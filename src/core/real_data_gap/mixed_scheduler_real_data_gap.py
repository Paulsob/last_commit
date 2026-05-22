import sys
import os
import json
import calendar
import time

# 📍 1. Находим корень проекта (на 3 уровня выше от текущей папки)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
sys.path.append(PROJECT_ROOT)

import config

# Импорт утилит из src/core/utils.py
from src.core.utils import (
    load_reference_data, load_absences_data, is_absent, is_qualified,
    count_permits, calculate_dynamic_quotas, get_day_type
)

PRIMARY_SCHEDULE = config.PRIMARY_SCHEDULE
SECONDARY_SCHEDULE = config.SECONDARY_SCHEDULE


def build_hybrid_driver_pools(drivers_data):
    """Распределяет водителей по пулам PRIMARY и SECONDARY"""
    pool_primary = {}
    pool_secondary = []

    drivers_list = drivers_data.get("drivers", []) if isinstance(drivers_data, dict) else drivers_data

    debug_modes = {}
    # Нормализация для защиты от смешивания русской 'х' и латинской 'x'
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

    return pool_primary, pool_secondary


# 📍 2. Теперь функция принимает пути и название сценария
def generate_hybrid_schedule(trams_file_path, scenario_name):
    start_time = time.time()

    # Загрузка справочников
    route_models_dict, _ = load_reference_data()
    absences_data = load_absences_data()

    # Загрузка РЕАЛЬНЫХ допусков
    REAL_PERMITS_FILE = os.path.join(config.REF_DIR, "permits_real.json")
    permits_dict = {}
    try:
        with open(REAL_PERMITS_FILE, "r", encoding="utf-8") as f:
            permits_raw = json.load(f)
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
    except FileNotFoundError:
        print(f"\n[ОШИБКА] Файл реальных допусков не найден: {REAL_PERMITS_FILE}")
        return 0, 0

    # 📍 ИСПРАВЛЕНИЕ 1: Читаем файл с реальными графиками (без приставок 5x2 и BLOCKED)
    REAL_DRIVERS_FILE = os.path.join(
        config.OPERATIONAL_DIR, "drivers", "prepared",
        str(config.TARGET_YEAR), f"{config.TARGET_MONTH:02d}",
        "marked_graphics_april.json"
    )

    try:
        with open(trams_file_path, "r", encoding="utf-8") as f:
            trams_data = json.load(f)
        with open(REAL_DRIVERS_FILE, "r", encoding="utf-8") as f:
            drivers_data = json.load(f)
    except FileNotFoundError as e:
        print(f"\n[ОШИБКА] Файл не найден: {e.filename}")
        return 0, 0

    YEAR = int(drivers_data.get("year", config.TARGET_YEAR))
    MONTH = int(drivers_data.get("month", config.TARGET_MONTH))
    DAYS_IN_MONTH = calendar.monthrange(YEAR, MONTH)[1]

    print(f"\n--- ГЕНЕРАЦИЯ: {scenario_name} ---")

    pool_primary, pool_secondary = build_hybrid_driver_pools(drivers_data)

    monthly_result = []
    total_assigned_primary = 0
    total_assigned_secondary = 0
    total_unassigned = 0
    overall_used_drivers = set()

    # ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ ПРИОРИТЕТА
    def candidate_priority(x):
        tab = str(x["driver"].get("tab_number"))
        driver_routes = set(str(r) for r in permits_dict.get(tab, {}).get("routes", []))
        target_routes = {"20", "48", "55"}

        if "ALL" in driver_routes:
            target_count = 3
        else:
            target_count = len(target_routes.intersection(driver_routes))

        return (target_count, count_permits(tab, permits_dict))

    for current_day in range(1, DAYS_IN_MONTH + 1):
        current_day_type = "рабочий"
        current_date_str = f"{YEAR}-{MONTH:02d}-{current_day:02d}"

        daily_assignments = []
        daily_unassigned = []
        day_assigned_primary = 0
        day_assigned_secondary = 0

        # Собираем доступных водителей на сегодня
        available_secondary_today = []
        for d in pool_secondary:
            actual_status = str(d["schedule_dict"].get(str(current_day), "В"))
            if actual_status in ["1", "2"]:
                if not is_absent(d.get("tab_number"), current_date_str, absences_data):
                    available_secondary_today.append({"driver": d, "actual_shift": actual_status})

        available_primary_today = []
        for b_id, roles_dict in pool_primary.items():
            for role, driver in roles_dict.items():
                actual_status = str(driver["schedule_dict"].get(str(current_day), "В"))
                if actual_status in ["1", "2"]:
                    if not is_absent(driver.get("tab_number"), current_date_str, absences_data):
                        available_primary_today.append({
                            "block_id": b_id, "role": str(role),
                            "driver": driver, "actual_shift": actual_status
                        })

        for route in trams_data:
            if route.get("день") and route.get("день") != "рабочий": continue

            route_num = route.get("маршрут")
            required_models = route_models_dict.get(str(route_num), [])

            for tram in route.get("трамваи", []):
                tram_num = tram.get("номер")

                # 📍 3. ПРОВЕРКА НА РАЗРЫВНОЙ ГРАФИК
                is_gap_shift = str(tram.get("разрыв", "")).strip().lower() == "да"

                s1 = tram.get("смена_1", {})
                s2 = tram.get("смена_2", {})
                has_s1 = bool(s1.get("отправление"))
                has_s2 = bool(s2.get("отправление"))

                if is_gap_shift and has_s1 and has_s2:
                    # ==========================================
                    # ЛОГИКА ДЛЯ РАЗРЫВНОГО ГРАФИКА (1 водитель на 2 смены)
                    # ==========================================
                    is_assigned = False

                    # Ищем PRIMARY
                    candidates = [
                        x for x in available_primary_today
                        if is_qualified(x["driver"], route_num, required_models, permits_dict)
                    ]
                    if candidates:
                        candidates.sort(key=candidate_priority)
                        pick = candidates[0]
                        available_primary_today.remove(pick)
                        overall_used_drivers.add(pick["driver"].get("tab_number"))

                        # Создаем 2 записи для одного водителя
                        for shift_name, shift_data in [("Утро", s1), ("Вечер", s2)]:
                            daily_assignments.append({
                                "маршрут": route_num, "трамвай": tram_num, "смена": shift_name,
                                "время": f"{shift_data.get('отправление')} - {shift_data.get('прибытие')}",
                                "график_водителя": PRIMARY_SCHEDULE,
                                "таб_номер_водителя": pick["driver"].get("tab_number"),
                                "роль_по_матрице": pick["role"],
                                "комментарий": f"Разрыв (Блок {pick['block_id']})"
                            })
                        is_assigned = True
                        day_assigned_primary += 2

                    # Ищем SECONDARY
                    if not is_assigned:
                        candidates_sec = [
                            x for x in available_secondary_today
                            if is_qualified(x["driver"], route_num, required_models, permits_dict)
                        ]
                        if candidates_sec:
                            candidates_sec.sort(key=candidate_priority)
                            pick_sec = candidates_sec[0]
                            available_secondary_today.remove(pick_sec)
                            overall_used_drivers.add(pick_sec["driver"].get("tab_number"))

                            for shift_name, shift_data in [("Утро", s1), ("Вечер", s2)]:
                                daily_assignments.append({
                                    "маршрут": route_num, "трамвай": tram_num, "смена": shift_name,
                                    "время": f"{shift_data.get('отправление')} - {shift_data.get('прибытие')}",
                                    "график_водителя": SECONDARY_SCHEDULE,
                                    "таб_номер_водителя": pick_sec["driver"].get("tab_number"),
                                    "роль_по_матрице": "Без роли",
                                    "комментарий": f"Разрыв {SECONDARY_SCHEDULE}"
                                })
                            is_assigned = True
                            day_assigned_secondary += 2

                    # Если никто не найден
                    if not is_assigned:
                        for shift_name in ["Утро", "Вечер"]:
                            daily_unassigned.append({
                                "маршрут": route_num, "трамвай": tram_num,
                                "смена": shift_name, "причина": "Нет водителя на разрыв"
                            })

                else:
                    # ==========================================
                    # СТАНДАРТНАЯ ЛОГИКА (Разные водители)
                    # ==========================================
                    shifts = []
                    if has_s1: shifts.append(("Утро", s1))
                    if has_s2: shifts.append(("Вечер", s2))

                    for shift_name, shift_data in shifts:
                        is_assigned = False
                        required_shift_type = "1" if shift_name == "Утро" else "2"

                        # Назначение PRIMARY
                        candidates = [
                            x for x in available_primary_today
                            if x["actual_shift"] == required_shift_type
                               and is_qualified(x["driver"], route_num, required_models, permits_dict)
                        ]

                        if candidates:
                            candidates.sort(key=candidate_priority)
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

                        # Назначение SECONDARY
                        if not is_assigned:
                            candidates_sec = [
                                x for x in available_secondary_today
                                if x["actual_shift"] == required_shift_type
                                   and is_qualified(x["driver"], route_num, required_models, permits_dict)
                            ]
                            if candidates_sec:
                                candidates_sec.sort(key=candidate_priority)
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

                        if not is_assigned:
                            daily_unassigned.append({
                                "маршрут": route_num, "трамвай": tram_num,
                                "смена": shift_name, "причина": "Нет водителя"
                            })

        total_assigned_primary += day_assigned_primary
        total_assigned_secondary += day_assigned_secondary
        total_unassigned += len(daily_unassigned)

        monthly_result.append({
            "дата": current_date_str, "тип_дня": current_day_type,
            "успешные_назначения": daily_assignments,
            "открытые_смены_без_водителя": daily_unassigned
        })

    # 📍 4. Изолированное сохранение результатов сценария
    file_prefix = f"{PRIMARY_SCHEDULE}_{SECONDARY_SCHEDULE}".replace(" ", "_")
    output_dir = os.path.join(config.OUTPUT_DIR, str(YEAR), f"{MONTH:02d}", f"{file_prefix}_{scenario_name}")
    os.makedirs(output_dir, exist_ok=True)

    # 📍 ИСПРАВЛЕНИЕ 2: Убрал префикс "5x2_" из имени файла
    final_path = os.path.join(output_dir, f"{file_prefix}_20_48_55_{scenario_name}_final_schedule.json")
    with open(final_path, "w", encoding="utf-8") as f:
        json.dump(monthly_result, f, ensure_ascii=False, indent=2)

    return len(overall_used_drivers), total_unassigned


if __name__ == "__main__":

    # 📍 5. Пути к обоим файлам расписания
    path_full = os.path.join(config.OPERATIONAL_DIR, "schedule", "prepared", "for_gap", "20_48_55_full.json")
    path_gap = os.path.join(config.OPERATIONAL_DIR, "schedule", "prepared", "for_gap", "20_48_55_gap.json")

    # ЗАПУСК 1: БЕЗ РАЗРЫВОВ
    drivers_no_gap, unassigned_no_gap = generate_hybrid_schedule(path_full, "NO_GAP")

    # ЗАПУСК 2: С РАЗРЫВАМИ
    drivers_with_gap, unassigned_with_gap = generate_hybrid_schedule(path_gap, "WITH_GAP")

    # ИТОГОВАЯ ТАБЛИЦА
    print(" ИТОГОВОЕ СРАВНЕНИЕ РЕЗУЛЬТАТОВ:")
    print(f" БЕЗ разрывов (NO_GAP):  Водителей: {drivers_no_gap} | Открытых смен: {unassigned_no_gap}")
    print(f" С разрывами  (WITH_GAP): Водителей: {drivers_with_gap} | Открытых смен: {unassigned_with_gap}")