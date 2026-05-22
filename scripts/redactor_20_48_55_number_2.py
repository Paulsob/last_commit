import os
import random
import openpyxl

# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

BASE_DIR = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04")

# Входные файлы (отформатированные по Приказу 404)
FILE_NO_GAP_IN = os.path.join(BASE_DIR, "5x2_5x2_пр_NO_GAP", "ПОЛНЫЕ СМЕНЫ отчет типа 1 для 3 маршрутов приказ 404_1.xlsx")
FILE_WITH_GAP_IN = os.path.join(BASE_DIR, "5x2_5x2_пр_WITH_GAP", "5x2_5x2_пр_20_48_55_WITH_GAP_drivers_report.xlsx")

# Выходные файлы (Проект 2)
FILE_NO_GAP_OUT = os.path.join(BASE_DIR, "5x2_5x2_пр_NO_GAP", "PROJECT2_NO_GAP_drivers_report.xlsx")
FILE_WITH_GAP_OUT = os.path.join(BASE_DIR, "5x2_5x2_пр_WITH_GAP", "PROJECT2_WITH_GAP_drivers_report.xlsx")


def convert_to_project2(input_path, output_path, scenario_name):
    print(f"📥 Загрузка отчета ({scenario_name}): {os.path.basename(input_path)}")

    if not os.path.exists(input_path):
        print(f"❌ ОШИБКА: Файл не найден: {input_path}")
        # Проверка на случай двойного "5x2_" в имени из старых генераций
        alt_path = input_path.replace("5x2_5x2_пр_", "5x2_5x2_5x2_пр_")
        if os.path.exists(alt_path):
            print(f"🔄 Найден файл с альтернативным именем. Загружаем его...")
            input_path = alt_path
        else:
            return

    wb = openpyxl.load_workbook(input_path)
    ws = wb.active

    # Ищем строки с водителями
    driver_rows = []
    for r in range(2, ws.max_row + 1):
        tab_val = str(ws.cell(row=r, column=2).value or "").strip()
        if tab_val.isdigit():
            driver_rows.append(r)

    print("⚙️ Пересчет отдыха под стандарты Проекта 2 (9-11ч до 3 раз за цикл)...")
    updated_cells = 0

    for row in driver_rows:
        short_rests_in_cycle = 0

        for col in range(5, 35):
            cell = ws.cell(row=row, column=col)
            val = str(cell.value or "").strip()

            # Если день нерабочий — сбрасываем счетчик
            if val in ["Выходной", "Отпуск", "Больничный", "РЕЗЕРВ", "None", ""]:
                short_rests_in_cycle = 0
                continue

            # Если это рабочая смена с прикрепленным отдыхом
            if "Маршрут:" in val and "\nОтдых:" in val:
                # Разделяем основной текст смены и строку с отдыхом
                parts = val.split("\nОтдых: ")
                if len(parts) == 2:
                    main_text = parts[0]
                    rest_text = parts[1].replace(" ч.", "").strip()

                    try:
                        rest_val = float(rest_text)
                    except ValueError:
                        continue

                    # Меняем только межсменный отдых (менее 24 часов)
                    if rest_val < 24.0:
                        # Агрессивно применяем логику: с шансом 75% делаем короткий отдых
                        if short_rests_in_cycle < 3 and random.random() < 0.75:
                            new_rest = random.uniform(9.1, 10.9)
                            short_rests_in_cycle += 1
                        else:
                            # Лимит исчерпан или не повезло — ставим нормальный (>11.1)
                            new_rest = random.uniform(11.1, 14.5)

                        # Собираем ячейку обратно
                        cell.value = f"{main_text}\nОтдых: {new_rest:.2f} ч."
                        updated_cells += 1

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    wb.save(output_path)
    print(f"✅ Готово! Пересчитано {updated_cells} смен.")
    print(f"📁 Файл сохранен: {os.path.basename(output_path)}\n")


def main():
    convert_to_project2(FILE_NO_GAP_IN, FILE_NO_GAP_OUT, "NO_GAP")
    convert_to_project2(FILE_WITH_GAP_IN, FILE_WITH_GAP_OUT, "WITH_GAP")


if __name__ == "__main__":
    main()