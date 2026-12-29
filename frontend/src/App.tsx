import { FormEvent, useEffect, useRef, useState } from "react";
import Answer from "./Answer";
import Gaps from "./Gaps";
import { ask, Reply, Role } from "./api";

type Turn = {
  id: number;
  question: string;
  role: Role;
  reply?: Reply;
  failed?: boolean;
};

const ROLES: { value: Role; label: string }[] = [
  { value: "everyone", label: "Employee" },
  { value: "hr", label: "HR" },
];

const EXAMPLES = [
  "Can I work from Spain for a month?",
  "My laptop was stolen. What do I do?",
  "What does salary band C pay?",
  "Can I bring my dog to work?",
];

const currentView = () => (window.location.hash === "#gaps" ? "gaps" : "chat");

export default function App() {
  const [role, setRole] = useState<Role>("everyone");
  const [draft, setDraft] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const end = useRef<HTMLDivElement>(null);
  const [view, setView] = useState(currentView);
  const busy = turns.some((t) => !t.reply && !t.failed);

  // Braces matter: an effect must not return what scrollIntoView returns.
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns]);

  // The address decides the view, so the Back button works.
  useEffect(() => {
    const onChange = () => setView(currentView());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  async function send(question: string) {
    if (busy || question.trim().length < 3) return;
    const id = Date.now();
    setTurns((all) => [...all, { id, question: question.trim(), role }]);
    setDraft("");

    const update = (change: Partial<Turn>) =>
      setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...change } : t)));
    try {
      update({ reply: await ask(question.trim(), role) });
    } catch {
      update({ failed: true });
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    send(draft);
  }

  return (
    <div className="page">
      <header>
        <div>
          <h1>Handbook assistant</h1>
          <p>Answers from the company handbook, with sources.</p>
        </div>
        <fieldset>
          <legend>View as</legend>
          {ROLES.map((r) => (
            <label key={r.value}>
              <input
                type="radio"
                name="role"
                checked={role === r.value}
                onChange={() => setRole(r.value)}
              />
              <span>{r.label}</span>
            </label>
          ))}
        </fieldset>
      </header>

      <nav>
        <a href="#" aria-current={view === "chat" ? "page" : undefined}>
          Ask
        </a>
        <a href="#gaps" aria-current={view === "gaps" ? "page" : undefined}>
          Gap report
        </a>
      </nav>

      {view === "gaps" ? (
        <main>
          <Gaps />
        </main>
      ) : (
        <>
          <main aria-live="polite">
            {turns.length === 0 && (
              <section className="start">
                <h2>Ask about leave, expenses, remote work or security</h2>
                <p>
                  Switch to HR to see salary pages that employees can't access. If the handbook has no
                  answer, the assistant says so.
                </p>
                <div className="examples">
                  {EXAMPLES.map((example) => (
                    <button key={example} onClick={() => send(example)}>
                      {example}
                    </button>
                  ))}
                </div>
              </section>
            )}

            {turns.map((turn) => (
              <article key={turn.id}>
                <div className="question">
                  <span className="asked-as">{turn.role === "hr" ? "HR" : "Employee"}</span>
                  <p>{turn.question}</p>
                </div>
                {turn.reply && <Answer reply={turn.reply} />}
                {turn.failed && (
                  <p className="error">Couldn't get an answer. Check the server is running and retry.</p>
                )}
                {!turn.reply && !turn.failed && <p className="waiting">Searching the handbook…</p>}
              </article>
            ))}
            <div ref={end} />
          </main>

          <footer>
            <form onSubmit={submit}>
              <input
                type="text"
                aria-label="Your question"
                placeholder="Ask a question about the handbook"
                value={draft}
                maxLength={500}
                onChange={(e) => setDraft(e.target.value)}
              />
              <button type="submit" disabled={busy || draft.trim().length < 3}>
                Ask
              </button>
            </form>
            <small>Demo with invented data; the role switch is not a real login. Unanswered questions are
              listed publicly for 7 days, so don't type personal information.</small>
          </footer>
        </>
      )}
    </div>
  );
}
