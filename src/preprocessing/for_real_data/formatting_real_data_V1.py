import json
from pathlib import Path


def process_schedules():
    # 1. Определяем базовые пути относительно расположения скрипта
    # __file__ указывает на сам скрипт (в папке formatting_data)
    script_dir = Path(__file__).resolve().parent

    # Поднимаемся на уровень выше к корню проекта (если input_data лежит рядом с formatting_data)
    project_root = script_dir.parent

    # Строим полные пути
    input_file = project_root / 'input_data' / '03_operational' / 'drivers' / 'raw' / 'real_graphics_may.json'
    output_file = project_root / 'input_data' / '03_operational' / 'drivers' / 'prepared' / 'marked_graphics.json'

    # Убеждаемся, что папка prepared существует (если нет - создаем)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # 2. Загружаем данные
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    month_days = 31
    clean_drivers_by_mode = {}
    processed_drivers = []

    # 3. Фильтрация и группировка
    for driver in data['drivers']:
        days_dict = driver.get('days', {})
        signature_tuple = tuple(days_dict.get(str(d), '') for d in range(1, month_days + 1))

        if 'О' in signature_tuple:
            driver['block_id'] = 0
            driver['matrix_role'] = 0
            processed_drivers.append(driver)
        else:
            mode = driver.get('mode')
            if mode not in clean_drivers_by_mode:
                clean_drivers_by_mode[mode] = []

            clean_drivers_by_mode[mode].append({
                'driver_data': driver,
                'signature': signature_tuple
            })

    # 4. Раздача ролей и блоков
    for mode, drivers_list in clean_drivers_by_mode.items():
        unique_signatures = {}
        current_role_id = 1

        for item in drivers_list:
            sig = item['signature']
            if sig not in unique_signatures:
                unique_signatures[sig] = current_role_id
                current_role_id += 1

        role_block_counters = {role: 1 for role in unique_signatures.values()}

        for item in drivers_list:
            driver = item['driver_data']
            role = unique_signatures[item['signature']]

            driver['matrix_role'] = role
            driver['block_id'] = role_block_counters[role]

            role_block_counters[role] += 1
            processed_drivers.append(driver)

    # 5. Сохранение результата
    data['drivers'] = processed_drivers

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Готово! Результат сохранен в: {output_file}")


# Запуск
if __name__ == "__main__":
    process_schedules()