import os
import openpyxl

# --- НАСТРОЙКИ ПУТЕЙ ---
# Скрипт лежит в scripts/, значит корень проекта находится на 1 уровень выше
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

FILE_REPORT = os.path.join(PROJECT_ROOT, "data", "output_data", "vacant_graphics", "vacant_smart_blocks_final.xlsx")
FILE_SOURCE = os.path.join(PROJECT_ROOT, "data", "input_data", "01_source_files", "graphics",
                           "Graphic_TM5_april_redactor.xlsx")
OUTPUT_FILE = os.path.join(PROJECT_ROOT, "data", "output_data", "vacant_graphics", "cleaned_vacant_graphics.xlsx")


def clean_tab(val):
    """Очищает табельный номер от лишних символов и ведущих нулей (например, '03979' -> '3979', '9305.0' -> '9305')."""
    if val is None:
        return ""
    v = str(val).strip()
    if v.endswith('.0'):
        v = v[:-2]
    if v.isdigit():
        return str(int(v))  # int() автоматически уберет ведущие нули
    return v


def load_source_graphics(filepath):
    """Считывает эталонные графики и возвращает словарь {табельный: [график на 30 дней]}."""
    print(f"📥 Загрузка исходных графиков из: {os.path.basename(filepath)}")
    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb.active

    source_data = {}

    # Обычно в таких табелях данные начинаются с 3 или 4 строки
    for row in range(3, ws.max_row + 1):
        tab = ws.cell(row=row, column=1).value
        c_tab = clean_tab(tab)

        if not c_tab:
            continue

        # В исходном файле дни с 1 по 30 находятся в колонках E(5) - AH(34)
        schedule = []
        for col in range(5, 35):
            val = ws.cell(row=row, column=col).value
            # Если пусто, записываем пустую строку
            schedule.append(str(val).strip() if val is not None else "")

        source_data[c_tab] = schedule

    print(f"✅ Успешно загружено {len(source_data)} эталонных графиков.")
    return source_data


def clean_vacant_graphics():
    if not os.path.exists(FILE_REPORT):
        print(f"❌ ОШИБКА: Файл отчета не найден: {FILE_REPORT}")
        return
    if not os.path.exists(FILE_SOURCE):
        print(f"❌ ОШИБКА: Исходный файл не найден: {FILE_SOURCE}")
        return

    # 1. Загружаем эталон
    source_dict = load_source_graphics(FILE_SOURCE)

    # 2. Открываем отчет
    print(f"\n⚙️ Проверка и исправление отчета: {os.path.basename(FILE_REPORT)}")
    wb = openpyxl.load_workbook(FILE_REPORT)
    ws = wb.active

    updated_count = 0
    not_found_count = 0

    # Данные в отчете начинаются со 2-й строки
    for row in range(2, ws.max_row + 1):
        tab = ws.cell(row=row, column=3).value
        c_tab = clean_tab(tab)

        # Пропускаем вакансии и пустые строки
        if c_tab.upper() == "ВАКАНСИЯ" or not c_tab:
            continue

        if c_tab in source_dict:
            source_sched = source_dict[c_tab]

            # Проверяем график по дням (в отчете дни лежат в колонках с 4 по 33)
            is_different = False
            for i in range(30):
                col = 4 + i
                cell = ws.cell(row=row, column=col)

                current_val = str(cell.value).strip() if cell.value is not None else ""
                new_val = source_sched[i]

                # Если значения не совпадают - заменяем
                if current_val != new_val:
                    is_different = True
                    # Пишем новое значение (или очищаем ячейку, если в оригинале пусто)
                    cell.value = new_val if new_val != "" else None

            if is_different:
                updated_count += 1
        else:
            not_found_count += 1
            print(f"⚠️ ПРЕДУПРЕЖДЕНИЕ: Водитель с таб. {c_tab} есть в отчете, но не найден в эталоне!")

    # 3. Сохранение
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    wb.save(OUTPUT_FILE)

    print("\n" + "=" * 40)
    print("ИТОГИ СВЕРКИ:")
    print(f"Исправлено графиков (нашлись ошибки): {updated_count}")
    print(f"Не найдено в эталонном файле:        {not_found_count}")
    print(f"✅ Файл сохранен: {OUTPUT_FILE}")
    print("=" * 40)


if __name__ == "__main__":
    clean_vacant_graphics()