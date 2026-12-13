from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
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


@router.post(
    "/login", response_model=schemas.TokenResponse, responses=responses_for(UnauthorizedError)
)
def login_user(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password flow: send `username` and `password` form-encoded (not JSON). Returns a JWT
    bearer token."""
    token = auth_service.login_user(db, form_data.username, form_data.password)
    return {"access_token": token, "token_type": "bearer"}
