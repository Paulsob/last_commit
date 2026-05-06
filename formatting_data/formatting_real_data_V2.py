import json
from pathlib import Path
from collections import Counter


def process_schedules():
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent

    # Убедись, что пути совпадают с твоей структурой
    input_file = project_root / 'input_data' / '03_operational' / 'drivers' / 'raw' / 'real_graphics_may.json'
    output_file = project_root / 'input_data' / '03_operational' / 'drivers' / 'prepared' / 'marked_graphics.json'

    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    month_days = 31

    # 1. Собираем идеальные (чистые) графики без отпусков как эталоны
    clean_4x2 = []
    clean_5x2 = []

    for driver in data['drivers']:
        mode = driver.get('mode', '').replace('х', 'x').replace('Х', 'X')
        days_dict = driver.get('days', {})
        sig = tuple(days_dict.get(str(d), '') for d in range(1, month_days + 1))

        if 'О' not in sig:
            if mode == '4x2':
                clean_4x2.append(sig)
            elif mode == '5x2 пр':
                clean_5x2.append(sig)

    # Считаем популярность паттернов 4х2, чтобы выявлять "дефицитные"
    counts_4x2 = Counter(clean_4x2)

    processed_drivers = []

    # 2. Создаем карту ролей и счетчики блоков на основе чистых эталонов
    role_map_4x2 = {sig: i + 1 for i, sig in enumerate(counts_4x2.keys())}
    role_map_5x2 = {sig: i + 1 for i, sig in enumerate(set(clean_5x2))}

    block_counters_4x2 = {role: 1 for role in role_map_4x2.values()}
    block_counters_5x2 = {role: 1 for role in role_map_5x2.values()}

    valid_4x2_sigs = list(counts_4x2.keys())

    # 3. Распределяем всех водителей
    for driver in data['drivers']:
        mode = driver.get('mode', '').replace('х', 'x').replace('Х', 'X')
        days_dict = driver.get('days', {})
        original_sig = tuple(days_dict.get(str(d), '') for d in range(1, month_days + 1))

        # Проверка на "весь месяц в отпуске/выходных"
        if all(val in ('О', 'В', '', None) for val in original_sig) and 'О' in original_sig:
            driver['block_id'] = 0
            driver['matrix_role'] = 0
            processed_drivers.append(driver)
            continue

        # КОНВЕРТАЦИЯ РЕДКИХ ГРАФИКОВ В 4х2 (Восполнение дефицита)
        if mode not in ['4x2', '5x2 пр']:
            driver['mode'] = '4x2'
            mode = '4x2'

            # Ищем самый дефицитный график 4х2 в парке
            rarest_sig = min(counts_4x2, key=counts_4x2.get)

            # Накатываем новый график, но бережно СОХРАНЯЕМ дни отпуска
            new_days = {}
            for i in range(month_days):
                if original_sig[i] == 'О':
                    new_days[str(i + 1)] = 'О'
                else:
                    new_days[str(i + 1)] = rarest_sig[i]

            driver['days'] = new_days
            original_sig = tuple(new_days.get(str(d), '') for d in range(1, month_days + 1))

            # Увеличиваем счетчик, чтобы следующие конвертации балансировались
            counts_4x2[rarest_sig] += 1

        # ВОССТАНОВЛЕНИЕ БАЗОВОГО ПАТТЕРНА (Для частичных отпусков)
        base_sig = None
        if mode == '4x2':
            # Сравниваем график с эталонами, игнорируя 'О'
            for csig in valid_4x2_sigs:
                match = True
                for p, c in zip(original_sig, csig):
                    if p not in ('О', '', None) and p != c:
                        match = False
                        break
                if match:
                    base_sig = csig
                    break

            # Присваиваем роль и блок от восстановленного эталона
            if not base_sig: base_sig = max(counts_4x2, key=counts_4x2.get)
            role = role_map_4x2[base_sig]
            driver['matrix_role'] = role
            driver['block_id'] = block_counters_4x2[role]
            block_counters_4x2[role] += 1

        elif mode == '5x2 пр':
            for csig in set(clean_5x2):
                match = True
                for p, c in zip(original_sig, csig):
                    if p not in ('О', '', None) and p != c:
                        match = False
                        break
                if match:
                    base_sig = csig
                    break

            if not base_sig and clean_5x2: base_sig = clean_5x2[0]
            role = role_map_5x2.get(base_sig, 1)
            driver['matrix_role'] = role
            driver['block_id'] = block_counters_5x2.get(role, 1)
            if role in block_counters_5x2:
                block_counters_5x2[role] += 1

        processed_drivers.append(driver)

    data['drivers'] = processed_drivers
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Готово! Обработано и размечено {len(processed_drivers)} водителей.")
    print(f"Редкие графики переведены на 4x2. Частичные отпуска сохранены.")
    print(f"Результат сохранен в: {output_file}")


if __name__ == "__main__":
    process_schedules()