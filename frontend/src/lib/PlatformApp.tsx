import { FormEvent, ReactNode, useState } from "react";
import { run } from "./api";

type Props = { title?: string; children?: ReactNode };

/** The shared UI. Clients set a title and add their own content as children. */
export function PlatformApp({ title = "Cohort Platform", children }: Props) {
  // The token is typed by the user and held in memory only; nothing secret is bundled.
  const [token, setToken] = useState("");
  const [text, setText] = useState("");
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      setResult((await run(token, text)).output);
    } catch (error) {
      setResult(error instanceof Error ? error.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{ maxWidth: 480, margin: "3rem auto", fontFamily: "system-ui" }}>
      <h1>{title}</h1>
      <form onSubmit={submit} style={{ display: "grid", gap: 8 }}>
        <input type="password" placeholder="API token" aria-label="API token" required
          value={token} onChange={(e) => setToken(e.target.value)} />
        <textarea placeholder="Message" aria-label="Message" required maxLength={4000}
          value={text} onChange={(e) => setText(e.target.value)} />
        <button disabled={busy}>{busy ? "Running…" : "Run"}</button>
      </form>
      <pre aria-live="polite" style={{ whiteSpace: "pre-wrap" }}>{result}</pre>
      {children}
    </main>
  );
}
