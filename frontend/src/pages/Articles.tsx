import { useEffect, useState, useCallback } from "react";
import { Article, PipelineConfig, articles, configs } from "../lib/api";
import ArticleCard from "../components/ArticleCard";

interface Filters {
  config_id: string;
  min_score: string;
  max_score: string;
  date_from: string;
  date_to: string;
  passed_only: boolean;
}

const DEFAULT_FILTERS: Filters = {
  config_id: "",
  min_score: "",
  max_score: "",
  date_from: "",
  date_to: "",
  passed_only: false,
};

const PAGE_SIZE = 50;

export default function Articles() {
  const [cfgList, setCfgList] = useState<PipelineConfig[]>([]);
  const [articleList, setArticleList] = useState<Article[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [f, setF] = useState<Filters>(DEFAULT_FILTERS);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    configs.list().then(setCfgList).catch(() => {});
  }, []);

  const load = useCallback(
    (o = 0) => {
      setLoading(true);
      const params: Record<string, unknown> = { limit: PAGE_SIZE, offset: o };
      if (f.config_id) params.config_id = Number(f.config_id);
      if (f.min_score) params.min_score = Number(f.min_score);
      if (f.max_score) params.max_score = Number(f.max_score);
      if (f.date_from) params.date_from = f.date_from;
      if (f.date_to) params.date_to = f.date_to;
      if (f.passed_only) params.passed_only = true;

      articles
        .list(params)
        .then((data) => {
          setArticleList(data);
          setTotal(data.length < PAGE_SIZE && o === 0 ? data.length : total);
          setOffset(o);
        })
        .catch(() => {})
        .finally(() => setLoading(false));
    },
    [f, total]
  );

  useEffect(() => {
    load(0);
  }, [f]);

  const set = (key: keyof Filters, val: string | boolean) =>
    setF((prev) => ({ ...prev, [key]: val }));

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-5">
      <h1 className="font-display text-lg font-semibold text-terminal-text tracking-wide">
        ARTICLES
      </h1>

      {/* Filter bar */}
      <div className="card p-4 grid grid-cols-2 md:grid-cols-4 gap-3">
        <div>
          <label className="label">Pipeline</label>
          <select className="input mt-1" value={f.config_id} onChange={(e) => set("config_id", e.target.value)}>
            <option value="">All configs</option>
            {cfgList.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="label">Min Score</label>
            <input
              className="input mt-1"
              type="number"
              step={1}
              min={1}
              max={5}
              placeholder="1"
              value={f.min_score}
              onChange={(e) => set("min_score", e.target.value)}
            />
          </div>
          <div>
            <label className="label">Max Score</label>
            <input
              className="input mt-1"
              type="number"
              step={1}
              min={1}
              max={5}
              placeholder="5"
              value={f.max_score}
              onChange={(e) => set("max_score", e.target.value)}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="label">From</label>
            <input className="input mt-1" type="date" value={f.date_from} onChange={(e) => set("date_from", e.target.value)} />
          </div>
          <div>
            <label className="label">To</label>
            <input className="input mt-1" type="date" value={f.date_to} onChange={(e) => set("date_to", e.target.value)} />
          </div>
        </div>

        <div className="flex flex-col justify-between">
          <label className="flex items-center gap-2 cursor-pointer mt-5">
            <input
              type="checkbox"
              checked={f.passed_only}
              onChange={(e) => set("passed_only", e.target.checked)}
              className="accent-amber-500"
            />
            <span className="font-mono text-xs text-terminal-text">Passed filters only</span>
          </label>
          <button className="btn text-xs" onClick={() => setF(DEFAULT_FILTERS)}>
            Reset
          </button>
        </div>
      </div>

      {/* Results header */}
      <div className="flex items-center justify-between">
        <p className="font-mono text-xs text-terminal-dim">
          {loading ? "Loading…" : `${articleList.length} articles`}
        </p>
        <div className="flex gap-2">
          {offset > 0 && (
            <button className="btn text-xs" onClick={() => load(offset - PAGE_SIZE)}>← Prev</button>
          )}
          {articleList.length === PAGE_SIZE && (
            <button className="btn text-xs" onClick={() => load(offset + PAGE_SIZE)}>Next →</button>
          )}
        </div>
      </div>

      {/* Article list */}
      <div className="space-y-2">
        {!loading && articleList.length === 0 && (
          <div className="card p-6 text-center">
            <p className="font-mono text-sm text-terminal-dim">
              No articles found. Run a pipeline to collect articles.
            </p>
          </div>
        )}
        {articleList.map((a) => (
          <ArticleCard key={a.id} article={a} />
        ))}
      </div>
    </div>
  );
}
