from sqlalchemy.orm import Session

from app import models, schemas
from app.security import create_token, hash_password, verify_password
from app.services.errors import ConflictError, UnauthorizedError


def register_user(db: Session, data: schemas.UserRegister) -> models.User:
    if db.query(models.User).filter(models.User.email == data.email).first() is not None:
        raise ConflictError("Email already exists.")
    if db.query(models.User).filter(models.User.username == data.username).first() is not None:
        raise ConflictError("Username already exists.")

    user = models.User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login_user(db: Session, username: str, password: str) -> str:
    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise UnauthorizedError("User not found")
    if not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Wrong Password")
    return create_token({"sub": str(user.id)})
