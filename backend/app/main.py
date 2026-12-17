import logging

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.logging_config import setup_logging
from app.middleware import CsrfHeaderMiddleware, RequestContextMiddleware
from app.routers import auth, games, leagues, players, rosters
from app.services.errors import ServiceError

setup_logging(settings.log_level, settings.log_json)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Fantasy All-Time Draft",
    description="A fantasy football all-time draft game built with FastAPI. Made by Luis Mendez.",
    version="0.1.0",
)

app.add_middleware(CsrfHeaderMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Added last so it is outermost: request IDs cover CORS responses and every log line.
app.add_middleware(RequestContextMiddleware)


@app.exception_handler(ServiceError)
def service_error_handler(request: Request, exc: ServiceError):
    logger.info("%s: %s", type(exc).__name__, exc.detail, extra={"status_code": exc.status_code})
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(players.router)
api_v1.include_router(auth.router)
api_v1.include_router(leagues.router)
api_v1.include_router(rosters.router)
api_v1.include_router(games.router)
app.include_router(api_v1)


@app.get("/", tags=["Health"])
def root():
    return {"message": "Fantasy All-Time Draft is alive!"}


@app.get("/health", tags=["Health"], responses={503: {"description": "Database unreachable"}})
def health(db: Session = Depends(get_db)):
    """Liveness + readiness: returns 503 if the database is unreachable."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health check: database unreachable")
        return JSONResponse(status_code=503, content={"status": "unhealthy", "database": "down"})
    return {"status": "ok", "database": "up"}
