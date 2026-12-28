from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.routes import router, workflow


@asynccontextmanager
async def lifespan(_app):
    try:
        yield
    finally:
        workflow.close()


app = FastAPI(
    title="Shramii Voice AI Repair Assistant",
    description="Browser voice and text repair workflow with explicit live/mock integration status.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)
