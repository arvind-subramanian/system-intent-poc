from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.db as db_module
from app.domain.models import Base, IntentEntity, PromptArtifact
from app.main import app
from app.prompting.baseline_diff import diff_baselines
from app.prompting.fingerprints import entity_fingerprint
from app.prompting.freshness import FRESHNESS_CURRENT, FRESHNESS_STALE, compute_freshness
from app.repositories import baselines as baseline_repo
from app.repositories import intent as intent_repo
from app.services.baseline_service import ensure_baseline_seeded

SCENARIO_1_TEXT = (
    "We are onboarding enterprise customers whose documents can contain up to 100 pages."
)


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("DATABASE_PATH", str(data_dir / "system_intent.db"))
    monkeypatch.setenv("INTERPRETATION_MODE", "fixture")

    engine = create_engine(
        f"sqlite:///{data_dir / 'system_intent.db'}",
        connect_args={"check_same_thread": False},
    )
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    monkeypatch.setattr(db_module, "engine", engine)
    monkeypatch.setattr(db_module, "SessionLocal", SessionLocal)

    def override_get_session():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[db_module.get_session] = override_get_session

    with SessionLocal() as session:
        ensure_baseline_seeded(session)

    with TestClient(app) as test_client:
        yield test_client, SessionLocal

    app.dependency_overrides.clear()


def test_diff_docsize_after_accept(client):
    test_client, SessionLocal = client
    before = test_client.post(
        "/api/prompts/build",
        json={
            "scope_type": "SYSTEM_ELEMENT",
            "scope_entity_key": "SE-PIPELINE-01",
            "prompt_mode": "CURRENT_STATE",
        },
    )
    assert before.status_code == 200, before.text
    body = before.json()
    assert body["freshness"] == FRESHNESS_CURRENT
    assert "SE-PIPELINE-01" in body["content"]
    assert "A-DOCSIZE-01" in body["content"] or "R-LATENCY-01" in body["content"]
    prompt_key = body["prompt_key"]

    submit = test_client.post("/api/inputs/text", json={"text": SCENARIO_1_TEXT})
    assert submit.status_code == 200, submit.text
    proposal_id = submit.json()["proposal"]["id"]
    decide = test_client.post(
        f"/api/proposals/{proposal_id}/decision",
        json={"decision": "ACCEPT"},
    )
    assert decide.status_code == 200, decide.text

    with SessionLocal() as session:
        current = baseline_repo.get_current_baseline(session)
        assert current is not None
        assert current.parent_baseline_id is not None
        parent = baseline_repo.get_baseline_by_id(session, current.parent_baseline_id)
        assert parent is not None
        delta = diff_baselines(session, parent, current)
        modified = {c.entity_key for c in delta.entity_changes if c.change == "MODIFIED"}
        assert "A-DOCSIZE-01" in modified

        artifact = session.scalar(
            select(PromptArtifact).where(PromptArtifact.prompt_key == prompt_key)
        )
        assert artifact is not None
        assert compute_freshness(session, artifact) == FRESHNESS_STALE

    stale = test_client.get(f"/api/prompts/{prompt_key}")
    assert stale.status_code == 200
    assert stale.json()["freshness"] == FRESHNESS_STALE

    delta_prompt = test_client.post(
        "/api/prompts/build",
        json={
            "scope_type": "SYSTEM_ELEMENT",
            "scope_entity_key": "SE-PIPELINE-01",
            "prompt_mode": "DELTA_UPDATE",
        },
    )
    assert delta_prompt.status_code == 200, delta_prompt.text
    delta_body = delta_prompt.json()
    assert delta_body["freshness"] == FRESHNESS_CURRENT
    assert "Baseline Delta" in delta_body["content"]
    assert "A-DOCSIZE-01" in delta_body["content"]
    assert "10" in delta_body["content"] and "100" in delta_body["content"]


def test_render_is_deterministic(client):
    test_client, _SessionLocal = client
    first = test_client.post(
        "/api/prompts/build",
        json={"scope_type": "SYSTEM", "prompt_mode": "CURRENT_STATE"},
    )
    second = test_client.post(
        "/api/prompts/build",
        json={"scope_type": "SYSTEM", "prompt_mode": "CURRENT_STATE"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["content_hash"] == second.json()["content_hash"]
    assert first.json()["content"] == second.json()["content"]


def test_delta_without_parent_fails_on_seed(client):
    test_client, _SessionLocal = client
    response = test_client.post(
        "/api/prompts/build",
        json={"scope_type": "SYSTEM", "prompt_mode": "DELTA_UPDATE"},
    )
    assert response.status_code == 400


def test_prompt_build_does_not_mutate_intent(client):
    test_client, SessionLocal = client
    with SessionLocal() as session:
        baseline = baseline_repo.get_current_baseline(session)
        assert baseline is not None
        before_fp = {
            e.entity_key: entity_fingerprint(e)
            for e in intent_repo.list_entities_for_baseline(session, baseline.id)
        }
    response = test_client.post(
        "/api/prompts/build",
        json={
            "scope_type": "SYSTEM_ELEMENT",
            "scope_entity_key": "SE-PIPELINE-01",
            "prompt_mode": "CURRENT_STATE",
            "task_text": "Handle larger documents",
        },
    )
    assert response.status_code == 200
    with SessionLocal() as session:
        baseline = baseline_repo.get_current_baseline(session)
        assert baseline is not None
        after = intent_repo.list_entities_for_baseline(session, baseline.id)
        after_fp = {e.entity_key: entity_fingerprint(e) for e in after}
        assert before_fp == after_fp


def test_list_prompts(client):
    test_client, _SessionLocal = client
    test_client.post(
        "/api/prompts/build",
        json={"scope_type": "SYSTEM", "prompt_mode": "CURRENT_STATE"},
    )
    listed = test_client.get("/api/prompts?scope_type=SYSTEM")
    assert listed.status_code == 200
    assert len(listed.json()) >= 1
