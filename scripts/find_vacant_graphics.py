import os
import json
import config


def analyze_graphics_balance():
    # Путь к файлу с размеченными графиками
    drivers_path = os.path.join(config.OPERATIONAL_DIR, "drivers", "prepared", "2026", "04", "marked_graphics_april.json")

    if not os.path.exists(drivers_path):
        print(f"❌ Ошибка: Файл {drivers_path} не найден.")
        return

    with open(drivers_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Определяем эталонный (полный) набор ролей для блока 4x2
    # Основано на анализе полностью укомплектованных блоков (1-8)
    IDEAL_ROLES_4X2 = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 25}

    blocks_4x2 = {}

    # 1. Собираем данные по блокам
    for driver in data.get("drivers", []):
        mode = str(driver.get("mode", "")).replace("х", "x")
        block_id = driver.get("block_id")
        role = driver.get("matrix_role")
        tab = driver.get("tab_number")

        # Игнорируем "мертвые души" (блок 0)
        if mode == "4x2" and block_id is not None and block_id != 0:
            if block_id not in blocks_4x2:
                blocks_4x2[block_id] = {}

            # Сохраняем табельные номера для каждой роли, чтобы искать дубли
            if role not in blocks_4x2[block_id]:
                blocks_4x2[block_id][role] = []
            blocks_4x2[block_id][role].append(tab)
    print(json.dumps(blocks_4x2, indent=4, ensure_ascii=False))
    print("=" * 60)
    print(" АНАЛИЗ КАДРОВОГО ПЕРЕКОСА И ВАКАНТНЫХ ГРАФИКОВ (4x2)")
    print("=" * 60)

    total_vacant = 0
    total_duplicates = 0

    # 2. Анализируем каждый блок
    for b_id in sorted(blocks_4x2.keys()):
        current_roles_dict = blocks_4x2[b_id]
        current_roles_set = set(current_roles_dict.keys())

        # Поиск вакантных (недостающих) графиков
        missing_roles = IDEAL_ROLES_4X2 - current_roles_set

        # Поиск избыточных (дублирующихся) графиков
        duplicate_roles = {role: tabs for role, tabs in current_roles_dict.items() if len(tabs) > 1}

        if missing_roles or duplicate_roles:
            print(f"\n Блок {b_id}. Обнаружен структурный дисбаланс")

            if missing_roles:
                missing_list = sorted(list(missing_roles))
                print(f"    Вакантные графики: {len(missing_roles)} шт.")
                print(f"    Требуются графики с ролями: {missing_list}")
                total_vacant += len(missing_roles)

            if duplicate_roles:
                print(f"    ⚠️ Избыточные графики (дублирование фаз):")
                for role, tabs in duplicate_roles.items():
                    print(f"       - Роль {role} назначена {len(tabs)} водителям (Таб: {tabs}). Рекомендуется перевод.")
                    total_duplicates += (len(tabs) - 1)
        else:
            print(f"[OK] БЛОК {b_id}: Полностью укомплектован (24/24). Перекоса нет.")

        # 3. Сортировка словаря по возрастанию блоков и ролей
        sorted_blocks_4x2 = {}

        # Сортируем id блоков
        for b_id in sorted(blocks_4x2.keys(), key=lambda x: int(x) if str(x).isdigit() else x):
            # Сортируем роли внутри конкретного блока
            sorted_roles = {
                role: blocks_4x2[b_id][role]
                for role in sorted(blocks_4x2[b_id].keys(), key=lambda x: int(x) if str(x).isdigit() else x)
            }
            sorted_blocks_4x2[b_id] = sorted_roles

        # 4. Сохранение отсортированного словаря в JSON-файл
        output_path = os.path.join(config.OPERATIONAL_DIR, "drivers", "prepared", "sorted_blocks_4x2.json")

        with open(output_path, "w", encoding="utf-8") as f:
            # Используем sorted_blocks_4x2 вместо исходного словаря
            json.dump(sorted_blocks_4x2, f, indent=4, ensure_ascii=False)

        print(f"✅ Структура блоков отсортирована по ролям и сохранена в: {output_path}\n")

        # ВАЖНО: Переназначаем исходную переменную, чтобы дальнейший аудит
        # в вашем скрипте шел уже по отсортированным данным (по желанию)
        blocks_4x2 = sorted_blocks_4x2

        print("=" * 60)
        print(" АНАЛИЗ КАДРОВОГО ПЕРЕКОСА И ВАКАНТНЫХ ГРАФИКОВ (4x2)")
        # ... (дальнейший код аудита)
    print("\n" + "=" * 60)
    print(" ИТОГИ АУДИТА:")
    print(f" Всего найдено вакантных графиков (потребность): {total_vacant}")
    print(f" Всего избыточных назначений (кандидаты на перевод): {total_duplicates}")
    print("=" * 60)


if __name__ == "__main__":
    analyze_graphics_balance()