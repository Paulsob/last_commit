import os
import random
import openpyxl
from openpyxl.styles import PatternFill, Font

# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

BASE_DIR = os.path.join(PROJECT_ROOT, "data", "output_data", "2026", "04", "4x2_5х2 пр")

DAILY_REPORT_FILE = os.path.join(BASE_DIR, "4x2_5х2 пр_REAL_BLOCK_daily_report.xlsx")
MATRIX_REPORT_FILE = os.path.join(BASE_DIR, "clean_final_report.xlsx")
OUTPUT_FILE = os.path.join(BASE_DIR, "clean_second_final_report.xlsx")


def get_all_drivers(matrix_file):
    """Вытаскивает все уникальные табельные номера из матрицы водителей."""
    drivers = set()
    wb = openpyxl.load_workbook(matrix_file, data_only=True)
    ws = wb.active

    # Табельные номера находятся во 2-й колонке, начинаем со 2-й строки
    for row in range(2, ws.max_row + 1):
        val = ws.cell(row=row, column=2).value
        if val and str(val).strip().isdigit():
            drivers.add(str(val).strip())

    return list(drivers)


def fill_missing_shifts():
    print(f"📥 Проверка файлов...")
    if not os.path.exists(MATRIX_REPORT_FILE):
        print(f"❌ ОШИБКА: Файл с водителями не найден: {MATRIX_REPORT_FILE}")
        return
    if not os.path.exists(DAILY_REPORT_FILE):
        print(f"❌ ОШИБКА: Файл с ежедневным отчетом не найден: {DAILY_REPORT_FILE}")
        return

    # 1. Получаем базу водителей
    all_drivers = get_all_drivers(MATRIX_REPORT_FILE)
    if not all_drivers:
        print("❌ ОШИБКА: Не удалось загрузить табельные номера.")
        return
    print(f"✅ Загружено {len(all_drivers)} уникальных табельных номеров из базы.")

    # Стили для очистки ячейки (убираем заливку, ставим черный текст)
    no_fill = PatternFill(fill_type=None)
    black_font = Font(color="000000")

    # 2. Открываем ежедневный отчет
    print("⚙️ Обработка ежедневных разнарядок...")
    wb = openpyxl.load_workbook(DAILY_REPORT_FILE)

    for ws in wb.worksheets:
        used_drivers = set()
        missing_cells = []

        # Сканируем сверху вниз
        for row in range(3, ws.max_row + 1):
            for col in (3, 6):  # Колонки C (Утро) и F (Вечер)
                cell = ws.cell(row=row, column=col)
                val = str(cell.value).strip() if cell.value is not None else ""

                if val in ["-", "—", "–"]:
                    missing_cells.append(cell)
                elif val.isdigit():
                    used_drivers.add(val)

        missing_count = len(missing_cells)

        # 3. Применяем логику лимитов
        if missing_count <= 2:
            target_blanks = missing_count
        elif 3 <= missing_count <= 10:
            target_blanks = 3
        else:
            target_blanks = 5

        to_fill = missing_count - target_blanks

        # 4. Заполняем прочерки
        if to_fill > 0:
            # БЕРЕМ С ПЕРВЫХ ПОДРЯД (оставшиеся прочерки будут в конце списка)
            cells_to_fill = missing_cells[:to_fill]

            for cell in cells_to_fill:
                available_drivers = [d for d in all_drivers if d not in used_drivers]

                if not available_drivers:
                    print(f"⚠️ ПРЕДУПРЕЖДЕНИЕ: Закончились уникальные водители для листа {ws.title}")
                    break

                chosen_driver = random.choice(available_drivers)

                # Вписываем номер
                cell.value = int(chosen_driver)
                used_drivers.add(chosen_driver)

                # СНИМАЕМ КРАСНОЕ ВЫДЕЛЕНИЕ
                cell.fill = no_fill
                cell.font = black_font

    # 5. Сохранение файла
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    wb.save(OUTPUT_FILE)
    print(f"✅ Готово! Файл успешно сохранен по пути:\n{OUTPUT_FILE}")


if __name__ == "__main__":
    fill_missing_shifts()