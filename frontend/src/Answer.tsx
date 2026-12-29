import { useState } from "react";
import type { Reply } from "./api";

// Splits "Up to 5 days [1]." into text pieces and citation markers.
const CITATION = /(\[\d+(?:\s*,\s*\d+)*\])/;

export default function Answer({ reply }: { reply: Reply }) {
  const [open, setOpen] = useState<number | null>(null);
  const selected = reply.sources.find((s) => s.number === open);
  const toggle = (n: number) => setOpen(open === n ? null : n);

  // The server only returns no sources when it refuses to answer.
  if (reply.sources.length === 0) {
    return (
      <div className="refusal">
        <strong>{reply.answer}</strong>
        <p>Try other words, or ask HR.</p>
      </div>
    );
  }

  return (
    <div className="answer">
      <p>
        {reply.answer.split(CITATION).map((part, i) =>
          CITATION.test(part) ? (
            part.match(/\d+/g)!.map((n) => (
              <button
                key={`${i}-${n}`}
                className="cite"
                aria-label={`Show source ${n}`}
                aria-expanded={open === Number(n)}
                onClick={() => toggle(Number(n))}
              >
                {n}
              </button>
            ))
          ) : (
            <span key={i}>{part}</span>
          ),
        )}
      </p>

      <ul className="sources">
        {reply.sources.map((s) => (
          <li key={s.number}>
            <button aria-expanded={open === s.number} onClick={() => toggle(s.number)}>
              <span className="number">{s.number}</span>
              {s.heading}
              <span className="file">{s.source}</span>
            </button>
          </li>
        ))}
      </ul>

      {selected && <blockquote>{selected.text}</blockquote>}
    </div>
  );
}
