import { useState } from "react";
import { Filter, SemanticFilterItem, generate } from "../lib/api";
import GenerateWithAI from "./GenerateWithAI";

interface Props {
  initial?: Filter;
  onSave: (data: Omit<Filter, "id" | "created_at">) => void;
  onCancel: () => void;
}

export default function FilterForm({ initial, onSave, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [keywords, setKeywords] = useState<string[]>(initial?.keyword_filters ?? []);
  const [kwInput, setKwInput] = useState("");
  const [semanticFilters, setSemanticFilters] = useState<SemanticFilterItem[]>(
    initial?.semantic_filters ?? []
  );
  const [llmPrompt, setLlmPrompt] = useState(initial?.llm_prompt ?? "");
  const [batchSize, setBatchSize] = useState(initial?.batch_size ?? 10);
  const [keywordEnabled, setKeywordEnabled] = useState(initial?.keyword_enabled ?? true);
  const [semanticEnabled, setSemanticEnabled] = useState(initial?.semantic_enabled ?? true);
  const [tags, setTags] = useState<string[]>(initial?.tags ?? []);
  const [tagInput, setTagInput] = useState("");

  const addTag = () => {
    const t = tagInput.trim();
    if (t && !tags.includes(t)) setTags((prev) => [...prev, t]);
    setTagInput("");
  };

  const addKeyword = () => {
    const kw = kwInput.trim();
    if (kw && !keywords.includes(kw)) {
      setKeywords((k) => [...k, kw]);
    }
    setKwInput("");
  };

  const addSemantic = () =>
    setSemanticFilters((f) => [...f, { term: "", threshold: 0.7 }]);

  const updateSemantic = (i: number, key: keyof SemanticFilterItem, val: string) =>
    setSemanticFilters((f) =>
      f.map((item, idx) =>
        idx === i ? { ...item, [key]: key === "threshold" ? parseFloat(val) : val } : item
      )
    );

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSave({
      name,
      keyword_filters: keywords,
      semantic_filters: semanticFilters.filter((s) => s.term.trim()),
      keyword_enabled: keywordEnabled,
      semantic_enabled: semanticEnabled,
      llm_prompt: llmPrompt,
      batch_size: batchSize,
      tags,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div>
        <label className="label">Name</label>
        <input className="input mt-1" value={name} onChange={(e) => setName(e.target.value)} required />
      </div>

      {/* Keyword filters */}
      <div className={!keywordEnabled ? "opacity-50" : ""}>
        <div className="flex items-center justify-between">
          <label className="label">
            Keyword Filters
            <span className="ml-2 normal-case text-terminal-dim/70">— passes if text contains ANY keyword</span>
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input type="checkbox" checked={keywordEnabled} onChange={(e) => setKeywordEnabled(e.target.checked)} className="accent-amber-500" />
            <span className="font-mono text-xs text-terminal-dim">{keywordEnabled ? "enabled" : "disabled"}</span>
          </label>
        </div>
        <GenerateWithAI
          placeholder="e.g. MENA sovereign wealth fund outbound investment and foreign company market entry"
          onGenerate={async (prompt, mode) => {
            const { results } = await generate.keywords(prompt);
            if (mode === "replace") setKeywords(results);
            else setKeywords((k) => [...k, ...results.filter((kw) => !k.includes(kw))]);
          }}
        />
        <div className="flex gap-2 mt-2">
          <input
            className="input flex-1"
            placeholder="Add keyword…"
            value={kwInput}
            onChange={(e) => setKwInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addKeyword(); } }}
          />
          <button type="button" className="btn" onClick={addKeyword}>Add</button>
        </div>
        {keywords.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            {keywords.map((kw) => (
              <span key={kw} className="inline-flex items-center gap-1 px-2 py-0.5 font-mono text-xs bg-terminal-bg border border-terminal-border rounded-sm text-terminal-text">
                {kw}
                <button type="button" onClick={() => setKeywords((k) => k.filter((x) => x !== kw))} className="text-terminal-dim hover:text-terminal-red transition-colors">×</button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Semantic filters */}
      <div className={!semanticEnabled ? "opacity-50" : ""}>
        <div className="flex items-center justify-between">
          <label className="label">
            Semantic Filters
            <span className="ml-2 normal-case text-terminal-dim/70">— passes if similarity to ANY term ≥ threshold</span>
          </label>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input type="checkbox" checked={semanticEnabled} onChange={(e) => setSemanticEnabled(e.target.checked)} className="accent-amber-500" />
              <span className="font-mono text-xs text-terminal-dim">{semanticEnabled ? "enabled" : "disabled"}</span>
            </label>
            <button type="button" className="btn text-xs" onClick={addSemantic}>+ Add Term</button>
          </div>
        </div>
        <GenerateWithAI
          placeholder="e.g. foreign companies setting up regional headquarters in UAE or Saudi Arabia"
          onGenerate={async (prompt, mode) => {
            const { results } = await generate.semanticFilters(prompt);
            if (mode === "replace") setSemanticFilters(results);
            else setSemanticFilters((f) => [...f, ...results]);
          }}
        />
        <div className="space-y-2 mt-2">
          {semanticFilters.map((sf, i) => (
            <div key={i} className="flex items-center gap-3 bg-terminal-bg border border-terminal-border rounded-sm p-2">
              <input
                className="input flex-1 text-xs"
                placeholder="Search term…"
                value={sf.term}
                onChange={(e) => updateSemantic(i, "term", e.target.value)}
              />
              <div className="flex items-center gap-2 flex-shrink-0">
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={sf.threshold}
                  onChange={(e) => updateSemantic(i, "threshold", e.target.value)}
                  className="w-24 accent-amber-500"
                />
                <span className="font-mono text-xs text-terminal-amber w-8">{sf.threshold.toFixed(2)}</span>
              </div>
              <button
                type="button"
                onClick={() => setSemanticFilters((f) => f.filter((_, idx) => idx !== i))}
                className="text-terminal-dim hover:text-terminal-red transition-colors text-sm"
              >×</button>
            </div>
          ))}
        </div>
      </div>

      {/* LLM Prompt */}
      <div>
        <label className="label">LLM Scoring Prompt</label>
        <textarea
          className="input mt-1 h-32 resize-y font-mono text-xs"
          placeholder={`Score each article on relevance (1–5).\n\nArticles will be provided as JSON: [{url, title, snippet}]\nReturn: [{url, score, reasoning}]`}
          value={llmPrompt}
          onChange={(e) => setLlmPrompt(e.target.value)}
        />
      </div>

      {/* Report Tags */}
      <div>
        <label className="label">
          Report Tags
          <span className="ml-2 normal-case text-terminal-dim/70">— LLM assigns these to articles scoring 3+; each tag becomes a report section</span>
        </label>
        <div className="flex gap-2 mt-2">
          <input
            className="input flex-1"
            placeholder="Add tag… (e.g. FDI, Market Entry, Regulatory)"
            value={tagInput}
            onChange={(e) => setTagInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addTag(); } }}
          />
          <button type="button" className="btn" onClick={addTag}>Add</button>
        </div>
        {tags.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            {tags.map((t) => (
              <span key={t} className="inline-flex items-center gap-1 px-2 py-0.5 font-mono text-xs bg-terminal-bg border border-terminal-amber/40 rounded-sm text-terminal-amber">
                {t}
                <button type="button" onClick={() => setTags((prev) => prev.filter((x) => x !== t))} className="text-terminal-dim hover:text-terminal-red transition-colors">×</button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Batch size */}
      <div className="w-32">
        <label className="label">Batch Size</label>
        <input
          className="input mt-1"
          type="number"
          min={1}
          max={50}
          value={batchSize}
          onChange={(e) => setBatchSize(Number(e.target.value))}
        />
      </div>

      <div className="flex gap-2 justify-end pt-2">
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn-primary">{initial ? "Update" : "Create"}</button>
      </div>
    </form>
  );
}
