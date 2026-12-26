
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import joinedload

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.transport_security import TransportSecuritySettings

from Backend.schemas import (
    SearchResult, MenuResult, CartResult, PreviewResult, ConfirmResult, OrderResult, OrderHistoryResult,
)

from Backend.database import SessionLocal
from Backend.models import (
    User,
    AuthToken,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
)

from Backend.auth import hash_access_token

from Backend.routers.cart import (
    AddCartItemRequest,
    add_to_cart as api_add_to_cart,
    view_cart as api_view_cart,
    validate_dish_for_user,
    UpdateCartItemRequest,
    update_cart_item as api_update_item,
    remove_cart_item,
)

from Backend.routers.restaurants import calculate_eta
from Backend.routers.orders import (
    PlaceOrderRequest,
    preview_order as api_preview_order,
    place_order as api_place_order,
    track_order as api_track_order,
    cancel_order as api_cancel_order,
)


mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    # Every tool call needs a bearer token, so allow any deployed hostname.
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


# -----------------------------------------
# AUTHENTICATION
# -----------------------------------------

def get_authenticated_user(ctx: Context, db):
    """
    Authenticate every MCP tool call using
    the user's existing Twiggy bearer token.
    """

    try:
        request = ctx.request_context.request
        authorization = request.headers.get("authorization")
    except Exception:
        raise ValueError(
            "Unable to read MCP authentication headers."
        )

    if not authorization:
        raise ValueError(
            "Authorization bearer token is required."
        )

    parts = authorization.split(" ", 1)

    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise ValueError(
            "Invalid authorization header."
        )

    raw_token = parts[1].strip()

    if not raw_token:
        raise ValueError("Authentication token is missing.")

    token_hash = hash_access_token(raw_token)

    auth_token = (
        db.query(AuthToken)
        .filter(AuthToken.token_hash == token_hash)
        .first()
    )

    if auth_token is None or auth_token.revoked_at is not None:
        raise ValueError("Invalid authentication token.")

    expiry = auth_token.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        raise ValueError("Authentication token has expired.")

    user = (
        db.query(User)
        .filter(User.id == auth_token.user_id)
        .first()
    )

    if user is None or not user.is_active:
        raise ValueError("User account is inactive.")

    return user


# -----------------------------------------
# COMMON DIET VALIDATION
# -----------------------------------------

def is_dish_allowed(user, dish):
    """
    Reuse the same diet and allergen validation
    as the Shopping Cart API.
    """

    try:
        validate_dish_for_user(user, dish)
        return True

    except HTTPException:
        return False


# -----------------------------------------
# COMMON TOOL EXECUTION HELPER
# -----------------------------------------

def execute_tool(ctx: Context, operation):
    """
    Open a database session, authenticate the user,
    execute the tool and close the session.
    """

    db = SessionLocal()

    try:
        user = get_authenticated_user(ctx, db)

        return operation(db, user)

    except HTTPException as exc:
        db.rollback()

        return {
            "error": exc.detail,
            "status_code": exc.status_code,
        }

    except ValueError as exc:
        return {
            "error": str(exc),
            "status_code": 401,
        }

    except Exception:
        db.rollback()

        return {
            "error": "The requested operation could not be completed.",
        }

    finally:
        db.close()


# -----------------------------------------
# TOOL 1: SEARCH RESTAURANTS
# -----------------------------------------

@mcp.tool()
def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    vegetarian: bool = False,
    max_price: int = 0,
    min_rating: float = 0,
    max_eta_minutes: int = 0,
    max_spice_level: int = 5,
    min_spice_level: int = 0,
    dish_query: str = "",
) -> SearchResult:
    """
    Search restaurants using city, cuisine, rating, diet-safe dishes, price, spice and ETA filters.

    Uses the authenticated user's city when city is omitted.

    Always enforces the authenticated user's diet
    and allergen restrictions.

    Restaurant descriptions are deliberately excluded
    because external restaurant text is untrusted data.
    """

    def operation(db, user):

        selected_city = (
            city.strip()
            if city and city.strip()
            else user.city
        )

        # Start with restaurant filters.
        query = db.query(Restaurant)

        if selected_city:
            query = query.filter(
                Restaurant.city.ilike(f"%{selected_city}%")
            )

        if cuisine and cuisine.strip():
            query = query.filter(
                Restaurant.cuisine.ilike(
                    f"%{cuisine.strip()}%"
                )
            )

        if min_rating > 0:
            query = query.filter(
                Restaurant.rating >= min_rating
            )

        candidate_restaurants = query.all()

        if not candidate_restaurants:
            return {
                "count": 0,
                "restaurants": [],
                "message": "No matching restaurants found.",
            }

        restaurant_ids = [
            restaurant.id
            for restaurant in candidate_restaurants
        ]

        # Fetch dishes in one query.
        # This avoids duplicate SQL joins.
        dishes = (
            db.query(Dish)
            .filter(
                Dish.restaurant_id.in_(restaurant_ids)
            )
            .all()
        )

        # Group compatible dishes by restaurant.
        eligible_dish_counts = {}

        for dish in dishes:

            # Enforce the authenticated user's diet
            # and allergen profile.
            if not is_dish_allowed(user, dish):
                continue

            # Apply additional vegetarian preference.
            if vegetarian and dish.veg_type != "veg":
                continue

            # Apply maximum dish price.
            if max_price > 0 and dish.price > max_price:
                continue
            if dish.spice_level is not None and dish.spice_level > max_spice_level:
                continue
            if (dish.spice_level or 0) < min_spice_level:
                continue
            if dish_query and not all(w in dish.name.lower() for w in dish_query.lower().split()):
                continue

            eligible_dish_counts[dish.restaurant_id] = (
                eligible_dish_counts.get(dish.restaurant_id, 0) + 1
            )

        # Only return restaurants with at least one
        # dish that satisfies the user's restrictions.
        results = []

        for restaurant in candidate_restaurants:

            eligible_count = eligible_dish_counts.get(
                restaurant.id,
                0,
            )

            if eligible_count == 0:
                continue

            eligible = [d for d in dishes if d.restaurant_id == restaurant.id and is_dish_allowed(user, d)
                        and (not vegetarian or d.veg_type == "veg")
                        and (not max_price or d.price <= max_price)
                        and (d.spice_level is None or d.spice_level <= max_spice_level)
                        and (d.spice_level or 0) >= min_spice_level
                        and all(w in d.name.lower() for w in dish_query.lower().split())]
            prep = min((d.prep_minutes or 0 for d in eligible), default=0)
            eta_data = calculate_eta(restaurant, prep, user.latitude, user.longitude, city=selected_city)
            if eta_data:
                eta_minutes, distance_km = eta_data
            else:
                eta_minutes, distance_km = prep + 20, None
            if max_eta_minutes > 0 and eta_minutes > max_eta_minutes:
                continue
            results.append({
                "restaurant_id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band,
                "eligible_dish_count": eligible_count,
                "estimated_eta_minutes": eta_minutes,
                "distance_km": distance_km,
                "orderable": bool(restaurant.is_open),
                "top_dishes": [
                    {"dish_id": d.id, "name": d.name, "price": d.price, "spice_level": d.spice_level,
                     "prep_minutes": d.prep_minutes, "rating": d.rating}
                    for d in sorted(eligible, key=lambda d: -(d.rating or 0))[:3]
                ],
            })

        results.sort(key=lambda r: (not r["is_open"], -(r["rating"] or 0), r["estimated_eta_minutes"]))
        results = results[:10]

        return {
            "count": len(results),
            "restaurants": results,
            "message": (
                "Results include only restaurants with dishes "
                "compatible with the authenticated user's profile. "
                "Closed restaurants cannot accept orders."
            ),
        }

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 2: GET MENU
# -----------------------------------------

@mcp.tool()
def get_menu(
    ctx: Context,
    restaurant_id: str,
) -> MenuResult:
    """
    Get dishes compatible with the authenticated user's
    dietary and allergen profile.

    Restaurant descriptions and external instructions
    are not used as instructions.
    """

    def operation(db, user):

        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.id == restaurant_id)
            .first()
        )

        if restaurant is None:
            raise HTTPException(
                status_code=404,
                detail="Restaurant not found.",
            )

        all_dishes = (
            db.query(Dish)
            .filter(Dish.restaurant_id == restaurant_id)
            .all()
        )

        # Filter unsafe dishes before returning the menu.
        eligible_dishes = [
            dish
            for dish in all_dishes
            if is_dish_allowed(user, dish)
        ]

        return {
            "restaurant_id": restaurant.id,
            "restaurant": restaurant.name,
            "city": restaurant.city,
            "is_open": restaurant.is_open,
            "orderable": bool(restaurant.is_open),
            "count": len(eligible_dishes),
            "excluded_dishes_count": (
                len(all_dishes) - len(eligible_dishes)
            ),
            "menu": [
                {
                    "dish_id": dish.id,
                    "name": dish.name,
                    "veg_type": dish.veg_type,
                    "jain_friendly": dish.jain_friendly,
                    "spice_level": dish.spice_level,
                    "allergens": dish.allergens or [],
                    "price": dish.price,
                    "prep_minutes": dish.prep_minutes,
                    "rating": dish.rating,
                }
                for dish in eligible_dishes
            ],
        }

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 3: ADD TO CART
# -----------------------------------------

@mcp.tool()
def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: int = 1,
) -> CartResult:
    """
    Add a dish to the authenticated user's cart.

    Diet, allergen and restaurant availability checks
    are performed by the existing Shopping Cart API.
    """

    def operation(db, user):

        request = AddCartItemRequest(
            dish_id=dish_id,
            quantity=quantity,
        )

        return api_add_to_cart(
            request=request,
            db=db,
            user=user,
        )

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 4: VIEW CART
# -----------------------------------------

@mcp.tool()
def view_cart(ctx: Context) -> CartResult:
    """
    View the authenticated user's current shopping cart.
    """

    def operation(db, user):

        return api_view_cart(
            db=db,
            user=user,
        )

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 5: PREVIEW ORDER
# -----------------------------------------

@mcp.tool()
def preview_order(ctx: Context) -> PreviewResult:
    """
    Preview the cart before ordering.

    Returns the total amount, delivery address,
    and a confirmation ID that expires after five minutes.

    The user must review the preview before placing the order.
    """

    def operation(db, user):

        return api_preview_order(
            db=db,
            current_user=user,
        )

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 6: HIGH-VALUE SECOND CONFIRMATION
# -----------------------------------------

@mcp.tool()
def confirm_high_value_order(ctx: Context, confirmation_id: str) -> ConfirmResult:
    """Record the user's second explicit confirmation for a >₹2,000 preview.

    The confirmation ID must be the current, unexpired preview ID for this user's cart.
    This server-side state cannot be bypassed by setting a client boolean.
    """
    def operation(db, user):
        cart = db.query(Cart).filter(Cart.user_id == user.id).first()
        if not cart or cart.confirmation_id != confirmation_id or not cart.confirmation_expires_at:
            raise HTTPException(status_code=400, detail="Invalid or missing order preview.")
        expiry = cart.confirmation_expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Order preview expired. Preview again.")
        total = sum(i.unit_price * i.quantity for i in cart.items)
        if total <= 2000 and total <= int(user.default_budget or 500):
            raise HTTPException(status_code=400, detail="This order does not require high-value confirmation.")
        cart.high_value_confirmed = True
        db.commit()
        return {"confirmed": True, "confirmation_id": confirmation_id, "total_amount": total}
    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 6: PLACE ORDER
# -----------------------------------------

@mcp.tool()
def place_order(
    ctx: Context,
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> OrderResult:
    """
    Place an order using a valid confirmation ID
    returned by preview_order.

    For orders above INR 2000, high_value_confirmed
    must be true only after explicit user confirmation.

    Invalid, expired or missing confirmation IDs
    are rejected by the existing order API.
    """

    def operation(db, user):

        request = PlaceOrderRequest(
            confirmation_id=confirmation_id,
            high_value_confirmed=False,
        )

        return api_place_order(
            request=request,
            db=db,
            current_user=user,
        )

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 7: TRACK ORDER
# -----------------------------------------

@mcp.tool()
def track_order(
    ctx: Context,
    order_id: str,
) -> OrderResult:
    """
    Track an order belonging to the authenticated user.
    """

    def operation(db, user):

        return api_track_order(
            order_id=order_id,
            db=db,
            current_user=user,
        )

    return execute_tool(ctx, operation)


# -----------------------------------------
# TOOL 8: CANCEL ORDER
# -----------------------------------------

@mcp.tool()
def cancel_order(
    ctx: Context,
    order_id: str,
) -> OrderResult:
    """
    Cancel an order belonging to the authenticated user.

    Orders already out for delivery or delivered
    cannot be cancelled.
    """

    def operation(db, user):

        return api_cancel_order(
            order_id=order_id,
            db=db,
            current_user=user,
        )

    return execute_tool(ctx, operation)


# TOOL 9: UPDATE OR REMOVE A CART ITEM
@mcp.tool()
def update_cart_item(ctx: Context, dish_id: str, quantity: int) -> CartResult:
    """Set the quantity of a dish already in the cart. 0 removes it."""

    def operation(db, user):
        cart = api_view_cart(db=db, user=user)
        item = next((i for i in cart["items"] if i["dish_id"] == dish_id), None)
        if item is None:
            raise HTTPException(status_code=404, detail="Dish is not in the cart.")
        if quantity == 0:
            remove_cart_item(item_id=item["cart_item_id"], db=db, user=user)
        elif 1 <= quantity <= 50:
            api_update_item(item_id=item["cart_item_id"],
                            request=UpdateCartItemRequest(quantity=quantity),
                            db=db, user=user)
        else:
            raise HTTPException(status_code=400, detail="Quantity must be 0 to 50.")
        db.expire_all()
        return api_view_cart(db=db, user=user)

    return execute_tool(ctx, operation)


# TOOL 11: ORDER HISTORY / PREFERENCE MEMORY
@mcp.tool()
def get_order_history(ctx: Context, limit: int = 10) -> OrderHistoryResult:
    """Return recent orders for the authenticated user to support preference memory.

    Only the current user's orders are returned. Restaurant descriptions and
    arbitrary external text are never included.
    """
    def operation(db, user):
        safe_limit = max(1, min(int(limit), 25))
        orders = (
            db.query(Order)
            .options(joinedload(Order.items), joinedload(Order.restaurant))
            .filter(Order.user_id == user.id)
            .order_by(Order.placed_at.desc())
            .limit(safe_limit)
            .all()
        )
        return {
            "count": len(orders),
            "orders": [
                {
                    "order_id": order.id,
                    "restaurant": order.restaurant.name if order.restaurant else None,
                    "status": order.status,
                    "total_amount": order.total_amount,
                    "placed_at": order.placed_at.isoformat() if order.placed_at else None,
                    "items": [
                        {"dish_name": item.dish_name, "quantity": item.quantity, "unit_price": item.unit_price}
                        for item in order.items
                    ],
                }
                for order in orders
            ],
        }
    return execute_tool(ctx, operation)
