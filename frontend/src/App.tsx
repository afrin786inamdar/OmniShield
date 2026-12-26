import { useEffect, useState } from "react";
import { api, type Analysis, type Review, type SendResult, type Status } from "./api/client";
import MicButton from "./components/MicButton";
import ReviewPanel from "./components/ReviewPanel";

type Turn = { sanitized: string; reply?: string; unresolved?: string[] };

export default function App() {
  const [status, setStatus] = useState<Status>();
  const [session, setSession] = useState("");
  const [text, setText] = useState("");
  const [analysis, setAnalysis] = useState<Analysis>();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [waitingForPaste, setWaitingForPaste] = useState(false);
  const [pasted, setPasted] = useState("");
  const [notes, setNotes] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (job: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await job(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  const start = () => run(async () => {
    setStatus(await api.status());
    setSession((await api.newSession()).session_id);
  });
  useEffect(() => { start(); }, []);

  const reset = () => run(async () => {
    if (session) await api.endSession(session).catch(() => {});
    setTurns([]); setAnalysis(undefined); setText(""); setNotes([]); setWaitingForPaste(false); setPasted("");
    setSession((await api.newSession()).session_id);
  });

  const addInput = (read: () => Promise<{ text: string; warnings: string[] }>) => run(async () => {
    const result = await read();
    setText((t) => (t ? `${t}\n${result.text}` : result.text));
    setNotes(result.warnings);
  });

  const upload = (file?: File) => file && addInput(() =>
    /\.(wav|mp3|m4a|ogg|flac|webm)$/i.test(file.name) ? api.transcribe(file) : api.extract(file));

  const send = (review: Review) => run(async () => {
    const r: SendResult = await api.send(session, review);
    setTurns((t) => [...t, r.mode === "copy_paste" ? { sanitized: r.sanitized }
      : { sanitized: r.sanitized, reply: r.reply, unresolved: r.unresolved }]);
    setWaitingForPaste(r.mode === "copy_paste");
    setAnalysis(undefined); setText(""); setNotes([]);
  });

  const restore = () => run(async () => {
    const r = await api.restore(session, pasted);
    setTurns((t) => t.map((turn, i) => (i === t.length - 1 ? { ...turn, ...r } : turn)));
    setWaitingForPaste(false); setPasted("");
  });

  return (
    <main className="mx-auto max-w-4xl space-y-4 p-4 text-slate-900"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files[0]); }}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">OmniShield</h1>
        {status && (
          <span className="text-sm text-slate-600">
            {status.backend === "ollama" ? `Local model: ${status.model}` : "Copy-paste mode"} · no outbound network
          </span>
        )}
        <button onClick={reset} className="rounded border px-3 py-1 text-sm">New session</button>
      </header>
      {status && status.unavailable.length > 0 && (
        <p className="text-sm text-red-700">Unavailable detectors: {status.unavailable.join(", ")}</p>
      )}

      {turns.map((t, i) => (
        <article key={i} className="space-y-2 rounded-lg border p-3">
          <div className="flex justify-between gap-2">
            <pre className="text-sm whitespace-pre-wrap text-slate-600">{t.sanitized}</pre>
            <button onClick={() => navigator.clipboard.writeText(t.sanitized)} className="self-start text-sm underline">Copy</button>
          </div>
          {t.reply !== undefined && <pre className="rounded bg-slate-100 p-2 text-sm whitespace-pre-wrap">{t.reply}</pre>}
          {!!t.unresolved?.length && <p className="text-sm text-red-700">Could not restore: {t.unresolved.join(", ")}</p>}
        </article>
      ))}

      {waitingForPaste && (
        <div className="space-y-2">
          <p className="text-sm">Copy the text above into your LLM, then paste its reply here.</p>
          <textarea value={pasted} onChange={(e) => setPasted(e.target.value)} rows={4} className="w-full rounded border p-2" />
          <button disabled={!pasted || busy} onClick={restore} className="rounded bg-slate-800 px-4 py-2 text-white disabled:opacity-50">Restore values</button>
        </div>
      )}

      {notes.map((n) => <p key={n} className="text-sm text-amber-700">{n}</p>)}
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}

      {analysis ? (
        <ReviewPanel session={session} analysis={analysis} busy={busy} onSend={send} onCancel={() => setAnalysis(undefined)} />
      ) : (
        <div className="space-y-2">
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={8}
            placeholder="Type or paste text or code, record audio, or drop a PDF, Word or audio file" className="w-full rounded border p-2" />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <MicButton disabled={busy} onError={setError} onAudio={(audio) => addInput(() => api.transcribe(audio))} />
            <input type="file" accept=".pdf,.docx,.wav,.mp3,.m4a,.ogg,.flac,.webm" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
            <button disabled={!text.trim() || !session || busy}
              onClick={() => run(async () => setAnalysis(await api.analyze(session, text)))}
              className="rounded bg-slate-800 px-4 py-2 text-white disabled:opacity-50">{busy ? "Working…" : "Check for sensitive data"}</button>
          </div>
        </div>
      )}
    </main>
  );
}
