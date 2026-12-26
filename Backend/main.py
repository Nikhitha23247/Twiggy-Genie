
from contextlib import asynccontextmanager
import os

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from Backend.routers.cart import router as cart_router
from Backend.routers.restaurants import router as restaurant_router
from Backend.routers.auth import router as auth_router
from Backend.routers.orders import router as orders_router
from Backend.genie import router as genie_router

from Backend.mcp_server import mcp
from Backend.database import create_tables, SessionLocal
from Backend.models import Restaurant
from Backend.seed_data import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    db = SessionLocal()
    try:
        has_seed_data = db.query(Restaurant).first() is not None
    finally:
        db.close()
    if not has_seed_data:
        seed_database()
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    lifespan=lifespan,
)


allowed_origins = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:8080"
).split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# REST API routers
app.include_router(restaurant_router)
app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(genie_router)




DIST = Path(__file__).resolve().parents[1] / "genie_frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/")
def home():
    if DIST.exists():
        return FileResponse(DIST / "index.html")
    from Backend.database import SessionLocal
    from Backend.models import Restaurant

    db = SessionLocal()

    try:
        restaurants = db.query(Restaurant).all()

        return {
            "message": "Welcome to Twiggy Genie",
            "total_restaurants": len(restaurants),
            "restaurants": [
                {
                    "id": r.id,
                    "name": r.name,
                    "city": r.city,
                    "cuisine": r.cuisine,
                    "rating": r.rating,
                }
                for r in restaurants
            ],
        }

    finally:
        db.close()


# MCP endpoint at /mcp. Mounted last so it never shadows the routes above.
app.mount("/", mcp.streamable_http_app())
