import { useEffect, useRef, useState } from "react";

type Props = { disabled: boolean; onAudio: (audio: Blob) => void; onError: (message: string) => void };

export default function MicButton({ disabled, onAudio, onError }: Props) {
  const [recording, setRecording] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);

  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
      const chunks: Blob[] = [];
      const r = new MediaRecorder(stream);
      r.ondataavailable = (e) => chunks.push(e.data);
      r.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        onAudio(new Blob(chunks, { type: r.mimeType }));
      };
      r.start();
      recorder.current = r;
      setRecording(true);
    } catch {
      onError("Could not use the microphone. Allow microphone access in the browser and try again.");
    }
  };

  const stop = () => { recorder.current?.stop(); setRecording(false); };

  // Release the microphone if the input box is closed while recording
  useEffect(() => () => {
    const r = recorder.current;
    if (r && r.state !== "inactive") { r.onstop = null; r.stream.getTracks().forEach((t) => t.stop()); }
  }, []);

  return (
    <button type="button" onClick={recording ? stop : start} disabled={disabled && !recording}
      className={`rounded border px-3 py-2 text-sm disabled:opacity-50 ${recording ? "border-red-600 bg-red-600 text-white" : ""}`}>
      {recording ? "● Recording… click to stop" : "🎤 Record"}
    </button>
  );
}
