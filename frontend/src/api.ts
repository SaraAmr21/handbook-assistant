// The shapes match the Pydantic models in api.py.
export type Role = "everyone" | "hr";

export type Source = {
  number: number;
  source: string;
  heading: string;
  text: string;
};

export type Reply = {
  answer: string;
  sources: Source[];
};

export async function ask(question: string, role: Role): Promise<Reply> {
  const response = await fetch("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, role }),
  });
  if (!response.ok) throw new Error(`Server returned ${response.status}`);
  return response.json();
}

export type Gap = {
  question: string;
  times: number;
};

export async function fetchGaps(): Promise<Gap[]> {
  const response = await fetch("/gaps");
  if (!response.ok) throw new Error(`Server returned ${response.status}`);
  return response.json();
}
