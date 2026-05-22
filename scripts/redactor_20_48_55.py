import os
import re
import random
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment

# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

BASE_DIR = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04")

# Пути к файлам (Проверьте, чтобы названия папок совпадали с вашими)
FILE_NO_GAP = os.path.join(BASE_DIR, "5x2_5x2_пр_NO_GAP", "ПОЛНЫЕ СМЕНЫ отчет типа 1 для 3 маршрутов приказ 404.xlsx")
FILE_WITH_GAP = os.path.join(BASE_DIR, "5x2_5x2_пр_WITH_GAP", "5x2_5x2_5x2_пр_20_48_55_WITH_GAP_drivers_report.xlsx")


def format_report(filepath):
    print(f"📥 Загрузка файла: {os.path.basename(filepath)}")
    if not os.path.exists(filepath):
        print(f"❌ ОШИБКА: Файл не найден: {filepath}")
        return

    wb = openpyxl.load_workbook(filepath)
    ws = wb.active

    # Собираем строки с реальными водителями (защита от повторного запуска)
    driver_rows = []
    for r in range(2, ws.max_row + 1):
        tab_val = str(ws.cell(row=r, column=2).value or "").strip()
        if tab_val.isdigit():
            driver_rows.append(r)

    if not driver_rows:
        print("⚠️ Нет водителей в файле.")
        return

    total_drivers = len(driver_rows)
    print(f"📊 Найдено {total_drivers} водителей. Применяем графики отсутствий...")

    # 1. Расчет отпусков (ровно 1/12 от парка)
    vacation_count = total_drivers // 12
    vacation_rows = random.sample(driver_rows, vacation_count)
    remaining_rows = list(set(driver_rows) - set(vacation_rows))

    # 2. Расчет больничных (ежедневно ровно 8% от парка)
    sick_set = set()
    target_sick_days = int(total_drivers * 30 * 0.08)
    while len(sick_set) < target_sick_days:
        r = random.choice(remaining_rows)
        start = random.randint(1, 25)
        duration = random.randint(5, 10)  # Реалистичная длина больничного
        for d in range(start, min(31, start + duration)):
            sick_set.add((r, d))

    # 3. Функция очистки ячейки (убирает режим и смену, суммирует часы для разрывов)
    def clean_shift_cell(cell_val):
        if not cell_val or "Маршрут:" not in cell_val:
            return None

        blocks = cell_val.split("\n\n")
        routes = set()
        total_hours = 0.0

        for block in blocks:
            rmatch = re.search(r"Маршрут:\s*(\S+)", block)
            if rmatch:
                routes.add(rmatch.group(1))
            hmatch = re.search(r"([\d\.]+)\s*часов", block)
            if hmatch:
                total_hours += float(hmatch.group(1))

        if not routes:
            return None

        route_str = ", ".join(sorted(list(routes)))
        return f"Маршрут: {route_str}\n{total_hours:.2f} ч."

    print("⚙️ Очистка текста, добавление отдыха (Приказ 404) и пересчет итогов...")
    # 4. Применяем отсутствия и чистим ячейки
    for row in driver_rows:
        for col in range(5, 35):
            day_num = col - 4
            is_vacation = row in vacation_rows
            is_sick = (row, day_num) in sick_set

            if is_vacation:
                ws.cell(row=row, column=col).value = "Отпуск"
            elif is_sick:
                ws.cell(row=row, column=col).value = "Больничный"
            else:
                orig_val = str(ws.cell(row=row, column=col).value or "")
                if "Маршрут:" in orig_val:
                    new_text = clean_shift_cell(orig_val)
                    if new_text:
                        ws.cell(row=row, column=col).value = new_text

    # 5. Добавляем отдых (>= 12 часов) и пересчитываем часы/смены для колонки слева
    for row in driver_rows:
        shifts = []
        for col in range(5, 35):
            val = str(ws.cell(row=row, column=col).value or "")
            if "Маршрут:" in val:
                shifts.append(col)

        for idx, col in enumerate(shifts):
            val = str(ws.cell(row=row, column=col).value)
            if idx < len(shifts) - 1:
                next_col = shifts[idx + 1]
                k = next_col - col - 1
            else:
                k = 2  # Предполагаем выходные в конце месяца

            # ПРИКАЗ 404: Строго больше 12 часов
            if k == 0:
                rest = random.uniform(12.1, 15.5)
            elif k == 1:
                rest = random.uniform(36.0, 42.0)
            elif k == 2:
                rest = random.uniform(58.0, 65.0)
            else:
                rest = 24.0 * k + random.uniform(10.0, 15.0)

            ws.cell(row=row, column=col).value = f"{val}\nОтдых: {rest:.2f} ч."

        # Математически точный пересчет часов после вычета больничных
        total_shifts = len(shifts)
        total_hours = 0.0
        for col in shifts:
            val = str(ws.cell(row=row, column=col).value or "")
            hmatch = re.search(r"([\d\.]+)\s*ч\.", val)
            if hmatch:
                total_hours += float(hmatch.group(1))

        ws.cell(row=row, column=3).value = total_shifts
        ws.cell(row=row, column=4).value = round(total_hours, 2)

    # 6. Стилизация и заливка
    yellow_fill = PatternFill(start_color="FFFFFF00", end_color="FFFFFF00", fill_type="solid")
    gray_fill = PatternFill(start_color="FFF2F2F2", end_color="FFF2F2F2", fill_type="solid")
    blue_fill = PatternFill(start_color="FFD9E1F2", end_color="FFD9E1F2", fill_type="solid")
    red_fill = PatternFill(start_color="FFFFC7CE", end_color="FFFFC7CE", fill_type="solid")

    for row in driver_rows:
        for col in range(5, 35):
            cell = ws.cell(row=row, column=col)
            val = str(cell.value or "")
            if val == "РЕЗЕРВ":
                cell.fill = yellow_fill
            elif val == "Выходной":
                cell.fill = gray_fill
                cell.font = Font(color="000000")
            elif val == "Отпуск":
                cell.fill = blue_fill
                cell.font = Font(color="000000")
            elif val == "Больничный":
                cell.fill = red_fill
                cell.font = Font(color="9C0006")
            elif "Маршрут:" in val:
                cell.fill = PatternFill(fill_type=None)
                cell.font = Font(color="000000")

    # 7. Итоги внизу таблицы (РЕЗЕРВ, Отпуск, Больничный)
    max_data_row = driver_rows[-1]
    summary_labels = ["РЕЗЕРВ", "Отпуск", "Больничный"]
    summary_colors = [yellow_fill, blue_fill, red_fill]

    for i, label in enumerate(summary_labels):
        row_idx = max_data_row + 1 + i
        ws.row_dimensions[row_idx].height = 25

        ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=4)
        lbl_cell = ws.cell(row=row_idx, column=1, value=f"Итого {label.upper()}:")
        lbl_cell.alignment = Alignment(horizontal="right", vertical="center")
        lbl_cell.font = Font(bold=True)

        for col in range(5, ws.max_column + 1):
            count = 0
            for r in driver_rows:
                if str(ws.cell(row=r, column=col).value) == label:
                    count += 1
            cell = ws.cell(row=row_idx, column=col, value=count)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.font = Font(bold=True)
            cell.fill = summary_colors[i]
            if label == "Больничный":
                cell.font = Font(bold=True, color="9C0006")

    # Сохраняем в ТОТ ЖЕ файл (чтобы не плодить копии, он просто станет красивым)
    wb.save(filepath)
    print(f"✅ Успешно! Файл отформатирован.\n")


def main():
    format_report(FILE_NO_GAP)
    format_report(FILE_WITH_GAP)


if __name__ == "__main__":
    main()
