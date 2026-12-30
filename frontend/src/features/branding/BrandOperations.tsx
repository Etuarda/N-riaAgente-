import { useEffect, useState } from "react";
import { api } from "../../services/api";
import { err } from "../../lib/constants";
import type { Dataset, Row, Service } from "../../types/models";
import type { Contact } from "../crm/model";
import { NewContact } from "../crm/ContactForm";
import type { BrandDetail, Brand } from "./model";
import { BrandIndicators, type Indicators } from "./BrandIndicators";
import type { GuideRequest } from "../guide/actions";

const presence: Record<string, string> = {
  unknown: "Não avaliado",
  present: "Possui",
  partial: "Parcial",
  absent: "Não possui",
  not_applicable: "Não aplicável",
};
const needs: Record<string, string> = {
  unknown: "A confirmar",
  adequate: "Adequado",
  recommended: "Recomendado",
  not_recommended: "Não recomendado",
};
const stages: Record<string, string> = {
  not_discussed: "Não discutido",
  qualified: "Qualificado",
  offered: "Ofertado",
  negotiating: "Negociação",
  won: "Contratado",
  lost: "Perdido",
  deferred: "Adiado",
  excluded: "Fora de escopo",
};
const delivery: Record<string, string> = {
  planned: "Planejado",
  in_progress: "Em execução",
  review: "Em revisão",
  delivered: "Entregue",
  cancelled: "Cancelado",
};
type Entry = {
  service_id: string;
  name: string;
  family: string;
  problem: string;
  scope_status: string;
  presence: string;
  need: string;
  stage: string;
  revision: number;
  observation?: string;
  source?: string;
  reason?: string;
  next_action?: string;
  observed_on?: string;
  scope_confirmed?: boolean;
  unexplored: boolean;
  next_question: string;
  sources: {
    id: string;
    title: string;
    references: { title: string; author: string; url: string | null }[];
  }[];
};
type Metric = {
  service_id: string;
  metric: string;
  label: string;
  unit: string;
  period: string;
  value: number;
  target: number | null;
  source: string;
  delta: number | null;
  previous_period: string | null;
  target_met: boolean | null;
};
type Plan = {
  item_id: string;
  service_id: string;
  month: string;
  title: string;
  material: string;
  due_on: string | null;
  status: string;
  result: string;
};
type View = {
  record: {
    dataset_id: string;
    record_id: string;
    display_name: string;
    segment: string;
    dataset_name: string;
  } | null;
  crm_contact_id: string;
  segment: string;
  linked_diagnostics: {
    origin: string;
    updated_at: string;
    snapshot: {
      assets: Record<
        string,
        { presence: string; observation: string; source: string }
      >;
    };
  }[];
  inventory: Entry[];
  metrics: Metric[];
  plans: Plan[];
  history: { sequence: number; payload: Entry; created_at: string }[];
  indicators: Indicators;
  metric_catalog: { id: string; label: string; unit: string }[];
};
const day = () => {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Fortaleza",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  return ["year", "month", "day"]
    .map((t) => parts.find((p) => p.type === t)?.value)
    .join("-");
};
const monthNow = () => day().slice(0, 7);
const options = (values: Record<string, string>) =>
  Object.entries(values).map(([key, label]) => (
    <option value={key} key={key}>
      {label}
    </option>
  ));
export function BrandOperations({
  brand,
  contacts,
  onContact,
  onChat,
  guideRequest,
}: {
  brand: BrandDetail;
  contacts: Contact[];
  onContact: (b: Brand) => void;
  onChat: () => void;
  guideRequest?: GuideRequest;
}) {
  const root = "/brands/" + encodeURIComponent(brand.id);
  const [view, setView] = useState<View>();
  const [tab, setTab] = useState("diagnosis");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [dataset, setDataset] = useState("");
  const [search, setSearch] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [record, setRecord] = useState("");
  const [contactId, setContactId] = useState(brand.crm_contact_id);
  const [creating, setCreating] = useState(false);
  const [services, setServices] = useState<Service[]>([]);
  const [entry, setEntry] = useState<Entry>();
  const [month, setMonth] = useState(monthNow);
  const [plan, setPlan] = useState<Plan>();
  useEffect(() => {
    if (
      guideRequest &&
      ["diagnosis", "metrics", "plan"].includes(guideRequest.action)
    ) {
      setTab(guideRequest.action);
      setEntry(undefined);
      setPlan(undefined);
    }
  }, [guideRequest]);
  useEffect(() => {
    let live = true;
    Promise.all([
      api<View>(root + "/workspace"),
      api<Dataset[]>("/datasets"),
      api<Service[]>("/crm/services"),
    ])
      .then(([v, d, s]) => {
        if (live) {
          setView(v);
          setDatasets(d);
          setServices(s);
          setDataset(v.record?.dataset_id || "");
          setRecord(v.record?.record_id || "");
        }
      })
      .catch((e) => {
        if (live) setError(err(e));
      });
    return () => {
      live = false;
    };
  }, [root]);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
      setNotice("Registros atualizados.");
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function withView(path: string, payload: unknown, method = "POST") {
    setView(
      await api<View>(root + path, { method, body: JSON.stringify(payload) }),
    );
  }
  async function attach(c: string) {
    const updated = await api<Brand>(root, {
      method: "PUT",
      body: JSON.stringify({
        name: brand.name,
        objective: brand.objective,
        crm_contact_id: c,
      }),
    });
    setContactId(c);
    setCreating(false);
    onContact(updated);
    setView(await api<View>(root + "/workspace"));
  }
  if (!view)
    return (
      <section className="card">
        <p>{error || "Carregando espaço de trabalho da marca…"}</p>
      </section>
    );
  const nameOf = (id: string) =>
    view.inventory.find((x) => x.service_id === id)?.name || id;
  const serviceOptions = view.inventory.map((x) => (
    <option key={x.service_id} value={x.service_id}>
      {x.name}
    </option>
  ));
  return (
    <section
      className="card brand-operations"
      data-task-view={
        ["diagnosis", "metrics", "plan"].includes(tab) ? tab : undefined
      }
    >
      <div className="section-title">
        <h2>Inteligência da marca</h2>
        <button
          className="primary"
          data-task-action="sales"
          onClick={onChat}
          disabled={busy}
        >
          Abrir chat desta marca
        </button>
      </div>
      <p className="muted">
        {brand.objective} · {view.segment || "Segmento não vinculado"}
      </p>
      <BrandIndicators data={view.indicators} />
      <div className="chat-tabs" aria-label="Áreas do projeto">
        {Object.entries({
          diagnosis: "Diagnóstico 360°",
          links: "Vínculos e base",
          metrics: "Metas e métricas",
          plan: "Planejamento mensal",
          history: "Histórico comercial",
        }).map(([key, label]) => (
          <button
            key={key}
            data-task-action={
              ["diagnosis", "metrics", "plan"].includes(key) ? key : undefined
            }
            className={tab === key ? "primary" : "secondary"}
            onClick={() => {
              setTab(key);
              setEntry(undefined);
              setPlan(undefined);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="note">
          {notice}
        </p>
      )}
      {tab === "links" && (
        <div className="brand-form">
          <h3>Contato e histórico WhatsApp</h3>
          <p className="muted">
            O mesmo contato é reutilizado no chat e nas importações TXT/ZIP. Não
            é criado um histórico duplicado.
          </p>
          <label>
            Contato vinculado
            <select
              aria-label="Contato vinculado"
              value={contactId}
              onChange={(e) => setContactId(e.target.value)}
            >
              <option value="">Sem contato</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.company} · {c.name}
                </option>
              ))}
            </select>
          </label>
          <div className="toolbar">
            <button
              className="primary"
              disabled={busy}
              onClick={() => void run(() => attach(contactId))}
            >
              Salvar vínculo CRM
            </button>
            <button
              className="secondary"
              onClick={() => setCreating(!creating)}
            >
              Cadastrar contato já realizado
            </button>
          </div>
          {creating && (
            <NewContact
              services={services}
              candidates={
                view.record ? [{ ...view.record, stage: "contatado" }] : []
              }
              done={(c) => void run(() => attach(c.id))}
              cancel={() => setCreating(false)}
            />
          )}
          <h3>Registro da base</h3>
          {view.record && (
            <p className="note">
              {view.record.display_name} · {view.record.dataset_name} ·{" "}
              {view.record.segment}
            </p>
          )}
          <label>
            Base do projeto
            <select
              aria-label="Base do projeto"
              value={dataset}
              onChange={(e) => {
                setDataset(e.target.value);
                setRows([]);
                setRecord("");
              }}
            >
              <option value="">Selecione</option>
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Buscar empresa
            <input
              aria-label="Buscar empresa"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Nome, segmento ou CNPJ"
            />
          </label>
          <button
            className="secondary"
            disabled={!dataset || busy}
            onClick={() =>
              void run(async () => {
                setRows(
                  (
                    await api<{ items: Row[] }>(
                      "/datasets/" +
                        encodeURIComponent(dataset) +
                        "/records?" +
                        new URLSearchParams({ q: search, limit: "50" }),
                    )
                  ).items,
                );
              })
            }
          >
            Buscar registros
          </button>
          <label>
            Registro
            <select
              aria-label="Registro"
              value={record}
              onChange={(e) => setRecord(e.target.value)}
            >
              <option value="">Selecione</option>
              {view.record &&
                view.record.dataset_id === dataset &&
                !rows.some((r) => r.record_id === view.record?.record_id) && (
                  <option value={view.record.record_id}>
                    {view.record.display_name}
                  </option>
                )}
              {rows.map((r) => (
                <option value={r.record_id} key={r.record_id}>
                  {r.display_name} · {r.segment}
                </option>
              ))}
            </select>
          </label>
          <div className="toolbar">
            <button
              className="primary"
              disabled={!dataset || !record || busy}
              onClick={() =>
                void run(() =>
                  withView(
                    "/record",
                    { dataset_id: dataset, record_id: record },
                    "PUT",
                  ),
                )
              }
            >
              Vincular registro
            </button>
            <button
              className="secondary"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await withView(
                    "/record",
                    { dataset_id: "", record_id: "" },
                    "PUT",
                  );
                  setRecord("");
                  setDataset("");
                })
              }
            >
              Remover vínculo explícito
            </button>
          </div>
        </div>
      )}
      {tab === "diagnosis" && (
        <>
          <p className="muted">
            Separe a situação do ativo, a necessidade e a decisão comercial.
            Ausência não é indicação automática. Escopos candidatos exigem
            confirmação.
          </p>
          {view.linked_diagnostics.length > 0 && (
            <details className="note">
              <summary>Diagnósticos existentes no CRM e na base</summary>
              {view.linked_diagnostics.map((d) => (
                <div key={d.origin}>
                  <strong>
                    {d.origin} · {d.updated_at.slice(0, 10)}
                  </strong>
                  {Object.entries(d.snapshot.assets)
                    .filter(([, a]) => a.presence !== "unknown")
                    .map(([dimension, a]) => (
                      <p key={dimension}>
                        {dimension}: {presence[a.presence]} · {a.observation} ·{" "}
                        {a.source}
                      </p>
                    ))}
                </div>
              ))}
              <small>
                Use estes registros como contexto; confirme a avaliação por
                serviço antes de salvar.
              </small>
            </details>
          )}
          <div className="brand-table-wrap">
            <table className="brand-table">
              <thead>
                <tr>
                  <th>Serviço</th>
                  <th>Situação</th>
                  <th>Necessidade</th>
                  <th>Comercial</th>
                  <th>Ação</th>
                </tr>
              </thead>
              <tbody>
                {view.inventory.map((x) => (
                  <tr key={x.service_id}>
                    <td>
                      <strong>{x.name}</strong>
                      {x.unexplored && (
                        <small className="muted">
                          {" "}
                          · Oportunidade não discutida
                        </small>
                      )}
                    </td>
                    <td>{presence[x.presence]}</td>
                    <td>{needs[x.need]}</td>
                    <td>{stages[x.stage]}</td>
                    <td>
                      <button
                        className="secondary small"
                        onClick={() =>
                          setEntry({
                            ...x,
                            observed_on: x.observed_on || day(),
                          })
                        }
                      >
                        Registrar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {entry && (
            <form
              className="brand-form"
              key={entry.service_id}
              onSubmit={(e) => {
                e.preventDefault();
                const {
                  service_id,
                  presence,
                  need,
                  stage,
                  revision,
                  observation,
                  source,
                  reason,
                  next_action,
                  observed_on,
                  scope_confirmed,
                } = entry;
                void run(async () => {
                  await withView("/services", {
                    service_id,
                    presence,
                    need,
                    stage,
                    revision,
                    observation,
                    source,
                    reason: reason || "",
                    next_action: next_action || "",
                    observed_on,
                    scope_confirmed: !!scope_confirmed,
                    confirmed: true,
                  });
                  setEntry(undefined);
                });
              }}
            >
              <h3>{entry.name}</h3>
              <p>{entry.problem}</p>
              <p className="note">
                <strong>Pergunta de diagnóstico:</strong> {entry.next_question}
              </p>
              {!!entry.sources?.length && (
                <details>
                  <summary>Referências conceituais aplicáveis</summary>
                  {entry.sources.map((c) => (
                    <div key={c.id}>
                      <strong>
                        {c.id} · {c.title}
                      </strong>
                      <ul>
                        {c.references.map((r) => (
                          <li key={r.title}>
                            {r.url ? (
                              <a href={r.url} target="_blank" rel="noreferrer">
                                {r.author} — {r.title}
                              </a>
                            ) : (
                              r.author + " — " + r.title
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </details>
              )}
              <label>
                Situação do ativo
                <select
                  aria-label="Situação do ativo"
                  value={entry.presence}
                  onChange={(e) =>
                    setEntry({ ...entry, presence: e.target.value })
                  }
                >
                  {options(presence)}
                </select>
              </label>
              <label>
                Necessidade
                <select
                  aria-label="Necessidade"
                  value={entry.need}
                  onChange={(e) => setEntry({ ...entry, need: e.target.value })}
                >
                  {options(needs)}
                </select>
              </label>
              <label>
                Etapa comercial
                <select
                  aria-label="Etapa comercial"
                  value={entry.stage}
                  onChange={(e) =>
                    setEntry({ ...entry, stage: e.target.value })
                  }
                >
                  {options(stages)}
                </select>
              </label>
              <label>
                Observação verificável
                <textarea
                  aria-label="Observação verificável"
                  required
                  minLength={3}
                  maxLength={700}
                  value={entry.observation || ""}
                  onChange={(e) =>
                    setEntry({ ...entry, observation: e.target.value })
                  }
                />
              </label>
              <label>
                Fonte da informação
                <input
                  aria-label="Fonte da informação"
                  required
                  minLength={2}
                  maxLength={250}
                  value={entry.source || ""}
                  onChange={(e) =>
                    setEntry({ ...entry, source: e.target.value })
                  }
                  placeholder="Relato confirmado, briefing, material ou reunião"
                />
              </label>
              <label>
                Justificativa da decisão
                <textarea
                  aria-label="Justificativa da decisão"
                  maxLength={500}
                  value={entry.reason || ""}
                  onChange={(e) =>
                    setEntry({ ...entry, reason: e.target.value })
                  }
                  placeholder="Por que recomendar, excluir, adiar ou perder?"
                />
              </label>
              <label>
                Próxima ação
                <input
                  aria-label="Próxima ação"
                  maxLength={240}
                  value={entry.next_action || ""}
                  onChange={(e) =>
                    setEntry({ ...entry, next_action: e.target.value })
                  }
                />
              </label>
              <label>
                Data da observação
                <input
                  aria-label="Data da observação"
                  type="date"
                  required
                  max={day()}
                  value={entry.observed_on}
                  onChange={(e) =>
                    setEntry({ ...entry, observed_on: e.target.value })
                  }
                />
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={!!entry.scope_confirmed}
                  onChange={(e) =>
                    setEntry({ ...entry, scope_confirmed: e.target.checked })
                  }
                />{" "}
                Escopo, capacidade e responsável confirmados (obrigatório para
                oferta/contrato)
              </label>
              <label className="check">
                <input type="checkbox" required /> Confirmo que este registro e
                a etapa refletem o contato real.
              </label>
              <div className="toolbar">
                <button className="primary" disabled={busy}>
                  Salvar diagnóstico e decisão
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setEntry(undefined)}
                >
                  Cancelar
                </button>
              </div>
            </form>
          )}
        </>
      )}
      {tab === "metrics" && (
        <>
          <p className="muted">
            Registre métricas reais por serviço e mês. A evolução compara o
            último período disponível; não atribui resultados automaticamente à
            NÓRIA.
          </p>
          <form
            className="brand-form"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              void run(() =>
                withView("/metrics", {
                  service_id: f.get("service_id"),
                  metric: f.get("metric"),
                  period: f.get("period"),
                  value: Number(f.get("value")),
                  target:
                    f.get("target") === "" ? null : Number(f.get("target")),
                  source: f.get("source"),
                  confirmed: true,
                }),
              );
            }}
          >
            <label>
              Serviço medido
              <select aria-label="Serviço medido" name="service_id" required>
                {serviceOptions}
              </select>
            </label>
            <label>
              Indicador
              <select aria-label="Indicador" name="metric" required>
                {view.metric_catalog.map((m) => (
                  <option value={m.id} key={m.id}>
                    {m.label} ({m.unit})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Período
              <input
                aria-label="Período"
                name="period"
                type="month"
                required
                defaultValue={monthNow()}
                max={monthNow()}
              />
            </label>
            <label>
              Valor observado
              <input
                aria-label="Valor observado"
                name="value"
                type="number"
                min="0"
                max="1000000000000"
                step="any"
                required
              />
            </label>
            <label>
              Meta do período (opcional)
              <input
                aria-label="Meta do período (opcional)"
                name="target"
                type="number"
                min="0"
                step="any"
              />
            </label>
            <label>
              Fonte da métrica
              <input
                aria-label="Fonte da métrica"
                name="source"
                required
                minLength={2}
                maxLength={250}
                placeholder="Relatório, painel ou registro interno"
              />
            </label>
            <label className="check">
              <input type="checkbox" required /> Confirmo os valores e a fonte.
            </label>
            <button className="primary" disabled={busy}>
              Registrar métrica
            </button>
          </form>
          <div className="brand-table-wrap">
            <table className="brand-table">
              <thead>
                <tr>
                  <th>Serviço / indicador</th>
                  <th>Mês</th>
                  <th>Real</th>
                  <th>Meta</th>
                  <th>Variação</th>
                  <th>Fonte</th>
                </tr>
              </thead>
              <tbody>
                {view.metrics.map((m) => (
                  <tr key={m.service_id + m.metric + m.period}>
                    <td>
                      {nameOf(m.service_id)} · {m.label}
                    </td>
                    <td>{m.period}</td>
                    <td>
                      {m.value.toLocaleString("pt-BR")} {m.unit}
                    </td>
                    <td>
                      {m.target === null
                        ? "—"
                        : m.target +
                          " · " +
                          (m.target_met === null
                            ? "referência"
                            : m.target_met
                              ? "atingida"
                              : "não atingida")}
                    </td>
                    <td>
                      {m.delta === null
                        ? "—"
                        : m.delta.toLocaleString("pt-BR") +
                          " vs. " +
                          m.previous_period}
                    </td>
                    <td>{m.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!view.metrics.length && (
            <p className="note">Nenhum resultado registrado.</p>
          )}
        </>
      )}
      {tab === "plan" && (
        <>
          <div className="section-title">
            <h3>Entregas e materiais</h3>
            <button
              className="secondary"
              onClick={() =>
                setPlan({
                  item_id: "",
                  service_id: view.inventory[0].service_id,
                  month,
                  title: "",
                  material: "",
                  due_on: null,
                  status: "planned",
                  result: "",
                })
              }
            >
              Novo material
            </button>
          </div>
          <label>
            Mês do planejamento
            <input
              aria-label="Mês do planejamento"
              type="month"
              value={month}
              onChange={(e) => {
                setMonth(e.target.value);
                setPlan(undefined);
              }}
            />
          </label>
          {view.plans
            .filter((p) => p.month === month)
            .map((p) => (
              <div className="note" key={p.item_id}>
                <strong>{p.title}</strong> · {nameOf(p.service_id)} ·{" "}
                {delivery[p.status]}
                <p className="muted">
                  {p.due_on || "Sem prazo"}
                  {p.result ? " · " + p.result : ""}
                </p>
                <details>
                  <summary>Material de execução</summary>
                  <p className="brand-material">
                    {p.material || "Sem material registrado"}
                  </p>
                </details>
                <button className="secondary small" onClick={() => setPlan(p)}>
                  Editar material
                </button>
              </div>
            ))}
          {plan && (
            <form
              className="brand-form"
              onSubmit={(e) => {
                e.preventDefault();
                void run(async () => {
                  const {
                    item_id,
                    service_id,
                    month,
                    title,
                    material,
                    due_on,
                    status,
                    result,
                  } = plan;
                  await withView("/plans", {
                    item_id,
                    service_id,
                    month,
                    title,
                    material,
                    due_on,
                    status,
                    result,
                    confirmed: true,
                  });
                  setPlan(undefined);
                });
              }}
            >
              <label>
                Serviço da entrega
                <select
                  aria-label="Serviço da entrega"
                  value={plan.service_id}
                  onChange={(e) =>
                    setPlan({ ...plan, service_id: e.target.value })
                  }
                >
                  {serviceOptions}
                </select>
              </label>
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    const draft = await api<{
                      title: string;
                      material: string;
                      sources: { id: string; title: string }[];
                    }>(
                      root +
                        "/plan-draft?" +
                        new URLSearchParams({
                          service_id: plan.service_id,
                          month: plan.month,
                        }),
                    );
                    setPlan({
                      ...plan,
                      title: plan.title || draft.title,
                      material:
                        draft.material +
                        "\nReferências conceituais: " +
                        draft.sources
                          .map((s) => s.id + " — " + s.title)
                          .join("; "),
                    });
                  })
                }
              >
                Sugerir rascunho de execução
              </button>
              <label>
                Título do material
                <input
                  aria-label="Título do material"
                  required
                  minLength={2}
                  maxLength={150}
                  value={plan.title}
                  onChange={(e) => setPlan({ ...plan, title: e.target.value })}
                />
              </label>
              <label>
                Planejamento / conteúdo / referência
                <textarea
                  aria-label="Planejamento / conteúdo / referência"
                  rows={7}
                  maxLength={8000}
                  value={plan.material}
                  onChange={(e) =>
                    setPlan({ ...plan, material: e.target.value })
                  }
                  placeholder="Calendário editorial, copy de página, briefing, plano de campanha ou link autorizado"
                />
              </label>
              <label>
                Prazo
                <input
                  aria-label="Prazo"
                  type="date"
                  value={plan.due_on || ""}
                  onChange={(e) =>
                    setPlan({ ...plan, due_on: e.target.value || null })
                  }
                />
              </label>
              <label>
                Status da execução
                <select
                  aria-label="Status da execução"
                  value={plan.status}
                  onChange={(e) => setPlan({ ...plan, status: e.target.value })}
                >
                  {options(delivery)}
                </select>
              </label>
              <label>
                Resultado / evidência de entrega
                <textarea
                  aria-label="Resultado / evidência de entrega"
                  maxLength={500}
                  value={plan.result}
                  onChange={(e) => setPlan({ ...plan, result: e.target.value })}
                />
              </label>
              <label className="check">
                <input type="checkbox" required /> Confirmo o registro.
              </label>
              <div className="toolbar">
                <button className="primary" disabled={busy}>
                  Salvar material mensal
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setPlan(undefined)}
                >
                  Cancelar
                </button>
              </div>
            </form>
          )}
        </>
      )}
      {tab === "history" && (
        <>
          <p className="muted">
            Últimos 100 registros de decisões confirmadas, preservando as
            versões anteriores.
          </p>
          {view.history.map((h) => (
            <div key={h.sequence} className="note">
              <strong>{nameOf(h.payload.service_id)}</strong> ·{" "}
              {stages[h.payload.stage]} · {h.payload.observed_on}
              <p>{h.payload.observation}</p>
              <p>
                Fonte: {h.payload.source} · Motivo:{" "}
                {h.payload.reason || "Não informado"}
              </p>
              {h.payload.next_action && (
                <p>Próxima ação: {h.payload.next_action}</p>
              )}
            </div>
          ))}
        </>
      )}
    </section>
  );
}
