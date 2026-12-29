import { useEffect, useState } from "react";
import { fetchGaps, Gap } from "./api";

export default function Gaps() {
  const [gaps, setGaps] = useState<Gap[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchGaps().then(setGaps, () => setFailed(true));
  }, []);

  return (
    <section className="gaps">
      <h2>Questions without an answer</h2>
      <p>Asked in the last 7 days. These are pages the handbook may be missing.</p>

      {failed && <p className="error">Couldn't load the report. Try again in a moment.</p>}
      {!failed && !gaps && <p className="waiting">Loading…</p>}
      {gaps?.length === 0 && <p className="waiting">Nothing yet. Every question got an answer.</p>}
      {gaps && gaps.length > 0 && (
        <table>
          <thead>
            <tr>
              <th scope="col">Question</th>
              <th scope="col">Times asked</th>
            </tr>
          </thead>
          <tbody>
            {gaps.map((gap) => (
              <tr key={gap.question}>
                <td>{gap.question}</td>
                <td>{gap.times}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
