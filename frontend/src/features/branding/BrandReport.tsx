import { useState } from "react";
import type { Audit } from "./model";
const labels: Record<string, string> = {
  observed: "Observação do recorte",
  declared: "Declaração fornecida",
  hypothesis: "Hipótese",
  awaiting_review: "Aguardando avaliação humana",
  insufficient_evidence: "Evidência insuficiente",
  evaluated: "Avaliado",
  not_applicable: "Fora do escopo",
};
export function BrandReport({
  audit,
  revision,
  busy,
  approve,
  handoff,
  remove,
}: {
  audit: Audit;
  revision: number;
  busy: boolean;
  approve: () => void;
  handoff: () => void;
  remove: () => void;
}) {
  const [reviewed, setReviewed] = useState(false);
  const r = audit.result;
  const current = revision === audit.revision;
  const sourceLink = (id: string) => (
    <a className="chat-citation" href={"#brand-source-" + audit.id + "-" + id}>
      {id}
    </a>
  );
  const refs = (ids: string[]) =>
    ids.map((id) => (
      <a
        key={id}
        className="chat-citation"
        href={"#brand-evidence-" + audit.id + "-" + id}
      >
        {r.evidence.find((e) => e.evidence_id === id)?.title || "Evidência"}
      </a>
    ));
  return (
    <article className="brand-report card">
      <div className="section-title">
        <h2>
          {r.type === "brand_strategy"
            ? "Proposta estratégica"
            : "Diagnóstico de marca"}
        </h2>
        <span className="pill">
          {!current
            ? "Desatualizado"
            : audit.status === "approved"
              ? "Revisado"
              : "Rascunho"}
        </span>
      </div>
      <p>{audit.question}</p>
      <p>{r.summary}</p>
      <small className="muted">
        {r.approach} · {r.retrieval_mode}
      </small>
      <div className="brand-score">
        <div>
          <small>Nota exploratória</small>
          <strong>
            {r.rubric.score === null ? "Sem nota" : r.rubric.score + "/100"}
          </strong>
        </div>
        <div>
          <small>Cobertura avaliada</small>
          <strong>{Math.round(r.rubric.coverage * 100)}%</strong>
        </div>
        <div>
          <small>Critérios avaliados</small>
          <strong>{r.rubric.evaluated_criteria}/8</strong>
        </div>
      </div>
      <small className="muted">
        {r.rubric.grading} {r.rubric.meaning}
      </small>
      <h3>Evidências selecionadas</h3>
      {r.evidence.length ? (
        r.evidence.map((e) => (
          <div
            className="brand-evidence"
            key={e.evidence_id}
            id={"brand-evidence-" + audit.id + "-" + e.evidence_id}
          >
            <strong>{e.title}</strong>
            <small>
              {e.classification} · {e.source}
              {e.captured_on ? " · " + e.captured_on : ""}
            </small>
            <p className="brand-quote">{e.excerpt}</p>
          </div>
        ))
      ) : (
        <p>Sem material no recorte.</p>
      )}
      <h3>Achados e hipóteses</h3>
      {r.findings.length ? (
        r.findings.map((f, i) => (
          <div className="brand-finding" key={i}>
            <small className="pill">{labels[f.kind]}</small>
            <h4>{f.title}</h4>
            <p>{f.detail}</p>
            <div className="brand-ref-row">
              {refs(f.evidence_ids)} {sourceLink(f.card_id)}
            </div>
          </div>
        ))
      ) : (
        <p>Não foi possível estabelecer achados.</p>
      )}
      {r.proposal.length > 0 && (
        <>
          <h3>Direção proposta (não oficial)</h3>
          {r.proposal.map((p, i) => (
            <div className="brand-finding" key={i}>
              <strong>{p.label}</strong>
              <p>{p.text}</p>
              <div className="brand-ref-row">
                {refs(p.evidence_ids)} {sourceLink(p.card_id)}
              </div>
            </div>
          ))}
        </>
      )}
      <h3>Plano de ação priorizado</h3>
      {r.priorities.map((p, i) => (
        <div className="brand-priority" key={i}>
          <span className={"pill priority-" + p.priority}>{p.priority}</span>
          <div>
            <strong>{p.title}</strong>
            <p>{p.detail}</p>
            <div className="brand-ref-row">
              {refs(p.evidence_ids)} {sourceLink(p.card_id)}
            </div>
          </div>
        </div>
      ))}
      <details className="brand-rubric">
        <summary>Detalhes da rubrica</summary>
        {r.rubric.criteria.map((c) => (
          <div className="brand-criterion" key={c.criterion_id}>
            <strong>
              {c.label} · {c.weight}%
            </strong>
            <small>
              {labels[c.status]}
              {c.rating === null ? "" : " · " + c.rating + "/4"}
            </small>
            {c.justification && <p>{c.justification}</p>}
            <div className="brand-ref-row">{refs(c.evidence_ids)}</div>
          </div>
        ))}
      </details>
      <h3>Fontes conceituais</h3>
      {r.sources.map((s) => (
        <div
          key={s.id}
          className="chat-source"
          id={"brand-source-" + audit.id + "-" + s.id}
        >
          <strong>
            {s.id} · {s.title}
          </strong>
          <p>{s.principle}</p>
          <ul>
            {s.references.map((ref) => (
              <li key={ref.reference_id}>
                {ref.url ? (
                  <a href={ref.url} target="_blank" rel="noopener noreferrer">
                    {ref.author} — {ref.title}
                  </a>
                ) : (
                  <span>
                    {ref.author} — {ref.title} (interno)
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      ))}
      <small className="muted">{r.reference_policy}</small>
      {current && audit.status === "draft" && r.evidence_ids.length > 0 && (
        <>
          <label className="check">
            <input
              type="checkbox"
              checked={reviewed}
              onChange={(e) => setReviewed(e.target.checked)}
            />{" "}
            Revisei as evidências e as recomendações.
          </label>
          <button
            className="primary"
            type="button"
            disabled={busy || !reviewed}
            onClick={approve}
          >
            Aprovar diagnóstico
          </button>
        </>
      )}
      {current && audit.status === "approved" && (
        <button
          type="button"
          className="primary"
          disabled={busy}
          onClick={handoff}
        >
          Levar contexto ao chat comercial
        </button>
      )}
      {!current && (
        <p className="note">
          A marca ou suas evidências mudaram. Gere nova análise antes de aprovar
          ou levar ao comercial.
        </p>
      )}
      <button
        className="secondary small"
        type="button"
        disabled={busy}
        onClick={remove}
      >
        Excluir análise
      </button>
    </article>
  );
}
