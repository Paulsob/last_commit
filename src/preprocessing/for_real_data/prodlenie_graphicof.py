import json
from collections import Counter
import os


def generate_april():
    # Настраиваем пути (поправь, если файл лежит в другой папке)
    input_file = "../../../data/input_data/03_operational/drivers/prepared/2026/05/marked_graphics.json"
    output_file = "../../../data/input_data/03_operational/drivers/prepared/2026/04/marked_graphics_april.json"

    if not os.path.exists(input_file):
        print(f"❌ Ошибка: Файл {input_file} не найден!")
        return

    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Инициализируем структуру на апрель (4 месяц, 30 дней)
    april_data = {
        "month": "4",
        "year": 2026,
        "drivers": []
    }

    # Выходные дни в апреле 2026 (субботы и воскресенья)
    april_weekends = {4, 5, 11, 12, 18, 19, 25, 26}

    for driver in data['drivers']:
        mode = driver.get('mode', '').replace('х', 'x').replace('Х', 'X')
        may_days = driver.get('days', {})

        # 1. Находим "родную" смену водителя (1 - утро, 2 - вечер), игнорируя В и О
        shifts = [v for v in may_days.values() if v in ('1', '2')]
        dominant_shift = Counter(shifts).most_common(1)[0][0] if shifts else '1'

        april_days = {}

        if mode == '5x2 пр':
            # Для пятидневки просто раскидываем выходные по календарю апреля
            for d in range(1, 31):
                if d in april_weekends:
                    april_days[str(d)] = 'В'
                else:
                    april_days[str(d)] = dominant_shift
        else:
            # Для 4x2 (цикл 6 дней) извлекаем базовый "ДНК" графика из мая
            base_seq = [None] * 6
            for d in range(1, 32):
                val = may_days.get(str(d))
                # Берем только реальные рабочие/выходные статусы (игнорируем О)
                if val in ('1', '2', 'В'):
                    idx = (d - 1) % 6
                    if base_seq[idx] is None:
                        base_seq[idx] = val

            # Если водитель весь май был в отпуске (мертвые души), даем ему стандартный шаблон
            if None in base_seq:
                base_seq = [dominant_shift, dominant_shift, dominant_shift, dominant_shift, 'В', 'В']

            # Разворачиваем 6-дневный цикл на 30 дней апреля
            # Так как 30 % 6 = 0, 1 апреля = 1 мая по фазе
            for d in range(1, 31):
                idx = (d - 1) % 6
                april_days[str(d)] = base_seq[idx]

        # Собираем данные водителя для нового файла
        new_driver = {
            "tab_number": driver["tab_number"],
            "mode": driver.get("mode"),
            "days": april_days,
            "matrix_role": driver.get("matrix_role"),
            "block_id": driver.get("block_id")
        }

        # Переносим допуски, если они уже размечены
        if "allowed_routes" in driver:
            new_driver["allowed_routes"] = driver["allowed_routes"]

        april_data["drivers"].append(new_driver)

    # Сохраняем результат
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(april_data, f, ensure_ascii=False, indent=2)

    print(f"✅ Готово! Файл {output_file} успешно сгенерирован.")
    print(f"Обработано {len(april_data['drivers'])} водителей.")


if __name__ == "__main__":
    generate_april()