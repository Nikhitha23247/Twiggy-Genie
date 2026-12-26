
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from Backend.database import get_db
from Backend.models import (
    User,
    Dish,
    Cart,
    CartItem,
)
from Backend.routers.auth import get_current_user

router = APIRouter(
    prefix="/api/cart",
    tags=["Shopping Cart"]
)


# --------------------------------
# REQUEST SCHEMAS
# --------------------------------

class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=50)


# --------------------------------
# ALLERGEN NORMALIZATION
# --------------------------------

def normalize_allergen(allergen: str) -> str:
    value = (
        str(allergen)
        .strip()
        .lower()
        .replace("_", " ")
        .replace("-", " ")
    )

    aliases = {
        "peanuts": "peanut",
        "ground nuts": "peanut",
        "arachis": "peanut",
        "groundnut": "peanut",
        "groundnuts": "peanut",

        "tree nuts": "tree nut",
        "nuts": "tree nut",
        "nut": "tree nut",
        "seafood": "shellfish",
        "prawn": "shellfish",
        "prawns": "shellfish",
        "curd": "dairy",
        "almonds": "almond",
        "cashews": "cashew",
        "walnuts": "walnut",

        "milk": "dairy",
        "milk products": "dairy",
        "lactose": "dairy",

        "wheat": "gluten",
        "wheat flour": "gluten",

        "soybeans": "soy",
        "soya": "soy",
        "soybean": "soy",

        "eggs": "egg",
    }

    return aliases.get(value, value)


# --------------------------------
# DIET AND ALLERGEN GUARDRAILS
# --------------------------------

def validate_dish_for_user(user: User, dish: Dish):

    diet = (user.diet or "").strip().lower()
    veg_type = (dish.veg_type or "").strip().lower()

    # Vegetarian restriction
    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=400,
            detail="This dish does not match your vegetarian diet."
        )

    # Jain restriction
    if diet == "jain" and (
        veg_type != "veg" or not dish.jain_friendly
    ):
        raise HTTPException(
            status_code=400,
            detail="This dish does not match your Jain dietary requirements."
        )

    # Eggetarian restriction
    if diet == "eggetarian" and veg_type not in (
        "veg", "egg", "eggetarian"
    ):
        raise HTTPException(
            status_code=400,
            detail="This dish does not match your eggetarian diet."
        )

    # Non-vegetarian users can eat any supported dish type.
    if diet == "nonveg" and veg_type not in (
        "veg", "egg", "eggetarian", "nonveg"
    ):
        raise HTTPException(
            status_code=400,
            detail="This dish does not match your dietary requirements."
        )

    # Normalize user allergens
    user_allergens = {
        normalize_allergen(item)
        for item in (user.allergens or [])
    }

    # Normalize dish allergens
    dish_allergens = {
        normalize_allergen(item)
        for item in (dish.allergens or [])
    }

    # Find matching allergens
    matching_allergens = user_allergens.intersection(
        dish_allergens
    )

    if matching_allergens:
        raise HTTPException(
            status_code=400,
            detail={
                "message": (
                    "This dish contains an allergen "
                    "from your profile."
                ),
                "blocked_allergens": sorted(matching_allergens)
            }
        )


# --------------------------------
# CART HELPER
# --------------------------------

def get_or_create_cart(db: Session, user: User):

    cart = (
        db.query(Cart)
        .filter(Cart.user_id == user.id)
        .first()
    )

    if cart is None:
        cart = Cart(
            id=uuid.uuid4().hex,
            user_id=user.id
        )

        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


# --------------------------------
# CART RESPONSE HELPER
# --------------------------------

def build_cart_response(cart: Cart):

    items = []
    total = 0

    for item in cart.items:

        subtotal = item.unit_price * item.quantity
        total += subtotal

        items.append({
            "cart_item_id": item.id,
            "dish_id": item.dish_id,
            "dish_name": item.dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": subtotal,
            "restaurant_id": cart.restaurant_id
        })

    return {
        "cart_id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "items": items,
        "item_count": sum(
            item["quantity"] for item in items
        ),
        "total_amount": total
    }


# --------------------------------
# ADD ITEM TO CART
# --------------------------------

@router.post("/items")
def add_to_cart(
    request: AddCartItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    dish = (
        db.query(Dish)
        .options(joinedload(Dish.restaurant))
        .filter(Dish.id == request.dish_id)
        .first()
    )

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    restaurant = dish.restaurant

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed."
        )

    # Enforce diet and allergen restrictions.
    validate_dish_for_user(user, dish)

    cart = get_or_create_cart(db, user)

    # One restaurant per cart.
    if cart.restaurant_id and cart.restaurant_id != restaurant.id:
        raise HTTPException(
            status_code=400,
            detail=(
                "Your cart already contains dishes from "
                "another restaurant. Clear your cart first."
            )
        )

    cart.restaurant_id = restaurant.id
    current_total = sum(
        row.unit_price * row.quantity
        for row in db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    )

    existing_item = (
        db.query(CartItem)
        .filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id
        )
        .first()
    )

    if existing_item:
        existing_item.quantity += request.quantity

    else:
        new_item = CartItem(
            id=uuid.uuid4().hex,
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity,
            unit_price=dish.price
        )

        db.add(new_item)

    # Invalidate previous order preview and any high-value approval.
    cart.confirmation_id = None
    cart.confirmation_expires_at = None
    cart.high_value_confirmed = False

    db.commit()

    cart = (
        db.query(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish)
        )
        .filter(Cart.id == cart.id)
        .first()
    )

    return {
        "message": "Dish added to cart",
        "cart": build_cart_response(cart)
    }


# --------------------------------
# VIEW CART
# --------------------------------

@router.get("")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = (
        db.query(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish)
        )
        .filter(Cart.user_id == user.id)
        .first()
    )

    if cart is None:
        return {
            "cart_id": None,
            "restaurant_id": None,
            "items": [],
            "item_count": 0,
            "total_amount": 0
        }

    return build_cart_response(cart)


# --------------------------------
# UPDATE ITEM QUANTITY
# --------------------------------

@router.patch("/items/{item_id}")
def update_cart_item(
    item_id: str,
    request: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(db, user)

    item = (
        db.query(CartItem)
        .filter(
            CartItem.id == item_id,
            CartItem.cart_id == cart.id
        )
        .first()
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    old_quantity = item.quantity
    item.quantity = request.quantity
    cart.confirmation_id = None
    cart.confirmation_expires_at = None
    cart.high_value_confirmed = False

    db.commit()

    return {
        "message": "Cart quantity updated"
    }


# --------------------------------
# REMOVE ITEM
# --------------------------------

@router.delete("/items/{item_id}")
def remove_cart_item(
    item_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(db, user)

    item = (
        db.query(CartItem)
        .filter(
            CartItem.id == item_id,
            CartItem.cart_id == cart.id
        )
        .first()
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    db.delete(item)

    cart.confirmation_id = None
    cart.confirmation_expires_at = None
    cart.high_value_confirmed = False

    db.commit()

    remaining_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .count()
    )

    if remaining_items == 0:
        cart.restaurant_id = None
        db.commit()

    return {
        "message": "Item removed from cart"
    }


# --------------------------------
# CLEAR CART
# --------------------------------

@router.delete("")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = (
        db.query(Cart)
        .filter(Cart.user_id == user.id)
        .first()
    )

    if cart is None:
        return {
            "message": "Cart is already empty"
        }

    cart.items.clear()
    cart.restaurant_id = None
    cart.confirmation_id = None
    cart.confirmation_expires_at = None
    cart.high_value_confirmed = False

    db.commit()

    return {
        "message": "Cart cleared successfully"
    }
