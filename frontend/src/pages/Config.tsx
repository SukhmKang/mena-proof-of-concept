import { useEffect, useState } from "react";
import { Feed, Filter, PipelineConfig, feeds, filters, configs, generate } from "../lib/api";
import FeedForm from "../components/FeedForm";
import FilterForm from "../components/FilterForm";
import GenerateWithAI from "../components/GenerateWithAI";
import clsx from "clsx";

type Tab = "feeds" | "filters" | "pipelines";

// ---------------------------------------------------------------------------
// Feeds tab
// ---------------------------------------------------------------------------

function FeedsTab() {
  const [list, setList] = useState<Feed[]>([]);
  const [editing, setEditing] = useState<Feed | null | "new">(null);
  const [error, setError] = useState("");

  const load = () => feeds.list().then(setList).catch(() => {});
  useEffect(() => { load(); }, []);

  const handleSave = async (data: { name: string; type: string; config: Record<string, unknown> }) => {
    try {
      if (editing === "new") {
        await feeds.create(data as Parameters<typeof feeds.create>[0]);

      } else if (editing) {
        await feeds.update(editing.id, data as Parameters<typeof feeds.update>[1]);
      }
      setEditing(null);
      load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const handleGenerateFeeds = async (prompt: string, mode: "append" | "replace") => {
    if (mode === "replace") {
      await Promise.all(list.map((f) => feeds.delete(f.id)));
    }
    const { results } = await generate.feeds(prompt);
    await Promise.all(results.map((f) => feeds.create(f as Parameters<typeof feeds.create>[0])));
    load();
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this feed?")) return;
    await feeds.delete(id).catch(() => {});
    load();
  };

  const FEED_TYPE_LABEL: Record<string, string> = {
    rss: "RSS",
    google_news: "GNEWS",
    tavily: "TAVILY",
    nitter: "NITTER",
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="section-header mb-0">Feeds</p>
        <button className="btn-primary" onClick={() => setEditing("new")}>+ New Feed</button>
      </div>

      <GenerateWithAI
        placeholder="e.g. MENA sovereign wealth fund activity and foreign company market entry into UAE and Saudi Arabia"
        onGenerate={handleGenerateFeeds}
      />

      {error && <p className="font-mono text-xs text-terminal-red">{error}</p>}

      {editing && (
        <div className="card p-4">
          <p className="font-mono text-xs text-terminal-dim mb-4">
            {editing === "new" ? "NEW FEED" : `EDITING: ${(editing as Feed).name}`}
          </p>
          <FeedForm
            initial={editing === "new" ? undefined : editing}
            onSave={handleSave}
            onCancel={() => setEditing(null)}
          />
        </div>
      )}

      <div className="space-y-2">
        {list.length === 0 && <p className="font-mono text-xs text-terminal-dim">No feeds configured.</p>}
        {list.map((feed) => (
          <div key={feed.id} className="card p-3 flex items-center gap-3">
            <span className={clsx(
              "font-mono text-xs px-1.5 py-0.5 border rounded-sm flex-shrink-0",
              "border-terminal-amber/50 text-terminal-amber"
            )}>
              {FEED_TYPE_LABEL[feed.type] ?? feed.type}
            </span>
            <div className="flex-1 min-w-0">
              <p className="font-mono text-sm text-terminal-text truncate">{feed.name}</p>
              <p className="font-mono text-xs text-terminal-dim truncate">
                {feed.config?.url as string || feed.config?.query as string || JSON.stringify(feed.config)}
              </p>
            </div>
            <div className="flex gap-2 flex-shrink-0">
              <button className="btn text-xs" onClick={() => setEditing(feed)}>Edit</button>
              <button className="btn text-xs text-terminal-red hover:border-terminal-red" onClick={() => handleDelete(feed.id)}>Del</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Filters tab
// ---------------------------------------------------------------------------

function FiltersTab() {
  const [list, setList] = useState<Filter[]>([]);
  const [editing, setEditing] = useState<Filter | null | "new">(null);
  const [error, setError] = useState("");

  const load = () => filters.list().then(setList).catch(() => {});
  useEffect(() => { load(); }, []);

  const handleSave = async (data: Omit<Filter, "id" | "created_at">) => {
    try {
      if (editing === "new") {
        await filters.create(data);
      } else if (editing) {
        await filters.update(editing.id, data);
      }
      setEditing(null);
      load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this filter?")) return;
    await filters.delete(id).catch(() => {});
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="section-header mb-0">Filter Profiles</p>
        <button className="btn-primary" onClick={() => setEditing("new")}>+ New Filter</button>
      </div>

      {error && <p className="font-mono text-xs text-terminal-red">{error}</p>}

      {editing && (
        <div className="card p-4">
          <p className="font-mono text-xs text-terminal-dim mb-4">
            {editing === "new" ? "NEW FILTER" : `EDITING: ${(editing as Filter).name}`}
          </p>
          <FilterForm
            initial={editing === "new" ? undefined : editing}
            onSave={handleSave}
            onCancel={() => setEditing(null)}
          />
        </div>
      )}

      <div className="space-y-2">
        {list.length === 0 && <p className="font-mono text-xs text-terminal-dim">No filters configured.</p>}
        {list.map((f) => (
          <div key={f.id} className="card p-3 flex items-center gap-3">
            <div className="flex-1 min-w-0">
              <p className="font-mono text-sm text-terminal-text">{f.name}</p>
              <div className="flex gap-3 mt-1">
                {f.keyword_filters.length > 0 && (
                  <span className="font-mono text-xs text-terminal-dim">
                    {f.keyword_filters.length} keyword{f.keyword_filters.length !== 1 ? "s" : ""}
                  </span>
                )}
                {f.semantic_filters.length > 0 && (
                  <span className="font-mono text-xs text-terminal-dim">
                    {f.semantic_filters.length} semantic term{f.semantic_filters.length !== 1 ? "s" : ""}
                  </span>
                )}
                {f.llm_prompt && (
                  <span className="font-mono text-xs text-terminal-amber">LLM</span>
                )}
                <span className="font-mono text-xs text-terminal-dim">batch={f.batch_size}</span>
              </div>
            </div>
            <div className="flex gap-2 flex-shrink-0">
              <button className="btn text-xs" onClick={() => setEditing(f)}>Edit</button>
              <button className="btn text-xs text-terminal-red hover:border-terminal-red" onClick={() => handleDelete(f.id)}>Del</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Pipeline configs tab
// ---------------------------------------------------------------------------

interface PipelineFormState {
  name: string;
  feed_ids: number[];
  filter_id: number | null;
}

function PipelinesTab() {
  const [list, setList] = useState<PipelineConfig[]>([]);
  const [feedList, setFeedList] = useState<Feed[]>([]);
  const [filterList, setFilterList] = useState<Filter[]>([]);
  const [editing, setEditing] = useState<PipelineConfig | null | "new">(null);
  const [form, setForm] = useState<PipelineFormState>({ name: "", feed_ids: [], filter_id: null });
  const [error, setError] = useState("");

  const load = () =>
    Promise.all([configs.list(), feeds.list(), filters.list()]).then(([c, f, fl]) => {
      setList(c); setFeedList(f); setFilterList(fl);
    });
  useEffect(() => { load(); }, []);

  const startEdit = (cfg: PipelineConfig | "new") => {
    if (cfg === "new") {
      setForm({ name: "", feed_ids: [], filter_id: null });
    } else {
      setForm({ name: cfg.name, feed_ids: cfg.feed_ids, filter_id: cfg.filter_id });
    }
    setEditing(cfg);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editing === "new") {
        await configs.create(form);
      } else if (editing) {
        await configs.update(editing.id, form);
      }
      setEditing(null);
      load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this pipeline config?")) return;
    await configs.delete(id).catch(() => {});
    load();
  };

  const toggleFeed = (id: number) =>
    setForm((f) => ({
      ...f,
      feed_ids: f.feed_ids.includes(id) ? f.feed_ids.filter((x) => x !== id) : [...f.feed_ids, id],
    }));

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="section-header mb-0">Pipeline Configs</p>
        <button className="btn-primary" onClick={() => startEdit("new")}>+ New Pipeline</button>
      </div>

      {error && <p className="font-mono text-xs text-terminal-red">{error}</p>}

      {editing && (
        <div className="card p-4">
          <p className="font-mono text-xs text-terminal-dim mb-4">
            {editing === "new" ? "NEW PIPELINE" : `EDITING: ${(editing as PipelineConfig).name}`}
          </p>
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label className="label">Name</label>
              <input className="input mt-1" value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} required />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="label">Feeds (select multiple)</label>
                {feedList.length > 0 && (
                  <button
                    type="button"
                    className="btn text-xs"
                    onClick={() =>
                      setForm((f) => ({
                        ...f,
                        feed_ids: f.feed_ids.length === feedList.length ? [] : feedList.map((fd) => fd.id),
                      }))
                    }
                  >
                    {form.feed_ids.length === feedList.length ? "Deselect All" : "Select All"}
                  </button>
                )}
              </div>
              <div className="mt-2 space-y-1 max-h-40 overflow-y-auto border border-terminal-border rounded-sm p-2 bg-terminal-bg">
                {feedList.length === 0 && (
                  <p className="font-mono text-xs text-terminal-dim">No feeds available. Create feeds first.</p>
                )}
                {feedList.map((feed) => (
                  <label key={feed.id} className="flex items-center gap-2 cursor-pointer group">
                    <input
                      type="checkbox"
                      checked={form.feed_ids.includes(feed.id)}
                      onChange={() => toggleFeed(feed.id)}
                      className="accent-amber-500"
                    />
                    <span className="font-mono text-xs text-terminal-text group-hover:text-terminal-amber-bright transition-colors">
                      {feed.name}
                      <span className="text-terminal-dim ml-2">({feed.type})</span>
                    </span>
                  </label>
                ))}
              </div>
            </div>

            <div>
              <label className="label">Filter Profile</label>
              <select
                className="input mt-1"
                value={form.filter_id ?? ""}
                onChange={(e) => setForm((f) => ({ ...f, filter_id: e.target.value ? Number(e.target.value) : null }))}
              >
                <option value="">— None —</option>
                {filterList.map((fl) => (
                  <option key={fl.id} value={fl.id}>{fl.name}</option>
                ))}
              </select>
            </div>

            <div className="flex gap-2 justify-end pt-2">
              <button type="button" className="btn" onClick={() => setEditing(null)}>Cancel</button>
              <button type="submit" className="btn-primary">{editing === "new" ? "Create" : "Update"}</button>
            </div>
          </form>
        </div>
      )}

      <div className="space-y-2">
        {list.length === 0 && <p className="font-mono text-xs text-terminal-dim">No pipeline configs yet.</p>}
        {list.map((cfg) => {
          const feedNames = cfg.feed_ids
            .map((id) => feedList.find((f) => f.id === id)?.name ?? `#${id}`)
            .join(", ");
          const filterName = cfg.filter_id
            ? filterList.find((f) => f.id === cfg.filter_id)?.name ?? `#${cfg.filter_id}`
            : "—";
          return (
            <div key={cfg.id} className="card p-3 flex items-start gap-3">
              <div className="flex-1 min-w-0">
                <p className="font-mono text-sm text-terminal-text">{cfg.name}</p>
                <p className="font-mono text-xs text-terminal-dim truncate mt-0.5">
                  Feeds: {feedNames || "none"}
                </p>
                <p className="font-mono text-xs text-terminal-dim">
                  Filter: {filterName}
                </p>
              </div>
              <div className="flex gap-2 flex-shrink-0">
                <button className="btn text-xs" onClick={() => startEdit(cfg)}>Edit</button>
                <button className="btn text-xs text-terminal-red hover:border-terminal-red" onClick={() => handleDelete(cfg.id)}>Del</button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Config page
// ---------------------------------------------------------------------------

export default function Config() {
  const [tab, setTab] = useState<Tab>("feeds");

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <h1 className="font-display text-lg font-semibold text-terminal-text tracking-wide">
        CONFIGURATION
      </h1>

      <div className="flex gap-1 border-b border-terminal-border">
        {(["feeds", "filters", "pipelines"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={clsx(
              "px-4 py-2 text-xs font-mono uppercase tracking-widest transition-colors border-b-2 -mb-px",
              tab === t
                ? "border-terminal-amber text-terminal-amber-bright"
                : "border-transparent text-terminal-dim hover:text-terminal-text"
            )}
          >
            {t}
          </button>
        ))}
      </div>

      <div>
        {tab === "feeds" && <FeedsTab />}
        {tab === "filters" && <FiltersTab />}
        {tab === "pipelines" && <PipelinesTab />}
      </div>
    </div>
  );
}
