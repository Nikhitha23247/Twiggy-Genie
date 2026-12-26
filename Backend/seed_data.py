
import json
from pathlib import Path

from Backend.database import SessionLocal, create_tables
from Backend.models import Restaurant, Dish

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data" / "twiggy_genie_v1"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    print("Restaurants found:", len(restaurants))
    print("Dishes found:", len(dishes))

    create_tables()

    db = SessionLocal()

    try:
        # Import restaurants first because dishes reference them.
        for item in restaurants:
            db.merge(Restaurant(**item))

        db.flush()

        # Import dishes.
        for item in dishes:
            db.merge(Dish(**item))

        db.commit()

        restaurant_count = db.query(Restaurant).count()
        dish_count = db.query(Dish).count()

        print("\n========== DATABASE RESULTS ==========")
        print("Restaurants imported:", restaurant_count)
        print("Dishes imported:", dish_count)
        print("Database:", BASE_DIR / "twiggy.db")
        print("======================================")

    except Exception as error:
        db.rollback()
        print("Database import failed:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
