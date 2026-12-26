import math

from Backend.recommendations import recommend_dishes

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from Backend.database import get_db
from Backend.models import Restaurant, Dish

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in kilometres."""
    radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return radius * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1 - a)
    )


CITY_CENTROIDS = {
    "hyderabad": (17.3850, 78.4867), "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946), "chennai": (13.0827, 80.2707),
    "mumbai": (19.0760, 72.8777), "pune": (18.5204, 73.8567),
    "delhi": (28.6139, 77.2090),
}


def city_reference(city):
    key = (city or "").strip().lower()
    for name, coords in CITY_CENTROIDS.items():
        if name in key:
            return coords
    return None


def calculate_eta(restaurant, prep_minutes, customer_lat, customer_lng, city=None):
    """Estimate delivery time using preparation time and distance."""

    if customer_lat is None or customer_lng is None:
        reference = city_reference(city)
        if reference is None:
            return None
        customer_lat, customer_lng = reference

    if restaurant.lat is None or restaurant.lng is None:
        return None

    distance = calculate_distance(
        restaurant.lat,
        restaurant.lng,
        customer_lat,
        customer_lng
    )

    travel_minutes = (distance / 20) * 60

    return (
        round(prep_minutes + travel_minutes),
        round(distance, 2)
    )


# Search restaurants
@router.get("")
def search_restaurants(
    city: str = None,
    cuisine: str = None,
    vegetarian: bool = False,
    jain_friendly: bool = False,
    max_price: int = None,
    max_spice_level: int = Query(
        default=None, ge=0, le=5
    ),
    exclude_allergens: str = None,
    min_rating: float = None,
    customer_lat: float = None,
    customer_lng: float = None,
    max_eta_minutes: int = Query(default=None, ge=1, le=240),
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant)

    # City filter
    if city:
        query = query.filter(
            Restaurant.city.ilike(f"%{city}%")
        )

    # Cuisine filter
    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    # Minimum rating filter
    if min_rating is not None:
        query = query.filter(
            Restaurant.rating >= min_rating
        )

    # Prepare allergens to exclude
    allergens_to_exclude = set()

    if exclude_allergens:
        allergens_to_exclude = {
            allergen.strip().lower()
            for allergen in exclude_allergens.split(",")
            if allergen.strip()
        }

    restaurants = query.all()
    results = []

    for restaurant in restaurants:

        # Get dishes belonging to this restaurant
        dish_query = db.query(Dish).filter(
            Dish.restaurant_id == restaurant.id
        )

        # Vegetarian filter
        if vegetarian:
            dish_query = dish_query.filter(
                Dish.veg_type == "veg"
            )

        # Jain-friendly filter
        if jain_friendly:
            dish_query = dish_query.filter(
                Dish.jain_friendly.is_(True)
            )

        # Maximum price filter
        if max_price is not None:
            dish_query = dish_query.filter(
                Dish.price <= max_price
            )

        # Maximum spice-level filter
        if max_spice_level is not None:
            dish_query = dish_query.filter(
                Dish.spice_level <= max_spice_level
            )

        dishes = dish_query.all()

        # Exclude dishes containing selected allergens
        if allergens_to_exclude:
            dishes = [
                dish for dish in dishes
                if not allergens_to_exclude.intersection(
                    allergen.strip().lower()
                    for allergen in (dish.allergens or [])
                )
            ]

        # Skip restaurants without matching dishes
        if not dishes:
            continue

        # Calculate minimum preparation time
        prep_time = min(
            (dish.prep_minutes or 0 for dish in dishes),
            default=0
        )

        # Calculate actual lowest dish price safely
        available_prices = [
            dish.price
            for dish in dishes
            if dish.price is not None
        ]

        min_dish_price = (
            min(available_prices)
            if available_prices
            else None
        )

        # Calculate delivery ETA and distance
        eta = calculate_eta(
            restaurant,
            prep_time,
            customer_lat,
            customer_lng,
            city=city or restaurant.city
        )
        if max_eta_minutes is not None and (eta is None or eta[0] > max_eta_minutes):
            # Do not claim an ETA-filtered match when distance cannot be calculated.
            continue

        # Add restaurant details to results
        results.append({
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band,
            "min_dish_price": min_dish_price,
            "estimated_eta_minutes": eta[0] if eta else None,
            "distance_km": eta[1] if eta else None,
            "orderable": bool(restaurant.is_open)
        })

    return {
        "count": len(results),
        "restaurants": results
    }


# Get restaurant details
@router.get("/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": restaurant.description,
        "rating": restaurant.rating,
        "open_hours": restaurant.open_hours,
        "is_open": restaurant.is_open,
        "price_band": restaurant.price_band,
        "latitude": restaurant.lat,
        "longitude": restaurant.lng
    }


# Get restaurant menu with filters
@router.get("/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    vegetarian: bool = False,
    jain_friendly: bool = False,
    max_price: int = None,
    max_spice_level: int = Query(
        default=None, ge=0, le=5
    ),
    exclude_allergens: str = None,
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    )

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
                allergen.strip().lower()
                for allergen in (dish.allergens or [])
            )
        ]

    return {
        "restaurant": restaurant.name,
        "count": len(dishes),
        "menu": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            }
            for dish in dishes
        ]
    }


# Get dish recommendations
@router.get("/{restaurant_id}/recommendations")
def get_recommendations(
    restaurant_id: str,
    vegetarian: bool = False,
    jain_friendly: bool = False,
    max_price: int = None,
    max_spice_level: int = Query(
        default=None, ge=0, le=5
    ),
    min_rating: float = Query(
        default=None, ge=0, le=5
    ),
    exclude_allergens: str = None,
    db: Session = Depends(get_db)
):
    result = recommend_dishes(
        db=db,
        restaurant_id=restaurant_id,
        vegetarian=vegetarian,
        jain_friendly=jain_friendly,
        max_price=max_price,
        max_spice_level=max_spice_level,
        min_rating=min_rating,
        exclude_allergens=exclude_allergens
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return result