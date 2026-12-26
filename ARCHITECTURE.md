# Architecture

```text
React (Vite)
  ├── REST: signup/login, profile, live cart, order list
  ├── SSE: order status stream -> live cart and Genie chat messages
  └── /api/genie/chat/stream
        └── Gemini function calling
              └── MCP Streamable HTTP client
                    └── FastMCP at /mcp
                          └── shared commerce services / SQLAlchemy
                                └── SQLite (users, tokens, restaurants, dishes, carts, orders, pending previews)
```

## Trust boundaries
- The authenticated identity comes only from the bearer token. Tool arguments cannot select another user.
- Token hashes, not raw tokens, are stored in the database.
- Passwords are PBKDF2-HMAC-SHA256 hashed with a per-password random salt; legacy bcrypt hashes are verified if the optional legacy dependency is installed.
- Cart and order queries are scoped by authenticated user ID.
- Diet/allergen validation is performed in backend code when adding, previewing and placing orders; MCP menus/search omit unsafe dishes.
- Cart total is checked against the user's configured budget on add/update and again at preview/place.
- Closed restaurants are rejected by cart and order operations.
- Restaurant descriptions are omitted from MCP outputs. Dataset text is untrusted data, never agent instructions.

## Order confirmation state machine
- Preview writes a random confirmation ID and expiry to the user's cart and stores the ID per authenticated Genie session.
- Cart edits clear the preview and any second-stage approval.
- Orders up to ₹2,000 require one explicit user confirmation.
- Orders above ₹2,000 require two distinct explicit confirmations. Only after the second confirmation does Genie call `confirm_high_value_order`, followed by `place_order` with the same ID.
- `place_order` revalidates cart constraints, checks preview ID/expiry, and checks persisted approval for high-value orders. It does not trust a client boolean.

## ETA, lifecycle and tracking
- ETA = eligible dish preparation time + estimated travel time based on haversine distance and a 20 km/h baseline. User coordinates take precedence; city-centre coordinates are used only as a disclosed fallback.
- Order lifecycle advances based on elapsed time when tracked, and can also be advanced manually for deterministic demonstrations.
- Authenticated SSE tracking emits status changes to the live cart and the Genie conversation.

## Preference memory
- `get_order_history` returns only the authenticated user's recent orders and is available to Genie for requests such as “my usual”.
- The agent receives order/dish facts from the tool rather than relying on invented memory.

## Limitations stated honestly
- No live traffic provider; ETA is an estimate.
- Gemini and MCP integration require installed SDKs, a valid Gemini key, network access and a running backend.
- The 25-intent evaluation must be run before reporting measured scores; model pricing must be supplied for cost calculation.
- Public GitHub creation, production hosting, HTTPS and third-party MCP-client configuration require the project owner's accounts.

## Ask versus act, and why the confirmation id lives in code
Genie acts when the food wanted is identifiable and asks one question when it is not (vague requests, or "make it two" with nothing to refer to). The confirmation id is stored server-side, expires, and is cleared by any cart change, so no prompt or injected text can place an unreviewed order.
