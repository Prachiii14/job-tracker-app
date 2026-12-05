"""FastAPI application entry point."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .database import Base, engine
from .routers import admin, ai, applications, auth, data, details, feedback, stats


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)  # simple setup; use Alembic for real migrations
    yield


app = FastAPI(title="Job Application Tracker", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,  # we use bearer tokens, not cookies
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(applications.router)
app.include_router(data.router)
app.include_router(details.router)
app.include_router(stats.router)
app.include_router(ai.router)
app.include_router(admin.router)
app.include_router(feedback.router)


@app.get("/health")
def health():
    return {"status": "ok"}