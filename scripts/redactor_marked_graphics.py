import os
import sys
import json

# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
sys.path.append(PROJECT_ROOT)

import config

# Исходный файл (матрица 4х2)
INPUT_FILE = os.path.join(
    config.OPERATIONAL_DIR, "drivers", "prepared",
    "2026", "04",
    "marked_graphics_april_BLOCKED.json"
)

# Выходной файл (новая матрица 5х2)
OUTPUT_FILE = os.path.join(
    config.OPERATIONAL_DIR, "drivers", "prepared",
    "2026", "04",
    "marked_graphics_april_5x2_BLOCKED.json"
)


def convert_to_5x2():
    print(f"📥 Загрузка исходной матрицы: {os.path.basename(INPUT_FILE)}")

    if not os.path.exists(INPUT_FILE):
        print(f"❌ ОШИБКА: Исходный файл не найден по пути:\n{INPUT_FILE}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    drivers = data.get("drivers", [])

    # Списки для сортировки водителей
    morning_pool = []
    evening_pool = []
    other_drivers = []  # Для графиков 5х2 пр, которые не трогаем

    print("⚙️ Анализ текущих графиков и смен...")
    for driver in drivers:
        mode = str(driver.get("mode", "")).lower().replace("х", "x")

        if mode == "4x2":
            # Считаем, каких смен у водителя было больше (1 - утро, 2 - вечер)
            days_vals = list(driver.get("days", {}).values())
            c1 = days_vals.count("1")
            c2 = days_vals.count("2")

            if c1 >= c2:
                morning_pool.append(driver)
            else:
                evening_pool.append(driver)
        else:
            other_drivers.append(driver)

    # Сортируем пулы по старому block_id, чтобы бывшие напарники по маршрутам остались рядом
    morning_pool.sort(key=lambda x: x.get("block_id", 0))
    evening_pool.sort(key=lambda x: x.get("block_id", 0))

    print(f"📊 Найдено водителей 4x2: {len(morning_pool)} (утро) и {len(evening_pool)} (вечер).")
    print("🏗️ Пересборка блоков под цикл 5х2 (по 14 человек на блок)...")

    new_4x2_drivers = []
    block_counter = 1

    # Пока есть хотя бы один водитель, формируем новые блоки
    while morning_pool or evening_pool:
        current_block = []

        # Набираем 7 человек на УТРО
        for _ in range(7):
            if morning_pool:
                current_block.append((morning_pool.pop(0), "1"))
            elif evening_pool:
                # Если утренние закончились, берем вечерних и переводим на утро
                current_block.append((evening_pool.pop(0), "1"))

        # Набираем 7 человек на ВЕЧЕР
        for _ in range(7):
            if evening_pool:
                current_block.append((evening_pool.pop(0), "2"))
            elif morning_pool:
                # Если вечерние закончились, берем утренних и переводим на вечер
                current_block.append((morning_pool.pop(0), "2"))

        # Обрабатываем набранный блок
        for idx, (driver, shift_type) in enumerate(current_block):
            driver["mode"] = "5x2"
            driver["block_id"] = block_counter
            driver["matrix_role"] = idx  # Уникальная роль от 0 до 13

            # --- ГЕНЕРАЦИЯ СЕТКИ 5x2 НА 30 ДНЕЙ ---
            # Базовый цикл: 5 рабочих дней (смена shift_type), затем 2 выходных
            base_pattern = [shift_type] * 5 + ["В", "В"]

            # Сдвиг паттерна в зависимости от роли (от 0 до 6)
            r = idx % 7
            new_days = {}

            for day in range(1, 31):  # 30 дней в апреле
                # Математическая формула скользящего графика 5х2
                pattern_idx = (day - 1 - r) % 7
                new_days[str(day)] = base_pattern[pattern_idx]

            driver["days"] = new_days
            new_4x2_drivers.append(driver)

        block_counter += 1

    # Собираем всех водителей обратно
    data["drivers"] = new_4x2_drivers + other_drivers

    # Сохраняем новую матрицу
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"✅ Успешно! Сформировано {block_counter - 1} блоков по графику 5x2.")
    print(f"📁 Новая матрица сохранена:\n{OUTPUT_FILE}")


if __name__ == "__main__":
    convert_to_5x2()