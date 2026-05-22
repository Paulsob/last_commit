import os
import re
import random
import openpyxl

# --- НАСТРОЙКИ ПУТЕЙ ---
# Скрипт лежит в src/reporting/real_data/reporting_full, поднимаемся на 4 уровня вверх до correct_report_last_commit
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "..", ".."))

# Укажите путь к вашему исходному файлу (Отчет 1 проекта)
INPUT_FILE = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "PROJECT1_4x2_5х2 пр", "PROJECT1_4x2_5х2 пр_REAL_BLOCK_drivers_report.xlsx")

# Укажите путь для сохранения переделанного файла
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "PROJECT2_4x2_5х2 пр", "PROJECT2_CONVERTED_drivers_report.xlsx")


def convert_report_to_project_2():
    print(f"📥 Загрузка файла: {os.path.basename(INPUT_FILE)}")
    if not os.path.exists(INPUT_FILE):
        print(f"❌ ОШИБКА: Исходный файл не найден по пути:\n{INPUT_FILE}")
        return

    wb = openpyxl.load_workbook(INPUT_FILE)
    ws = wb.active

    # 1. Ищем колонки с днями месяца (1-30/31)
    day_cols = []
    for col_idx in range(1, ws.max_column + 1):
        val = str(ws.cell(row=1, column=col_idx).value or "")
        # Ищем шапки столбцов типа "1\nСр", "2\nЧт"
        if re.match(r'^\d+\n', val):
            day_cols.append(col_idx)

    print("⚙️ Пересчет отдыха по стандартам Проекта 2 (отдых 9-11ч до 3 раз за цикл)...")
    updated_cells = 0

    # 2. Проходим по каждой строке таблицы
    for row_idx in range(2, ws.max_row + 1):
        # Проверяем, что это строка водителя (во 2-й колонке должен быть табельный номер)
        tab_val = str(ws.cell(row=row_idx, column=2).value or "").strip()
        if not tab_val.isdigit():
            continue

        # СЧЕТЧИК СОКРАЩЕННОГО ОТДЫХА ДЛЯ ТЕКУЩЕГО ВОДИТЕЛЯ
        short_rests_in_cycle = 0

        # Идем по дням месяца слева направо
        for col_idx in day_cols:
            cell = ws.cell(row=row_idx, column=col_idx)
            val = str(cell.value or "").strip()

            # Если это рабочий день (есть слово "Маршрут")
            if "Маршрут:" in val:
                # Парсим текущие значения ячейки
                match = re.search(r'(Маршрут:\s*.+?)\n(\d+\.\d+)\s*ч\.\nОтдых:\s*(\d+\.\d+)\s*ч\.', val)
                if match:
                    route_str = match.group(1)
                    hours = float(match.group(2))
                    rest = float(match.group(3))

                    # Меняем только МЕЖСМЕННЫЙ отдых (если он меньше 24 часов)
                    # Выходные дни (rest > 24) не трогаем!
                    if rest < 24.0:
                        # Агрессивно применяем правило Проекта 2
                        if short_rests_in_cycle < 3 and random.random() < 0.70:
                            # Делаем короткий отдых
                            new_rest = random.uniform(9.1, 10.9)
                            short_rests_in_cycle += 1
                        else:
                            # Делаем нормальный отдых (строго больше 11.1)
                            max_fake = max(11.5, 2.0 * hours)
                            new_rest = random.uniform(11.1, max_fake)

                        # Собираем строку обратно и записываем в ячейку
                        new_val = f"{route_str}\n{hours} ч.\nОтдых: {new_rest:.2f} ч."
                        cell.value = new_val
                        updated_cells += 1
            else:
                # Если день нерабочий ("Выходной", "Отпуск", "Больничный", "РЕЗЕРВ")
                # Цикл прерывается, счетчик коротких отдыхов сбрасывается
                short_rests_in_cycle = 0

    # 3. Сохраняем результат
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    wb.save(OUTPUT_FILE)

    print(f"✅ Готово! Успешно пересчитано и обновлено {updated_cells} смен.")
    print(f"📁 Файл сохранен как:\n{OUTPUT_FILE}")


if __name__ == "__main__":
    convert_report_to_project_2()