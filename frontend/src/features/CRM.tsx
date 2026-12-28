import { MetricsPanel } from "./crm/MetricsPanel";
import { useCallback, useEffect, useState } from "react";
import { Bell, CalendarClock, Plus, Search, UserRound } from "lucide-react";
import { api, post } from "../services/api";
import { STAGES, err } from "../lib/constants";
import type { Service } from "../types/models";
import type { Contact, Candidate } from "./crm/model";
import { stages, fmt, isClosed } from "./crm/model";
import { NewContact } from "./crm/ContactForm";
import { ContactPanel } from "./crm/ContactPanel";
export function CRM({ openBrand }: { openBrand?: (id: string) => void }) {
  const [contacts, setContacts] = useState<Contact[]>([]),
    [reminders, setReminders] = useState<Contact[]>([]),
    [services, setServices] = useState<Service[]>([]),
    [candidates, setCandidates] = useState<Candidate[]>([]),
    [selected, setSelected] = useState(""),
    [adding, setAdding] = useState(false),
    [q, setQ] = useState(""),
    [filter, setFilter] = useState(""),
    [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try {
      const [c, r] = await Promise.all([
        api<Contact[]>("/crm/contacts"),
        api<Contact[]>("/crm/reminders"),
      ]);
      setContacts(c);
      setReminders(r);
      setError("");
    } catch (e) {
      setError(err(e));
    }
  }, []);
  useEffect(() => {
    refresh();
    api<Service[]>("/crm/services")
      .then(setServices)
      .catch((e) => setError(err(e)));
    const t = window.setInterval(refresh, 30000);
    return () => window.clearInterval(t);
  }, [refresh]);
  async function add() {
    try {
      setCandidates(await api<Candidate[]>("/crm/candidates"));
      setAdding(true);
      setSelected("");
    } catch (e) {
      setError(err(e));
    }
  }
  function updated(c: Contact) {
    setContacts((prev) => [c, ...prev.filter((x) => x.id !== c.id)]);
    setSelected(c.id);
    setAdding(false);
    refresh();
  }
  const active = contacts.find((c) => c.id === selected);
  const visible = contacts.filter(
    (c) =>
      (!filter || c.stage === filter) &&
      [c.name, c.company, c.segment].some((v) =>
        v.toLowerCase().includes(q.toLowerCase()),
      ),
  );
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>CRM de relacionamento</h1>
          <p>Contatos já realizados, guia de negociação e acompanhamento.</p>
        </div>
        <button className="primary" onClick={add}>
          <Plus size={18} /> Novo contato
        </button>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {active && openBrand && (
        <button
          className="secondary brand-origin-action"
          onClick={async () => {
            const objective = window.prompt(
              "Objetivo inicial do projeto",
              "Acompanhar o relacionamento e diagnosticar oportunidades",
            );
            if (!objective?.trim()) return;
            try {
              const b = await post<{ id: string }>("/brands/from-origin", {
                crm_contact_id: active.id,
                objective,
              });
              openBrand(b.id);
            } catch (e) {
              setError(err(e));
            }
          }}
        >
          Abrir projeto da marca de {active.company}
        </button>
      )}
      <div className="metric-grid crm-metrics">
        <div className="metric">
          <UserRound size={20} />
          <span>Contatos</span>
          <strong>{contacts.length}</strong>
        </div>
        <div className="metric">
          <Bell size={20} />
          <span>Retornos vencidos</span>
          <strong>{reminders.length}</strong>
        </div>
        <div className="metric">
          <CalendarClock size={20} />
          <span>Com próxima ação</span>
          <strong>
            {contacts.filter((c) => c.due_at && !isClosed(c.stage)).length}
          </strong>
        </div>
        <div className="metric">
          <span>Propostas em andamento</span>
          <strong>
            {contacts.filter((c) => c.stage === "proposta").length}
          </strong>
        </div>
      </div>
      <section className="card crm-notices">
        <div className="section-title">
          <h2>
            <Bell size={18} /> Avisos internos
          </h2>
          <button className="secondary small" onClick={refresh}>
            Atualizar
          </button>
        </div>
        {reminders.length ? (
          reminders.map((c) => (
            <button
              className="crm-notice"
              key={c.id}
              onClick={() => {
                setSelected(c.id);
                setAdding(false);
              }}
            >
              <strong>
                {c.name} · {c.company}
              </strong>
              <span>
                {c.next_action} — {fmt(c.due_at)}
              </span>
            </button>
          ))
        ) : (
          <p className="muted">
            Nenhuma ação vencida. Avisos aparecem aqui enquanto o CRM estiver
            aberto.
          </p>
        )}
      </section>
      <MetricsPanel />
      <div className="crm-layout">
        <section className="card crm-list">
          <h2>Contatos cadastrados</h2>
          <label className="searchbox">
            <Search size={16} />
            <input
              placeholder="Buscar contato ou empresa"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </label>
          <select
            aria-label="Filtrar etapa CRM"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="">Todas as etapas</option>
            {stages.map((s) => (
              <option key={s} value={s}>
                {STAGES[s]}
              </option>
            ))}
          </select>
          {visible.length ? (
            visible.map((c) => (
              <button
                key={c.id}
                className={"crm-contact " + (c.id === selected ? "chosen" : "")}
                onClick={() => {
                  setSelected(c.id);
                  setAdding(false);
                }}
              >
                <strong>{c.name}</strong>
                <span>{c.company}</span>
                <small>
                  {STAGES[c.stage]}
                  {c.due_at ? " · " + fmt(c.due_at) : ""}
                </small>
              </button>
            ))
          ) : (
            <p className="muted">Nenhum contato neste filtro.</p>
          )}
        </section>
        {adding ? (
          <NewContact
            services={services}
            candidates={candidates}
            done={updated}
            cancel={() => setAdding(false)}
          />
        ) : active ? (
          <ContactPanel
            key={active.id + ":" + active.revision}
            contact={active}
            services={services}
            updated={updated}
          />
        ) : (
          <section className="card empty">
            <UserRound size={30} />
            <h2>Selecione ou adicione um contato</h2>
            <p>As empresas da base CNPJ não entram automaticamente no CRM.</p>
          </section>
        )}
      </div>
    </>
  );
}
