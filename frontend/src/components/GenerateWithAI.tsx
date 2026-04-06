import { useState } from "react";
import clsx from "clsx";

interface Props {
  placeholder?: string;
  onGenerate: (prompt: string, mode: "append" | "replace") => Promise<void>;
}

export default function GenerateWithAI({ placeholder, onGenerate }: Props) {
  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState<"append" | "replace">("append");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handle = async () => {
    if (!prompt.trim()) return;
    setLoading(true);
    setError("");
    try {
      await onGenerate(prompt.trim(), mode);
      setPrompt("");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="border border-terminal-amber/30 rounded-sm bg-terminal-amber-dim/10 p-3 space-y-2 mt-2">
      <div className="flex items-center justify-between">
        <p className="font-mono text-xs text-terminal-amber">✦ Generate with AI</p>
        <div className="flex items-center gap-1 bg-terminal-bg border border-terminal-border rounded-sm p-0.5">
          {(["append", "replace"] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={clsx(
                "px-2 py-0.5 font-mono text-xs rounded-sm transition-colors",
                mode === m
                  ? "bg-terminal-amber text-black"
                  : "text-terminal-dim hover:text-terminal-text"
              )}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
      <textarea
        className="input text-xs w-full h-20 resize-y"
        placeholder={placeholder ?? "Describe what you want to track…"}
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && e.metaKey) {
            e.preventDefault();
            handle();
          }
        }}
        disabled={loading}
      />
      <div className="flex items-center justify-between">
        <p className="font-mono text-xs text-terminal-dim">⌘↵ to submit</p>
        <button
          type="button"
          className="btn-primary text-xs"
          onClick={handle}
          disabled={loading || !prompt.trim()}
        >
          {loading ? "Generating…" : "Generate"}
        </button>
      </div>
      {error && <p className="font-mono text-xs text-terminal-red">{error}</p>}
    </div>
  );
}
