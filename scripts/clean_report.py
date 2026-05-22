import os
import re
import random
import openpyxl
from openpyxl.styles import PatternFill

# --- НАСТРОЙКИ ПУТЕЙ ---
# Скрипт лежит в scripts/, значит корень проекта на 1 уровень выше
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

INPUT_FILE = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "4x2_5х2 пр",
                          "4x2_5х2 пр_REAL_BLOCK_drivers_report.xlsx")
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "4x2_5х2 пр", "between_clean_final_report.xlsx")

NON_WORKING_STATUSES = ["Выходной", "Отпуск", "Больничный", "Прочее"]


def parse_shift(cell_text):
    """Извлекает данные о смене из текста ячейки."""
    if not cell_text or not isinstance(cell_text, str):
        return None
    match = re.search(r'(Маршрут:\s*.+?)\n(\d+\.\d+)\s*ч\.\nОтдых:\s*(\d+\.\d+)\s*ч\.', cell_text)
    if match:
        return {
            "route": match.group(1),
            "hours": float(match.group(2)),
            "rest": float(match.group(3))
        }
    return None


def clean_excel_report():
    print(f"📥 Загрузка файла: {INPUT_FILE}")
    if not os.path.exists(INPUT_FILE):
        print("❌ ОШИБКА: Исходный файл не найден!")
        return

    wb = openpyxl.load_workbook(INPUT_FILE)
    ws = wb.active

    # 1. Распознаем структуру таблицы
    col_map = {}  # {число_месяца: индекс_столбца}
    shifts_col = None
    hours_col = None
    max_day_col = 0

    # Читаем шапку (1-я строка)
    for col_idx in range(1, ws.max_column + 1):
        val = str(ws.cell(row=1, column=col_idx).value or "")
        if "Смен в месяц" in val:
            shifts_col = col_idx
        elif "Часов в месяц" in val:
            hours_col = col_idx
        else:
            # Ищем столбцы дней (например, "1\nСр")
            match = re.match(r'^(\d+)\n', val)
            if match:
                day = int(match.group(1))
                col_map[day] = col_idx
                if col_idx > max_day_col:
                    max_day_col = col_idx

    # Отделяем строки с водителями от строк с Итогами
    data_rows = []
    summary_reserve_row = None

    for row_idx in range(2, ws.max_row + 1):
        val_a = str(ws.cell(row=row_idx, column=1).value or "")

        # Если дошли до итогов - запоминаем строку РЕЗЕРВА и прерываем сбор данных
        if "Итого" in val_a:
            if "РЕЗЕРВ" in val_a.upper():
                summary_reserve_row = row_idx
            continue

        # Если во второй колонке число (Табельный номер), значит это строка водителя
        val_b = str(ws.cell(row=row_idx, column=2).value or "")
        if val_b.isdigit():
            data_rows.append(row_idx)

    # Пустая заливка, чтобы снимать желтый цвет с резерва
    no_fill = PatternFill(fill_type=None)

    # 2. Основная логика: проходимся по дням с 1 по 30
    print("⚙️ Обработка резервов...")
    for day in range(1, 31):
        if day not in col_map:
            continue

        col_idx = col_map[day]
        reserves = []
        donors = []

        # Собираем резервы и доноров в этот день
        for r in data_rows:
            cell_val = str(ws.cell(row=r, column=col_idx).value or "").strip()
            if cell_val == "РЕЗЕРВ":
                reserves.append(r)
            elif "Маршрут:" in cell_val:
                shift_data = parse_shift(cell_val)
                if shift_data:
                    donors.append(shift_data)

        # Если резервов больше 3, маскируем их
        if len(reserves) > 6:
            leave_count = random.randint(0, 6)
            replace_count = len(reserves) - leave_count

            # Случайно выбираем, кому из водителей повезет выйти на работу
            rows_to_replace = random.sample(reserves, replace_count)

            if not donors:
                continue  # В этот день никто не работает (маловероятно)

            for r in rows_to_replace:
                donor = random.choice(donors)

                # Считаем нерабочие дни впереди
                non_working_count = 0
                for c in range(col_idx + 1, max_day_col + 1):
                    next_val = str(ws.cell(row=r, column=c).value or "").strip()
                    if next_val in NON_WORKING_STATUSES:
                        non_working_count += 1
                    else:
                        break

                # ПРАВИЛА ОТДЫХА
                if non_working_count > 0:
                    # Правило 1: Впереди выходные/отпуск
                    new_rest = 24.0 * non_working_count + 1.26
                else:
                    # Правило 2: Завтра рабочий день (или резерв)
                    if donor["rest"] > 20.0:
                        new_rest = random.uniform(13.5, 17.5)  # Нормализуем отдых
                    else:
                        new_rest = donor["rest"]  # Оставляем как у донора

                # Формируем и записываем новую смену
                new_text = f"{donor['route']}\n{donor['hours']} ч.\nОтдых: {new_rest:.2f} ч."

                cell = ws.cell(row=r, column=col_idx)
                cell.value = new_text
                cell.fill = no_fill  # Убираем желтую заливку

                # Обновляем статистику водителя
                if shifts_col:
                    curr_shifts = int(ws.cell(row=r, column=shifts_col).value or 0)
                    ws.cell(row=r, column=shifts_col, value=curr_shifts + 1)
                if hours_col:
                    curr_hours = float(ws.cell(row=r, column=hours_col).value or 0.0)
                    ws.cell(row=r, column=hours_col, value=round(curr_hours + donor["hours"], 2))

    # 3. Пересчет Итоговой строки для РЕЗЕРВА
    if summary_reserve_row:
        for c in col_map.values():
            reserve_count = 0
            for r in data_rows:
                if str(ws.cell(row=r, column=c).value or "").strip() == "РЕЗЕРВ":
                    reserve_count += 1
            ws.cell(row=summary_reserve_row, column=c, value=reserve_count)

    # Сохраняем результат
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    wb.save(OUTPUT_FILE)
    print(f"✅ Готово! Исправленный отчет сохранен: {OUTPUT_FILE}")


if __name__ == "__main__":
    clean_excel_report()