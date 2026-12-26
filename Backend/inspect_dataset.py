
import json
import csv
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data" / "twiggy_genie_v1"

print("\n========== TWIGGY DATASET INSPECTION ==========\n")

for file_path in DATA_DIR.iterdir():

    if not file_path.is_file():
        continue

    print(f"\nFILE: {file_path.name}")

    try:
        if file_path.suffix.lower() == ".json":
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            print("Format: JSON")
            print("Top-level type:", type(data).__name__)

            if isinstance(data, list):
                print("Total records:", len(data))

                if data:
                    print("Available fields:")
                    print(list(data[0].keys())
                          if isinstance(data[0], dict)
                          else "Records are not dictionaries")

                    print("First record:")
                    print(json.dumps(data[0], indent=2)[:1500])

            elif isinstance(data, dict):
                print("Top-level keys:", list(data.keys()))

                for key, value in data.items():
                    if isinstance(value, list):
                        print(f"{key}: {len(value)} records")
                        if value:
                            print("Sample fields:",
                                  list(value[0].keys())
                                  if isinstance(value[0], dict)
                                  else type(value[0]).__name__)

        elif file_path.suffix.lower() == ".csv":
            with open(file_path, "r", encoding="utf-8-sig",
                      newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            print("Format: CSV")
            print("Total records:", len(rows))
            print("Columns:", reader.fieldnames)

            if rows:
                print("First record:")
                print(rows[0])

        else:
            print("Other file type - skipped")

    except Exception as e:
        print("ERROR:", str(e))

print("\n========== INSPECTION COMPLETED ==========\n")
