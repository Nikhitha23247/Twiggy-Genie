# Twiggy Genie 🍔
### AI-Powered Food Ordering Assistant using Gemini AI and MCP

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering assistant that allows users to discover restaurants, explore menus, manage shopping carts, and place food orders using natural language conversations.

The application integrates Google's Gemini AI with Model Context Protocol (MCP) tools and a FastAPI backend to provide intelligent restaurant recommendations and reliable food ordering workflows.

The system supports dietary preferences, allergen restrictions, budget validation, cart management, order previews, and confirmation-based ordering.

## 2. Key Features

- **AI Food Assistant:** Natural language food discovery and ordering using Gemini AI.
- **Restaurant Discovery:** Search and explore restaurants.
- **Menu Browsing:** View available dishes and menu information.
- **Dietary Preferences:** Support for vegetarian, Jain, and other dietary requirements.
- **Allergen Protection:** Check dietary restrictions and prevent unsuitable orders.
- **Cart Management:** Add, view, and manage cart items.
- **Order Preview:** Review order details and totals before placing orders.
- **Order Confirmation:** Confirmation safeguards before order placement.
- **Budget Validation:** Enforce order budget restrictions.
- **Order Tracking:** Track order status.
- **Order Cancellation:** Cancel eligible orders.
- **MCP Integration:** Expose food-ordering operations through MCP tools.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js |
| Frontend Build Tool | Vite |
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Integration | Gemini Tool Calling |
| Tool Integration | Model Context Protocol (MCP) |
| API Communication | REST API |
| Deployment | Render |
| Version Control | Git and GitHub |

## 4. Project Architecture

The application follows a modular architecture.

- React frontend handles the user interface and Genie chat.
- FastAPI handles authentication and food-ordering operations.
- Gemini AI interprets user requests and determines appropriate actions.
- MCP connects the AI assistant with backend food-ordering tools.
- Restaurant, dish, cart, and order data are managed by the backend.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the architecture diagram, data model, and design decisions.

## 5. Project Structure

```text
twiggy-genie-project/
│
├── Backend/
│   ├── main.py
│   ├── genie.py
│   ├── mcp_server.py
│   ├── routers/
│   └── data/
│       └── twiggy_genie_v1/
│
├── genie_frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── index.html
│
├── evaluations/
│   └── evaluate.py
│
├── tests/
│
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .env.example
├── README.md
└── ARCHITECTURE.md
```

## 6. Local Setup Instructions

### Prerequisites

- Python 3.10 or later
- Node.js and npm
- Git
- Google Gemini API key

### Step 1: Clone the repository

```bash
git clone https://github.com/Nikhitha23247/twiggy-genie-project.git

cd twiggy-genie-project
```

### Step 2: Create a Python virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install backend dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

Add the required Gemini API key and configuration values.

### Step 5: Start the backend

```bash
uvicorn Backend.main:app --reload
```

The backend should be accessible at:

```text
http://127.0.0.1:8000
```

FastAPI documentation:

```text
http://127.0.0.1:8000/docs
```

### Step 6: Start the frontend

Open another terminal:

```bash
cd genie_frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

The Vite frontend is typically accessible at:

```text
http://localhost:5173
```

## 7. Environment Variables

Create a `.env` file using the following template.

### .env.example

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_configured_gemini_model
MCP_URL=http://127.0.0.1:8000/mcp
```

Additional environment variables required by your configuration should also be documented here.

**Security:** Never commit actual API keys, passwords, access tokens, or production secrets to GitHub.

## 8. MCP Integration

Twiggy Genie integrates with the Model Context Protocol (MCP) to expose food-ordering operations to AI assistants.

### MCP Endpoint

```text
/mcp
```

The MCP server uses Streamable HTTP communication with bearer-token authentication.

### Required MCP Tools

The project supports the following required tool names:

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search restaurants |
| `get_menu` | Retrieve restaurant menus |
| `add_to_cart` | Add dishes to the cart |
| `view_cart` | View cart contents |
| `preview_order` | Preview order details |
| `place_order` | Place confirmed orders |
| `track_order` | Track order status |
| `cancel_order` | Cancel eligible orders |

The required tool names and MCP endpoint are preserved for compatibility with the evaluation system.

## 9. Evaluation API

The evaluation token endpoint is:

```http
POST /api/eval/token
```

This endpoint is used to obtain an evaluation token using the required profile information.

The evaluation profile supports user preferences such as:

- Dietary preferences
- Allergens
- City
- Budget

Refer to the API implementation for the exact request schema.

## 10. Test Logins

Authentication is handled through the application's registration and login functionality.

**Demo credentials:**

- Username/Email: [Insert verified demo account]
- Password: [Insert verified demo password]

Do not publish real personal account credentials.

If no demo account is configured, use the registration flow to create a test account.

## 11. Feature Status

| Feature | Status |
|---|---|
| FastAPI backend | Implemented |
| Restaurant discovery | Implemented |
| Menu retrieval | Implemented |
| Cart management | Implemented |
| Order preview | Implemented |
| Order confirmation safeguards | Implemented |
| MCP server integration | Implemented |
| Required MCP tools | Implemented |
| Gemini AI integration | Implemented |
| React frontend | Implemented |
| Dietary restrictions | Implemented |
| Allergen validation | Implemented |
| Budget validation | Implemented |
| Order tracking | Implemented |
| Automated evaluation | Requires final verification |
| Complete end-to-end evaluation | Requires final verification |

Feature status should be updated if any functionality changes.

## 12. Testing and Evaluation

The project includes automated evaluation scripts and test cases.

Run the evaluation script using:

```powershell
python .\evaluations\evaluate.py --limit 40 --delay 5
```

To evaluate an individual intent:

```powershell
python .\evaluations\evaluate.py --intent-id 1 --delay 5
```

The evaluation covers important ordering requirements, including:

- No order without confirmation.
- Dietary preference compliance.
- Allergen restrictions.
- Budget restrictions.
- Appropriate restaurant and dish recommendations.

Evaluation results should be recorded using the actual output generated by the latest test run.

## 13. Deployment

The backend is deployed using Render.

Deployment configuration:

- Source: GitHub repository
- Runtime: Docker
- Branch: main
- Environment variables: Configured through Render
- Application entry point: `Backend.main:app`

The live deployment URL:

[INSERT YOUR RENDER LIVE URL]

API documentation:

[INSERT YOUR LIVE URL]/docs

## 14. AI Usage Log

Google Gemini AI is integrated into Twiggy Genie to understand natural language food requests and assist with restaurant discovery and ordering.

AI-assisted development was used for:

- Understanding and implementing Gemini API integration.
- Designing natural language food-ordering workflows.
- Integrating MCP tools with the AI assistant.
- Debugging and improving backend functionality.
- Testing dietary restrictions and order-confirmation safeguards.
- Improving error handling and user interactions.

The application logic, backend integration, frontend implementation, and project testing were developed and reviewed as part of the project implementation.

## 15. Security Considerations

- API keys are stored in environment variables.
- Authentication is required for protected operations.
- MCP communication uses bearer-token authentication.
- User-specific cart and order operations are protected.
- Allergen and dietary restrictions are checked during ordering.
- Orders require appropriate confirmation before placement.

## 16. Future Improvements

- Improve multi-turn conversational context.
- Expand automated evaluation coverage.
- Improve recommendation accuracy.
- Add enhanced order-status notifications.
- Improve handling of ambiguous food requests.

## 17. Repository

GitHub: https://github.com/Nikhitha23247/twiggy-genie-project

---

**Project:** Twiggy Genie  
**Category:** AI / Food Technology / Agentic Applications  
**Backend:** FastAPI  
**AI:** Google Gemini  
**Protocol:** Model Context Protocol (MCP)
