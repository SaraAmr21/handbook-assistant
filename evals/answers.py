"""Score the replies: right fact, right citation, and refusal when it should."""

import json
from collections import Counter
from pathlib import Path

from fastembed import TextEmbedding

from handbook_assistant.answer import REFUSAL, answer, ask_ollama, retrieve
from handbook_assistant.store import MODEL_NAME, connect


def label(chunk) -> str:
    return f"{chunk.source} > {chunk.heading}"


cases = json.loads(Path("evals/questions.json").read_text(encoding="utf-8"))
model = TextEmbedding(MODEL_NAME)
results: Counter = Counter()

with connect() as conn:
    for case in cases:
        question, role, expected = case["question"], case["role"], case["expected"]
        best, chunks = retrieve(conn, question, model, role)

        raw = []  # what the model really said, before the citation check

        def generate(system: str, prompt: str) -> str:
            raw.append(ask_ollama(system, prompt))
            return raw[-1]

        reply, sources = answer(question, best, chunks, generate)

        if expected is None:
            passed = reply == REFUSAL
            if not passed:
                results["should have refused"] += 1
            elif raw:
                results["refused by the model or citation check"] += 1
            else:
                results["refused by the cut-off"] += 1
        else:
            if reply == REFUSAL:
                results["wrongly refused"] += 1
                passed = False
            elif not any(fact.lower() in reply.lower() for fact in case["fact"]):
                results["fact missing"] += 1
                passed = False
            elif expected not in [label(chunk) for _, chunk in sources]:
                results["wrong citation"] += 1
                passed = False
            else:
                results["correct answer"] += 1
                passed = True

        if not passed:
            print(f"FAIL [{role}] {question}")
            print(f"     model said: {raw[-1].strip() if raw else '(not asked)'!r}")

answerable = sum(case["expected"] is not None for case in cases)
unanswerable = len(cases) - answerable
refused = unanswerable - results["should have refused"]

print(f"\nCorrect answers:  {results['correct answer']}/{answerable}")
print(f"Correct refusals: {refused}/{unanswerable}\n")
for outcome, count in sorted(results.items()):
    print(f"  {count:>2}  {outcome}")
