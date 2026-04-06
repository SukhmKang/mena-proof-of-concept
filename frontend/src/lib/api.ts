const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface Feed {
  id: number;
  name: string;
  type: "rss" | "google_news" | "tavily" | "nitter";
  config: Record<string, unknown>;
  created_at: string;
}

export interface SemanticFilterItem {
  term: string;
  threshold: number;
}

export interface Filter {
  id: number;
  name: string;
  keyword_filters: string[];
  semantic_filters: SemanticFilterItem[];
  keyword_enabled: boolean;
  semantic_enabled: boolean;
  llm_prompt: string;
  batch_size: number;
  tags: string[];
  created_at: string;
}

export interface PipelineConfig {
  id: number;
  name: string;
  feed_ids: number[];
  filter_id: number | null;
  created_at: string;
}

export interface Article {
  id: number;
  pipeline_config_id: number;
  title: string;
  url: string;
  content: string;
  published_at: string | null;
  fetched_at: string;
  score: number | null;
  score_reasoning: string;
  passed_keyword: boolean | null;
  passed_semantic: boolean | null;
  passed_llm: boolean | null;
  article_tags: string[];
}

export interface ArticleStats {
  total: number;
  today: number;
  avg_score: number | null;
  daily: { date: string; count: number; avg_score: number | null }[];
}

export interface Report {
  id: number;
  pipeline_config_id: number;
  days_back: number;
  content: string;
  created_at: string;
}

export interface PipelineStatus {
  status: "idle" | "running" | "done" | "error";
  message: string;
  started_at?: string;
  finished_at?: string;
  articles_added?: number;
  error?: string;
}

// ---------------------------------------------------------------------------
// Feeds
// ---------------------------------------------------------------------------

export const feeds = {
  list: () => request<Feed[]>("/feeds/"),
  get: (id: number) => request<Feed>(`/feeds/${id}`),
  create: (body: Omit<Feed, "id" | "created_at">) =>
    request<Feed>("/feeds/", { method: "POST", body: JSON.stringify(body) }),
  update: (id: number, body: Partial<Omit<Feed, "id" | "created_at">>) =>
    request<Feed>(`/feeds/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  delete: (id: number) =>
    request<void>(`/feeds/${id}`, { method: "DELETE" }),
};

// ---------------------------------------------------------------------------
// Filters
// ---------------------------------------------------------------------------

export const filters = {
  list: () => request<Filter[]>("/filters/"),
  get: (id: number) => request<Filter>(`/filters/${id}`),
  create: (body: Omit<Filter, "id" | "created_at">) =>
    request<Filter>("/filters/", { method: "POST", body: JSON.stringify(body) }),
  update: (id: number, body: Partial<Omit<Filter, "id" | "created_at">>) =>
    request<Filter>(`/filters/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  delete: (id: number) =>
    request<void>(`/filters/${id}`, { method: "DELETE" }),
};

// ---------------------------------------------------------------------------
// Pipeline configs
// ---------------------------------------------------------------------------

export const configs = {
  list: () => request<PipelineConfig[]>("/configs/"),
  get: (id: number) => request<PipelineConfig>(`/configs/${id}`),
  create: (body: Omit<PipelineConfig, "id" | "created_at">) =>
    request<PipelineConfig>("/configs/", { method: "POST", body: JSON.stringify(body) }),
  update: (id: number, body: Partial<Omit<PipelineConfig, "id" | "created_at">>) =>
    request<PipelineConfig>(`/configs/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  delete: (id: number) =>
    request<void>(`/configs/${id}`, { method: "DELETE" }),
};

// ---------------------------------------------------------------------------
// Articles
// ---------------------------------------------------------------------------

export interface ArticleQuery {
  config_id?: number;
  min_score?: number;
  max_score?: number;
  date_from?: string;
  date_to?: string;
  passed_only?: boolean;
  limit?: number;
  offset?: number;
}

export const articles = {
  list: (params: ArticleQuery = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null) q.set(k, String(v));
    });
    return request<Article[]>(`/articles/?${q}`);
  },
  stats: (config_id?: number) => {
    const q = config_id ? `?config_id=${config_id}` : "";
    return request<ArticleStats>(`/articles/stats${q}`);
  },
};

// ---------------------------------------------------------------------------
// Pipeline
// ---------------------------------------------------------------------------

export const pipeline = {
  run: (configId: number) =>
    request<{ detail: string }>(`/pipeline/${configId}/run`, { method: "POST" }),
  reprocess: (configId: number) =>
    request<{ detail: string }>(`/pipeline/${configId}/reprocess`, { method: "POST" }),
  status: (configId: number) =>
    request<PipelineStatus>(`/pipeline/${configId}/status`),
};

// ---------------------------------------------------------------------------
// Generate
// ---------------------------------------------------------------------------

export type GenerateType = "feeds" | "keywords" | "semantic_filters";

export const generate = {
  feeds: (prompt: string) =>
    request<{ type: "feeds"; results: Omit<Feed, "id" | "created_at">[] }>(
      "/generate/",
      { method: "POST", body: JSON.stringify({ prompt, type: "feeds" }) }
    ),
  keywords: (prompt: string) =>
    request<{ type: "keywords"; results: string[] }>(
      "/generate/",
      { method: "POST", body: JSON.stringify({ prompt, type: "keywords" }) }
    ),
  semanticFilters: (prompt: string) =>
    request<{ type: "semantic_filters"; results: SemanticFilterItem[] }>(
      "/generate/",
      { method: "POST", body: JSON.stringify({ prompt, type: "semantic_filters" }) }
    ),
};

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

export const reports = {
  list: () => request<Report[]>("/reports/"),
  get: (id: number) => request<Report>(`/reports/${id}`),
  generate: (body: { pipeline_config_id: number; days_back: number }) =>
    request<Report>("/reports/generate", { method: "POST", body: JSON.stringify(body) }),
  delete: (id: number) =>
    request<void>(`/reports/${id}`, { method: "DELETE" }),
};
