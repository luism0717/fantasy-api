import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app

if not settings.test_database_url:
    raise RuntimeError("TEST_DATABASE_URL must be set to run the tests")

engine = create_engine(settings.test_database_url)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_headers(client):
    """Auth headers for a freshly registered admin user."""
    client.post(
        "/api/v1/auth/register",
        json={"username": "admin", "email": "admin@test.com", "password": "test1234"},
    )
    from app import models

    db = TestingSessionLocal()
    try:
        db.query(models.User).filter(models.User.username == "admin").update({"is_admin": True})
        db.commit()
    finally:
        db.close()
    login = client.post("/api/v1/auth/login", data={"username": "admin", "password": "test1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
