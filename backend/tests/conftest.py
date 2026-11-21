# ruff: noqa: E402
"""Shared pytest fixtures.

Uses a temporary file-backed SQLite database so each test run is hermetic and
requires no external services. The file lives for the duration of the pytest
session and is cleaned up at exit.
"""

from __future__ import annotations

import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

# Ensure backend/app is importable regardless of CWD.
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models import (
    Property,
    PropertyManager,
    PropertyType,
    Role,
    RoleName,
    User,
)
from app.services.auth_service import ensure_default_roles

# Force testing environment.
settings.APP_ENV = "testing"
settings.DEBUG = False
settings.SECRET_KEY = "test-secret-key"
settings.AI_FALLBACK_ENABLED = False

_TEST_DB_PATH = Path(__file__).resolve().parent / "test_rentmate.db"
_TEST_DB_URL = f"sqlite+pysqlite:///{_TEST_DB_PATH}"

engine = create_engine(
    _TEST_DB_URL,
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)

# Route the app lifespan's role seeding to the test database too.
import app.main as _main_module

_main_module.SessionLocal = TestingSessionLocal


def override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def _setup_database() -> Generator:
    """Create the schema once and seed default roles for the whole session."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        ensure_default_roles(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    _TEST_DB_PATH.unlink(missing_ok=True)


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def _clean_tables() -> Generator:
    """Reset all tables between tests so each test is fully isolated.

    Rows are deleted in dependency order (children first), then default roles
    are re-seeded so fixtures that attach roles during setup always find them.
    """
    session = TestingSessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()
    finally:
        session.close()

    session = TestingSessionLocal()
    try:
        ensure_default_roles(session)
    finally:
        session.close()
    yield


@pytest.fixture()
def client() -> Generator:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def fresh_user(db: Session) -> User:
    """Create a user directly in the DB (bypasses the API) with the tenant role."""
    user = User(
        email="fresh.user@example.com",
        password_hash=hash_password("TestPass123!"),
        full_name="Fresh User",
        phone="+91-9876543210",
        is_verified=True,
    )
    role = db.scalar(select(Role).where(Role.name == RoleName.TENANT.value))
    if role is not None:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def owner_user(db: Session) -> User:
    """A user with the property_owner role."""
    user = User(
        email="owner@example.com",
        password_hash=hash_password("OwnerPass123!"),
        full_name="Property Owner",
        phone="+91-9876543211",
        is_verified=True,
    )
    role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_OWNER.value))
    if role is not None:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def manager_user(db: Session) -> User:
    """A user with the property_manager role."""
    user = User(
        email="manager@example.com",
        password_hash=hash_password("ManagerPass123!"),
        full_name="Property Manager",
        phone="+91-9876543212",
        is_verified=True,
    )
    role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_MANAGER.value))
    if role is not None:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def owner_with_property(db: Session, owner_user: User) -> tuple[User, Property]:
    """An owner who owns a property."""
    prop = Property(
        owner_id=owner_user.id,
        name="Green View PG",
        property_type=PropertyType.PG,
        city="Mumbai",
        state="Maharashtra",
        country="India",
        postal_code="400001",
    )
    db.add(prop)
    db.commit()
    db.refresh(prop)
    return owner_user, prop


@pytest.fixture()
def manager_with_property(
    db: Session, owner_user: User, manager_user: User
) -> tuple[User, Property]:
    """An owner who owns a property; a manager is assigned to it."""
    prop = Property(
        owner_id=owner_user.id,
        name="Sunrise Apartment",
        property_type=PropertyType.APARTMENT,
        city="Bangalore",
        state="Karnataka",
        country="India",
        postal_code="560001",
    )
    db.add(prop)
    db.commit()
    db.refresh(prop)
    db.add(PropertyManager(property_id=prop.id, user_id=manager_user.id))
    db.commit()
    return manager_user, prop


@pytest.fixture()
def other_owner_user(db: Session) -> User:
    """A different property owner (for cross-owner access tests)."""
    user = User(
        email="other.owner@example.com",
        password_hash=hash_password("OtherPass123!"),
        full_name="Other Owner",
        phone="+91-9876543213",
        is_verified=True,
    )
    role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_OWNER.value))
    if role is not None:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def other_owner_property(db: Session, other_owner_user: User) -> Property:
    """A property owned by a different owner."""
    prop = Property(
        owner_id=other_owner_user.id,
        name="Other Property",
        property_type=PropertyType.HOUSE,
        city="Delhi",
        state="Delhi",
        country="India",
        postal_code="110001",
    )
    db.add(prop)
    db.commit()
    db.refresh(prop)
    return prop
