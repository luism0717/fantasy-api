from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import auth, leagues, players, rosters
from app.services.errors import ServiceError

app = FastAPI(
    title="Fantasy Sports API",
    description="A fantasy sports app build with FastAPI. Made by Luis Mendez.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ServiceError)
def service_error_handler(request: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# That request → route → function → response
app.include_router(players.router)
app.include_router(auth.router)
app.include_router(leagues.router)
app.include_router(rosters.router)


@app.get("/", tags=["Health"])
def root():
    return {"message": "Fantasy API is alive!"}
