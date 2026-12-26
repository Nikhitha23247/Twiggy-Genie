
from sqlalchemy.orm import Session

from Backend.models import Restaurant, Dish


def recommend_dishes(
    db: Session,
    restaurant_id: str,
    vegetarian: bool = False,
    jain_friendly: bool = False,
    max_price: int = None,
    max_spice_level: int = None,
    min_rating: float = None,
    exclude_allergens: str = None
):
    # Check whether restaurant exists
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        return None

    # Get restaurant dishes
    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    )

    # Apply customer preferences
    if vegetarian:
        query = query.filter(
            Dish.veg_type == "veg"
        )

    if jain_friendly:
        query = query.filter(
            Dish.jain_friendly.is_(True)
        )

    if max_price is not None:
        query = query.filter(
            Dish.price <= max_price
        )

    if max_spice_level is not None:
        query = query.filter(
            Dish.spice_level <= max_spice_level
        )

    if min_rating is not None:
        query = query.filter(
            Dish.rating >= min_rating
        )

    dishes = query.all()

    # Exclude dishes containing selected allergens
    if exclude_allergens:
        allergens_to_exclude = {
            allergen.strip().lower()
            for allergen in exclude_allergens.split(",")
            if allergen.strip()
        }

        dishes = [
            dish for dish in dishes
            if not allergens_to_exclude.intersection(
                allergen.lower()
                for allergen in (dish.allergens or [])
            )
        ]

    # Sort by highest rating
    dishes.sort(
        key=lambda dish: dish.rating or 0,
        reverse=True
    )

    return {
        "restaurant": restaurant.name,
        "recommendation_count": len(dishes),
        "recommendations": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "rating": dish.rating
            }
            for dish in dishes
        ]
    }
