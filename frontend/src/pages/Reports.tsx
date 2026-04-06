import { useEffect, useState } from "react";
import { Report, PipelineConfig, reports, configs } from "../lib/api";
import ReportViewer from "../components/ReportViewer";

export default function Reports() {
  const [cfgList, setCfgList] = useState<PipelineConfig[]>([]);
  const [reportList, setReportList] = useState<Report[]>([]);
  const [selected, setSelected] = useState<Report | null>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  // Generate form state
  const [configId, setConfigId] = useState<string>("");
  const [daysBack, setDaysBack] = useState(7);

  const loadReports = () => reports.list().then(setReportList).catch(() => {});

  useEffect(() => {
    Promise.all([configs.list(), reports.list()])
      .then(([c, r]) => {
        setCfgList(c);
        setReportList(r);
        if (c.length > 0) setConfigId(String(c[0].id));
      })
      .catch(() => {});
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!configId) return;
    setGenerating(true);
    setError("");
    try {
      const report = await reports.generate({
        pipeline_config_id: Number(configId),
        days_back: daysBack,
      });
      setReportList((prev) => [report, ...prev]);
      setSelected(report);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this report?")) return;
    await reports.delete(id).catch(() => {});
    setReportList((prev) => prev.filter((r) => r.id !== id));
    if (selected?.id === id) setSelected(null);
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <h1 className="font-display text-lg font-semibold text-terminal-text tracking-wide">
        REPORTS
      </h1>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Left panel: generate + list */}
        <div className="space-y-4">
          {/* Generate form */}
          <div className="card p-4 space-y-3">
            <p className="section-header">Generate Report</p>
            <form onSubmit={handleGenerate} className="space-y-3">
              <div>
                <label className="label">Pipeline Config</label>
                <select
                  className="input mt-1"
                  value={configId}
                  onChange={(e) => setConfigId(e.target.value)}
                  required
                >
                  <option value="">Select…</option>
                  {cfgList.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label">Days Back</label>
                <input
                  className="input mt-1"
                  type="number"
                  min={1}
                  max={90}
                  value={daysBack}
                  onChange={(e) => setDaysBack(Number(e.target.value))}
                />
              </div>
              {error && <p className="font-mono text-xs text-terminal-red">{error}</p>}
              <button type="submit" className="btn-primary w-full" disabled={generating || !configId}>
                {generating ? "Generating…" : "▶ Generate"}
              </button>
              {generating && (
                <p className="font-mono text-xs text-terminal-amber animate-pulse text-center">
                  Synthesizing with Claude…
                </p>
              )}
            </form>
          </div>

          {/* Past reports list */}
          <div className="card p-3 space-y-1">
            <p className="section-header">Past Reports</p>
            {reportList.length === 0 && (
              <p className="font-mono text-xs text-terminal-dim">No reports yet.</p>
            )}
            {reportList.map((r) => {
              const cfgName = cfgList.find((c) => c.id === r.pipeline_config_id)?.name ?? `Config #${r.pipeline_config_id}`;
              const date = new Date(r.created_at).toLocaleDateString("en-GB", {
                day: "numeric",
                month: "short",
                year: "numeric",
              });
              return (
                <button
                  key={r.id}
                  onClick={() => setSelected(r)}
                  className={`w-full text-left px-2 py-2 rounded-sm transition-colors border ${
                    selected?.id === r.id
                      ? "border-terminal-amber bg-terminal-amber-dim/20 text-terminal-amber-bright"
                      : "border-transparent hover:bg-terminal-bg text-terminal-text"
                  }`}
                >
                  <p className="font-mono text-xs">{cfgName}</p>
                  <p className="font-mono text-xs text-terminal-dim">
                    {date} · {r.days_back}d
                  </p>
                </button>
              );
            })}
          </div>
        </div>

        {/* Right panel: report viewer */}
        <div className="md:col-span-2">
          {selected ? (
            <ReportViewer report={selected} onDelete={handleDelete} />
          ) : (
            <div className="card p-8 text-center h-64 flex items-center justify-center">
              <p className="font-mono text-sm text-terminal-dim">
                Select or generate a report to view it here.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
