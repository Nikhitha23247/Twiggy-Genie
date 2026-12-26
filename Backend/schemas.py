"""Typed MCP tool outputs. Unset fields are omitted; errors use error/status_code."""
from typing import Any

from pydantic import BaseModel, ConfigDict, model_serializer


class ToolResult(BaseModel):
    model_config = ConfigDict(extra="allow")
    error: Any = None
    status_code: int | None = None
    message: str | None = None

    @model_serializer(mode="wrap")
    def drop_empty(self, handler):
        return {k: v for k, v in handler(self).items() if v is not None}


class SearchResult(ToolResult):
    count: int | None = None
    restaurants: list[dict] | None = None


class MenuResult(ToolResult):
    restaurant_id: str | None = None
    is_open: bool | None = None
    menu: list[dict] | None = None


class CartResult(ToolResult):
    items: list[dict] | None = None
    total_amount: float | None = None
    cart: dict | None = None


class PreviewResult(ToolResult):
    confirmation_id: str | None = None
    total_amount: float | None = None
    items: list[dict] | None = None
    expires_at: str | None = None
    requires_high_value_confirmation: bool | None = None


class ConfirmResult(ToolResult):
    confirmed: bool | None = None
    confirmation_id: str | None = None
    total_amount: float | None = None


class OrderResult(ToolResult):
    order_id: str | None = None
    status: str | None = None


class OrderHistoryResult(ToolResult):
    count: int | None = None
    orders: list[dict] | None = None
