from decimal import Decimal

from app.config import Settings
from app.main import create_app, lifespan


class FakeContainer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


def make_settings() -> Settings:
    return Settings(
        app_name="Loans",
        kafka_bootstrap_servers="kafka:19092",
        kafka_applications_topic="applications",
        database_url="postgresql+asyncpg://test:test@postgres/test",
        redis_url="redis://redis:6379/1",
        cache_ttl_seconds=120,
        auto_approve_max_amount=Decimal("5000"),
    )


def test_create_app_uses_settings_title_and_registers_routes(monkeypatch) -> None:
    monkeypatch.setattr("app.main.load_settings", make_settings)

    app = create_app()

    assert app.title == "Loans"
    paths = {route.path for route in app.routes}
    assert "/application" in paths
    assert "/application/{applicant_id}" in paths


async def test_lifespan_starts_and_stops_container(monkeypatch) -> None:
    monkeypatch.setattr("app.main.load_settings", make_settings)
    monkeypatch.setattr("app.main.ApplicationContainer", FakeContainer)
    app = create_app()

    async with lifespan(app):
        container = app.state.container
        assert container.started

    assert container.stopped
