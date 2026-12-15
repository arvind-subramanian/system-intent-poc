from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.db as db_module
from app.domain.models import Base
from app.main import app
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
        yield test_client

    app.dependency_overrides.clear()


def _submit(client: TestClient):
    response = client.post("/api/inputs/text", json={"text": SCENARIO_1_TEXT})
    assert response.status_code == 200, response.text
    return response.json()


def test_pipeline_trace_on_scenario_1(client: TestClient):
    body = _submit(client)
    trace = body["pipeline_trace"]
    assert len(trace) >= 5
    actors = [step["actor"] for step in trace]
    assert "system" in actors
    assert "interpreter" in actors
    assert "human" in actors
    assert all(step["status"] in {"done", "awaiting", "blocked"} for step in trace)
    interpret = next(step for step in trace if step["id"] == "interpret")
    assert "Grounded claim:" in interpret["detail"]
    assert "A-DOCSIZE-01" in interpret["detail"]
    grounding = body["structured_grounding"]
    assert grounding
    assert grounding[0]["entity_key"] == "A-DOCSIZE-01"
    impact = next(step for step in trace if step["id"] == "impact")
    assert "Requirements:" in impact["detail"]
    human = next(step for step in trace if step["id"] == "human")
    assert human["status"] == "awaiting"
    assert "baseline" in human["detail"].lower() or "ACCEPT" in human["detail"]


SCENARIO_3_TEXT = (
    "Standup notes: no change to document size assumptions or architecture. "
    "Discussed sprint capacity only."
)


def test_pipeline_trace_observation_only(client: TestClient):
    response = client.post("/api/inputs/text", json={"text": SCENARIO_3_TEXT})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["proposal"] is None
    assert body["uncertainties"]
    assert body["structured_grounding"]
    assert body["structured_grounding"][0]["kind"] == "NONE"
    trace = body["pipeline_trace"]
    human = next(step for step in trace if step["id"] == "human")
    assert "No ChangeProposal" in human["detail"] or "unchanged" in human["detail"].lower()
    interpret = next(step for step in trace if step["id"] == "interpret")
    assert "Grounded claim:" in interpret["detail"]


def test_inputs_text_end_to_end_accept(client: TestClient):
    body = _submit(client)
    proposal_id = body["proposal"]["id"]
    assert body["proposal"]["status"] == "AWAITING_REVIEW"
    assert body["observations"][0]["observation_type"] == "STATEMENT"

    impacts = body["proposal"]["impacts"]
    assert len(impacts) == 5
    by_type: dict[str, set[str]] = {}
    for impact in impacts:
        assert impact["deterministic"] is True
        assert len(impact["reasoning_path"]) >= 3
        by_type.setdefault(impact["impact_type"], set()).add(
            impact["affected_entity_key"]
        )
    assert by_type["REVIEW_REQUIRED"] == {
        "R-LATENCY-01",
        "C-COST-01",
        "D-CHUNKING-01",
    }
    assert by_type["EVIDENCE_STALE"] == {"EV-LATENCY-01", "EV-COST-01"}
    assert "EV-ACCURACY-01" not in by_type["EVIDENCE_STALE"]

    stale_ops = [
        op
        for op in body["proposal"]["operations"]
        if op["operation_type"] == "MARK_EVIDENCE_STALE"
    ]
    assert {op["target_entity_key"] for op in stale_ops} == {
        "EV-LATENCY-01",
        "EV-COST-01",
    }
    assert all(op["origin"] == "DETERMINISTIC_RULE" for op in stale_ops)

    graph_before = client.get("/api/intent/graph").json()
    docsize = next(e for e in graph_before["entities"] if e["entity_key"] == "A-DOCSIZE-01")
    assert docsize["attributes"]["max_pages"] == 10
    assert graph_before["baseline"]["version"] == "v1"

    decision = client.post(
        f"/api/proposals/{proposal_id}/decision",
        json={"decision": "ACCEPT", "comment": "Approved for Slice 2 demo"},
    )
    assert decision.status_code == 200, decision.text
    result = decision.json()
    assert result["proposal"]["status"] == "ACCEPTED"
    assert result["baseline"]["version"] == "v2"
    assert result["baseline"]["status"] == "CURRENT"

    graph_after = client.get("/api/intent/graph").json()
    assert graph_after["baseline"]["version"] == "v2"
    entities = {e["entity_key"]: e for e in graph_after["entities"]}
    assert entities["A-DOCSIZE-01"]["attributes"]["max_pages"] == 100
    assert entities["EV-LATENCY-01"]["status"] == "stale"
    assert entities["EV-COST-01"]["status"] == "stale"
    assert entities["EV-ACCURACY-01"]["status"] == "active"


def test_old_value_mismatch_returns_structured_failure(client: TestClient):
    """After Accept, re-running Scenario 1 fixture is blocked with a narrative payload."""
    body = _submit(client)
    proposal_id = body["proposal"]["id"]
    accepted = client.post(
        f"/api/proposals/{proposal_id}/decision",
        json={"decision": "ACCEPT"},
    )
    assert accepted.status_code == 200, accepted.text

    blocked = client.post("/api/inputs/text", json={"text": SCENARIO_1_TEXT})
    assert blocked.status_code == 422, blocked.text
    detail = blocked.json()["detail"]
    assert isinstance(detail, dict)
    assert detail["code"] == "OLD_VALUE_MISMATCH"
    assert "Semantic validation blocked" in detail["title"]
    assert "authority" in detail["thesis"].lower() or "trusted" in detail["thesis"].lower()
    claim = detail["claim"]
    assert claim["entity_key"] == "A-DOCSIZE-01"
    assert claim["field"] == "attributes.max_pages"
    assert claim["claimed_old"] == 10
    assert claim["claimed_new"] == 100
    assert claim["baseline_value"] == 100
    assert detail["next_step"]
    assert "already has" in detail["next_step"].lower() or "reset" in detail["next_step"].lower()
    assert detail["structured_grounding"]
    trace = detail["pipeline_trace"]
    interpret = next(step for step in trace if step["id"] == "interpret")
    assert interpret["status"] == "done"
    validate = next(step for step in trace if step["id"] == "validate")
    assert validate["status"] == "blocked"
    assert validate["title"] == "Semantic validation"
    assert "Impact analysis skipped" in validate["detail"]


def test_reject_leaves_baseline_unchanged(client: TestClient):
    body = _submit(client)
    proposal_id = body["proposal"]["id"]

    decision = client.post(
        f"/api/proposals/{proposal_id}/decision",
        json={"decision": "REJECT", "comment": "Not yet"},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["proposal"]["status"] == "REJECTED"

    graph = client.get("/api/intent/graph").json()
    assert graph["baseline"]["version"] == "v1"
    docsize = next(e for e in graph["entities"] if e["entity_key"] == "A-DOCSIZE-01")
    assert docsize["attributes"]["max_pages"] == 10


def test_double_accept_conflict(client: TestClient):
    body = _submit(client)
    proposal_id = body["proposal"]["id"]
    first = client.post(
        f"/api/proposals/{proposal_id}/decision", json={"decision": "ACCEPT"}
    )
    assert first.status_code == 200
    second = client.post(
        f"/api/proposals/{proposal_id}/decision", json={"decision": "ACCEPT"}
    )
    assert second.status_code == 409


def test_accept_after_reject_conflict(client: TestClient):
    body = _submit(client)
    proposal_id = body["proposal"]["id"]
    rejected = client.post(
        f"/api/proposals/{proposal_id}/decision", json={"decision": "REJECT"}
    )
    assert rejected.status_code == 200
    accepted = client.post(
        f"/api/proposals/{proposal_id}/decision", json={"decision": "ACCEPT"}
    )
    assert accepted.status_code == 409


def test_unknown_text_returns_422(client: TestClient):
    response = client.post(
        "/api/inputs/text", json={"text": "This note is not Scenario 1."}
    )
    assert response.status_code == 422


def test_list_awaiting_review(client: TestClient):
    _submit(client)
    response = client.get("/api/proposals", params={"status": "AWAITING_REVIEW"})
    assert response.status_code == 200
    assert len(response.json()) == 1


def _submit_image(client: TestClient):
    response = client.post(
        "/api/inputs/image",
        files={
            "file": (
                "architecture_external_model.png",
                b"fake-image-bytes",
                "image/png",
            )
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_inputs_image_scenario_2(client: TestClient):
    body = _submit_image(client)
    proposal = body["proposal"]
    assert proposal["status"] == "AWAITING_REVIEW"
    assert body["observations"][0]["observation_type"] == "DESIGN_OBSERVATION"

    agent_ops = [
        op for op in proposal["operations"] if op["origin"] == "AGENT_INTERPRETATION"
    ]
    assert len(agent_ops) == 4

    stale = {
        i["affected_entity_key"]
        for i in proposal["impacts"]
        if i["impact_type"] == "EVIDENCE_STALE"
    }
    assert stale == {"EV-ACCURACY-01", "EV-LATENCY-01", "EV-COST-01"}

    validations = proposal["validations"]
    assert any(v["code"] == "DATA_RESIDENCY_VIOLATION" for v in validations)
    assert any(v["outcome"] == "FAIL" for v in validations)

    graph = client.get("/api/intent/graph").json()
    keys = {e["entity_key"] for e in graph["entities"]}
    assert "SE-MODEL-B-01" not in keys
    assert "D-MODEL-02" not in keys


def test_inputs_image_accept(client: TestClient):
    body = _submit_image(client)
    proposal_id = body["proposal"]["id"]
    decision = client.post(
        f"/api/proposals/{proposal_id}/decision",
        json={"decision": "ACCEPT"},
    )
    assert decision.status_code == 200, decision.text

    graph = client.get("/api/intent/graph").json()
    entities = {e["entity_key"]: e for e in graph["entities"]}
    assert "SE-MODEL-B-01" in entities
    assert "D-MODEL-02" in entities
    assert entities["EV-ACCURACY-01"]["status"] == "stale"
    assert entities["EV-LATENCY-01"]["status"] == "stale"
    assert entities["EV-COST-01"]["status"] == "stale"

    relation_types = {r["relation_type"] for r in graph["relations"]}
    assert "supersedes" in relation_types


def test_interpretation_mode_toggle(client: TestClient):
    response = client.get("/api/interpretation/mode")
    assert response.status_code == 200
    assert response.json()["mode"] == "fixture"

    set_live = client.post("/api/interpretation/mode", json={"mode": "live"})
    assert set_live.status_code == 200
    assert set_live.json()["mode"] == "live"

    reset = client.post("/api/interpretation/mode", json={"mode": "fixture"})
    assert reset.status_code == 200
    assert reset.json()["mode"] == "fixture"


def test_inputs_text_includes_interpretation_source(client: TestClient):
    body = _submit(client)
    assert body["interpretation_source"] == "FIXTURE"
    assert body["interpretation_mode"] == "fixture"
    assert body["proposal"] is not None


def test_interpretation_config_api(client: TestClient):
    response = client.get("/api/interpretation/config")
    assert response.status_code == 200
    body = response.json()
    assert "api_key" not in body
    assert "api_key_configured" in body

    save = client.post(
        "/api/interpretation/config",
        json={
            "provider": "openai",
            "model": "gpt-4o-mini",
            "base_url": "https://api.openai.com/v1",
            "api_key": "test-secret-key",
            "timeout_seconds": 60,
        },
    )
    assert save.status_code == 200
    saved = save.json()
    assert saved["api_key_configured"] is True
    assert "test-secret-key" not in str(saved)

    update = client.post(
        "/api/interpretation/config",
        json={
            "provider": "openai",
            "model": "gpt-4o",
            "base_url": "https://api.openai.com/v1",
            "timeout_seconds": 90,
        },
    )
    assert update.status_code == 200
    assert update.json()["model"] == "gpt-4o"
    assert update.json()["api_key_configured"] is True
