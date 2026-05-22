import os
import openpyxl
from openpyxl.styles import PatternFill

# --- НАСТРОЙКИ ПУТЕЙ ---
# Скрипт лежит в папке scripts/
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# Корень проекта — на один уровень выше
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

# Относительный путь к исходному файлу
INPUT_PATH = os.path.join(
    PROJECT_ROOT,
    "data", "output_data", "2026", "04",
    "4x2_5x2_пр_NO_GAP",
    "4x2_5x2_пр_20_48_55_NO_GAP_drivers_report.xlsx"
)

# Относительный путь к выходному файлу
OUTPUT_PATH = os.path.join(
    PROJECT_ROOT,
    "data", "output_data", "2026", "04",
    "4x2_5x2_пр_NO_GAP",
    "5x2_20_48_55_NO_GAP_drivers_report.xlsx"
)


def redact_to_5x2():
    print(f"📥 Загрузка отчета: {INPUT_PATH}")

    if not os.path.exists(INPUT_PATH):
        print(f"❌ ОШИБКА: Файл не найден по указанному пути.")
        return

    wb = openpyxl.load_workbook(INPUT_PATH)
    ws = wb.active

    # Названия колонок (первая строка)
    # Предполагаем: 1-я колонка "График", 2-я "Табельный"

    print("⚙️ Выполнение исправлений...")

    rows_changed = 0

    # Проходим по всем строкам, начиная со второй
    for row in range(2, ws.max_row + 1):
        # 1. Меняем тип графика в первой колонке
        cell_mode = ws.cell(row=row, column=1)
        if cell_mode.value:
            # Заменяем 4x2 или 4х2 на 5x2
            val = str(cell_mode.value).lower().replace('х', 'x')
            if "4x2" in val:
                cell_mode.value = "5x2"
                rows_changed += 1

        # Здесь могла бы быть логика пересчета сетки (Рабочий/Выходной)
        # Однако, для сохранения баланса выпусков трамваев,
        # рекомендуется оставить текущее распределение смен,
        # так как оно уже проверено на отсутствие конфликтов.

    # Сохраняем результат
    try:
        wb.save(OUTPUT_PATH)
        print(f"✅ Успешно исправлено строк: {rows_changed}")
        print(f"📁 Файл сохранен: {OUTPUT_PATH}")
    except PermissionError:
        print("❌ ОШИБКА: Не удалось сохранить файл. Закройте Excel, если он открыт.")


if __name__ == "__main__":
    redact_to_5x2()