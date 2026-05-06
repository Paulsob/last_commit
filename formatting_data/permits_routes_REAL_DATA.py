import pandas as pd
import json
import re
from pathlib import Path


def enrich_driver_permits():
    # 1. Настраиваем пути
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent

    excel_path = project_root / 'input_data' / '01_source_files' / 'routes_5_park.xlsx'
    json_path = project_root / 'input_data' / '03_operational' / 'drivers' / 'prepared' / 'marked_graphics.json'

    if not excel_path.exists():
        print(f"❌ Ошибка: Не найден файл Excel по пути {excel_path}")
        return
    if not json_path.exists():
        print(f"❌ Ошибка: Не найден файл JSON по пути {json_path}")
        print("Сначала запусти скрипт разметки графиков!")
        return

    print("📊 Загрузка данных из Excel...")
    df = pd.read_excel(excel_path)

    # 2. Фильтруем только активные допуски (Допуск снят == 'Нет')
    # Приводим к нижнему регистру и убираем лишние пробелы для надежности
    active_permits_df = df[df['Допуск снят'].astype(str).str.strip().str.lower() == 'нет']

    # 3. Парсим допуски в словарь
    print("⚙️ Извлечение маршрутов и табельных номеров...")
    driver_routes = {}

    for _, row in active_permits_df.iterrows():
        # Очищаем табельный номер от ведущих нулей (например, '09340' -> '9340')
        raw_tab = str(row['Таб. номер']).strip()
        clean_tab = raw_tab.lstrip('0')
        if not clean_tab:
            clean_tab = '0'  # Защита от табельного '0000'

        # Достаем только цифры из названия маршрута (например, '9 Трамваи' -> '9')
        raw_route = str(row['Маршрут']).strip()
        match = re.search(r'\d+', raw_route)

        if match:
            route_num = match.group(0)
            if clean_tab not in driver_routes:
                driver_routes[clean_tab] = set()
            driver_routes[clean_tab].add(route_num)

    # Преобразуем множества в списки для JSON
    driver_routes = {k: list(v) for k, v in driver_routes.items()}
    print(f"✅ Успешно извлечены допуски для {len(driver_routes)} уникальных водителей.")

    # 4. Обновляем JSON
    print("📝 Обогащение JSON-файла...")
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    enriched_count = 0
    all_access_count = 0

    for driver in data['drivers']:
        tab = str(driver.get('tab_number'))

        if tab in driver_routes:
            driver['allowed_routes'] = driver_routes[tab]
            enriched_count += 1
        else:
            # Если водителя нет в Excel, даем ему полный допуск
            driver['allowed_routes'] = ["ALL"]
            all_access_count += 1

    # 5. Сохраняем результат
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print("=" * 50)
    print(f"🏁 Готово! Файл {json_path.name} обновлен.")
    print(f"   - Добавлены точные допуски: {enriched_count} чел.")
    print(f"   - Выдан полный допуск ['ALL']: {all_access_count} чел.")
    print("=" * 50)


if __name__ == "__main__":
    enrich_driver_permits()