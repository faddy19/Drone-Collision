"""Pytest configuration and fixtures."""

import pytest
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db import get_db
from app.core.security import get_password_hash, create_access_token
from app.models.user import User, Organization, Membership, RoleType
from app.models.project import Project


# Use in-memory SQLite for tests
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    """Create a fresh database for each test."""
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db):
    """Create a test client with database session override."""

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db) -> User:
    """Create a test user."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        hashed_password=get_password_hash("testpassword"),
        full_name="Test User",
        is_active=True,
        privacy_consent_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_org(db, test_user) -> Organization:
    """Create a test organization."""
    org = Organization(
        id=uuid4(),
        name="Test Organization",
        slug="test-org",
        owner_id=test_user.id,
    )
    db.add(org)

    # Add user as owner
    membership = Membership(
        id=uuid4(),
        user_id=test_user.id,
        organization_id=org.id,
        role=RoleType.OWNER,
    )
    db.add(membership)
    db.commit()
    db.refresh(org)
    return org


@pytest.fixture
def test_project(db, test_org) -> Project:
    """Create a test project."""
    project = Project(
        id=uuid4(),
        organization_id=test_org.id,
        name="Test Project",
        slug="test-project",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@pytest.fixture
def auth_headers(test_user) -> dict:
    """Create authentication headers for test user."""
    token = create_access_token(subject=test_user.id)
    return {"Authorization": f"Bearer {token}"}
