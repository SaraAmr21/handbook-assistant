from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastembed import TextEmbedding
from pydantic import BaseModel, Field

from handbook_assistant.answer import answer, retrieve
from handbook_assistant.store import MODEL_NAME, connect

# Built by "npm run build" inside frontend/.
WEB = Path(__file__).resolve().parents[2] / "frontend" / "dist"

models = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    models["embed"] = TextEmbedding(MODEL_NAME)  # load once, at startup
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


@app.post("/ask")
def ask(body: Question) -> Reply:
    with connect() as conn:
        best, chunks = retrieve(conn, body.question, models["embed"], body.role)
    reply, cited = answer(body.question, best, chunks)
    sources = [
        Source(number=n, source=c.source, heading=c.heading, text=c.text)
        for n, c in cited
    ]
    return Reply(answer=reply, sources=sources)


# Mounted last, so it doesn't swallow the routes above.
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
