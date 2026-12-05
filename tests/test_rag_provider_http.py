"""Real HTTP client against an explicit local Postman simulation only."""

import os

import pytest

from app import rag_generation
from app.features import review2
from app.rag_generation import GenerationError
from app.rag_store import RagStore

pytestmark = pytest.mark.skipif(
    not os.getenv("RAG_SIMULATION_URL"), reason="Requires local Postman simulation"
)


@pytest.fixture
def simulated_provider(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "local-simulation-only")
    monkeypatch.setenv("RAG_PROVIDER_APPROVED", "free-tier-confirmed")
    monkeypatch.setattr(rag_generation, "API_BASE", os.environ["RAG_SIMULATION_URL"])
    monkeypatch.setattr(rag_generation, "PROVIDER_TIMEOUT", 0.2)
    return [
        {
            "id": "CBP-S01-v1-fixture-1",
            "text": "View Details opens an individual sample build detail page.",
        }
    ]


@pytest.mark.parametrize(
    "suffix, expected",
    [
        ("SIM_INVALID", "invalid evidence"),
        ("SIM_ERROR", "Generation failed"),
        ("SIM_TIMEOUT", "timed out"),
    ],
)
def test_real_http_provider_failure(simulated_provider, suffix, expected):
    with pytest.raises(GenerationError, match=expected):
        rag_generation.generate("View Details " + suffix, simulated_provider)


def test_real_http_provider_success_and_abstention(simulated_provider):
    result = rag_generation.generate(
        "Where does View Details take me?", simulated_provider
    )
    assert result["citations"] == [simulated_provider[0]["id"]]
    assert result["insufficient"] is False
    result = rag_generation.generate("SIM_UNSUPPORTED", simulated_provider)
    assert result["insufficient"] is True
    assert result["citations"] == []


def test_real_embedding_to_simulated_generation_and_source(
    client, tmp_path, simulated_provider, monkeypatch
):
    """Real import/vectors + simulated HTTP generation, never a real Gemini claim."""
    index = RagStore(tmp_path / "pipeline")
    assert index.ingest()["documents"] == 5
    client.app.state.rag_store = index
    response = client.post(
        "/api/rag/ask", json={"question": "Where does View Details take me?"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["generation"] == "gemini"
    assert data["trace"][0]["source_id"] == "CBP-S01"
    assert data["citations"][0]["id"] in {p["id"] for p in data["trace"]}
    source = client.get(data["citations"][0]["url"])
    assert source.status_code == 200
    assert "View Details opens an individual sample build detail page" in source.text
    monkeypatch.delenv("GEMINI_API_KEY")
    response = client.post(
        "/api/rag/ask", json={"question": "Where does View Details take me?"}
    )
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
    assert response.json()["trace"]
    # Verify an actual HTTP timeout traverses the public handler too.
    monkeypatch.setenv("GEMINI_API_KEY", "local-simulation-only")
    monkeypatch.setattr(
        review2, "generate", lambda q, p: rag_generation.generate(q + " SIM_TIMEOUT", p)
    )
    response = client.post(
        "/api/rag/ask", json={"question": "Where does View Details take me?"}
    )
    assert response.status_code == 503
    assert "timed out" in response.json()["detail"]


def test_peer_questions_keep_error_trace_and_abstention_distinct(
    client, tmp_path, simulated_provider, monkeypatch
):
    """Use the real exact questions for retrieval and model only the provider outcomes."""
    index = RagStore(tmp_path / "peer-questions")
    assert index.ingest()["chunks"] == 18
    client.app.state.rag_store = index

    monkeypatch.setattr(
        review2, "generate", lambda q, p: rag_generation.generate(q + " SIM_ERROR", p)
    )
    response = client.post(
        "/api/rag/ask",
        json={
            "question": "What happens when someone clicks View Details on a sample car build?"
        },
    )
    assert response.status_code == 503
    data = response.json()
    assert data["generation"] == "unavailable"
    assert data["error_code"] == "provider-http"
    assert "horsepower_scope_passage_id" not in data
    assert data["detail"] == (
        "Generation failed: provider rejected the request. Please try again later."
    )
    assert "answer" not in data and "citations" not in data
    navigation = next(
        p for p in data["trace"] if p["id"] == "CBP-S01-v1-40f3df8f794e-2"
    )
    assert navigation["title"] == "Site navigation"
    source = client.get(navigation["url"])
    assert source.status_code == 200
    assert "View Details opens an individual sample build detail page." in source.text

    monkeypatch.setattr(
        review2,
        "generate",
        lambda q, p: rag_generation.generate(q + " SIM_UNSUPPORTED", p),
    )
    response = client.post(
        "/api/rag/ask",
        json={
            "question": "What is the verified measured horsepower of the Skyline sample build?"
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["insufficient"] is True
    assert data["citations"] == []
    scope = next(p for p in data["trace"] if p["id"] == "CBP-S05-v1-9a017135492c-3")
    assert data["horsepower_scope_passage_id"] == scope["id"]
    assert scope["score"] >= 0.30
    assert scope["title"] == "Assistant scope and provenance"
    source = client.get(scope["url"])
    assert source.status_code == 200
    assert "The corpus contains no measured horsepower gains" in source.text
