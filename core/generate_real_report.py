import os
import sys
import json
import pandas as pd
from datetime import datetime
from openpyxl.styles import PatternFill, Alignment, Font
from openpyxl.utils import get_column_letter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
sys.path.append(PROJECT_ROOT)

import config

RU_DAYS = {0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс"}
TARGET_SCHEDULES = ["4x2", "5x2 пр"]


def load_absences_data():
    abs_path = os.path.join(config.OPERATIONAL_DIR, "absences.json")
    if os.path.exists(abs_path):
        with open(abs_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def is_absent(tab_number, current_date_str, absences_data):
    for record in absences_data:
        if str(record.get("tab_number")) == str(tab_number):
            if record["start_date"] <= current_date_str <= record["end_date"]:
                return True
    return False


def calculate_hours(time_range_str):
    try:
        start_raw, end_raw = time_range_str.split(" - ")
        start = start_raw.strip()[:5]
        end = end_raw.strip()[:5]
        t1 = datetime.strptime(start, "%H:%M")
        t2 = datetime.strptime(end, "%H:%M")
        delta = (t2 - t1).total_seconds() / 3600.0
        if delta < 0: delta += 24.0
        return round(delta, 2)
    except Exception:
        return 0.0


def generate_excel():
    prefix = "4x2_5х2 пр"
    print(f"📊 Формирование отчета: [{prefix}]...")

    YEAR = int(config.TARGET_YEAR)
    MONTH = 4

    output_dir = os.path.join(PROJECT_ROOT, "output_data", str(YEAR), f"{MONTH:02d}", prefix)
    json_filename = f"{prefix}_REAL_BLOCK_final_schedule.json"
    excel_filename = f"{prefix}_REAL_BLOCK_drivers_report.xlsx"

    schedule_path = os.path.join(output_dir, json_filename)
    report_path = os.path.join(output_dir, excel_filename)
    drivers_path = os.path.join(config.OPERATIONAL_DIR, "drivers", "prepared", "marked_graphics.json")

    if not os.path.exists(schedule_path):
        print(f"❌ Ошибка: Файл расписания не найден: {schedule_path}")
        return

    with open(schedule_path, "r", encoding="utf-8") as f:
        schedule_data = json.load(f)
    with open(drivers_path, "r", encoding="utf-8") as f:
        drivers_data = json.load(f)

    absences_data = load_absences_data()
    drivers_stats = {}
    normalized_targets = [ts.replace("х", "x").replace("Х", "X") for ts in TARGET_SCHEDULES]

    for driver in drivers_data.get("drivers", []):
        raw_mode = str(driver.get("mode") or driver.get("schedule_type"))
        norm_mode = raw_mode.replace("х", "x").replace("Х", "X")
        if norm_mode not in normalized_targets: continue

        tab = str(driver.get("tab_number"))
        drivers_stats[tab] = {
            "График": raw_mode,
            "Табельный номер": tab,
            "Смен в месяц": 0,
            "Часов в месяц": 0.0
        }

    max_day_in_month = max([datetime.strptime(d.get("дата"), "%Y-%m-%d").day for d in schedule_data if d.get("дата")],
                           default=0)

    # 1. Заполняем сетку с учетом реальных отпусков из absences.json
    for tab, data in drivers_stats.items():
        original_days = next(
            (d.get("days", {}) for d in drivers_data.get("drivers", []) if str(d.get("tab_number")) == tab), {})
        for d in range(1, max_day_in_month + 1):
            day_str = str(d)
            val = original_days.get(day_str, "В")
            date_str = f"{YEAR}-{MONTH:02d}-{d:02d}"

            # Читаем больничные и отпуска
            if is_absent(tab, date_str, absences_data) or val == "О":
                data[day_str] = "Отпуск/Больничный"
            elif val == "В":
                data[day_str] = "Выходной"
            else:
                data[day_str] = "РЕЗЕРВ"

    # 2. Накладываем назначения
    for day_info in schedule_data:
        date_str = day_info.get("дата", "")
        if not date_str: continue
        day_str = str(datetime.strptime(date_str, "%Y-%m-%d").day)

        for assignment in day_info.get("успешные_назначения", []):
            tab_number = str(assignment.get("таб_номер_водителя"))
            if tab_number not in drivers_stats: continue

            hours = calculate_hours(assignment.get("время", ""))
            drivers_stats[tab_number]["Смен в месяц"] += 1
            drivers_stats[tab_number]["Часов в месяц"] += hours

            cell_text = f"Маршрут: {assignment.get('маршрут', '-')}\n{hours} часов"
            current_val = drivers_stats[tab_number][day_str]

            if current_val in ["РЕЗЕРВ", "Выходной", "Отпуск/Больничный"]:
                drivers_stats[tab_number][day_str] = cell_text
            else:
                drivers_stats[tab_number][day_str] += f"\n\n{cell_text}"

    data_for_df = list(drivers_stats.values())
    if not data_for_df: return

    df = pd.DataFrame(data_for_df).sort_values(by=["График", "Табельный номер"])
    df["Часов в месяц"] = df["Часов в месяц"].round(2)

    day_cols = [str(d) for d in range(1, max_day_in_month + 1)]
    base_cols = ["График", "Табельный номер", "Смен в месяц", "Часов в месяц"]
    df = df[[c for c in base_cols + day_cols if c in df.columns]]

    new_columns = [c if c in base_cols else f"{int(c)}\n{RU_DAYS[datetime(YEAR, MONTH, int(c)).weekday()]}" for c in
                   df.columns]
    df.columns = new_columns

    yellow_fill = PatternFill(start_color="FFFFFF00", end_color="FFFFFF00", fill_type="solid")
    gray_fill = PatternFill(start_color="FFF2F2F2", end_color="FFF2F2F2", fill_type="solid")
    blue_fill = PatternFill(start_color="FFD9E1F2", end_color="FFD9E1F2", fill_type="solid")
    center_aligned_text = Alignment(horizontal="center", vertical="center", wrap_text=True)

    with pd.ExcelWriter(report_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Отчет май")
        ws = writer.sheets["Отчет май"]
        ws.freeze_panes = "E2"
        ws.row_dimensions[1].height = 30
        for r in range(2, ws.max_row + 1): ws.row_dimensions[r].height = 45

        for idx, col in enumerate(df.columns, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = 12 if idx <= 4 else 16

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=5, max_col=ws.max_column):
            for cell in row:
                cell.alignment = center_aligned_text
                if cell.value == "РЕЗЕРВ":
                    cell.fill = yellow_fill
                elif cell.value == "Выходной":
                    cell.fill = gray_fill
                elif cell.value == "Отпуск/Больничный":
                    cell.fill = blue_fill

        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=4):
            for cell in row: cell.alignment = Alignment(horizontal="center", vertical="center")
        for cell in ws[1]:
            cell.alignment = center_aligned_text;
            cell.font = Font(bold=True)

    print(f"✅ Отчет успешно сформирован:\n{report_path}")


if __name__ == "__main__":
    generate_excel()