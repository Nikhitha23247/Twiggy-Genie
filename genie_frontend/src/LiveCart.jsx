
import { useCallback, useEffect, useState } from "react";
import "./LiveCart.css";

const API_BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const CART_API = `${API_BASE}/api/cart`;

function LiveCart({ token, refreshKey = 0 }) {
  const [cart, setCart] = useState({
    items: [],
    item_count: 0,
    total_amount: 0,
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [orders, setOrders] = useState([]);
  const [trackingOrderId, setTrackingOrderId] = useState("");
  const [trackingMessage, setTrackingMessage] = useState("");

  const headers = {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };

  const loadCart = useCallback(async () => {
    if (!token) return;

    setLoading(true);
    setError("");

    try {
      const response = await fetch(CART_API, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not load cart.");
      }

      setCart(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [token]);

  const loadOrders = useCallback(async () => {
    if (!token) return;
    try {
      const response = await fetch(`${API_BASE}/api/orders/`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json();
      if (response.ok) setOrders(data.orders || []);
    } catch (err) {
      setTrackingMessage(err.message || "Could not load recent orders.");
    }
  }, [token]);

  useEffect(() => {
    loadCart();
    loadOrders();
  }, [loadCart, loadOrders, refreshKey]);

  async function trackLive(orderId) {
    setTrackingOrderId(orderId);
    setTrackingMessage("Connecting to live order updates...");
    try {
      const response = await fetch(`${API_BASE}/api/orders/${orderId}/track/stream`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok || !response.body) {
        const failure = await response.json().catch(() => ({}));
        throw new Error(failure.detail || "Could not start live tracking.");
      }
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";
        for (const raw of events) {
          const dataLine = raw.split("\n").find((line) => line.startsWith("data: "));
          if (!dataLine) continue;
          const update = JSON.parse(dataLine.slice(6));
          if (update.status) {
            setTrackingMessage(`Order ${orderId}: ${update.status.replaceAll("_", " ")}`);
            window.dispatchEvent(new CustomEvent("twiggy-order-update", { detail: update }));
            setOrders((previous) => previous.map((order) =>
              order.order_id === orderId ? { ...order, status: update.status } : order
            ));
          }
        }
      }
      setTrackingMessage((message) => message || "Live tracking finished.");
      await loadOrders();
    } catch (err) {
      setTrackingMessage(err.message || "Live tracking failed.");
    } finally {
      setTrackingOrderId("");
    }
  }

  async function updateQuantity(itemId, quantity) {
    if (quantity < 1 || quantity > 50) return;

    try {
      const response = await fetch(
        `${CART_API}/items/${itemId}`,
        {
          method: "PATCH",
          headers,
          body: JSON.stringify({ quantity }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not update quantity.");
      }

      await loadCart();
    } catch (err) {
      setError(err.message);
    }
  }

  async function removeItem(itemId) {
    try {
      const response = await fetch(
        `${CART_API}/items/${itemId}`,
        {
          method: "DELETE",
          headers,
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not remove item.");
      }

      await loadCart();
    } catch (err) {
      setError(err.message);
    }
  }

  async function clearCart() {
    if (!window.confirm("Are you sure you want to clear your cart?")) {
      return;
    }

    try {
      const response = await fetch(CART_API, {
        method: "DELETE",
        headers,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not clear cart.");
      }

      await loadCart();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="live-cart">
      <div className="live-cart-header">
        <div>
          <h2>🛒 Your Live Cart</h2>
          <p>{cart.item_count} item(s) in your cart</p>
        </div>

        <button
          className="cart-refresh"
          onClick={loadCart}
          disabled={loading}
        >
          ↻ Refresh
        </button>
      </div>

      {loading && <p className="cart-message">Loading cart...</p>}

      {error && <p className="cart-error">{error}</p>}

      {!loading && cart.items.length === 0 && (
        <div className="empty-cart">
          <span>🛍️</span>
          <h3>Your cart is empty</h3>
          <p>Ask Twiggy Genie to find something delicious!</p>
        </div>
      )}

      {cart.items.length > 0 && (
        <>
          <div className="cart-items">
            {cart.items.map((item) => (
              <div className="cart-item" key={item.cart_item_id}>
                <div className="cart-item-details">
                  <h3>{item.dish_name}</h3>
                  <p>₹{item.unit_price} per item</p>
                  <strong>Subtotal: ₹{item.subtotal}</strong>
                </div>

                <div className="cart-item-actions">
                  <div className="quantity-control">
                    <button
                      onClick={() =>
                        updateQuantity(
                          item.cart_item_id,
                          item.quantity - 1
                        )
                      }
                      disabled={item.quantity <= 1}
                    >
                      −
                    </button>

                    <span>{item.quantity}</span>

                    <button
                      onClick={() =>
                        updateQuantity(
                          item.cart_item_id,
                          item.quantity + 1
                        )
                      }
                      disabled={item.quantity >= 50}
                    >
                      +
                    </button>
                  </div>

                  <button
                    className="remove-cart-item"
                    onClick={() => removeItem(item.cart_item_id)}
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="cart-total">
            <div>
              <span>Total Amount</span>
              <strong>₹{cart.total_amount}</strong>
            </div>

            <button onClick={clearCart}>
              Clear Cart
            </button>
          </div>
        </>
      )}

      {orders.length > 0 && (
        <div className="recent-orders">
          <h3>Recent orders</h3>
          {orders.slice(0, 5).map((order) => (
            <div className="recent-order" key={order.order_id}>
              <div>
                <strong>{order.items?.map((item) => `${item.quantity}× ${item.dish_name}`).join(", ") || "Twiggy order"}</strong>
                <span>₹{order.total_amount} · {order.status.replaceAll("_", " ")}</span>
              </div>
              <button onClick={() => trackLive(order.order_id)} disabled={Boolean(trackingOrderId)}>
                {trackingOrderId === order.order_id ? "Tracking..." : "Track live"}
              </button>
            </div>
          ))}
          {trackingMessage && <p className="tracking-message">{trackingMessage}</p>}
        </div>
      )}
    </section>
  );
}

export default LiveCart;
