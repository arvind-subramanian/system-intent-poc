from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.db as db_module
from app.domain.models import Base
from app.main import app
from app.seed.baseline import SEED_ENTITIES, SEED_RELATIONS


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "api.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    monkeypatch.setattr(db_module, "engine", engine)
    monkeypatch.setattr(db_module, "SessionLocal", SessionLocal)

    def override_get_session():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[db_module.get_session] = override_get_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_healthz(client: TestClient):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_baseline(client: TestClient):
    response = client.get("/api/intent/baseline")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "v1"
    assert body["status"] == "CURRENT"


def test_graph(client: TestClient):
    response = client.get("/api/intent/graph")
    assert response.status_code == 200
    body = response.json()

    assert body["baseline"]["version"] == "v1"
    assert len(body["entities"]) == len(SEED_ENTITIES)
    assert len(body["relations"]) == len(SEED_RELATIONS)

    entity_keys = {e["entity_key"] for e in body["entities"]}
    assert entity_keys == {e.entity_key for e in SEED_ENTITIES}

    relation = next(
        r
        for r in body["relations"]
        if r["source_entity_key"] == "R-LATENCY-01"
        and r["relation_type"] == "depends_on"
        and r["target_entity_key"] == "A-DOCSIZE-01"
    )
    assert relation["relation_key"] == "R-LATENCY-01__depends_on__A-DOCSIZE-01"


def test_entity_detail(client: TestClient):
    response = client.get("/api/intent/entities/A-DOCSIZE-01")
    assert response.status_code == 200
    body = response.json()

    assert body["entity"]["entity_key"] == "A-DOCSIZE-01"
    assert body["entity"]["entity_type"] == "Assumption"
    assert body["entity"]["attributes"]["max_pages"] == 10
    assert len(body["relations"]) >= 1

    incident_types = {r["relation_type"] for r in body["relations"]}
    assert "depends_on" in incident_types
    assert "valid_under" in incident_types


def test_entity_not_found(client: TestClient):
    response = client.get("/api/intent/entities/DOES-NOT-EXIST")
    assert response.status_code == 404
