import sys
import os
import json
import calendar
import time

# Подключаем конфиг
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from ..utils import (
    load_reference_data, load_absences_data, is_absent, is_qualified,
    count_permits, calculate_dynamic_quotas, get_day_type
)

PRIMARY_SCHEDULE = "4x2"
SECONDARY_SCHEDULE = "5х2 пр"


def build_hybrid_driver_pools(drivers_data):
    pool_primary = {}
    pool_secondary = []

    drivers_list = drivers_data.get("drivers", []) if isinstance(drivers_data, dict) else drivers_data

    debug_modes = {}
    normalized_primary = PRIMARY_SCHEDULE.replace("х", "x").replace("Х", "X")
    normalized_secondary = SECONDARY_SCHEDULE.replace("х", "x").replace("Х", "X") if SECONDARY_SCHEDULE else None

    for driver in drivers_list:
        sched_mode = str(driver.get("mode") or driver.get("schedule_type"))
        debug_modes[sched_mode] = debug_modes.get(sched_mode, 0) + 1
        driver["schedule_dict"] = driver.get("days", {})

        normalized_mode = sched_mode.replace("х", "x").replace("Х", "X")

        if normalized_mode == normalized_primary:
            b_id = driver.get("block_id", 0)
            m_role = driver.get("matrix_role", 0)
            if b_id not in pool_primary:
                pool_primary[b_id] = {}
            pool_primary[b_id][m_role] = driver

        elif normalized_secondary and normalized_mode == normalized_secondary:
            pool_secondary.append(driver)

    print("\n" + "=" * 40)
    print(f"[DEBUG] ЗАГРУЗКА ПУЛА ВОДИТЕЛЕЙ:")
    print(f"[DEBUG] Ищем PRIMARY: '{PRIMARY_SCHEDULE}', SECONDARY: '{SECONDARY_SCHEDULE}'")
    print(f"[DEBUG] Найденные режимы (mode) в JSON:")
    for m, count in debug_modes.items():
        print(f"        - '{m}': {count} чел.")

    total_in_primary = sum(len(roles) for roles in pool_primary.values())
    print(f"[DEBUG] Успешно добавлено в пул PRIMARY: {total_in_primary} чел.")
    print(f"[DEBUG] Успешно добавлено в пул SECONDARY: {len(pool_secondary)} чел.")
    print("=" * 40 + "\n")

    return pool_primary, pool_secondary


def generate_hybrid_schedule():
    start_time = time.time()

    # 1. Загрузка справочников (игнорируем синтетические допуски из utils)
    route_models_dict, _ = load_reference_data()
    absences_data = load_absences_data()

    # Эксклюзивная загрузка РЕАЛЬНЫХ допусков
    REAL_PERMITS_FILE = os.path.join(config.REF_DIR, "permits_real.json")
    permits_dict = {}
    try:
        with open(REAL_PERMITS_FILE, "r", encoding="utf-8") as f:
            permits_raw = json.load(f)
            # Поддерживаем оба формата (и список, и словарь), как у тебя в utils.py
            if isinstance(permits_raw, list):
                for p in permits_raw:
                    tab = str(p.get("tab_number"))
                    if tab:
                        permits_dict[tab] = {
                            "routes": p.get("routes", []),
                            "models": p.get("models", [])
                        }
            elif isinstance(permits_raw, dict):
                permits_dict = permits_raw
        print(f"[DEBUG] Загружены РЕАЛЬНЫЕ допуски: {len(permits_dict)} записей")
    except FileNotFoundError:
        print(f"\n[ОШИБКА] Файл реальных допусков не найден: {REAL_PERMITS_FILE}")
        return

    # Загружаем JSON трамваев и водителей
    REAL_DRIVERS_FILE = os.path.join(config.OPERATIONAL_DIR, "drivers", "prepared","2026", "04", "marked_graphics_april.json")
    REAL_TRAMS_FILE = config.SCHEDULE_PREPARED

    try:
        with open(REAL_TRAMS_FILE, "r", encoding="utf-8") as f:
            trams_data = json.load(f)
        with open(REAL_DRIVERS_FILE, "r", encoding="utf-8") as f:
            drivers_data = json.load(f)
    except FileNotFoundError as e:
        print(f"\n[ОШИБКА] Файл не найден: {e.filename}")
        return

    # Динамическое определение дат из файла
    global YEAR, MONTH, DAYS_IN_MONTH, CUSTOM_HOLIDAYS
    YEAR = int(drivers_data.get("year", config.TARGET_YEAR))
    MONTH = int(drivers_data.get("month", config.TARGET_MONTH))
    DAYS_IN_MONTH = calendar.monthrange(YEAR, MONTH)[1]

    CUSTOM_HOLIDAYS = []
    if MONTH == 5:
        CUSTOM_HOLIDAYS = [1, 9, 11]  # 9 мая суббота -> перенос на 11 понедельник

    print("=" * 60)
    print(f" СТАРТ МОДЕЛИРОВАНИЯ (РЕАЛЬНЫЕ ДАННЫЕ | БЕЗ ЛИМИТОВ ШТАТА)")
    print(f" Динамический период: {YEAR}-{MONTH:02d}")
    print("=" * 60)

    pool_primary, pool_secondary = build_hybrid_driver_pools(drivers_data)
    quotas = calculate_dynamic_quotas(trams_data, buffer_weekend=2)

    print("\nАНАЛИТИКА НАГРУЗКИ:")
    print(f" Смен в будни: {quotas['weekday_shifts']} | В выходные: {quotas['weekend_shifts']}\n")

    monthly_result = []
    total_assigned_primary = 0
    total_assigned_secondary = 0
    total_unassigned = 0
    unassigned_qualification = 0
    overall_used_drivers = set()

    print("Генерация расписания по дням:")
    print("-" * 60)

    for current_day in range(1, DAYS_IN_MONTH + 1):
        current_day_type = get_day_type(current_day, YEAR, MONTH, CUSTOM_HOLIDAYS)
        current_date_str = f"{YEAR}-{MONTH:02d}-{current_day:02d}"

        daily_assignments = []
        daily_unassigned = []
        day_assigned_primary = 0
        day_assigned_secondary = 0

        # Собираем доступных SECONDARY
        available_secondary_today = []
        for d in pool_secondary:
            actual_status = str(d["schedule_dict"].get(str(current_day), "В"))
            if actual_status in ["1", "2"]:
                if not is_absent(d.get("tab_number"), current_date_str, absences_data):
                    available_secondary_today.append({
                        "driver": d,
                        "actual_shift": actual_status
                    })

        # Собираем доступных PRIMARY
        available_primary_today = []
        for b_id, roles_dict in pool_primary.items():
            for role, driver in roles_dict.items():
                actual_status = str(driver["schedule_dict"].get(str(current_day), "В"))
                if actual_status in ["1", "2"]:
                    if not is_absent(driver.get("tab_number"), current_date_str, absences_data):
                        available_primary_today.append({
                            "block_id": b_id,
                            "role": str(role),
                            "driver": driver,
                            "actual_shift": actual_status
                        })

        for route in trams_data:
            if route.get("день") and route.get("день") != current_day_type: continue
            route_num = route.get("маршрут")
            required_models = route_models_dict.get(str(route_num), [])

            for tram in route.get("трамваи", []):
                tram_num = tram.get("номер")

                # Собираем только реальные смены, где время не null
                shifts = []

                # Проверка первой смены
                s1 = tram.get("смена_1")
                if s1 and s1.get("отправление") is not None and s1.get("прибытие") is not None:
                    shifts.append(("Утро", s1))

                # Проверка второй смены
                s2 = tram.get("смена_2")
                if s2 and s2.get("отправление") is not None and s2.get("прибытие") is not None:
                    shifts.append(("Вечер", s2))

                for shift_name, shift_data in shifts:
                    is_assigned = False
                    # ... (далее весь остальной код назначения без изменений)
                    is_assigned = False
                    required_shift_type = "1" if shift_name == "Утро" else "2"

                    # ЭТАП 1: Назначение PRIMARY (Без лимитов)
                    candidates = [
                        x for x in available_primary_today
                        if x["actual_shift"] == required_shift_type
                           and is_qualified(x["driver"], route_num, required_models, permits_dict)
                    ]

                    if candidates:
                        # Приоритет отдаем водителям с наименьшим числом допусков
                        candidates.sort(key=lambda x: count_permits(x["driver"].get("tab_number"), permits_dict))
                        pick = candidates[0]

                        available_primary_today.remove(pick)
                        overall_used_drivers.add(pick["driver"].get("tab_number"))

                        daily_assignments.append({
                            "маршрут": route_num, "трамвай": tram_num, "смена": shift_name,
                            "время": f"{shift_data.get('отправление')} - {shift_data.get('прибытие')}",
                            "график_водителя": PRIMARY_SCHEDULE,
                            "таб_номер_водителя": pick["driver"].get("tab_number"),
                            "роль_по_матрице": pick["role"],
                            "комментарий": f"Штатно (Блок {pick['block_id']})"
                        })
                        is_assigned = True
                        day_assigned_primary += 1

                    # ЭТАП 2: Назначение SECONDARY (в рабочие дни)
                    if not is_assigned and current_day_type == "рабочий":
                        candidates_sec = [
                            x for x in available_secondary_today
                            if x["actual_shift"] == required_shift_type
                               and is_qualified(x["driver"], route_num, required_models, permits_dict)
                        ]
                        if candidates_sec:
                            candidates_sec.sort(
                                key=lambda x: count_permits(x["driver"].get("tab_number"), permits_dict))
                            pick_sec = candidates_sec[0]

                            available_secondary_today.remove(pick_sec)
                            overall_used_drivers.add(pick_sec["driver"].get("tab_number"))

                            daily_assignments.append({
                                "маршрут": route_num, "трамвай": tram_num, "смена": shift_name,
                                "время": f"{shift_data.get('отправление')} - {shift_data.get('прибытие')}",
                                "график_водителя": SECONDARY_SCHEDULE,
                                "таб_номер_водителя": pick_sec["driver"].get("tab_number"),
                                "роль_по_матрице": "Без роли",
                                "комментарий": f"Штатно {SECONDARY_SCHEDULE}"
                            })
                            is_assigned = True
                            day_assigned_secondary += 1

                    # ЭТАП 3: Обработка незакрытых смен
                    if not is_assigned:
                        unassigned_qualification += 1
                        daily_unassigned.append({
                            "маршрут": route_num, "трамвай": tram_num,
                            "смена": shift_name, "причина": "Нет водителя с допуском и нужной сменой"
                        })

        total_assigned_primary += day_assigned_primary
        total_assigned_secondary += day_assigned_secondary
        total_unassigned += len(daily_unassigned)

        sec_label = SECONDARY_SCHEDULE if SECONDARY_SCHEDULE else "Откл"
        print(
            f"День {current_day:02d} | {current_day_type.ljust(8)} | {PRIMARY_SCHEDULE}: {day_assigned_primary:3} | {sec_label}: {day_assigned_secondary:3} | Резерв: {len(available_primary_today):2} | Открыто: {len(daily_unassigned):2}")
        monthly_result.append({
            "дата": f"{current_date_str}", "тип_дня": current_day_type,
            "успешные_назначения": daily_assignments,
            "открытые_смены_без_водителя": daily_unassigned
        })

    print("-" * 60)

    print("-" * 60)

    # Строим динамический путь для сохранения, игнорируя config.get_schedule_output_dir
    file_prefix = f"{PRIMARY_SCHEDULE}_{SECONDARY_SCHEDULE}" if SECONDARY_SCHEDULE else PRIMARY_SCHEDULE
    output_dir = os.path.join(config.OUTPUT_DIR, str(YEAR), f"{MONTH:02d}", file_prefix)

    os.makedirs(output_dir, exist_ok=True)
    final_output_path = os.path.join(output_dir, f"{file_prefix}_REAL_BLOCK_final_schedule.json")

    with open(final_output_path, "w", encoding="utf-8") as f:
        json.dump(monthly_result, f, ensure_ascii=False, indent=2)

    print(f"\nФайл сохранён: {final_output_path}")
    print("=" * 60)
    print(" ИТОГИ:")
    print(f"  - Назначено {PRIMARY_SCHEDULE}:  {total_assigned_primary}")
    if SECONDARY_SCHEDULE:
        print(f"  - Назначено {SECONDARY_SCHEDULE}: {total_assigned_secondary}")

    print(f"  - ВСЕГО уникальных водителей: {len(overall_used_drivers)} чел.")
    print(f"  - Не закрыто всего:     {total_unassigned}")
    print("=" * 60)

    execution_time = time.time() - start_time
    print(f"Время выполнения: {execution_time:.2f} сек.")

    return len(overall_used_drivers), total_unassigned, (total_assigned_primary + total_assigned_secondary)


if __name__ == "__main__":
    generate_hybrid_schedule()