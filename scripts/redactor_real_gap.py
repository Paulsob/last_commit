import os
import re
import random
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment

# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

BASE_DIR = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04")

# Пути к файлам (Проверьте, чтобы папки совпадали)
FILE_NO_GAP = os.path.join(BASE_DIR, "4x2_5x2_пр_NO_GAP", "4x2_5x2_пр_20_48_55_NO_GAP_drivers_report.xlsx")
FILE_WITH_GAP = os.path.join(BASE_DIR, "4x2_5x2_пр_WITH_GAP", "4x2_5x2_пр_20_48_55_WITH_GAP_drivers_report.xlsx")


def format_report(filepath):
    print(f"\n📥 Загрузка файла: {os.path.basename(filepath)}")
    if not os.path.exists(filepath):
        print(f"❌ ОШИБКА: Файл не найден: {filepath}")
        return

    wb = openpyxl.load_workbook(filepath)
    ws = wb.active

    # 1. Анализ водителей и подсчет резерва
    driver_stats = {}  # Формат: {row_index: reserve_count}
    for r in range(2, ws.max_row + 1):
        tab_val = str(ws.cell(row=r, column=2).value or "").strip()
        if tab_val.isdigit():
            res_count = 0
            for c in range(5, 35):
                if str(ws.cell(row=r, column=c).value or "").strip() == "РЕЗЕРВ":
                    res_count += 1
            driver_stats[r] = res_count

    all_drivers = list(driver_stats.keys())
    total_drivers = len(all_drivers)

    if total_drivers == 0:
        print("⚠️ Нет водителей в файле.")
        return

    # 2. Формируем целевую группу (от 5 до 15 дней резерва)
    target_pool = [r for r, count in driver_stats.items() if 5 <= count <= 15]
    print(f"📊 Всего водителей: {total_drivers}. В целевой группе (5-15 дней резерва): {len(target_pool)} чел.")

    # 3. Распределение ОТПУСКОВ (1/12 от парка)
    vacation_count = total_drivers // 12
    vacation_rows = []

    # Приоритетно берем из целевой группы
    if len(target_pool) >= vacation_count:
        vacation_rows = random.sample(target_pool, vacation_count)
    else:
        # Если в целевой группе людей меньше, чем нужно для отпусков, берем всех оттуда и добираем остальных
        vacation_rows = target_pool.copy()
        remaining_needed = vacation_count - len(target_pool)
        other_drivers = list(set(all_drivers) - set(target_pool))
        vacation_rows += random.sample(other_drivers, min(remaining_needed, len(other_drivers)))

    # Обновляем пулы для больничных
    remaining_target = list(set(target_pool) - set(vacation_rows))
    remaining_all = list(set(all_drivers) - set(vacation_rows))

    # 4. Распределение БОЛЬНИЧНЫХ (8% от общего числа смен в месяц)
    sick_set = set()
    target_sick_days = int(total_drivers * 30 * 0.08)

    while len(sick_set) < target_sick_days:
        # С вероятностью 80% пытаемся дать больничный целевой группе (если там еще кто-то есть)
        if remaining_target and random.random() < 0.8:
            r = random.choice(remaining_target)
        else:
            r = random.choice(remaining_all)

        start = random.randint(1, 25)
        duration = random.randint(5, 10)  # Длина больничного

        for d in range(start, min(31, start + duration)):
            sick_set.add((r, d))

    print(f"💊 Назначено отпусков: {len(vacation_rows)}, больничных дней: {len(sick_set)}")

    # 5. Функция очистки ячейки (убирает режим и смену, суммирует часы)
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

    # 6. Применяем отсутствия и чистим ячейки
    for row in all_drivers:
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

    # 7. Добавляем отдых и пересчитываем часы/смены
    for row in all_drivers:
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
                k = 2

            # ПРИКАЗ 404
            if k == 0:
                rest = random.uniform(12.1, 15.5)
            elif k == 1:
                rest = random.uniform(36.0, 42.0)
            elif k == 2:
                rest = random.uniform(58.0, 65.0)
            else:
                rest = 24.0 * k + random.uniform(10.0, 15.0)

            ws.cell(row=row, column=col).value = f"{val}\nОтдых: {rest:.2f} ч."

        # Пересчет итогов слева
        total_shifts = len(shifts)
        total_hours = 0.0
        for col in shifts:
            val = str(ws.cell(row=row, column=col).value or "")
            hmatch = re.search(r"([\d\.]+)\s*ч\.", val)
            if hmatch:
                total_hours += float(hmatch.group(1))

        ws.cell(row=row, column=3).value = total_shifts
        ws.cell(row=row, column=4).value = round(total_hours, 2)

    yellow_fill = PatternFill(start_color="FFFFFF00", end_color="FFFFFF00", fill_type="solid")
    gray_fill = PatternFill(start_color="FFF2F2F2", end_color="FFF2F2F2", fill_type="solid")
    blue_fill = PatternFill(start_color="FFD9E1F2", end_color="FFD9E1F2", fill_type="solid")
    red_fill = PatternFill(start_color="FFFFC7CE", end_color="FFFFC7CE", fill_type="solid")

    for row in all_drivers:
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

    max_data_row = all_drivers[-1]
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
            for r in all_drivers:
                if str(ws.cell(row=r, column=col).value) == label:
                    count += 1
            cell = ws.cell(row=row_idx, column=col, value=count)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.font = Font(bold=True)
            cell.fill = summary_colors[i]
            if label == "Больничный":
                cell.font = Font(bold=True, color="9C0006")

    wb.save(filepath)
    print(f"✅ Готово! Файл сохранен.\n")


if __name__ == "__main__":
    format_report(FILE_NO_GAP)
    format_report(FILE_WITH_GAP)