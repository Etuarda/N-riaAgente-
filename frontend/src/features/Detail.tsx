import React, { useEffect, useState } from "react";
import { ArrowUpRight, PanelRightClose, Loader2, Sparkles } from "lucide-react";
import type { Row, Diagnosis } from "../types/models";
import { STAGES, EVID, DIMS, err } from "../lib/constants";
import { api, post } from "../services/api";
import { DiscoveryPanel } from "./discovery/DiscoveryPanel";
import { SDRPanel } from "./SDRPanel";
export function Detail({
  row,
  base,
  llm,
  close,
  updated,
  openBrand,
}: {
  row: Row;
  base: string;
  llm: boolean;
  close: () => void;
  updated: (r: Row) => void;
  openBrand?: (id: string) => void;
}) {
  const [diagnosis, setDiagnosis] = useState<Diagnosis | null>(null),
    [question, setQuestion] = useState("Como qualificar esta oportunidade?"),
    [stage, setStage] = useState(row.stage || "novo"),
    [note, setNote] = useState(""),
    [history, setHistory] = useState<
      { stage: string; note: string; created_at: string }[]
    >([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [consent, setConsent] = useState(false),
    [observations, setObservations] = useState<
      Record<string, { rating: number | null; evidence: string }>
    >({}),
    [copied, setCopied] = useState(false);
  const root = base + "/records/" + encodeURIComponent(row.record_id);
  const refreshHistory = () =>
    api<{ stage: string; note: string; created_at: string }[]>(
      root + "/history",
    )
      .then(setHistory)
      .catch((e) => setError(err(e)));
  useEffect(() => {
    refreshHistory();
  }, [root]);
  async function run() {
    setBusy(true);
    setError("");
    try {
      const a = await post<Diagnosis>(root + "/diagnose", {
        question,
        observations,
        llm_consent: llm && consent,
      });
      setDiagnosis(a);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function update() {
    try {
      const r = await post<Row>(root + "/lead", { stage, note });
      updated(r);
      setNote("");
      refreshHistory();
      setError("");
    } catch (e) {
      setError(err(e));
    }
  }
  const e = row.evidence;
  return (
    <div className="detail-shade">
      <aside
        className="detail"
        role="dialog"
        aria-modal="true"
        aria-label="Detalhes e diagnóstico"
      >
        <div className="detail-top">
          <span className="eyebrow">DIAGNÓSTICO DE REGISTRO</span>
          <button
            className="iconbtn"
            onClick={close}
            aria-label="Fechar diagnóstico"
          >
            <PanelRightClose size={22} />
          </button>
        </div>
        <h2>{row.display_name}</h2>
        <p className="muted">
          {row.cnpj || row.record_id} · {row.segment}
        </p>
        {error && <div className="error">{error}</div>}
        {openBrand && (
          <button
            className="primary"
            disabled={busy}
            onClick={async () => {
              const objective = window.prompt(
                "Objetivo inicial do projeto",
                "Diagnosticar necessidades e oportunidades",
              );
              if (!objective?.trim()) return;
              setBusy(true);
              try {
                const result = await post<{ id: string }>(
                  "/brands/from-origin",
                  {
                    dataset_id: row.dataset_id,
                    record_id: row.record_id,
                    objective,
                  },
                );
                openBrand(result.id);
              } catch (e) {
                setError(err(e));
              } finally {
                setBusy(false);
              }
            }}
          >
            Abrir projeto da marca
          </button>
        )}
        <DiscoveryPanel key={root} root={root} />
        <section className="detail-card">
          <h3>Evidência digital</h3>
          {e ? (
            <>
              <span className={"pill " + e.website_status}>
                {EVID[e.website_status]}
              </span>
              <p>{e.website_evidence}</p>
              {e.website_url && (
                <a href={e.website_url} target="_blank" rel="noreferrer">
                  Fonte de presença digital <ArrowUpRight size={13} />
                </a>
              )}
              {e.candidate_website_url && (
                <a
                  href={e.candidate_website_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Site candidato, confirmar vínculo <ArrowUpRight size={13} />
                </a>
              )}
              {e.registry_url && (
                <a href={e.registry_url} target="_blank" rel="noreferrer">
                  Referência cadastral <ArrowUpRight size={13} />
                </a>
              )}
              <small className="muted">Pesquisa: {e.collected_on}</small>
            </>
          ) : (
            <p>
              Não pesquisado. A ausência de evidência não indica deficiência.
            </p>
          )}
        </section>
        <SDRPanel
          key={root}
          root={root}
          blocked={row.stage === "nao_contatar"}
          llm={llm}
        />
        <section className="detail-card">
          <h3>Consulta comercial</h3>
          <label>
            Objetivo do diagnóstico
            <textarea
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={800}
            />
          </label>
          <details>
            <summary>Qualificação com evidências (opcional)</summary>
            <p>
              Somente atribua um nível se você tiver evidência real. A cobertura
              mínima é 60%.
            </p>
            {Object.entries(DIMS).map(([k, v]) => (
              <div className="obs" key={k}>
                <label>
                  {v}
                  <select
                    value={observations[k]?.rating ?? ""}
                    onChange={(e) =>
                      setObservations({
                        ...observations,
                        [k]: {
                          rating:
                            e.target.value === ""
                              ? null
                              : Number(e.target.value),
                          evidence: observations[k]?.evidence || "",
                        },
                      })
                    }
                  >
                    <option value="">Desconhecido</option>
                    <option value="0">0 — não atende</option>
                    <option value="0.5">0,5 — parcial</option>
                    <option value="1">1 — atende</option>
                  </select>
                </label>
                {observations[k]?.rating != null && (
                  <input
                    placeholder="Evidência declarada, origem e data"
                    value={observations[k]?.evidence || ""}
                    onChange={(e) =>
                      setObservations({
                        ...observations,
                        [k]: {
                          rating: observations[k].rating,
                          evidence: e.target.value,
                        },
                      })
                    }
                    maxLength={400}
                  />
                )}
              </div>
            ))}
          </details>
          {llm && (
            <label className="check">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
              />{" "}
              Usar Ollama local (objetivo da consulta e trechos do corpus, sem
              registros brutos)
            </label>
          )}
          <button
            className="primary wide"
            disabled={busy || row.stage === "nao_contatar"}
            onClick={run}
          >
            {busy ? (
              <Loader2 className="spin" size={18} />
            ) : (
              <Sparkles size={17} />
            )}{" "}
            Gerar diagnóstico
          </button>
        </section>
        {diagnosis && row.stage !== "nao_contatar" && (
          <section className="detail-card diag">
            {diagnosis.status === "blocked" ? (
              <p className="error">{diagnosis.reason}</p>
            ) : (
              <>
                <div className="section-title">
                  <h3>Plano de diagnóstico</h3>
                  <span className="pill candidate_brand">Revisão humana</span>
                </div>
                <div className="score">
                  <div>
                    <small>Score heurístico</small>
                    <strong>{diagnosis.score ?? "—"}</strong>
                  </div>
                  <div>
                    <small>Cobertura</small>
                    <strong>{diagnosis.coverage_pct}%</strong>
                  </div>
                </div>
                <p className="muted">
                  {diagnosis.mode === "llm_validated"
                    ? "Ollama local: saída validada"
                    : diagnosis.mode === "deterministic_no_llm"
                      ? "Modo local sem inferência LLM"
                      : "Modo determinístico de contingência (Ollama indisponível ou saída rejeitada)"}{" "}
                  · não é probabilidade de conversão.
                </p>
                <h4>Hipótese, não fato</h4>
                <p>{diagnosis.hypothesis}</p>
                <h4>Pergunta de descoberta</h4>
                <p>{diagnosis.question}</p>
                <h4>Possíveis soluções</h4>
                {diagnosis.service_options.map((s) => (
                  <div className="service-mini" key={s.id}>
                    <strong>{s.name}</strong>
                    <small>{s.problem}</small>
                  </div>
                ))}
                <h4>Abordagem sugerida</h4>
                <div className="draft">{diagnosis.draft}</div>
                <button
                  className="secondary"
                  onClick={() => {
                    if (diagnosis.draft)
                      navigator.clipboard
                        .writeText(diagnosis.draft)
                        .then(() => setCopied(true))
                        .catch(() => setError("Não foi possível copiar."));
                  }}
                >
                  {copied ? "Copiado" : "Copiar rascunho"}
                </button>
                <h4>Proposta preliminar</h4>
                <p>
                  {diagnosis.proposal?.deliverables}{" "}
                  {diagnosis.proposal?.conditions}
                </p>
                <h4>Próximo passo</h4>
                <p>{diagnosis.next_action}</p>
                <details>
                  <summary>
                    Fontes e trilha do agente ({diagnosis.sources.length})
                  </summary>
                  {diagnosis.facts.map((f) => (
                    <p key={f.id}>
                      <b>{f.id}</b> {f.text}
                      <small className="muted block">{f.source}</small>
                    </p>
                  ))}
                  {diagnosis.sources.map((s) => (
                    <p key={s.id}>
                      <b>
                        {s.id} · {s.title}
                      </b>
                      <br />
                      {s.principle}
                    </p>
                  ))}
                  <p>{diagnosis.trace.join(" → ")}</p>
                  {diagnosis.agent_telemetry && (
                    <>
                      <h4>Execução local</h4>
                      <p>
                        {diagnosis.agent_telemetry.status} ·{" "}
                        {diagnosis.agent_telemetry.inference.length}/
                        {diagnosis.agent_telemetry.max_steps} passos · custo API
                        R$ 0 (energia/hardware não medidos)
                      </p>
                      {diagnosis.agent_telemetry.calls.map((call, i) => (
                        <p key={i}>
                          {call.tool}: {call.status} · {call.duration_ms} ms ·{" "}
                          {call.result_count} resultados
                        </p>
                      ))}
                    </>
                  )}
                </details>
              </>
            )}
          </section>
        )}
        <section className="detail-card">
          <h3>Registrar interação real</h3>
          <label>
            Estágio
            <select
              aria-label="Estágio"
              value={stage}
              onChange={(e) => setStage(e.target.value)}
            >
              {Object.entries(STAGES).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            O que ocorreu?
            <textarea
              placeholder="Anote apenas o evento realmente ocorrido..."
              rows={3}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={1000}
            />
          </label>
          <button
            className="secondary wide"
            disabled={!note.trim()}
            onClick={update}
          >
            Salvar interação
          </button>
          {history.map((h, i) => (
            <div className="history" key={i}>
              <strong>{STAGES[h.stage]}</strong>
              <p>{h.note}</p>
              <small>{new Date(h.created_at).toLocaleString("pt-BR")}</small>
            </div>
          ))}
        </section>
        <section className="detail-card">
          <details>
            <summary>Campos originais do CSV</summary>
            <dl>
              {Object.entries(row.raw || {}).map(([k, v]) => (
                <React.Fragment key={k}>
                  <dt>{k}</dt>
                  <dd>{v || "—"}</dd>
                </React.Fragment>
              ))}
            </dl>
          </details>
        </section>
      </aside>
    </div>
  );
}
