export type RunResult = { id: number; output: string };

export async function run(token: string, text: string): Promise<RunResult> {
  const response = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ text }),
  });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}
