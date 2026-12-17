from fastapi import APIRouter, Depends, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import schemas
from app.config import settings
from app.database import get_db
from app.security import AUTH_COOKIE, get_current_user
from app.services import auth as auth_service
from app.services.errors import ConflictError, UnauthorizedError, responses_for

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    status_code=201,
    response_model=schemas.UserResponse,
    responses=responses_for(ConflictError),
)
def register_user(user_register: schemas.UserRegister, db: Session = Depends(get_db)):
    return auth_service.register_user(db, user_register)


@router.post("/login", status_code=204, responses=responses_for(UnauthorizedError))
def login_user(
    response: Response,
    db: Session = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    """OAuth2 password flow: send `username` and `password` form-encoded (not JSON). Sets the JWT in
    an httpOnly cookie."""
    token = auth_service.login_user(db, form_data.username, form_data.password)
    response.set_cookie(
        AUTH_COOKIE,
        token,
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


@router.post("/logout", status_code=204)
def logout_user(response: Response):
    response.delete_cookie(
        AUTH_COOKIE, httponly=True, secure=settings.cookie_secure, samesite="lax"
    )


@router.get("/me", response_model=schemas.UserResponse, responses=responses_for(UnauthorizedError))
def read_me(current_user=Depends(get_current_user)):
    return current_user
