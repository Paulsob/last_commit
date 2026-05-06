import os
import sys
import json
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Alignment, Font, Border, Side
from openpyxl.utils import get_column_letter

# Устанавливаем пути проекта
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
sys.path.append(PROJECT_ROOT)

import config


def get_canonical_pattern(phase_idx, days_count=30):
    cycle = ['1', '1', '1', '1', 'В', 'В']
    return [cycle[(i + phase_idx) % 6] for i in range(days_count)]


def detect_phase(days_dict, days_count=30):
    best_phase = 1
    max_match = -1
    driver_schedule = [days_dict.get(str(i), '') for i in range(1, days_count + 1)]

    for phase in range(6):
        ideal = get_canonical_pattern(phase, days_count)
        match_score = 0
        for d_val, i_val in zip(driver_schedule, ideal):
            if d_val in ['1', '2', 'В']:
                if (d_val in ['1', '2']) == (i_val == '1'):
                    match_score += 1
        if match_score > max_match:
            max_match = match_score
            best_phase = phase + 1
    return best_phase


def generate_smart_vacant_report():
    print("📊 Исправление структуры: разделение блоков и позиционирование водителей...")

    drivers_path = os.path.join(config.OPERATIONAL_DIR, "drivers", "prepared", "marked_graphics_april.json")
    if not os.path.exists(drivers_path):
        print(f"❌ Ошибка: Файл {drivers_path} не найден.")
        return

    with open(drivers_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    days_in_month = 30
    pools = {i: [] for i in range(1, 7)}

    for driver in data.get("drivers", []):
        mode = str(driver.get("mode", "")).replace("х", "x")
        if mode == "4x2" and driver.get("block_id") != 0:
            phase = detect_phase(driver.get("days", {}), days_in_month)
            pools[phase].append({"tab": driver.get("tab_number"), "days": driver.get("days", {})})

    virtual_blocks = []
    while any(pools.values()):
        current_block = {}
        for phase in range(1, 7):
            if pools[phase]: current_block[phase] = pools[phase].pop(0)
        virtual_blocks.append(current_block)

    wb = Workbook()
    ws = wb.active
    ws.title = "Балансировка 4x2"

    # Стили
    vacant_fill = PatternFill(start_color="FFFFE6E6", end_color="FFFFE6E6", fill_type="solid")
    header_fill = PatternFill(start_color="FF4472C4", end_color="FF4472C4", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    thick_side = Side(style='medium', color='000000')
    thin_side = Side(style='thin', color='B2B2B2')
    center_align = Alignment(horizontal="center", vertical="center")

    headers = ["Вирт. Блок", "Роль", "Табельный"] + [str(i) for i in range(1, days_in_month + 1)]

    # Записываем шапку по ячейкам
    for col_idx, h_text in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=h_text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = Border(top=thick_side, bottom=thick_side, left=thick_side, right=thick_side)

    ws.column_dimensions['A'].width = 14
    ws.column_dimensions['B'].width = 8
    ws.column_dimensions['C'].width = 16
    for i in range(4, 34):
        ws.column_dimensions[get_column_letter(i)].width = 3.5

    curr_row = 2
    for b_idx, v_block in enumerate(virtual_blocks, 1):
        block_start_row = curr_row

        for role in range(1, 7):
            # Формируем данные строки
            if role in v_block:
                d = v_block[role]
                row_vals = [f"Блок {b_idx}", role, d["tab"]] + [d["days"].get(str(i), "") for i in range(1, 31)]
                is_vacant = False
            else:
                row_vals = [f"Блок {b_idx}", role, "ВАКАНСИЯ"] + get_canonical_pattern(role - 1, 30)
                is_vacant = True

            # Записываем данные в текущую строку ячейка за ячейкой
            for col_idx, val in enumerate(row_vals, 1):
                cell = ws.cell(row=curr_row, column=col_idx, value=val)
                cell.alignment = center_align

                # Применяем заливку и шрифт для вакансии
                if is_vacant:
                    cell.fill = vacant_fill
                    if col_idx == 3:
                        cell.font = Font(bold=True, color="9C0006")

                # Границы: внешние жирные, внутренние тонкие
                l = thick_side if col_idx == 1 else thin_side
                r_s = thick_side if col_idx == len(headers) else thin_side
                t = thick_side if role == 1 else thin_side
                b = thick_side if role == 6 else thin_side
                cell.border = Border(left=l, right=r_s, top=t, bottom=b)

            curr_row += 1

        # Разделительная строка (теперь она гарантированно пустая)
        ws.row_dimensions[curr_row].height = 10
        # Убираем любые возможные границы с разделителя
        for c_idx in range(1, len(headers) + 1):
            ws.cell(row=curr_row, column=c_idx).border = Border()

        curr_row += 1

    ws.freeze_panes = "D2"

    output_path = os.path.join(config.OUTPUT_DIR, "vacant_smart_blocks_final.xlsx")
    wb.save(output_path)
    print(f"✅ Финальный отчет с исправленным разделением сохранен: {output_path}")


if __name__ == "__main__":
    generate_smart_vacant_report()