import { useEffect, useRef, useState } from "react";
import { pipeline, PipelineStatus } from "../lib/api";
import clsx from "clsx";

interface Props {
  configId: number;
  configName: string;
}

export default function PipelineRunner({ configId, configName }: Props) {
  const [status, setStatus] = useState<PipelineStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPoll = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const startPoll = () => {
    stopPoll();
    pollRef.current = setInterval(async () => {
      try {
        const s = await pipeline.status(configId);
        setStatus(s);
        if (s.status !== "running") stopPoll();
      } catch {
        stopPoll();
      }
    }, 2000);
  };

  useEffect(() => {
    // Fetch initial status
    pipeline.status(configId).then(setStatus).catch(() => {});
    return stopPoll;
  }, [configId]);

  const handleRun = async () => {
    setLoading(true);
    try {
      await pipeline.run(configId);
      setStatus({ status: "running", message: "Pipeline starting…" });
      startPoll();
    } catch (e: unknown) {
      setStatus({ status: "error", message: e instanceof Error ? e.message : String(e) });
    } finally {
      setLoading(false);
    }
  };

  const isRunning = status?.status === "running" || loading;

  return (
    <div className="card p-4 space-y-3">
      <div className="flex items-center justify-between">
        <span className="font-mono text-sm text-terminal-text truncate">{configName}</span>
        <span className="font-mono text-xs text-terminal-dim">ID:{configId}</span>
      </div>

      <div className="flex items-center gap-3">
        <button
          className="btn-primary"
          onClick={handleRun}
          disabled={isRunning}
        >
          {isRunning ? "RUNNING…" : "▶ RUN"}
        </button>
        <button
          className="btn text-xs"
          disabled={isRunning}
          onClick={async () => {
            setLoading(true);
            try {
              await pipeline.reprocess(configId);
              setStatus({ status: "running", message: "Reprocessing…" });
              startPoll();
            } catch (e: unknown) {
              setStatus({ status: "error", message: e instanceof Error ? e.message : String(e) });
            } finally {
              setLoading(false);
            }
          }}
        >
          ↺ REPROCESS
        </button>

        {status && (
          <div className="flex items-center gap-2 min-w-0">
            <span
              className={clsx("w-2 h-2 rounded-full flex-shrink-0", {
                "bg-terminal-amber animate-pulse": status.status === "running",
                "bg-terminal-green": status.status === "done",
                "bg-terminal-red": status.status === "error",
                "bg-terminal-muted": status.status === "idle",
              })}
            />
            <span className="font-mono text-xs text-terminal-dim truncate">
              {status.message}
            </span>
          </div>
        )}
      </div>

      {status?.status === "done" && status.articles_added !== undefined && (
        <p className="font-mono text-xs text-terminal-amber">
          +{status.articles_added} articles added
        </p>
      )}
    </div>
  );
}
