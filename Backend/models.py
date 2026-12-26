
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Text,
    ForeignKey,
    DateTime,
    UniqueConstraint,
)
from sqlalchemy.types import JSON
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

Base = declarative_base()


# --------------------------------
# RESTAURANT MODEL
# --------------------------------

class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=False, index=True)
    cuisine = Column(String, nullable=False)
    description = Column(Text)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer)

    dishes = relationship("Dish", back_populates="restaurant")
    carts = relationship("Cart", back_populates="restaurant")
    orders = relationship("Order", back_populates="restaurant")


# --------------------------------
# DISH MODEL
# --------------------------------

class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)

    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True
    )

    name = Column(String, nullable=False)
    veg_type = Column(String, nullable=False)
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(Integer)
    allergens = Column(JSON, default=list)
    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer)
    rating = Column(Float)

    restaurant = relationship("Restaurant", back_populates="dishes")
    cart_items = relationship("CartItem", back_populates="dish")
    order_items = relationship("OrderItem", back_populates="dish")


# --------------------------------
# USER MODEL
# --------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)

    email = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = Column(String, nullable=False)
    address = Column(Text, nullable=False)
    city = Column(String, nullable=False)

    diet = Column(
        String,
        nullable=False,
        default="veg"
    )

    allergens = Column(
        JSON,
        nullable=False,
        default=list
    )

    default_budget = Column(
        Integer,
        nullable=False,
        default=500
    )

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    auth_tokens = relationship(
        "AuthToken",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    carts = relationship(
        "Cart",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    orders = relationship(
        "Order",
        back_populates="user"
    )


# --------------------------------
# AUTHENTICATION TOKEN MODEL
# --------------------------------

class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id = Column(String, primary_key=True)

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    token_hash = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    revoked_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    user = relationship("User", back_populates="auth_tokens")


# --------------------------------
# CART MODEL
# --------------------------------

class Cart(Base):
    __tablename__ = "carts"

    id = Column(String, primary_key=True)

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False,
        unique=True,
        index=True
    )

    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=True
    )

    confirmation_id = Column(
        String,
        unique=True,
        nullable=True
    )

    confirmation_expires_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    high_value_confirmed = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    user = relationship("User", back_populates="carts")

    restaurant = relationship(
        "Restaurant",
        back_populates="carts"
    )

    items = relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan"
    )


# --------------------------------
# CART ITEM MODEL
# --------------------------------

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(String, primary_key=True)

    cart_id = Column(
        String,
        ForeignKey("carts.id"),
        nullable=False,
        index=True
    )

    dish_id = Column(
        String,
        ForeignKey("dishes.id"),
        nullable=False
    )

    quantity = Column(
        Integer,
        nullable=False,
        default=1
    )

    unit_price = Column(
        Integer,
        nullable=False
    )

    cart = relationship("Cart", back_populates="items")
    dish = relationship("Dish", back_populates="cart_items")

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="uq_cart_dish"
        ),
    )


# --------------------------------
# ORDER MODEL
# --------------------------------

class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True)

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False
    )

    confirmation_id = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    status = Column(
        String,
        nullable=False,
        default="PLACED"
    )

    total_amount = Column(
        Integer,
        nullable=False
    )

    delivery_address = Column(
        Text,
        nullable=False
    )

    placed_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    status_updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    estimated_delivery_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    user = relationship("User", back_populates="orders")

    restaurant = relationship(
        "Restaurant",
        back_populates="orders"
    )

    items = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan"
    )


# --------------------------------
# ORDER ITEM MODEL
# --------------------------------

class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    order_id = Column(
        String,
        ForeignKey("orders.id"),
        nullable=False,
        index=True
    )

    dish_id = Column(
        String,
        ForeignKey("dishes.id"),
        nullable=True
    )

    dish_name = Column(
        String,
        nullable=False
    )

    quantity = Column(
        Integer,
        nullable=False
    )

    unit_price = Column(
        Integer,
        nullable=False
    )

    order = relationship("Order", back_populates="items")
    dish = relationship("Dish", back_populates="order_items")


class PendingPreview(Base):
    """Genie's preview awaiting a yes; stored so restarts and workers share it."""
    __tablename__ = "genie_pending"

    user_key = Column(String, primary_key=True)
    confirmation_id = Column(String, nullable=False)
    total = Column(Integer, nullable=False)
    first_yes = Column(Boolean, nullable=False, default=False)
