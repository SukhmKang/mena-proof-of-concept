import { useEffect, useState } from "react";
import { ArticleStats, PipelineConfig, articles, configs } from "../lib/api";
import PipelineRunner from "../components/PipelineRunner";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="card p-4 space-y-1">
      <p className="label">{label}</p>
      <p className="font-mono text-2xl font-semibold text-terminal-amber-bright">{value}</p>
      {sub && <p className="font-mono text-xs text-terminal-dim">{sub}</p>}
    </div>
  );
}

function CustomTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number; name: string }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-terminal-surface border border-terminal-border rounded-sm p-2 font-mono text-xs">
      <p className="text-terminal-dim mb-1">{label}</p>
      {payload.map((p) => (
        <p key={p.name} className="text-terminal-amber-bright">
          {p.name}: {p.value}
        </p>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const [stats, setStats] = useState<ArticleStats | null>(null);
  const [cfgs, setCfgs] = useState<PipelineConfig[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([articles.stats(), configs.list()])
      .then(([s, c]) => { setStats(s); setCfgs(c); })
      .finally(() => setLoading(false));
  }, []);

  const refresh = () => {
    articles.stats().then(setStats).catch(() => {});
  };

  if (loading) {
    return (
      <div className="p-8 font-mono text-terminal-dim text-sm animate-pulse">
        Loading…
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6 max-w-6xl mx-auto">
      <div className="flex items-center justify-between">
        <h1 className="font-display text-lg font-semibold text-terminal-text tracking-wide">
          INTELLIGENCE FEED
        </h1>
        <span className="font-mono text-xs text-terminal-dim">
          {new Date().toUTCString().slice(0, 25)}
        </span>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-4">
        <StatCard label="Articles Today" value={stats?.today ?? 0} />
        <StatCard
          label="Avg Score (all time)"
          value={stats?.avg_score != null ? stats.avg_score.toFixed(3) : "—"}
        />
        <StatCard label="Active Pipelines" value={cfgs.length} />
      </div>

      {/* Sparkline chart */}
      {stats?.daily && stats.daily.length > 0 && (
        <div className="card p-4">
          <p className="section-header">7-day Article Volume + Avg Score</p>
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={stats.daily} margin={{ top: 4, right: 8, bottom: 0, left: -20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#252528" />
              <XAxis
                dataKey="date"
                tick={{ fontSize: 10, fontFamily: "monospace", fill: "#6b6b72" }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                yAxisId="count"
                tick={{ fontSize: 10, fontFamily: "monospace", fill: "#6b6b72" }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                yAxisId="score"
                orientation="right"
                domain={[0, 1]}
                tick={{ fontSize: 10, fontFamily: "monospace", fill: "#6b6b72" }}
                tickLine={false}
                axisLine={false}
              />
              <Tooltip content={<CustomTooltip />} />
              <Line
                yAxisId="count"
                type="monotone"
                dataKey="count"
                name="articles"
                stroke="#d97706"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 3 }}
              />
              <Line
                yAxisId="score"
                type="monotone"
                dataKey="avg_score"
                name="avg score"
                stroke="#16a34a"
                strokeWidth={1.5}
                dot={false}
                strokeDasharray="4 2"
                activeDot={{ r: 3 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Pipeline runners */}
      {cfgs.length > 0 && (
        <div>
          <p className="section-header">Pipeline Runs</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {cfgs.map((cfg) => (
              <PipelineRunner
                key={cfg.id}
                configId={cfg.id}
                configName={cfg.name}
              />
            ))}
          </div>
        </div>
      )}

      {cfgs.length === 0 && (
        <div className="card p-6 text-center">
          <p className="font-mono text-sm text-terminal-dim">
            No pipeline configs yet.{" "}
            <a href="/config" className="text-terminal-amber hover:underline">
              Create one in Config →
            </a>
          </p>
        </div>
      )}
    </div>
  );
}
