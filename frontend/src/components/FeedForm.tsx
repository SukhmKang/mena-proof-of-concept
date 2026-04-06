import { useState } from "react";
import { Feed } from "../lib/api";

type FeedType = "rss" | "google_news" | "tavily" | "nitter";

interface Props {
  initial?: Feed;
  onSave: (data: { name: string; type: FeedType; config: Record<string, unknown> }) => void;
  onCancel: () => void;
}

const GOOGLE_NEWS_URL = (query: string, site: string) => {
  const q = site ? `site:${site} ${query}` : query;
  return `https://news.google.com/rss/search?q=${encodeURIComponent(q + " when:7d")}&hl=en-US&gl=US&ceid=US:en`;
};

const NITTER_RSS = (nitterUrl: string, username: string, search: string) => {
  if (username) return `${nitterUrl || "<NITTER_URL>"}/${username}/rss`;
  if (search) return `${nitterUrl || "<NITTER_URL>"}/search/rss?q=${encodeURIComponent(search)}`;
  return "";
};

export default function FeedForm({ initial, onSave, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [type, setType] = useState<FeedType>((initial?.type as FeedType) ?? "rss");
  const [cfg, setCfg] = useState<Record<string, string>>(
    Object.fromEntries(
      Object.entries(initial?.config ?? {}).map(([k, v]) => [k, String(v)])
    )
  );

  const set = (k: string, v: string) => setCfg((c) => ({ ...c, [k]: v }));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const config: Record<string, unknown> = {};
    Object.entries(cfg).forEach(([k, v]) => {
      if (v !== "") config[k] = k === "max_results" ? Number(v) : v;
    });
    onSave({ name, type, config });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">Name</label>
          <input className="input mt-1" value={name} onChange={(e) => setName(e.target.value)} required />
        </div>
        <div>
          <label className="label">Type</label>
          <select
            className="input mt-1"
            value={type}
            onChange={(e) => { setType(e.target.value as FeedType); setCfg({}); }}
          >
            <option value="rss">RSS</option>
            <option value="google_news">Google News</option>
            <option value="tavily">Tavily</option>
            <option value="nitter">Nitter</option>
          </select>
        </div>
      </div>

      {type === "rss" && (
        <div>
          <label className="label">Feed URL</label>
          <input className="input mt-1" placeholder="https://..." value={cfg.url ?? ""} onChange={(e) => set("url", e.target.value)} required />
        </div>
      )}

      {type === "google_news" && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Search Query</label>
              <input className="input mt-1" placeholder="foreign company UAE Saudi Arabia" value={cfg.query ?? ""} onChange={(e) => set("query", e.target.value)} required />
            </div>
            <div>
              <label className="label">Site Filter <span className="normal-case text-terminal-dim/70">(optional)</span></label>
              <input className="input mt-1" placeholder="zawya.com" value={cfg.site ?? ""} onChange={(e) => set("site", e.target.value)} />
            </div>
          </div>
          {cfg.query && (
            <p className="font-mono text-xs text-terminal-dim break-all">
              RSS: {GOOGLE_NEWS_URL(cfg.query, cfg.site ?? "")}
            </p>
          )}
        </div>
      )}

      {type === "tavily" && (
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="label">Search Query</label>
            <input className="input mt-1" placeholder="MENA investment 2025" value={cfg.query ?? ""} onChange={(e) => set("query", e.target.value)} required />
          </div>
          <div>
            <label className="label">Max Results</label>
            <input className="input mt-1" type="number" min={1} max={20} value={cfg.max_results ?? "10"} onChange={(e) => set("max_results", e.target.value)} />
          </div>
        </div>
      )}

      {type === "nitter" && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Username (timeline)</label>
              <input className="input mt-1" placeholder="username" value={cfg.username ?? ""} onChange={(e) => set("username", e.target.value)} />
            </div>
            <div>
              <label className="label">Search Query</label>
              <input className="input mt-1" placeholder="MENA investment" value={cfg.search ?? ""} onChange={(e) => set("search", e.target.value)} />
            </div>
          </div>
          {(cfg.username || cfg.search) && (
            <p className="font-mono text-xs text-terminal-dim break-all">
              RSS: {NITTER_RSS("", cfg.username ?? "", cfg.search ?? "")}
            </p>
          )}
        </div>
      )}

      <div className="flex gap-2 justify-end pt-2">
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn-primary">{initial ? "Update" : "Create"}</button>
      </div>
    </form>
  );
}
