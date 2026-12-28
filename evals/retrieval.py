"""Score how well search finds the right section for a set of known questions."""

import json
from pathlib import Path

from fastembed import TextEmbedding

from handbook_assistant.answer import MIN_SIMILARITY
from handbook_assistant.store import MODEL_NAME, connect, hybrid_search, search


def label(chunk) -> str:
    return f"{chunk.source} > {chunk.heading}"


cases = json.loads(Path("evals/questions.json").read_text(encoding="utf-8"))
model = TextEmbedding(MODEL_NAME)

positions: dict[str, list] = {"vector": [], "hybrid": []}
answerable, unanswerable = [], []  # (best similarity, question)
misses = []

with connect() as conn:
    for case in cases:
        question, role, expected = case["question"], case["role"], case["expected"]
        by_vector = search(conn, question, model, role, limit=3)
        found = {
            "vector": [label(chunk) for _, chunk in by_vector],
            "hybrid": [label(c) for c in hybrid_search(conn, question, model, role)],
        }
        best_score = by_vector[0][0]

        if expected is None:
            unanswerable.append((best_score, question))
            continue

        answerable.append((best_score, question))
        for method, labels in found.items():
            position = labels.index(expected) + 1 if expected in labels else None
            positions[method].append(position)
        if expected not in found["hybrid"]:
            misses.append(f"{question!r} -> got {found['hybrid']}")

print(f"{len(answerable)} answerable, {len(unanswerable)} unanswerable\n")

print("method   hit@1  hit@3")
for method, results in positions.items():
    hit1 = sum(p == 1 for p in results) / len(results)
    hit3 = sum(p is not None for p in results) / len(results)
    print(f"{method:<8} {hit1:>5.0%}  {hit3:>5.0%}")

for miss in misses:
    print("MISS:", miss)

lowest = min(answerable)
highest = max(unanswerable)
print(f"\nLowest answerable score:    {lowest[0]:.2f}  {lowest[1]}")
print(f"Highest unanswerable score: {highest[0]:.2f}  {highest[1]}")

wrongly_refused = sum(score < MIN_SIMILARITY for score, _ in answerable)
passed_on = sum(score >= MIN_SIMILARITY for score, _ in unanswerable)
print(f"\nAt a cut-off of {MIN_SIMILARITY}:")
print(f"  answerable questions wrongly refused: {wrongly_refused}/{len(answerable)}")
print(f"  unanswerable questions sent to the model: {passed_on}/{len(unanswerable)}")
