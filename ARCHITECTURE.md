# Twiggy Genie – System Architecture

## 1. Introduction

Twiggy Genie is an AI-powered food ordering application designed to simplify restaurant discovery and food ordering through natural language conversations.

The system combines Google Gemini AI, Model Context Protocol (MCP), a FastAPI backend, and a React frontend to provide an intelligent food-ordering experience.

Users can discover restaurants, explore dishes, specify dietary preferences, manage carts, preview orders, and place orders after confirmation.

## 2. Architecture Overview

The application follows a modular client-server architecture with an AI orchestration layer and MCP-based tool integration.

### High-Level Architecture Diagram

```mermaid
flowchart TD
    U[User] --> FE[React Frontend]
    FE --> API[FastAPI Backend]
    FE --> AI[Genie AI Assistant]

    AI --> GEM[Google Gemini API]
    GEM --> AI

    AI --> MCP[MCP Client]
    MCP --> TOOLS[MCP Tools]

    TOOLS --> API
    API --> DATA[Restaurant and Dish Data]
    API --> CART[Cart Management]
    API --> ORDER[Order Management]

    CART --> DATA
    ORDER --> DATA

    API --> AUTH[Authentication and Validation]
    AUTH --> API
```

### Architecture Layers

**1. Presentation Layer**
- Built using React.js and Vite.
- Provides the user interface.
- Displays restaurants, menus, conversations, carts, and order information.
- Communicates with the backend through API requests.

**2. AI Layer**
- Uses Google Gemini AI.
- Understands natural language requests.
- Identifies user preferences and ordering requirements.
- Helps select appropriate tools based on user requests.

**3. MCP Integration Layer**
- Implements Model Context Protocol integration.
- Exposes food-ordering operations as tools.
- Allows the AI assistant to interact with backend functionality through structured tool calls.

**4. Backend Layer**
- Built using Python and FastAPI.
- Handles API requests and business logic.
- Validates user inputs and ordering constraints.
- Manages restaurant, menu, cart, and order operations.

**5. Data Layer**
- Stores restaurant and dish catalogue information.
- Maintains cart and order information according to the backend implementation.
- Provides data for restaurant searches and food recommendations.

## 3. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React.js |
| Build Tool | Vite |
| Backend | Python |
| API Framework | FastAPI |
| AI Model | Google Gemini |
| AI Integration | Gemini API |
| Tool Protocol | Model Context Protocol (MCP) |
| Communication | HTTP / REST |
| Containerization | Docker |
| Deployment | Render |
| Version Control | GitHub |

## 4. Backend Architecture

The backend is implemented using FastAPI.

Main responsibilities include:

- Processing frontend requests.
- Handling AI assistant operations.
- Managing restaurant and dish information.
- Executing cart operations.
- Generating order previews.
- Validating order requirements.
- Processing confirmed orders.
- Handling order tracking and cancellation.
- Providing MCP tool functionality.

The main FastAPI application entry point is:

```text
Backend/main.py
```

The application is started using:

```bash
uvicorn Backend.main:app --host 0.0.0.0 --port 8000
```

## 5. AI and MCP Integration

### Google Gemini Integration

Google Gemini is used as the language-model component of Twiggy Genie.

Its responsibilities include:

- Understanding natural language food requests.
- Identifying restaurant and dish preferences.
- Interpreting dietary requirements.
- Supporting multi-step food-ordering conversations.
- Selecting appropriate backend tools when required.

The Gemini API key and model configuration are provided through environment variables.

### Model Context Protocol (MCP)

MCP provides a structured interface between the AI assistant and food-ordering functionality.

The MCP integration allows the assistant to invoke backend operations through defined tools.

The main operations include:

| Operation | Responsibility |
|---|---|
| Restaurant search | Discover suitable restaurants |
| Menu retrieval | Retrieve available dishes |
| Cart operations | Add and view cart items |
| Order preview | Display order details before placement |
| Order placement | Place confirmed orders |
| Order tracking | Retrieve order status |
| Order cancellation | Handle eligible cancellation requests |

The exact MCP tool names are maintained in the implementation for compatibility with the evaluation system.

### MCP Communication Flow

```mermaid
sequenceDiagram
    participant U as User
    participant G as Genie Assistant
    participant AI as Gemini
    participant M as MCP Server
    participant B as FastAPI Backend
    participant D as Data Layer

    U->>G: Send food request
    G->>AI: Interpret request
    AI-->>G: Determine required action
    G->>M: Invoke appropriate tool
    M->>B: Execute backend operation
    B->>D: Read or update data
    D-->>B: Return result
    B-->>M: Operation result
    M-->>G: Tool response
    G-->>U: Display response
```

## 6. Data Model

The application works with the following main logical entities.

### 6.1 User

Represents an application user.

| Attribute | Description |
|---|---|
| User ID | Unique user identifier |
| Name | User name |
| Email | User email |
| Preferences | Food and dietary preferences |
| Allergens | Restricted ingredients |
| City | User's delivery city |

### 6.2 Restaurant

Represents a restaurant available in the food catalogue.

| Attribute | Description |
|---|---|
| Restaurant ID | Unique restaurant identifier |
| Name | Restaurant name |
| Location | Restaurant location |
| Rating | Restaurant rating |
| Availability | Restaurant availability |

### 6.3 Dish

Represents an individual food item.

| Attribute | Description |
|---|---|
| Dish ID | Unique dish identifier |
| Restaurant ID | Associated restaurant |
| Name | Dish name |
| Price | Dish price |
| Veg Type | Vegetarian classification |
| Allergens | Associated allergens |
| Availability | Dish availability |
| Dietary Information | Dietary suitability |

### 6.4 Cart

Represents the user's selected food items.

| Attribute | Description |
|---|---|
| Cart ID | Unique cart identifier |
| User ID | Associated user |
| Items | Selected dishes |
| Quantity | Quantity of each dish |
| Total | Calculated cart total |

### 6.5 Order

Represents a food-ordering transaction.

| Attribute | Description |
|---|---|
| Order ID | Unique order identifier |
| User ID | Associated user |
| Items | Ordered dishes |
| Total Amount | Final order amount |
| Status | Current order status |
| Confirmation | Order confirmation state |

### Logical Data Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ CART : owns
    USER ||--o{ ORDER : places
    RESTAURANT ||--o{ DISH : offers
    CART ||--o{ CART_ITEM : contains
    DISH ||--o{ CART_ITEM : selected
    ORDER ||--o{ ORDER_ITEM : contains
    DISH ||--o{ ORDER_ITEM : ordered

    USER {
        string user_id
        string name
        string email
        string city
    }

    RESTAURANT {
        string restaurant_id
        string name
        string location
    }

    DISH {
        string dish_id
        string restaurant_id
        string name
        float price
    }

    CART {
        string cart_id
        string user_id
        float total
    }

    ORDER {
        string order_id
        string user_id
        float total_amount
        string status
    }
```

*Note: This is a logical representation of the application's data entities and relationships, not a claim that all entities are implemented as relational database tables. Actual persistence and field names depend on the implementation.*

## 7. Order Processing Workflow

Twiggy Genie follows a confirmation-based order-processing workflow.

1. The user submits a food request.
2. The AI assistant interprets the request.
3. Suitable restaurants and dishes are retrieved.
4. Dietary and allergen restrictions are checked.
5. The selected dishes are added to the cart.
6. The cart total is validated against the user's budget.
7. An order preview is generated.
8. The user reviews the order details.
9. Explicit user confirmation is required before order placement.
10. The backend processes the confirmed order and returns the result.

### Order Workflow Diagram

```mermaid
flowchart TD
    A[User Food Request] --> B[AI Intent Understanding]
    B --> C[Restaurant and Dish Search]
    C --> D[Dietary and Allergen Validation]
    D --> E{Suitable Dishes Found?}
    E -->|No| F[Suggest Alternatives]
    E -->|Yes| G[Add to Cart]
    G --> H[Calculate Total]
    H --> I{Within Budget?}
    I -->|No| F
    I -->|Yes| J[Generate Order Preview]
    J --> K{User Confirms?}
    K -->|No| L[Do Not Place Order]
    K -->|Yes| M[Place Order]
    M --> N[Return Order Details]
```

## 8. API Architecture

FastAPI exposes backend functionality through HTTP endpoints.

The API layer handles:

- User and application requests.
- Restaurant and menu operations.
- Cart management.
- Order processing.
- Evaluation-related requests.
- MCP communication.

### Important Endpoint

Evaluation token endpoint:

```http
POST /api/eval/token
```

MCP communication endpoint:

```text
/mcp
```

The exact API routes and request/response schemas are defined by the backend implementation.

Interactive API documentation is available through FastAPI Swagger UI:

```text
/docs
```

## 9. Security and Validation

The application incorporates several safeguards.

**Environment Variable Security**
- Sensitive API keys are stored in environment variables.
- Production secrets are configured through the deployment platform.
- `.env` files are excluded from version control.

**Authentication**
- Protected operations use the authentication mechanisms implemented by the backend.
- MCP requests use bearer-token authentication where configured.

**Ordering Validation**
- Dietary requirements are checked.
- Allergen restrictions are considered.
- Budget limits are validated.
- Order details are previewed before placement.
- Explicit confirmation is required before placing an order.

## 10. Deployment Architecture

The backend is containerized using Docker and deployed through Render.

### Deployment Flow

```mermaid
flowchart TD
    A[Developer] --> B[GitHub Repository]
    B --> C[Render]
    C --> D[Docker Build]
    D --> E[FastAPI Application]
    E --> F[Public Backend URL]
    F --> G[Frontend API Requests]
    G --> H[User Interface]
```

### Deployment Configuration

| Component | Configuration |
|---|---|
| Source Code | GitHub |
| Branch | main |
| Containerization | Docker |
| Hosting Platform | Render |
| Backend Entry Point | Backend.main:app |
| Environment Variables | Render Environment Settings |
| API Documentation | FastAPI /docs |

The deployed application is accessible through the configured Render service URL.

## 11. Design Decisions and Trade-offs

### FastAPI for Backend Development

**Decision:** Use FastAPI for backend services.

**Reason:**
- Supports asynchronous request handling.
- Provides automatic API documentation.
- Supports structured request validation.
- Integrates with Python-based AI libraries.

**Trade-off:** Requires careful dependency and environment management.

### Gemini for Natural Language Understanding

**Decision:** Use Google Gemini as the AI model.

**Reason:**
- Supports natural language understanding.
- Helps interpret complex food requests.
- Supports tool-based interactions.

**Trade-off:** AI responses depend on API availability, latency, and model behavior.

### MCP for Tool Integration

**Decision:** Use MCP to expose food-ordering operations.

**Reason:**
- Provides a structured tool interface.
- Separates AI reasoning from backend operations.
- Makes backend functionality accessible through standardized tools.

**Trade-off:** Requires additional tool schemas, validation, and error handling.

### Docker for Deployment

**Decision:** Containerize the backend.

**Reason:**
- Provides consistent runtime configuration.
- Simplifies dependency installation.
- Makes deployment more reproducible.

**Trade-off:** Docker configuration and image size require maintenance.

### File-Based Catalogue Data

**Decision:** Use the provided structured catalogue data where applicable.

**Reason:**
- Simple to inspect and maintain.
- Suitable for a fixed restaurant and dish catalogue.
- Reduces initial infrastructure requirements.

**Trade-off:** File-based storage has limitations for concurrent writes, scaling, and transactional operations compared with a production database.

## 12. Limitations and Future Enhancements

Potential future improvements include:

- Integration with a production-grade database.
- Improved concurrent cart and order management.
- More comprehensive automated testing.
- Enhanced conversation memory.
- Improved recommendation personalization.
- Real-time order notifications.
- More robust monitoring and logging.
- Improved production authentication and authorization.

## 13. Conclusion

Twiggy Genie demonstrates how generative AI and MCP can be integrated with a food-ordering application to create an intelligent conversational experience.

The modular architecture separates frontend presentation, AI interaction, MCP tool execution, backend business logic, and data management.

The application focuses on reliable food discovery and safer ordering through dietary validation, allergen checks, budget restrictions, and explicit order confirmation.

---

**Project Name:** Twiggy Genie  
**Backend:** FastAPI  
**Frontend:** React.js and Vite  
**AI Model:** Google Gemini  
**Integration Protocol:** Model Context Protocol (MCP)  
**Deployment:** Docker and Render  
**Repository:** https://github.com/Nikhitha23247/twiggy-genie-project
