import { useEffect, useState } from "react";
import { api, post } from "../../services/api";
import { err } from "../../lib/constants";
import type { Source } from "../assistant/model";
const dimensions = {
  branding: "Marca e posicionamento",
  paid_media: "Tráfego pago",
  ai: "Inteligência artificial e dados",
  seo: "Descoberta local e SEO",
  instagram: "Instagram e conteúdo",
  landing: "Landing page",
  website: "Site institucional",
  automation: "Automação",
  systems: "Sistemas",
  capture: "Captação",
  conversion: "Conversão e atendimento",
  retention: "Fidelização",
} as const;
type Dimension = keyof typeof dimensions;
type Asset = {
  presence: string;
  adequacy: string;
  source: string;
  captured_on: string | null;
  observation: string;
};
type Snapshot = {
  revision: number;
  assets: Partial<Record<Dimension, Asset>>;
  objective: string;
  focus: Dimension | null;
  problem: string;
  impact: string;
  desired_change: string;
  constraints: string;
  readiness: string;
  confirmed: boolean;
  accounting_interest: string;
};
type Report = {
  snapshot: Snapshot;
  status: string;
  stage: string;
  draft: string;
  next_question: string;
  recommendations: {
    service_id: string;
    name: string;
    reason: string;
    prerequisites: string[];
    exclusions: string[];
  }[];
  pending_service_review: string[];
  sources: Source[];
  coverage: number;
  accounting: string;
  corpus_mode: string;
};
const empty = (): Asset => ({
  presence: "unknown",
  adequacy: "unknown",
  source: "operator",
  captured_on: null,
  observation: "",
});
export function DiscoveryPanel({ root }: { root: string }) {
  const [form, setForm] = useState<Snapshot | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [draft, setDraft] = useState("");
  useEffect(() => {
    let live = true;
    api<Report>(root + "/discovery")
      .then((r) => {
        if (live) {
          setForm(r.snapshot);
          setReport(r);
          setDraft(r.draft);
        }
      })
      .catch((e) => {
        if (live) setError(err(e));
      });
    return () => {
      live = false;
    };
  }, [root]);
  if (!form)
    return (
      <section className="card">
        <h3>Diagnóstico consultivo</h3>
        <p>{error || "Carregando…"}</p>
      </section>
    );
  const update = (data: Partial<Snapshot>) => {
    setForm((old) => (old ? { ...old, confirmed: false, ...data } : old));
    setDirty(true);
    setReport(null);
    setDraft("");
  };
  function updateAsset(key: Dimension, patch: Partial<Asset>) {
    if (!form) return;
    update({
      assets: {
        ...form.assets,
        [key]: { ...(form.assets[key] || empty()), ...patch },
      },
    });
  }
  async function save() {
    setBusy(true);
    setError("");
    setDraft("");
    try {
      const r = await post<Report>(root + "/discovery", form);
      setForm(r.snapshot);
      setReport(r);
      setDraft(r.draft);
      setDirty(false);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card crm-form">
      <h2>Diagnóstico consultivo</h2>
      <p className="muted">
        Registre somente informações confirmadas. Não inclua dados pessoais
        sensíveis, fiscais ou clínicos.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <label>
        Objetivo da empresa
        <input
          maxLength={350}
          value={form.objective}
          onChange={(e) => update({ objective: e.target.value })}
        />
      </label>
      <details>
        <summary>
          Inventário de ativos e processos (
          {report ? Math.round(report.coverage * 100) : "—"}% preenchido)
        </summary>
        {Object.entries(dimensions).map(([k, label]) => {
          const key = k as Dimension;
          const a = form.assets[key] || empty();
          return (
            <fieldset key={key}>
              <legend>{label}</legend>
              <label>
                Existência
                <select
                  value={a.presence}
                  onChange={(e) =>
                    updateAsset(key, {
                      presence: e.target.value,
                      adequacy: "unknown",
                    })
                  }
                >
                  <option value="unknown">Não verificado</option>
                  <option value="absent">Não possui (confirmado)</option>
                  <option value="partial">Possui parcialmente</option>
                  <option value="present">Possui</option>
                  <option value="not_applicable">Não aplicável</option>
                </select>
              </label>
              <label>
                Adequação
                <select
                  value={a.adequacy}
                  disabled={
                    !["present", "partial"].includes(a.presence) ||
                    a.source === "url_reference"
                  }
                  onChange={(e) =>
                    updateAsset(key, { adequacy: e.target.value })
                  }
                >
                  <option value="unknown">Não avaliada</option>
                  <option value="adequate">Adequada</option>
                  <option value="improvement">Melhoria observada</option>
                  <option value="problem">Problema confirmado</option>
                </select>
              </label>
              <label>
                Fonte
                <select
                  value={a.source}
                  onChange={(e) =>
                    updateAsset(key, {
                      source: e.target.value,
                      adequacy: "unknown",
                    })
                  }
                >
                  <option value="operator">Operador</option>
                  <option value="client">Cliente</option>
                  <option value="provided_material">Material examinado</option>
                  <option value="url_reference">
                    URL informada, não examinada
                  </option>
                </select>
              </label>
              <label>
                Data da observação
                <input
                  type="date"
                  value={a.captured_on || ""}
                  onChange={(e) =>
                    updateAsset(key, { captured_on: e.target.value || null })
                  }
                />
              </label>
              <label>
                Evidência declarada
                <textarea
                  rows={2}
                  maxLength={350}
                  value={a.observation}
                  onChange={(e) =>
                    updateAsset(key, { observation: e.target.value })
                  }
                />
              </label>
            </fieldset>
          );
        })}
      </details>
      <label>
        Principal área a investigar
        <select
          value={form.focus || ""}
          onChange={(e) =>
            update({
              focus: (e.target.value || null) as Dimension | null,
              problem: "",
              impact: "",
              desired_change: "",
              constraints: "",
              readiness: "unknown",
            })
          }
        >
          <option value="">A definir</option>
          {Object.entries(dimensions).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Problema relatado
        <textarea
          rows={2}
          maxLength={350}
          value={form.problem}
          onChange={(e) => update({ problem: e.target.value })}
        />
      </label>
      <label>
        Impacto informado (sem estimar perdas)
        <textarea
          rows={2}
          maxLength={350}
          value={form.impact}
          onChange={(e) => update({ impact: e.target.value })}
        />
      </label>
      <label>
        Mudança desejada
        <textarea
          rows={2}
          maxLength={350}
          value={form.desired_change}
          onChange={(e) => update({ desired_change: e.target.value })}
        />
      </label>
      <label>
        Restrições declaradas
        <textarea
          rows={2}
          maxLength={350}
          value={form.constraints}
          onChange={(e) => update({ constraints: e.target.value })}
        />
      </label>
      <label>
        Prontidão
        <select
          value={form.readiness}
          onChange={(e) => update({ readiness: e.target.value })}
        >
          <option value="unknown">Não informada</option>
          <option value="not_ready">Não é o momento</option>
          <option value="ready">Disponível para avaliar</option>
        </select>
      </label>
      <label>
        Interesse declarado em contador para IR
        <select
          value={form.accounting_interest}
          onChange={(e) => update({ accounting_interest: e.target.value })}
        >
          <option value="unknown">Não investigado</option>
          <option value="not_requested">Não solicitado</option>
          <option value="requested">Solicitou encaminhamento</option>
        </select>
      </label>
      <label className="check">
        <input
          type="checkbox"
          checked={form.confirmed}
          onChange={(e) => update({ confirmed: e.target.checked })}
        />
        O cliente confirmou objetivo, problema, impacto, necessidade e
        prontidão.
      </label>
      <button type="button" className="primary" disabled={busy} onClick={save}>
        {busy ? "Salvando…" : "Salvar diagnóstico e próxima pergunta"}
      </button>
      {dirty && <p className="muted">Alterações ainda não salvas.</p>}
      {report && (
        <>
          <p className="note">
            Etapa: {report.stage} ·{" "}
            {report.corpus_mode === "lab"
              ? "Corpus em revisão — laboratório"
              : "Corpus aprovado exigido"}
          </p>
          {report.status === "blocked" && (
            <p className="error">
              Contato bloqueado. Não prepare nova abordagem.
            </p>
          )}
          {report.status === "paused" && (
            <p>Respeite o momento do cliente. Não insista.</p>
          )}
          {report.status === "approval_required" && (
            <p>Bibliografia ainda não aprovada para o piloto.</p>
          )}
          {report.next_question && (
            <>
              <h3>Próxima pergunta SPIN</h3>
              <p>{report.next_question}</p>
            </>
          )}
          {report.recommendations.map((s) => (
            <div key={s.service_id}>
              <strong>{s.name}</strong>
              <p>{s.reason}</p>
              <small>Pré-requisitos: {s.prerequisites.join(" · ")}</small>
              <p>
                Orçamento após escopo. Exclusões: {s.exclusions.join(" · ")}
              </p>
            </div>
          ))}
          {!!report.pending_service_review.length && (
            <p>
              Serviço candidato requer aprovação de escopo:{" "}
              {report.pending_service_review.join(", ")}
            </p>
          )}
          <p className="muted">{report.accounting}</p>
          {report.draft && (
            <>
              <label>
                Mensagem editável para revisão
                <textarea
                  rows={4}
                  maxLength={1200}
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                />
              </label>
              <button
                type="button"
                className="secondary"
                onClick={() =>
                  navigator.clipboard
                    .writeText(draft)
                    .catch((e) => setError(err(e)))
                }
              >
                Copiar pergunta revisada
              </button>
            </>
          )}
          {report.sources.map((s) => (
            <details key={s.id}>
              <summary>
                {s.id} · {s.title}
              </summary>
              <p>{s.principle}</p>
              {s.references.map((r) => (
                <p key={r.reference_id}>
                  {r.author} — {r.title} (referência conceitual)
                </p>
              ))}
            </details>
          ))}
        </>
      )}
    </section>
  );
}
