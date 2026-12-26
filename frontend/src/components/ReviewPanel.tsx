import { useEffect, useState } from "react";
import { api, type Analysis, type Review } from "../api/client";

type Props = {
  session: string; analysis: Analysis; busy: boolean;
  onSend: (review: Review) => void; onCancel: () => void;
};

export default function ReviewPanel({ session, analysis, busy, onSend, onCancel }: Props) {
  const [rejected, setRejected] = useState<number[]>([]);
  const [added, setAdded] = useState<string[]>([]);
  const [extra, setExtra] = useState("");
  const [redacted, setRedacted] = useState(analysis.redacted);
  const [stale, setStale] = useState(false);
  const [error, setError] = useState("");
  const review: Review = { message_id: analysis.message_id, rejected, added };

  // The preview always comes from the server, so it matches exactly what will be sent
  useEffect(() => {
    let current = true;
    setStale(true);
    api.preview(session, review)
      .then((r) => { if (current) { setRedacted(r.redacted); setStale(false); setError(""); } })
      .catch((e) => current && setError(e.message));
    return () => { current = false; };
  }, [rejected, added]);

  const toggle = (id: number) =>
    setRejected((r) => (r.includes(id) ? r.filter((x) => x !== id) : [...r, id]));

  const addValue = () => {
    if (extra.trim()) setAdded((a) => [...a, extra]);
    setExtra("");
  };

  return (
    <section className="space-y-3 rounded-lg border border-amber-400 bg-amber-50 p-4">
      <h2 className="font-semibold">Review before sending</h2>
      {analysis.warnings.map((w) => <p key={w} className="text-sm text-red-700">{w}</p>)}
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <h3 className="text-sm font-medium">Original (stays on this device)</h3>
          <pre className="max-h-72 overflow-auto rounded bg-white p-2 text-sm whitespace-pre-wrap">
            {analysis.segments.map((s, i) =>
              s.id === undefined ? <span key={i}>{s.text}</span> : (
                <mark key={i} className={rejected.includes(s.id) ? "bg-slate-200" : "bg-amber-300"}>{s.text}</mark>
              ))}
          </pre>
        </div>
        <div>
          <h3 className="text-sm font-medium">Will be sent</h3>
          <pre className="max-h-72 overflow-auto rounded bg-white p-2 text-sm whitespace-pre-wrap">{redacted}</pre>
        </div>
      </div>
      {analysis.detections.length === 0 && <p className="text-sm">Nothing was detected. Please check the text yourself.</p>}
      <ul className="space-y-1">
        {analysis.detections.map((d) => (
          <li key={d.id}>
            <label className="flex flex-wrap items-center gap-2 text-sm">
              <input type="checkbox" checked={!rejected.includes(d.id)} onChange={() => toggle(d.id)} />
              <b>{d.label}</b>
              <code className="max-w-xs truncate">{d.value}</code>
              <span className="text-slate-600">found by {d.detectors.join(" + ")}, confidence {Math.round(d.score * 100)}%</span>
            </label>
          </li>
        ))}
      </ul>
      <p className="text-xs text-slate-600">Unticking marks a false positive for the rest of this session.</p>
      <div className="flex flex-wrap items-center gap-2">
        <input value={extra} onChange={(e) => setExtra(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addValue()}
          placeholder="Also hide this exact text" className="rounded border bg-white px-2 py-1 text-sm" />
        <button onClick={addValue} className="rounded border bg-white px-3 py-1 text-sm">Add</button>
        {added.map((a, i) => (
          <button key={i} onClick={() => setAdded(added.filter((_, j) => j !== i))} className="rounded-full bg-white px-2 text-sm">
            {a} ✕
          </button>
        ))}
      </div>
      {error && <p className="text-sm text-red-700">{error}</p>}
      <div className="flex gap-2">
        <button disabled={busy || stale} onClick={() => onSend(review)}
          className="rounded bg-emerald-700 px-4 py-2 text-white disabled:opacity-50">
          {busy ? "Working…" : "Approve and send"}
        </button>
        <button disabled={busy} onClick={onCancel} className="rounded border px-4 py-2">Cancel</button>
      </div>
    </section>
  );
}
