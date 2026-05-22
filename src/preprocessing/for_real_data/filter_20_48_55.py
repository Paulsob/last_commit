import json
import os
import sys

# 📍 1. Динамически вычисляем корень проекта
# __file__ = src/preprocessing/for_real_data/filter_20_48_55.py
# Поднимаемся на 3 уровня вверх: for_real_data -> preprocessing -> src -> PROJECT_ROOT
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))

# Добавляем корень в sys.path, чтобы Python увидел файл config.py
sys.path.append(PROJECT_ROOT)

import config


def get_driver_pattern(driver):
    """
    Извлекает рисунок расписания водителя в виде кортежа.
    Например: ('1', '1', '1', 'В', 'В', '1', ...)
    """
    days_dict = driver.get("days", {})
    # Берем ключи-дни (1, 2, 3...), переводим в числа для правильной сортировки (чтобы '10' шло после '9')
    sorted_days = sorted([k for k in days_dict.keys() if k.isdigit()], key=int)
    # Возвращаем неизменяемую последовательность
    return tuple(days_dict[str(d)] for d in sorted_days)


def create_smart_blocks(input_path, output_path):
    print(f"📥 Чтение файла: {input_path}")

    if not os.path.exists(input_path):
        print(f"❌ ОШИБКА: Файл не найден по пути:\n{input_path}")
        return

    with open(input_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    all_drivers = data.get("drivers", [])
    target_routes = {"20", "48", "55"}

    # ---------------------------------------------------------
    # ЭТАП 1: Отбор водителей с нужными допусками
    # ---------------------------------------------------------
    filtered_drivers = []
    for driver in all_drivers:
        routes = set(str(r) for r in driver.get("allowed_routes", []))
        if target_routes.intersection(routes) or "ALL" in routes:
            filtered_drivers.append(driver)

    print(f"✅ Отбор пройден: {len(filtered_drivers)} из {len(all_drivers)} водителей.")

    # ---------------------------------------------------------
    # ЭТАП 2: Разделение по типам графиков
    # ---------------------------------------------------------
    drivers_4x2 = []
    drivers_other = []

    for driver in filtered_drivers:
        # Унифицируем букву "х" (заменяем кириллицу на латиницу для проверки)
        mode = str(driver.get("mode", "")).strip().lower().replace("х", "x")
        if "4x2" in mode:
            drivers_4x2.append(driver)
        else:
            drivers_other.append(driver)

    # ---------------------------------------------------------
    # ЭТАП 3: Умная группировка 4х2 (Уникальные рисунки)
    # ---------------------------------------------------------
    blocks_4x2 = []

    for driver in drivers_4x2:
        pattern = get_driver_pattern(driver)
        placed = False

        # Ищем блок, в котором еще НЕТ такого рисунка графика
        for block in blocks_4x2:
            pattern_exists = any(get_driver_pattern(d) == pattern for d in block)
            if not pattern_exists:
                block.append(driver)
                placed = True
                break

        if not placed:
            blocks_4x2.append([driver])

    # ---------------------------------------------------------
    # ЭТАП 4: Назначение block_id и объединение
    # ---------------------------------------------------------
    final_drivers_list = []
    block_counter = 1

    # Сохраняем блоки 4х2
    for block in blocks_4x2:
        for driver in block:
            driver["block_id"] = block_counter
            final_drivers_list.append(driver)
        print(f"📦 Блок {block_counter} (4х2): {len(block)} чел.")
        block_counter += 1

    # Сохраняем остальные графики (например, 5х2 пр)
    if drivers_other:
        print(f"📦 Блок {block_counter} (Остальные графики): {len(drivers_other)} чел.")
        for driver in drivers_other:
            driver["block_id"] = block_counter
            final_drivers_list.append(driver)

    # Заменяем старый список водителей на новый
    data["drivers"] = final_drivers_list

    # ---------------------------------------------------------
    # Сохранение результата
    # ---------------------------------------------------------
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n💾 Результат успешно сохранен в:\n{output_path}")


if __name__ == "__main__":
    # 📍 2. Собираем динамические пути на основе настроек из config.py
    # Путь до папки: data/input_data/03_operational/drivers/prepared/2026/04/
    target_dir = os.path.join(
        config.OPERATIONAL_DIR,
        "drivers",
        "prepared",
        str(config.TARGET_YEAR),
        f"{config.TARGET_MONTH:02d}"
    )

    INPUT_FILE = os.path.join(target_dir, "marked_graphics_april.json")
    OUTPUT_FILE = os.path.join(target_dir, "marked_graphics_april_BLOCKED.json")

    create_smart_blocks(INPUT_FILE, OUTPUT_FILE)