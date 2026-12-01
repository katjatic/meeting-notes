from collections.abc import Callable, Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers the ORM models on Base.metadata)
from app.database import Base, create_database_engine, get_db
from app.dependencies import get_today
from app.main import app
from app.services.llm import get_llm_providers
from app.services.provider_health import ProviderHealth, get_provider_health
from tests.fakes import FakeClock, FakeProvider
from tests.helpers import working_provider

# Tuesday. Notes without a date are counted from here, so the tests do not depend on the day.
FIXED_TODAY = date(2026, 12, 1)


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    # StaticPool keeps one in-memory database shared across the threads that
    # FastAPI uses for sync endpoints; the default pool would give each thread an empty one.
    engine = create_database_engine(
        ":memory:", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False)
    engine.dispose()


@pytest.fixture
def llm_providers() -> list[FakeProvider]:
    """The providers the app will use, in priority order. Replaced via configure_llm."""
    return [working_provider("groq", items=[]), working_provider("google", items=[])]


@pytest.fixture
def configure_llm(llm_providers: list[FakeProvider]) -> Callable[..., None]:
    def configure(*providers: FakeProvider) -> None:
        llm_providers[:] = providers

    return configure


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def provider_health(clock: FakeClock) -> ProviderHealth:
    """Fresh for every test: a cooldown must never leak from one test into the next."""
    return ProviderHealth(clock=clock)


@pytest.fixture
def client(
    session_factory: sessionmaker[Session],
    llm_providers: list[FakeProvider],
    provider_health: ProviderHealth,
) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_providers] = lambda: llm_providers
    app.dependency_overrides[get_provider_health] = lambda: provider_health
    app.dependency_overrides[get_today] = lambda: FIXED_TODAY
    yield TestClient(app)
    app.dependency_overrides.clear()
