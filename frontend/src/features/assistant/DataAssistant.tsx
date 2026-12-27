import { useState } from "react";
import { Database, Loader2, Sparkles } from "lucide-react";
import type { Dataset, Row, Ask } from "../../types/models";
import { num, err } from "../../lib/constants";
import { post } from "../../services/api";
import { RecordTable } from "../../components/RecordTable";
export function DataAssistant({
  base,
  active,
  open,
}: {
  base: string;
  active: Dataset;
  open: (r: Row) => void;
}) {
  const [query, setQuery] = useState(""),
    [mode, setMode] = useState("auto"),
    [column, setColumn] = useState(active.headers[0] || ""),
    [output, setOutput] = useState<Ask | null>(null),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(false),
    [segment, setSegment] = useState(""),
    [city, setCity] = useState(""),
    [adaptiveResult, setAdaptiveResult] = useState<{
      answer: string;
      total?: number;
      source?: string;
      plan: { status: string; routes: string[] };
    } | null>(null);
  async function ask(text = query, op = mode) {
    if (!text.trim()) return;
    setLoading(true);
    setError("");
    try {
      setOutput(
        await post<Ask>(base + "/ask", {
          query: text,
          mode: op,
          column: op === "profile" ? column : null,
        }),
      );
    } catch (e) {
      setError(err(e));
    } finally {
      setLoading(false);
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Assistente de dados</h1>
          <p>
            Consulta fundamentada exclusivamente na base ativa. Nenhum dado é
            criado pelo agente.
          </p>
        </div>
        <span className="pill verified_cnpj">
          <Database size={14} /> {active.name}
        </span>
      </div>
      <section className="card ask">
        <div className="ask-intro">
          <div className="metric-icon">
            <Sparkles size={23} />
          </div>
          <h2>O que você quer descobrir?</h2>
          <p>
            Consulte o total, encontre registros ou examine uma coluna do seu
            CSV.
          </p>
        </div>
        <div className="suggestions">
          <button
            className="secondary"
            onClick={() => {
              setQuery("Qual é o resumo da base?");
              ask("Qual é o resumo da base?", "summary");
            }}
          >
            Resumo da base
          </button>
          <button
            className="secondary"
            onClick={() => {
              setMode("profile");
              setQuery("Perfil da coluna");
            }}
          >
            Perfil de coluna
          </button>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask();
          }}
        >
          <div className="ask-fields">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value)}
              aria-label="Modo de consulta"
            >
              <option value="auto">Automático</option>
              <option value="summary">Resumo</option>
              <option value="search">Busca textual</option>
              <option value="profile">Perfil de coluna</option>
            </select>
            {mode === "profile" && (
              <select
                value={column}
                onChange={(e) => setColumn(e.target.value)}
                aria-label="Coluna"
              >
                {active.headers.map((h) => (
                  <option key={h}>{h}</option>
                ))}
              </select>
            )}
          </div>
          <div className="ask-input">
            <textarea
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ex.: buscar clínicas, resumo da base..."
              rows={3}
              maxLength={600}
            />
            <button className="primary" disabled={!query.trim() || loading}>
              {loading ? (
                <Loader2 className="spin" size={18} />
              ) : (
                <Sparkles size={18} />
              )}{" "}
              Consultar
            </button>
          </div>
        </form>
      </section>
      <section className="card">
        <h2>Contagem com filtros estruturados</h2>
        <div className="crm-form-grid">
          <label>
            Segmento exato
            <input
              value={segment}
              onChange={(e) => {
                setSegment(e.target.value);
                setAdaptiveResult(null);
              }}
            />
          </label>
          <label>
            Cidade exata
            <input
              value={city}
              onChange={(e) => {
                setCity(e.target.value);
                setAdaptiveResult(null);
              }}
            />
          </label>
        </div>
        <button
          type="button"
          className="secondary"
          disabled={loading}
          onClick={async () => {
            setLoading(true);
            setError("");
            try {
              setAdaptiveResult(
                await post("/assistant/adaptive", {
                  query: "Contagem com filtros selecionados",
                  operation: "count",
                  dataset_id: active.id,
                  segment,
                  city,
                }),
              );
            } catch (e) {
              setError(err(e));
            } finally {
              setLoading(false);
            }
          }}
        >
          Contar registros
        </button>
        {adaptiveResult && (
          <p>
            {adaptiveResult.answer} · {adaptiveResult.source}
          </p>
        )}
      </section>
      {error && <div className="error">{error}</div>}
      {output && (
        <section className="card result">
          <h2>Resultado da consulta</h2>
          <p>{output.answer}</p>
          <small className="muted">Fonte: {output.source}</small>
          {output.items && <RecordTable rows={output.items} open={open} />}{" "}
          {output.stats && (
            <div className="bars">
              {output.stats.segments.slice(0, 10).map((s) => (
                <div className="evidence-line" key={s.name}>
                  {s.name}
                  <b>{num(s.count)}</b>
                </div>
              ))}
            </div>
          )}
          {output.values &&
            output.values.map((v) => (
              <div className="evidence-line" key={v.name}>
                {v.name}
                <b>{num(v.count)}</b>
              </div>
            ))}
        </section>
      )}
    </>
  );
}
