
import uuid
import asyncio
import json
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from Backend.database import get_db
from Backend.models import (
    User,
    Cart,
    CartItem,
    Order,
    OrderItem,
)
from Backend.routers.auth import get_current_user
from Backend.routers.restaurants import calculate_eta
from Backend.routers.cart import validate_dish_for_user


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


# --------------------------------
# REQUEST SCHEMAS
# --------------------------------

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    high_value_confirmed: bool = False


# --------------------------------
# ORDER STATUS SIMULATOR
# --------------------------------

ORDER_STATUSES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]


# --------------------------------
# ALLERGEN NORMALIZATION
# --------------------------------

def normalize_allergen(value: str) -> str:

    value = (
        str(value)
        .strip()
        .lower()
        .replace("_", " ")
        .replace("-", " ")
    )

    aliases = {
        "peanuts": "peanut",
        "groundnut": "peanut",
        "groundnuts": "peanut",
        "tree nuts": "tree nut",
        "almonds": "almond",
        "cashews": "cashew",
        "walnuts": "walnut",
        "milk": "dairy",
        "milk products": "dairy",
        "lactose": "dairy",
        "wheat": "gluten",
        "wheat flour": "gluten",
        "eggs": "egg",
        "soybeans": "soy",
        "soya": "soy",
        "soybean": "soy",
    }

    return aliases.get(value, value)


# --------------------------------
# USER DIET AND ALLERGEN CHECK
# --------------------------------

def validate_order_items_for_user(user: User, cart: Cart):
    """Same diet and allergen rules as the cart, so the two can never drift."""
    for item in cart.items:
        if not item.dish:
            raise HTTPException(status_code=400, detail="A dish in your cart is no longer available.")
        validate_dish_for_user(user, item.dish)


# --------------------------------
# CART HELPERS
# --------------------------------

def get_user_cart(db: Session, user_id: str):

    cart = (
        db.query(Cart)
        .options(
            joinedload(Cart.items).joinedload(CartItem.dish),
            joinedload(Cart.restaurant)
        )
        .filter(Cart.user_id == user_id)
        .first()
    )

    if not cart or not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    return cart


def calculate_cart_total(cart: Cart):

    return sum(
        item.unit_price * item.quantity
        for item in cart.items
    )


# --------------------------------
# ORDER ACCESS HELPER
# --------------------------------

def get_user_order(db: Session, order_id: str, user_id: str):

    order = (
        db.query(Order)
        .options(
            joinedload(Order.items),
            joinedload(Order.restaurant)
        )
        .filter(
            Order.id == order_id,
            Order.user_id == user_id
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return order


# --------------------------------
# ORDER PREVIEW
# --------------------------------

@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_user_cart(db, current_user.id)

    # Recheck every dish before preview
    validate_order_items_for_user(current_user, cart)

    restaurant = cart.restaurant

    if not restaurant:
        raise HTTPException(
            status_code=400,
            detail="No restaurant selected for this cart."
        )

    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed."
        )

    total = calculate_cart_total(cart)

    # Generate fresh confirmation ID
    confirmation_id = str(uuid.uuid4())

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(minutes=5)
    )

    cart.confirmation_id = confirmation_id
    cart.confirmation_expires_at = expires_at
    cart.high_value_confirmed = False

    db.commit()

    items = []

    for item in cart.items:

        items.append({
            "dish_id": item.dish_id,
            "dish_name": item.dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": item.unit_price * item.quantity
        })

    over_budget = total > int(current_user.default_budget or 500)
    requires_high_value_confirmation = total > 2000 or over_budget

    return {
        "message": "Order preview generated successfully.",
        "restaurant": restaurant.name,
        "items": items,
        "total_amount": total,
        "over_budget": over_budget,
        "budget": current_user.default_budget,
        "delivery_address": current_user.address,
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "requires_high_value_confirmation": (
            requires_high_value_confirmation
        ),
        "next_step": (
            "A second confirmation is required: the order exceeds ₹2,000 or your budget."
            if requires_high_value_confirmation
            else "Confirm this order using the confirmation ID."
        )
    }


# --------------------------------
# PLACE ORDER
# --------------------------------

@router.post("/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_user_cart(db, current_user.id)

    # Revalidate before placing order
    validate_order_items_for_user(current_user, cart)

    if not cart.confirmation_id:
        raise HTTPException(
            status_code=400,
            detail="Please preview your order before placing it."
        )

    if cart.confirmation_id != request.confirmation_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID."
        )

    if not cart.confirmation_expires_at:
        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired. Preview your order again."
        )

    expiry = cart.confirmation_expires_at

    # Handle SQLite timezone behavior
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expiry:

        cart.confirmation_id = None
        cart.confirmation_expires_at = None

        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired. Preview your order again."
        )

    restaurant = cart.restaurant

    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is unavailable."
        )

    total = calculate_cart_total(cart)
    # Require additional confirmation above ₹2,000
    if (total > 2000 or total > int(current_user.default_budget or 500)) and not cart.high_value_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Order exceeds ₹2,000 or your budget. Call confirm_high_value_order after receiving the user's second explicit confirmation."
        )

    order_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    prep_minutes = max((item.dish.prep_minutes or 0 for item in cart.items), default=20)
    # Conservative default travel estimate when no customer coordinates are stored.
    eta_data = calculate_eta(restaurant, prep_minutes, current_user.latitude, current_user.longitude, city=current_user.city)
    estimated_minutes = max(15, eta_data[0] if eta_data else prep_minutes + 20)

    order = Order(
        id=order_id,
        user_id=current_user.id,
        restaurant_id=restaurant.id,
        confirmation_id=cart.confirmation_id,
        status="PLACED",
        total_amount=total,
        delivery_address=current_user.address,
        placed_at=now,
        status_updated_at=now,
        estimated_delivery_at=now + timedelta(minutes=estimated_minutes)
    )

    db.add(order)
    db.flush()

    # Copy cart items into order items
    for item in cart.items:

        order_item = OrderItem(
            id=str(uuid.uuid4()),
            order_id=order.id,
            dish_id=item.dish_id,
            dish_name=item.dish.name,
            quantity=item.quantity,
            unit_price=item.unit_price
        )

        db.add(order_item)

    restaurant_name = restaurant.name
    delivery_address = current_user.address

    # Clear cart after successful order creation
    for item in list(cart.items):
        db.delete(item)

    cart.restaurant_id = None
    cart.confirmation_id = None
    cart.confirmation_expires_at = None
    cart.high_value_confirmed = False

    db.commit()

    return {
        "message": "Order placed successfully.",
        "order_id": order_id,
        "status": "PLACED",
        "restaurant": restaurant_name,
        "total_amount": total,
        "delivery_address": delivery_address,
        "estimated_delivery_at": (
            order.estimated_delivery_at.isoformat()
            if order.estimated_delivery_at else None
        )
    }


# --------------------------------
# GET USER ORDERS
# --------------------------------

@router.get("/")
def get_my_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    orders = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.user_id == current_user.id)
        .order_by(Order.placed_at.desc())
        .all()
    )

    return {
        "count": len(orders),
        "orders": [
            {
                "order_id": order.id,
                "restaurant_id": order.restaurant_id,
                "status": order.status,
                "total_amount": order.total_amount,
                "delivery_address": order.delivery_address,
                "placed_at": (
                    order.placed_at.isoformat()
                    if order.placed_at else None
                ),
                "items": [
                    {
                        "dish_name": item.dish_name,
                        "quantity": item.quantity,
                        "unit_price": item.unit_price
                    }
                    for item in order.items
                ]
            }
            for order in orders
        ]
    }


# --------------------------------
# TIME-BASED ORDER LIFECYCLE
# --------------------------------

def advance_order_by_elapsed_time(order: Order, db: Session):
    """Deterministic simulator: status advances as elapsed time passes."""
    if order.status in ("CANCELLED", "DELIVERED") or not order.placed_at:
        return
    placed = order.placed_at
    if placed.tzinfo is None:
        placed = placed.replace(tzinfo=timezone.utc)
    elapsed = (datetime.now(timezone.utc) - placed).total_seconds()
    # Stage boundaries: 10s accepted, 25s preparing, 50s out, 90s delivered.
    target = 0 if elapsed < 10 else 1 if elapsed < 25 else 2 if elapsed < 50 else 3 if elapsed < 90 else 4
    current = ORDER_STATUSES.index(order.status) if order.status in ORDER_STATUSES else 0
    if target > current:
        order.status = ORDER_STATUSES[target]
        order.status_updated_at = datetime.now(timezone.utc)
        db.commit()


# --------------------------------
# TRACK INDIVIDUAL ORDER
# --------------------------------

@router.get("/{order_id}/track")
def track_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    order = get_user_order(
        db,
        order_id,
        current_user.id
    )
    advance_order_by_elapsed_time(order, db)

    return {
        "order_id": order.id,
        "restaurant": (
            order.restaurant.name
            if order.restaurant else None
        ),
        "status": order.status,
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "placed_at": (
            order.placed_at.isoformat()
            if order.placed_at else None
        ),
        "status_updated_at": (
            order.status_updated_at.isoformat()
            if order.status_updated_at else None
        ),
        "estimated_delivery_at": (
            order.estimated_delivery_at.isoformat()
            if order.estimated_delivery_at else None
        ),
        "items": [
            {
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price
            }
            for item in order.items
        ]
    }


@router.get("/{order_id}/track/stream")
async def stream_order_tracking(
    order_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Push order status changes as Server-Sent Events for up to two minutes."""
    order = get_user_order(db, order_id, current_user.id)

    async def events():
        started = time.monotonic()
        last_status = None
        while time.monotonic() - started < 125:
            if await request.is_disconnected():
                break
            db.refresh(order)
            advance_order_by_elapsed_time(order, db)
            if order.status != last_status:
                last_status = order.status
                payload = {
                    "order_id": order.id,
                    "status": order.status,
                    "status_updated_at": order.status_updated_at.isoformat() if order.status_updated_at else None,
                    "estimated_delivery_at": order.estimated_delivery_at.isoformat() if order.estimated_delivery_at else None,
                }
                yield f"event: order_status\ndata: {json.dumps(payload)}\n\n"
            if order.status in ("DELIVERED", "CANCELLED"):
                break
            yield ": keep-alive\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --------------------------------
# SIMULATE NEXT ORDER STATUS
# --------------------------------

@router.post("/{order_id}/simulate-next-status")
def simulate_next_status(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    order = get_user_order(
        db,
        order_id,
        current_user.id
    )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="A cancelled order cannot be advanced."
        )

    if order.status == "DELIVERED":
        raise HTTPException(
            status_code=400,
            detail="This order has already been delivered."
        )

    try:
        current_index = ORDER_STATUSES.index(order.status)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid current order status."
        )

    next_status = ORDER_STATUSES[current_index + 1]

    order.status = next_status
    order.status_updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully.",
        "order_id": order.id,
        "previous_status": ORDER_STATUSES[current_index],
        "current_status": order.status,
        "status_updated_at": order.status_updated_at.isoformat()
    }


# --------------------------------
# CANCEL ORDER
# --------------------------------

@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    order = get_user_order(
        db,
        order_id,
        current_user.id
    )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="This order is already cancelled."
        )

    if order.status in ("OUT_FOR_DELIVERY", "DELIVERED"):
        raise HTTPException(
            status_code=400,
            detail="This order can no longer be cancelled."
        )

    previous_status = order.status

    order.status = "CANCELLED"
    order.status_updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully.",
        "order_id": order.id,
        "previous_status": previous_status,
        "current_status": order.status
    }
