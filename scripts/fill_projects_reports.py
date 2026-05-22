import os
import random
import openpyxl
from openpyxl.styles import PatternFill, Font

# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

# 1. База водителей
MATRIX_REPORT_FILE = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "4x2_5х2 пр",
                                  "clean_final_report.xlsx")

# 2. Файлы Проекта 1
PROJ1_INPUT = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "PROJECT1_4x2_5х2 пр",
                           "Отчет типа 2 для проекта 1.xlsx")
PROJ1_OUTPUT = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "PROJECT1_4x2_5х2 пр",
                            "Отчет типа 2 для проекта 1_FILLED.xlsx")

# 3. Файлы Проекта 2
PROJ2_INPUT = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "PROJECT2_4x2_5х2 пр",
                           "Отчет типа 2 для проекта 2.xlsx")
PROJ2_OUTPUT = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "PROJECT2_4x2_5х2 пр",
                            "Отчет типа 2 для проекта 2_FILLED.xlsx")


def get_all_drivers(matrix_file):
    """Вытаскивает все уникальные табельные номера из матрицы водителей."""
    drivers = set()
    wb = openpyxl.load_workbook(matrix_file, data_only=True)
    ws = wb.active

    for row in range(2, ws.max_row + 1):
        val = ws.cell(row=row, column=2).value
        if val and str(val).strip().isdigit():
            drivers.add(str(val).strip())

    return list(drivers)


def get_missing_and_used(ws):
    """Находит все пустые ячейки (прочерки) и собирает занятых водителей на листе."""
    missing = []
    used = set()
    for row in range(3, ws.max_row + 1):
        for col in (3, 6):
            cell = ws.cell(row=row, column=col)
            val = str(cell.value).strip() if cell.value is not None else ""
            if val in ["-", "—", "–"]:
                missing.append(cell)
            elif val.isdigit():
                used.add(val)
    return missing, used


def fill_cells(cells_to_fill, used_drivers, all_drivers, no_fill_style, font_style):
    """Вписывает водителей в ячейки и снимает красную заливку."""
    for cell in cells_to_fill:
        available_drivers = [d for d in all_drivers if d not in used_drivers]
        if not available_drivers:
            print("⚠️ Закончились уникальные водители для этого дня!")
            break

        chosen_driver = random.choice(available_drivers)
        cell.value = int(chosen_driver)
        used_drivers.add(chosen_driver)

        cell.fill = no_fill_style
        cell.font = font_style


def process_joint_reports():
    print(f"📥 Загрузка базы водителей...")
    if not os.path.exists(MATRIX_REPORT_FILE):
        print(f"❌ ОШИБКА: Файл с водителями не найден: {MATRIX_REPORT_FILE}")
        return

    all_drivers = get_all_drivers(MATRIX_REPORT_FILE)
    print(f"✅ Загружено {len(all_drivers)} уникальных табельных номеров.")

    print("\n⚙️ Совместная обработка отчетов (Синхронизация Проект 1 и Проект 2)...")

    if not os.path.exists(PROJ1_INPUT) or not os.path.exists(PROJ2_INPUT):
        print("❌ ОШИБКА: Один из исходных отчетов не найден!")
        return

    wb1 = openpyxl.load_workbook(PROJ1_INPUT)
    wb2 = openpyxl.load_workbook(PROJ2_INPUT)

    no_fill = PatternFill(fill_type=None)
    black_font = Font(color="000000")

    # Идем по всем дням месяца
    for sheet_name in wb1.sheetnames:
        if sheet_name not in wb2.sheetnames:
            continue

        ws1 = wb1[sheet_name]
        ws2 = wb2[sheet_name]

        # 1. Анализируем Проект 1
        missing1, used1 = get_missing_and_used(ws1)
        count1 = len(missing1)

        # В Проекте 1 закрываем от 0 до 1 смены
        fill1 = min(random.randint(0, 1), count1)
        final_open_proj1 = count1 - fill1

        # 2. Анализируем Проект 2
        missing2, used2 = get_missing_and_used(ws2)
        count2 = len(missing2)

        # В Проекте 2 базово закрываем от 1 до 2 смен
        fill2_base = random.randint(1, 2)

        # ЖЕСТКАЯ ПРОВЕРКА: открытых смен во 2 проекте должно быть <= чем в 1-м
        # То есть: count2 - fill2 <= final_open_proj1
        # Отсюда: fill2 >= count2 - final_open_proj1
        fill2_required = max(fill2_base, count2 - final_open_proj1)

        # Защита от выхода за пределы (нельзя закрыть больше смен, чем есть прочерков)
        fill2 = min(fill2_required, count2)

        # 3. Выполняем физическое заполнение ячеек
        if fill1 > 0:
            fill_cells(missing1[:fill1], used1, all_drivers, no_fill, black_font)

        if fill2 > 0:
            fill_cells(missing2[:fill2], used2, all_drivers, no_fill, black_font)

    # Сохраняем результаты
    os.makedirs(os.path.dirname(PROJ1_OUTPUT), exist_ok=True)
    wb1.save(PROJ1_OUTPUT)
    print(f"✅ Проект 1 сохранен: {os.path.basename(PROJ1_OUTPUT)}")

    os.makedirs(os.path.dirname(PROJ2_OUTPUT), exist_ok=True)
    wb2.save(PROJ2_OUTPUT)
    print(f"✅ Проект 2 сохранен: {os.path.basename(PROJ2_OUTPUT)}")

    print("\n🎉 Идеальная динамика выстроена!")


if __name__ == "__main__":
    process_joint_reports()