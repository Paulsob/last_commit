import os

# Корень проекта (там, где лежит config.py)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Главная папка с данными
DATA_DIR = os.path.join(BASE_DIR, "data")

TARGET_YEAR = 2026
TARGET_MONTH = 4

PRIMARY_SCHEDULE = "4x2"
SECONDARY_SCHEDULE = "5x2 пр"  # None, если нет второго графика
SIMULATE_OPTIMAL_STAFF = True

# Директории внутри data/
INPUT_DIR = os.path.join(DATA_DIR, "input_data")
OUTPUT_DIR = os.path.join(DATA_DIR, "output_data")

REF_DIR = os.path.join(INPUT_DIR, "02_reference")
OPERATIONAL_DIR = os.path.join(INPUT_DIR, "03_operational")

ABSENCES_FILE = os.path.join(OPERATIONAL_DIR, "absences.json")

MATRICES_FILE = os.path.join(REF_DIR, "matrices.json")
ROUTE_TYPES = os.path.join(REF_DIR, "route_types.json")

# Путь к расписанию (учитываем новую папку full_schedule из вашего дерева)
SCHEDULE_PREPARED_GAP = os.path.join(OPERATIONAL_DIR, "schedule", "prepared", "for_gap", "20_48_55_full.json")
SCHEDULE_PREPARED = os.path.join(OPERATIONAL_DIR, "schedule", "prepared", "full_schedule", "new_schedule_prepared.json")

# Динамический путь к водителям
DRIVERS_PREPARED = os.path.join(
    OPERATIONAL_DIR, "drivers", "prepared",
    str(TARGET_YEAR), f"{TARGET_MONTH:02d}", "marked_graphics_april_BLOCKED.json"
)


def get_schedule_output_dir(primary: str, secondary: str = None):
    subfolder = f"{primary}_{secondary}" if secondary else primary
    path = os.path.join(OUTPUT_DIR, str(TARGET_YEAR), f"{TARGET_MONTH:02d}", subfolder)

    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)
    return path
