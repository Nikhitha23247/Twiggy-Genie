# Twiggy Genie — food ordering with MCP

Twiggy Genie is a local-first reference implementation of a food commerce API, an authenticated Streamable HTTP MCP server, and a React chat agent backed by Gemini function calling.

## Included
- 120 restaurants, 3,000 dishes and 40 sample intents from the supplied dataset.
- FastAPI + SQLAlchemy + SQLite commerce API.
- Signup/login, hashed bearer tokens, per-user carts/orders and evaluation-token endpoint.
- Streamable HTTP MCP endpoint at `/mcp`.
- MCP tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `confirm_high_value_order`, `place_order`, `track_order`, `cancel_order`, `update_cart_item`, `get_order_history`.
- React + Vite Genie chat, live cart, recent-order history and SSE live order tracking.
- Per-user order-history MCP tool for preference memory (e.g. “my usual”).
- Server-side diet/allergen/budget/closed-restaurant checks and persisted confirmation IDs.
- Time-based order status progression when an order is tracked; a manual simulator endpoint is also available.

## Requirements
- Python 3.10+
- Node.js 18+
- A Gemini API key for AI chat (`GEMINI_API_KEY`).

## Windows PowerShell setup
From the extracted project directory:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY=your_key
# Startup automatically creates tables and seeds the supplied dataset when the DB is empty.
python -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd genie_frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. The frontend currently uses a local API base URL; configure `VITE_API_URL` at frontend build time if deploying the frontend separately; Docker Compose uses same-origin Nginx proxying.

## Get a test token (required contract)

```powershell
$body = @{ diet = 'veg'; allergens = @('peanuts'); city = 'Hyderabad'; budget = 500 } | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/eval/token -ContentType 'application/json' -Body $body
$result.token
```

The endpoint creates a fresh isolated user for every request and returns `{"token":"..."}`. Use it as `Authorization: Bearer <token>` for REST and MCP requests.

## Docker deployment

For a containerized demo (frontend on port 8080, API + MCP on port 8000):

```powershell
Copy-Item .env.example .env
# Edit .env and add GEMINI_API_KEY
 docker compose up --build -d
```

Open http://localhost:8080. The backend persists SQLite data in the `twiggy_data` volume and seeds the dataset automatically on first startup. For a public deployment, use a managed database, HTTPS, a secret manager, and set `CORS_ORIGINS` to the exact public frontend origin. No public URL is included because deployment requires your hosting account and credentials.

## MCP Inspector / Claude Desktop / Cursor

MCP URL: `http://127.0.0.1:8000/mcp`

Run `npx @modelcontextprotocol/inspector`, select **Streamable HTTP**, set the URL above, and add the HTTP header:

`Authorization: Bearer YOUR_TEST_TOKEN`

The server validates the bearer token on every tool call. It does not trust user IDs supplied as tool arguments. Restaurant descriptions are not passed to the model, so prompt-injection text in dataset descriptions is treated as untrusted data and excluded from tool results.

### Ordering safety protocol
1. `preview_order` returns a random, user-cart-bound confirmation ID with a five-minute expiry.
2. For totals above ₹2,000, call `confirm_high_value_order` only after the user's second explicit confirmation.
3. `place_order` accepts only the current, unexpired preview ID and requires the server-side high-value approval flag when applicable. A client boolean cannot bypass this check.
4. Any cart edit invalidates the preview and approval.

## Key API routes
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `POST /api/eval/token`
- `GET /api/restaurants`, `GET /api/restaurants/{id}/menu`
- `GET/DELETE /api/cart`, `POST /api/cart/items`, `PATCH/DELETE /api/cart/items/{id}`
- `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders/`, `GET /api/orders/{id}/track`
- `POST /api/orders/{id}/simulate-next-status`, `POST /api/orders/{id}/cancel`
- `POST /api/genie/chat`, `POST /api/genie/chat/stream` (server-sent events)
- `GET /api/orders/{order_id}/track/stream` (SSE status updates)
- `GET /docs`

## Delivery ETA
ETA is calculated as dish preparation time plus estimated travel time at 20 km/h, using user-provided latitude/longitude where available. If coordinates are absent, the service uses a documented city-centre reference point for supported dataset cities (Hyderabad, Bengaluru, Chennai, Mumbai, Pune and Delhi). This is an estimate, not a live traffic prediction. MCP search supports `max_eta_minutes`, `max_spice_level`, `max_price`, cuisine, rating and vegetarian filters.

## Evaluation
Run with backend + Gemini key active:

```powershell
python evaluations/evaluate.py --limit 25 --delay 2
```

Optional model pricing inputs (USD per million tokens):

```powershell
python evaluations/evaluate.py --limit 25 --input-price 0.10 --output-price 0.40
```

The script writes `evaluations/evaluation_report.json` and `evaluations/evaluation_results.csv`. **No evaluation scores are pre-filled or claimed in this repository**: run the script with your own API key and include the generated results in your submission README. Single-turn intent evaluation is not a substitute for manual multi-turn tests; see `TESTING.md`.

## Automated execution and verification

One-command Windows verification (installs dependencies, runs tests, builds the frontend, starts a temporary local backend on port 8001, and runs REST + MCP smoke tests):

```powershell
.\scripts\run_verification.ps1
```

To also call Gemini and run 25 sample intents (uses API quota):

```powershell
.\scripts\run_verification.ps1 -RunEvals
```

Set `GEMINI_INPUT_PRICE_PER_MILLION` and `GEMINI_OUTPUT_PRICE_PER_MILLION` in the environment to have the evaluator calculate cost using your provider's current model pricing. Without supplied prices, cost is explicitly reported as not computed.

Start the backend first. The following scripts use disposable evaluation users and may create test orders in your local database.

REST/API guardrail smoke test (auth, profile, isolation, search/menu, cart, invalid confirmation ID, checkout, tracking, cancellation, diet, allergen, budget and closed restaurant checks):

```powershell
python scripts/smoke_test.py --base-url http://127.0.0.1:8000
```

Authenticated MCP Streamable HTTP smoke test (tool discovery, menu, cart, preview, invalid-ID rejection, high-value second approval, placement, tracking, cancellation and order-history memory):

```powershell
python scripts/mcp_smoke_test.py --url http://127.0.0.1:8000/mcp --base-url http://127.0.0.1:8000
```

Run unit and contract tests:

```powershell
python -m pytest -q
```

Some integration tests are skipped when the MCP SDK or Gemini SDK is not installed. Install all dependencies from `requirements.txt` before the full suite. Live Gemini responses require a valid `GEMINI_API_KEY` and network access.

## Security / production notes
- Use HTTPS and a managed database in deployment; rotate tokens and secrets.
- Configure CORS to the deployed frontend origin only.
- Use Alembic for production schema migrations; the included SQLite migration is intentionally lightweight.
- The lifecycle simulator advances through status stages based on elapsed time when tracking is requested; the manual simulation route remains available for deterministic demos.
- Genie streams reply text and tool progress over SSE. The order tracking stream emits status changes to the React live-cart panel. Order-history preference memory is exposed to Genie through the authenticated `get_order_history` MCP tool.

### Checkout confirmation behavior

Genie stores the active preview confirmation ID per authenticated user. A clear
standalone confirmation is handled deterministically in backend code rather than
asking the LLM to choose a checkout tool. For orders up to ₹2,000, one explicit
confirmation calls `place_order` with the exact stored confirmation ID. Orders
above ₹2,000 require a first confirmation prompt and a separate second confirmation; only then does Genie call `confirm_high_value_order` followed by `place_order`. The pending preview is cleared only after a
successful placement; cart edits invalidate the pending preview so the user must
review a fresh preview.

## Deploy (one URL for web, API and MCP)
On Render: New > Blueprint, pick this repo, set `GEMINI_API_KEY`. The app is at `/`, MCP at `/mcp`. The free plan's SQLite data resets on restart; set `DATABASE_URL` for persistence.

## Budget, voice, Hinglish
Orders above ₹2,000 or above the profile budget need a second confirmation (`confirm_high_value_order` over MCP). Limits typed in chat ("under 300", "no peanuts") are enforced in code. The mic button takes voice input (Chrome/Edge) and reads the reply aloud; Hinglish such as "haan order kar do" is accepted.
#   T w i g g y - G e n i e  
 