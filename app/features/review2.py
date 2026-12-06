"""Additive public portfolio/chat and server-authorized corpus administration."""

import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app import security
from app.rag_identity import client_identity, trusted_proxy_ips
from app.rag_generation import GenerationError, generate
from app.rag_store import CorpusError, RagStore

router = APIRouter()
RAG_SCRIPT = Path(__file__).resolve().parents[1] / "static" / "rag.js"


class Question(BaseModel):
    """No arbitrary files, URLs, provider settings or tools are accepted."""

    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=1000)


def store(request):
    """Keep test and production indexes alongside their own isolated app data."""
    return request.app.state.rag_store


def initialize(application, settings):
    """Do not load/download embeddings during ordinary car-site startup."""
    application.state.rag_store = RagStore(Path(str(settings.database) + ".rag"))
    application.state.rag_generation_lock = threading.Lock()
    application.state.rag_trusted_proxies = trusted_proxy_ips(
        os.getenv("RAG_TRUSTED_PROXY_IPS", "")
    )
    application.include_router(router)


def page(request, template, **context):
    """Render escaped HTML under the existing security headers."""
    return request.app.state.templates.TemplateResponse(
        request=request, name=template, context=context
    )


@router.get("/portfolio", include_in_schema=False)
def portfolio(request: Request):
    """The professional introduction is public."""
    return page(request, "portfolio.html")


@router.get("/portfolio/projects/portfolio", include_in_schema=False)
def portfolio_case_study(request: Request):
    """Show the career research and portfolio evidence."""
    return page(request, "portfolio_case.html")


@router.get("/portfolio/projects/group-content-system", include_in_schema=False)
def group_content_case_study(request: Request):
    """Present the verified team system without changing its frozen runtime."""
    return page(request, "group_content_case.html")


@router.get("/portfolio/projects/rag", include_in_schema=False)
def case_study(request: Request):
    """Expose implementation decisions and honest operational status."""
    return page(request, "rag_case.html", stats=store(request).stats())


@router.get("/rag", include_in_schema=False)
def chat_page(request: Request):
    """Public interface; import controls still require server authorization."""
    script_version = hashlib.sha256(RAG_SCRIPT.read_bytes()).hexdigest()
    return page(
        request, "rag.html", stats=store(request).stats(), script_version=script_version
    )


@router.get("/rag/sources/{ident}", include_in_schema=False)
def source_page(request: Request, ident: str):
    """Resolve only indexed corpus IDs, never paths or user-supplied URLs."""
    source = store(request).source(ident)
    if not source:
        raise HTTPException(404, "Source not found.")
    return page(request, "rag_source.html", source=source)


@router.post("/api/rag/import")
def import_corpus(request: Request):
    """Admin-only, CSRF-protected import of the fixed approved directory."""
    security.require_admin(request)
    security.require_csrf(request, request.headers.get("x-csrf-token"))
    if request.state.rag_body_length:
        raise HTTPException(400, "Import does not accept uploaded content or paths.")
    try:
        return store(request).ingest()
    except (CorpusError, UnicodeError, json.JSONDecodeError) as error:
        raise HTTPException(
            400, "Corpus validation failed; active index unchanged."
        ) from error
    except (ImportError, RuntimeError, OSError) as error:
        raise HTTPException(
            503, "Embedding/index service unavailable; check server setup."
        ) from error


def horsepower_scope_passage(question, selected):
    """Identify the retrieved passage that explicitly rules out a measurement."""
    if not re.search(r"\b(?:horse[\s-]?power|bhp|whp|hp)\b", question, re.IGNORECASE):
        return None
    for passage in selected:
        if passage["source_id"] != "CBP-S05":
            continue
        body = " ".join(passage["text"].partition("\n")[2].split())
        if body.startswith("The corpus contains no measured horsepower gains,") and (
            body.endswith(
                "Never infer a horsepower number from a modification category."
            )
        ):
            return passage["id"]
    return None


@router.post("/api/rag/ask")
def ask(request: Request, question: Question):
    """Validate citations and optionally identify a scope passage for an abstention."""
    index = store(request)
    now = int(time.time())
    peer = client_identity(request, request.app.state.rag_trusted_proxies)
    bucket = hashlib.sha256(peer.encode()).hexdigest()
    if not index.consume(bucket, now // 60 * 60, 5):
        raise HTTPException(429, "Question limit reached. Try again in a minute.")
    try:
        passages = index.retrieve(question.question.strip())
    except (ImportError, RuntimeError, OSError) as error:
        raise HTTPException(
            503, "Semantic search unavailable; check server setup."
        ) from error
    trace = [
        {
            k: p[k]
            for k in ("id", "source_id", "version", "title", "score", "metric", "url")
        }
        for p in passages
    ]
    selected = [p for p in passages if p["score"] >= 0.30]
    if not selected:
        return {
            "answer": "Insufficient evidence in the approved corpus.",
            "citations": [],
            "insufficient": True,
            "trace": trace,
            "generation": "not-called",
        }
    if not request.app.state.rag_generation_lock.acquire(blocking=False):
        raise HTTPException(429, "Another answer is being generated. Please retry.")
    try:
        if not index.consume("generation-daily", now // 86400 * 86400, 100):
            raise HTTPException(429, "Daily generation limit reached.")
        output = generate(question.question, selected)
    except GenerationError as error:
        return JSONResponse(
            {
                "detail": str(error),
                "error_code": error.code,
                "trace": trace,
                "generation": "unavailable",
            },
            status_code=503,
        )
    finally:
        request.app.state.rag_generation_lock.release()
    sources = {p["id"]: p for p in selected}
    output["citations"] = [
        {"id": ident, "title": sources[ident]["title"], "url": sources[ident]["url"]}
        for ident in output["citations"]
    ]
    if output["insufficient"]:
        scope_id = horsepower_scope_passage(question.question, selected)
        if scope_id:
            output["horsepower_scope_passage_id"] = scope_id
    return dict(output, trace=trace, generation="gemini")
