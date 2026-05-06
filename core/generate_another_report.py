import json
import re
import os
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
import sys

# Настраиваем доступ к config.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
sys.path.append(PROJECT_ROOT)

import config


def natural_sort_key(s):
    return [int(text) if text.isdigit() else text.lower()
            for text in re.split('([0-9]+)', str(s))]


def load_route_types():
    """
    Загружает справочник типов ПС.
    Возвращает словарь, где ключ - номер маршрута, а значение - дефолтный тип ПС для него.
    """
    route_types_path = Path(PROJECT_ROOT) / "input_data" / "02_reference" / "route_types.json"
    type_map = {}

    if route_types_path.exists():
        with open(route_types_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for route in data:
                r_num = str(route.get("маршрут"))
                # Берем самый первый тип ПС из списка трамваев для этого маршрута
                if route.get("трамваи"):
                    type_map[r_num] = route["трамваи"][0].get("тип", "Н/Д")
    else:
        print(f"⚠️ Справочник ПС не найден: {route_types_path}")

    return type_map


def generate_schedule_report():
    # Настраиваем пути динамически через config
    YEAR = int(config.TARGET_YEAR)
    MONTH = 4  # Для реальных данных у нас жестко апрель
    PREFIX = "4x2_5х2 пр"

    # Путь к базовому расписанию трамваев
    schedule_path = Path(config.SCHEDULE_PREPARED)
    if not schedule_path.is_absolute():
        schedule_path = Path(PROJECT_ROOT) / schedule_path

    # Путь к результатам симулятора
    output_dir = Path(PROJECT_ROOT) / "output_data" / str(YEAR) / f"{MONTH:02d}" / PREFIX
    assignment_path = output_dir / f"{PREFIX}_REAL_BLOCK_final_schedule.json"
    output_path = output_dir / f"{PREFIX}_REAL_BLOCK_daily_report.xlsx"

    if not schedule_path.exists():
        print(f"❌ Ошибка: Файл расписания трамваев не найден: {schedule_path}")
        return
    if not assignment_path.exists():
        print(f"❌ Ошибка: Файл сгенерированных назначений не найден: {assignment_path}")
        return

    print(f"📊 Формирование поденного отчета: [{PREFIX}]...")

    with open(schedule_path, 'r', encoding='utf-8') as f:
        schedule_data = json.load(f)
    with open(assignment_path, 'r', encoding='utf-8') as f:
        assignment_data = json.load(f)

    # Загружаем дефолтные типы ПС для маршрутов
    ps_types_map = load_route_types()

    wb = Workbook()
    wb.remove(wb.active)

    # Настройка стилей линий
    m = Side(style='medium', color='000000')  # Жирная
    t = Side(style='thin', color='000000')  # Тонкая

    def get_border(col_idx):
        left = m if col_idx in [1, 3, 6] else t
        right = m if col_idx in [2, 5, 8] else t
        return Border(left=left, right=right, top=m, bottom=m)

    # Собираем карту трамваев
    sched_map = {}
    for r_info in schedule_data:
        sched_map.setdefault(r_info['день'], {})[str(r_info['маршрут'])] = {str(t['номер']): t for t in
                                                                            r_info['трамваи']}

    # Идем по каждому дню месяца
    for day_entry in assignment_data:
        date_str = day_entry.get('дата', "")
        if not date_str:
            continue

        day_num = str(int(date_str.split('-')[-1]))
        ws = wb.create_sheet(title=f"День {day_num}")

        # Ширина колонок
        widths = [10, 18, 12, 10, 10, 12, 10, 10]
        for idx, w in enumerate(widths, 1):
            from openpyxl.utils import get_column_letter
            ws.column_dimensions[get_column_letter(idx)].width = w

        # Шапка и заголовки
        headers = ['Наряд', 'Тип ПС', 'Таб. Утро', 'Начало', 'Конец', 'Таб. Вечер', 'Начало', 'Конец']
        for i, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=i, value=h)
            cell.font = Font(bold=True)
            cell.border = get_border(i)
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.fill = PatternFill(start_color="FFF2F2F2", end_color="FFF2F2F2", fill_type="solid")

        curr_row = 4
        day_type = day_entry.get('тип_дня')
        if day_type not in sched_map:
            ws.cell(row=4, column=1, value="Нет рейсов в этот день").font = Font(italic=True)
            continue

        routes = sorted(sched_map[day_type].keys(), key=natural_sort_key)

        for r_num in routes:
            trams = sched_map[day_type][r_num]

            # Заголовок маршрута
            ws.merge_cells(f'A{curr_row}:H{curr_row}')
            ws[f'A{curr_row}'] = f"Маршрут {r_num}"
            ws[f'A{curr_row}'].font = Font(bold=True)
            ws[f'A{curr_row}'].fill = PatternFill(start_color="FFD9E1F2", end_color="FFD9E1F2", fill_type="solid")
            ws[f'A{curr_row}'].alignment = Alignment(horizontal='left', vertical='center')

            for col in range(1, 9):
                l_border = m if col == 1 else None
                r_border = m if col == 8 else None
                ws.cell(row=curr_row, column=col).border = Border(left=l_border, right=r_border, top=m, bottom=m)
            curr_row += 1

            for t_num in sorted(trams.keys(), key=natural_sort_key):
                u_tab = v_tab = ""

                # Извлекаем расписание для проверки "нулевых" смен
                shift_1 = trams[t_num].get('смена_1', {})
                shift_2 = trams[t_num].get('смена_2', {})

                # Проверяем, существует ли смена физически
                has_s1 = bool(shift_1 and shift_1.get('отправление'))
                has_s2 = bool(shift_2 and shift_2.get('отправление'))

                # Ищем назначения на этот трамвай
                for assign in day_entry.get('успешные_назначения', []):
                    if str(assign['маршрут']) == str(r_num) and str(assign['трамвай']) == str(t_num):
                        if assign['смена'] == "Утро":
                            u_tab = assign['таб_номер_водителя']
                        if assign['смена'] == "Вечер":
                            v_tab = assign['таб_номер_водителя']

                # Достаем дефолтный тип ПС для этого маршрута
                ps_display = ps_types_map.get(str(r_num), "Н/Д")

                # ЖЕСТКАЯ ЗАЧИСТКА: если смены нет (has_s1 == False), то табельный номер = ""
                # Если смена есть (has_s1 == True), но водитель не назначен (u_tab == ""), то ставим "—"
                u_display = u_tab if (has_s1 and u_tab) else ("—" if has_s1 else "")
                v_display = v_tab if (has_s2 and v_tab) else ("—" if has_s2 else "")

                row_vals = [
                    t_num,
                    ps_display,
                    u_display,
                    shift_1.get('отправление', '') if has_s1 else '',
                    shift_1.get('прибытие', '') if has_s1 else '',
                    v_display,
                    shift_2.get('отправление', '') if has_s2 else '',
                    shift_2.get('прибытие', '') if has_s2 else ''
                ]

                for i, val in enumerate(row_vals, 1):
                    cell = ws.cell(row=curr_row, column=i, value=val)
                    cell.border = get_border(i)
                    cell.alignment = Alignment(horizontal='center', vertical='center')

                    # Красная заливка ТОЛЬКО для реальных незакрытых смен ("—")
                    if val == "—":
                        cell.fill = PatternFill(start_color="FFFFCCCC", end_color="FFFFCCCC", fill_type="solid")

                curr_row += 1
            curr_row += 1

    wb.save(output_path)
    print(f"✅ Поденный отчет по реальным данным готов: \n{output_path}")


if __name__ == "__main__":
    generate_schedule_report()