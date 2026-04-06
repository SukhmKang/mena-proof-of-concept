import { useState } from "react";
import clsx from "clsx";
import { Article } from "../lib/api";

interface Props {
  article: Article;
}

function ScoreBadge({ score }: { score: number | null }) {
  if (score === null) return null;
  const s = Math.round(score);
  const color =
    s >= 4
      ? "border-terminal-green text-terminal-green"
      : s === 3
      ? "border-terminal-amber text-terminal-amber-bright"
      : "border-terminal-muted text-terminal-dim";
  return (
    <span className={clsx("badge-score", color)}>
      {s}/5
    </span>
  );
}

function FilterPip({ passed, label }: { passed: boolean | null; label: string }) {
  if (passed === null) return null;
  return (
    <span
      className={clsx(
        "text-xs font-mono px-1 py-0.5 rounded-sm border",
        passed
          ? "border-terminal-green/40 text-terminal-green"
          : "border-terminal-red/40 text-terminal-dim line-through"
      )}
    >
      {label}
    </span>
  );
}

export default function ArticleCard({ article }: Props) {
  const [expanded, setExpanded] = useState(false);

  const domain = (() => {
    try {
      return new URL(article.url).hostname.replace("www.", "");
    } catch {
      return article.url;
    }
  })();

  const pubDate = article.published_at
    ? new Date(article.published_at).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : null;

  return (
    <article className="card p-4 space-y-2 hover:border-terminal-muted transition-colors">
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          <a
            href={article.url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-display text-sm font-medium text-terminal-text hover:text-terminal-amber-bright transition-colors leading-snug"
          >
            {article.title || article.url}
          </a>
        </div>
        <ScoreBadge score={article.score} />
      </div>

      <div className="flex items-center gap-3 flex-wrap">
        <span className="font-mono text-xs text-terminal-dim">{domain}</span>
        {pubDate && (
          <span className="font-mono text-xs text-terminal-dim">{pubDate}</span>
        )}
        <FilterPip passed={article.passed_keyword} label="KW" />
        <FilterPip passed={article.passed_semantic} label="SEM" />
        <FilterPip passed={article.passed_llm} label="LLM" />
        {article.article_tags?.map((tag) => (
          <span key={tag} className="font-mono text-xs px-1.5 py-0.5 border border-terminal-amber/40 rounded-sm text-terminal-amber">
            {tag}
          </span>
        ))}
      </div>

      {article.score_reasoning && (
        <button
          onClick={() => setExpanded((x) => !x)}
          className="text-xs font-mono text-terminal-amber hover:text-terminal-amber-bright transition-colors"
        >
          {expanded ? "▲ hide reasoning" : "▼ reasoning"}
        </button>
      )}

      {expanded && article.score_reasoning && (
        <p className="text-xs font-mono text-terminal-dim bg-terminal-bg border border-terminal-border rounded-sm p-2 leading-relaxed">
          {article.score_reasoning}
        </p>
      )}

      {expanded && article.content && (
        <p className="text-xs text-terminal-dim leading-relaxed line-clamp-4">
          {article.content}
        </p>
      )}
    </article>
  );
}
