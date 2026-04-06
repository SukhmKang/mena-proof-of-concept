import ReactMarkdown from "react-markdown";
import { Report } from "../lib/api";

interface Props {
  report: Report;
  onDelete?: (id: number) => void;
}

export default function ReportViewer({ report, onDelete }: Props) {
  const date = new Date(report.created_at).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <div className="card p-6 space-y-4">
      <div className="flex items-center justify-between border-b border-terminal-border pb-3">
        <div>
          <span className="font-mono text-xs text-terminal-dim">Generated</span>
          <p className="font-mono text-xs text-terminal-text">{date}</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="font-mono text-xs text-terminal-dim">
            {report.days_back}d window
          </span>
          {onDelete && (
            <button
              onClick={() => onDelete(report.id)}
              className="font-mono text-xs text-terminal-red hover:text-red-400 transition-colors"
            >
              DELETE
            </button>
          )}
        </div>
      </div>

      <div className="prose prose-invert prose-sm max-w-none
        prose-headings:font-display prose-headings:text-terminal-text
        prose-h1:text-lg prose-h2:text-base prose-h2:text-terminal-amber prose-h2:border-b prose-h2:border-terminal-border prose-h2:pb-1
        prose-p:text-terminal-text prose-p:leading-relaxed
        prose-li:text-terminal-text prose-li:leading-relaxed
        prose-a:text-terminal-amber prose-a:no-underline hover:prose-a:underline
        prose-strong:text-terminal-amber-bright
        prose-code:font-mono prose-code:text-terminal-amber prose-code:bg-terminal-bg prose-code:px-1
        prose-hr:border-terminal-border">
        <ReactMarkdown>{report.content}</ReactMarkdown>
      </div>
    </div>
  );
}
