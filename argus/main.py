"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from argus.auth import require_api_key
from argus.config import settings
from argus.database import init_db
from argus.services.scheduler import start_scheduler, stop_scheduler
from argus.routers import dashboard, targets, scans, alerts, export

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("argus")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Argus starting up — initialising database...")
    init_db()
    start_scheduler()
    logger.info("Argus ready. Visit http://%s:%d", settings.APP_HOST, settings.APP_PORT)
    yield
    logger.info("Argus shutting down...")
    stop_scheduler()


app = FastAPI(
    title="Project Argus",
    description="Security monitoring dashboard for domains, IPs, and URLs.",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="static"), name="static")

# HTML dashboard routes (no prefix)
app.include_router(dashboard.router)

# JSON API routes (protected by ARGUS_API_KEY when configured)
api_deps = [Depends(require_api_key)]
app.include_router(targets.router, prefix="/api", dependencies=api_deps)
app.include_router(scans.router, prefix="/api", dependencies=api_deps)
app.include_router(alerts.router, prefix="/api", dependencies=api_deps)
app.include_router(export.router, prefix="/api", dependencies=api_deps)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "argus.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
    )
