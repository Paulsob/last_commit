import os
import json
from openpyxl import load_workbook

# ==========================================
# КОНФИГУРАЦИЯ ПУТЕЙ И ПАРАМЕТРОВ
# ==========================================

# Определяем пути (скрипт лежит в /formatting_data)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(CURRENT_DIR)

# Откуда берем и куда кладем
INPUT_FILE = os.path.join(BASE_DIR, "input_data", "01_source_files", "Graphic_TM5_may_redactor.xlsx")
# Для примера сохраняем в соседнюю папку. Если нужна другая - просто поменяйте путь
OUTPUT_FILE = os.path.join(BASE_DIR, "input_data", "02_parsed_json", "real_graphics_may.json")

TARGET_MONTH = "10"
TARGET_YEAR = 2026


# ==========================================
# ЛОГИКА ПАРСИНГА
# ==========================================

def parse_schedule():
    if not os.path.exists(INPUT_FILE):
        print(f"Ошибка: Файл не найден по пути {INPUT_FILE}")
        return

    print(f"Чтение файла: {INPUT_FILE}...")
    # data_only=True позволяет читать значения, а не формулы, если они там есть
    wb = load_workbook(INPUT_FILE, data_only=True)
    sheet = wb.active

    drivers = []

    # Итерируемся начиная с 4-й строки (1-2 пустые/служебные, 3 заголовок)
    for row in sheet.iter_rows(min_row=4, values_only=True):
        tab_num_raw = row[0]

        # Если табельный пустой, значит таблица закончилась или это пустая строка
        if tab_num_raw is None:
            continue

        try:
            # Приводим '03979' к целому числу 3979 (согласно вашему примеру)
            tab_num = int(tab_num_raw)
        except ValueError:
            continue

        # 3-я колонка (индекс 2) содержит режим работы (например, "4х2")
        mode = str(row[2]).strip() if row[2] else ""

        days_dict = {}
        # Дни месяца идут с 7-й колонки (индекс 6) по 37-ю (индекс 36)
        for i, col_idx in enumerate(range(6, 37)):
            day_num = str(i + 1)
            cell_val = row[col_idx]

            # Добавляем в словарь только непустые ячейки (отбрасываем None)
            if cell_val is not None and str(cell_val).strip() != "":
                days_dict[day_num] = str(cell_val).strip()

        driver_data = {
            "tab_number": tab_num,
            "mode": mode,
            "days": days_dict
        }
        drivers.append(driver_data)

    # Итоговый словарь
    result = {
        "month": TARGET_MONTH,
        "year": TARGET_YEAR,
        "drivers": drivers
    }

    # Создаем папку назначения, если её еще нет
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    # Сохраняем в JSON
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"Успешно! Распарсено {len(drivers)} водителей.")
    print(f"Файл сохранен: {OUTPUT_FILE}")


if __name__ == "__main__":
    parse_schedule()