"""Answer a question from the handbook, with citations, or refuse."""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from fastembed import TextEmbedding

from handbook_assistant.chunking import Chunk
from handbook_assistant.store import MODEL_NAME, connect, search

LLM_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434/api/chat"
MIN_SIMILARITY = 0.6  
REFUSAL = "The handbook doesn't cover this."

SYSTEM_PROMPT = """You answer employees' questions using only the numbered sources.
Every sentence must end with its source number in square brackets.
Example: Lunch is free on Fridays [2].
If the sources do not answer the question, reply with exactly: NOT_COVERED
The question may use different words from the sources. Answer if a source implies the answer.
"""


def build_prompt(question: str, chunks: list[Chunk]) -> str:
    sources = "\n\n".join(
        f"[{number}] {chunk.heading}\n{chunk.text}"
        for number, chunk in enumerate(chunks, start=1)
    )
    return f"Sources:\n{sources}\n\nQuestion: {question}"


def ask_ollama(system: str, prompt: str) -> str:
    """Send one question to the model running on this computer."""
    body = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": 0},  # stick to the most likely wording
    }
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["message"]["content"]

def ask_groq(system: str, prompt: str) -> str:
    """Send one question to Groq's hosted model."""
    body = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "reasoning_effort": "low",  # fewer tokens used from the free quota
    }
    request = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
            "Content-Type": "application/json",
            "User-Agent": "handbook-assistant",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                text = json.load(response)["choices"][0]["message"]["content"]
            return text.replace("【", "[").replace("】", "]")
        except urllib.error.HTTPError as error:
            wait = float(error.headers.get("retry-after", 10))
            # 429 means "slow down". A long wait means the quota is gone, so give up.
            if error.code != 429 or attempt == 2 or wait > 15:
                raise
            time.sleep(wait)


def ask_model(system: str, prompt: str) -> str:
    """Use Groq if there is a key, otherwise the local model."""
    ask = ask_groq if "GROQ_API_KEY" in os.environ else ask_ollama
    return ask(system, prompt)

def cited_numbers(text: str) -> set[int]:
    """Find every number cited as [1] or [1, 2]."""
    groups = re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text)
    return {int(number) for group in groups for number in group.split(",")}


def retrieve(
    conn, question: str, model: TextEmbedding, role: str
) -> tuple[float, list[Chunk]]:
    """Return the best similarity score and the chunks to send to the model."""
    results = search(conn, question, model, role)
    best = results[0][0] if results else 0.0
    return best, [chunk for _, chunk in results]


def answer(
    question: str,
    best_similarity: float,
    chunks: list[Chunk],
    generate: Callable[[str, str], str] = ask_model,
) -> tuple[str, list[tuple[int, Chunk]]]:
    """Return the reply and the (number, chunk) sources it cites."""
    if not chunks or best_similarity < MIN_SIMILARITY:
        return REFUSAL, []

    reply = generate(SYSTEM_PROMPT, build_prompt(question, chunks)).strip()
    numbers = cited_numbers(reply)

    # Never show an answer with no citation, or one pointing to a missing source.
    valid = set(range(1, len(chunks) + 1))
    if "NOT_COVERED" in reply or not numbers or not numbers <= valid:
        return REFUSAL, []

    return reply, [(n, chunks[n - 1]) for n in sorted(numbers)]

def covered_for_hr(conn, question: str, model: TextEmbedding) -> bool:
    """Could HR get an answer? Returns only yes or no, never any HR text."""
    best, chunks = retrieve(conn, question, model, "hr")
    reply, _ = answer(question, best, chunks)
    return reply != REFUSAL

if __name__ == "__main__":
    question = sys.argv[1]
    role = sys.argv[2] if len(sys.argv) > 2 else "everyone"

    model = TextEmbedding(MODEL_NAME)
    with connect() as conn:
        best, chunks = retrieve(conn, question, model, role)

    reply, sources = answer(question, best, chunks)
    print(reply)
    for number, chunk in sources:
        print(f"  [{number}] {chunk.source} > {chunk.heading}")
