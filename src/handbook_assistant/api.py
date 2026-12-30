import logging
import urllib.error
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastembed import TextEmbedding
from pydantic import BaseModel, Field

from handbook_assistant.answer import REFUSAL, answer, retrieve, covered_for_hr
from handbook_assistant.gaps import create_gap_table, list_gaps, record_gap
from handbook_assistant.limits import RateLimiter
from handbook_assistant.store import MODEL_NAME, connect

WEB = Path(__file__).resolve().parents[2] / "frontend" / "dist"

PAUSED = "Written answers are paused right now. These passages match your question best:"

models = {}
limiter = RateLimiter(((60, 5), (86400, 30)))  # per visitor: a minute, a day


@asynccontextmanager
async def lifespan(app: FastAPI):
    models["embed"] = TextEmbedding(MODEL_NAME)  # load once, at startup
    with connect() as conn:
        create_gap_table(conn)
    yield


app = FastAPI(title="Handbook assistant", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    role: Literal["everyone", "hr"] = "everyone"


class Source(BaseModel):
    number: int
    source: str
    heading: str
    text: str


class Reply(BaseModel):
    answer: str
    sources: list[Source]


def as_source(number, chunk) -> Source:
    return Source(number=number, source=chunk.source, heading=chunk.heading, text=chunk.text)


def note_gap(question: str, role: str) -> None:
    """Record a refused question, unless HR could have answered it."""
    try:
        with connect() as conn:
            if role == "hr" or not covered_for_hr(conn, question, models["embed"]):
                record_gap(conn, question)
    except (urllib.error.URLError, TimeoutError):
        logging.warning("Model unavailable, so the gap was not recorded")


@app.post("/ask")
def ask(body: Question, request: Request) -> Reply:
    visitor = request.client.host if request.client else "unknown"
    if not limiter.allow(visitor):
        raise HTTPException(429, "Too many questions. Try again later.")

    with connect() as conn:
        best, chunks = retrieve(conn, body.question, models["embed"], body.role)

    try:
        reply, cited = answer(body.question, best, chunks)
    except (urllib.error.URLError, TimeoutError):
        # Quota used up or model down: show what search found instead.
        # "chunks" is already filtered by role, so nothing hidden can appear.
        logging.warning("Model unavailable", exc_info=True)
        return Reply(answer=PAUSED, sources=[as_source(n, c) for n, c in enumerate(chunks, 1)])

    if reply == REFUSAL:
        note_gap(body.question, body.role)
    return Reply(answer=reply, sources=[as_source(n, c) for n, c in cited])


class Gap(BaseModel):
    question: str
    times: int


@app.get("/gaps")
def gaps() -> list[Gap]:
    """Questions from the last week that got no answer."""
    with connect() as conn:
        return [Gap(question=q, times=n) for q, n in list_gaps(conn)]


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
