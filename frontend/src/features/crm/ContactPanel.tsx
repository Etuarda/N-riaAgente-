import { ConversationPanel } from "./ConversationPanel";
import { DiscoveryPanel } from "../discovery/DiscoveryPanel";
import { useState, useEffect } from "react";
import { CalendarClock, ArrowUpRight } from "lucide-react";
import { api, post } from "../../services/api";
import { STAGES, err } from "../../lib/constants";
import type { Service } from "../../types/models";
import type { Contact, Fields, Event, Guide } from "./model";
import { stages, objections, channels, fmt, isClosed } from "./model";
import { ContactFields } from "./ContactForm";
export function ContactPanel({
  contact,
  services,
  updated,
}: {
  contact: Contact;
  services: Service[];
  updated: (c: Contact) => void;
}) {
  const root = "/crm/contacts/" + encodeURIComponent(contact.id);
  const [fields, setFields] = useState<Fields>({
    name: contact.name,
    company: contact.company,
    segment: contact.segment,
    service_id: contact.service_id,
    profile: contact.profile,
  });
  const [stage, setStage] = useState(contact.stage),
    [objection, setObjection] = useState(contact.objection),
    [note, setNote] = useState(""),
    [channel, setChannel] = useState("other"),
    [eventType, setEventType] = useState("legacy"),
    [occurred, setOccurred] = useState(""),
    [eventKey] = useState(() => crypto.randomUUID()),
    [action, setAction] = useState(""),
    [due, setDue] = useState(""),
    [history, setHistory] = useState<Event[]>([]),
    [guide, setGuide] = useState<Guide | null>(null),
    [message, setMessage] = useState(""),
    [delivery, setDelivery] = useState("whatsapp"),
    [reviewed, setReviewed] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false);
  const closed = isClosed(contact.stage);
  useEffect(() => {
    let live = true;
    api<Event[]>(root + "/history")
      .then((h) => {
        if (live) setHistory(h);
      })
      .catch((e) => {
        if (live) setError(err(e));
      });
    return () => {
      live = false;
    };
  }, [root]);
  const doWork = async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await work();
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  };
  async function open() {
    if (!reviewed || closed) return;
    const win = window.open("about:blank", "_blank");
    if (win) win.opener = null;
    await doWork(async () => {
      try {
        const result = await post<{ url: string; sent: false }>(
          root + "/open",
          { channel: delivery, message, reviewed },
        );
        if (win) win.location.replace(result.url);
        else window.location.assign(result.url);
        setNotice(
          delivery === "instagram"
            ? "Perfil aberto; copie a mensagem na conversa."
            : "Conversa preparada. O envio é manual.",
        );
      } catch (e) {
        win?.close();
        throw e;
      }
    });
  }
  return (
    <div className="crm-detail">
      <section className="card crm-form">
        <div className="section-title">
          <div>
            <h2>{contact.name}</h2>
            <p>
              {contact.company} · {contact.segment || "Segmento a definir"}
            </p>
          </div>
          <span className="pill">{STAGES[contact.stage]}</span>
        </div>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="note">
            {notice}
          </p>
        )}
        {closed && (
          <p className="note">
            Contato encerrado ou bloqueado. Nova abordagem indisponível.
          </p>
        )}
        <details>
          <summary>Editar cadastro e autorizações</summary>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              doWork(async () => updated(await post<Contact>(root, fields)));
            }}
          >
            <ContactFields
              value={fields}
              onChange={setFields}
              services={services}
              blocked={contact.stage === "nao_contatar"}
            />
            <button className="secondary" disabled={busy}>
              Salvar cadastro
            </button>
          </form>
        </details>
        <div className="crm-next">
          <CalendarClock size={18} />
          <div>
            <strong>{contact.next_action || "Sem retorno agendado"}</strong>
            <p>{fmt(contact.due_at)}</p>
          </div>
        </div>
        <h3>Registrar interação e próximo passo</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            doWork(async () =>
              updated(
                await post<Contact>(root + "/events", {
                  stage,
                  objection,
                  note,
                  channel,
                  next_action: action,
                  due_at: due ? new Date(due).toISOString() : null,
                  event_type: eventType,
                  occurred_at:
                    eventType !== "legacy" && occurred
                      ? new Date(occurred).toISOString()
                      : null,
                  idempotency_key: eventType !== "legacy" ? eventKey : "",
                }),
              ),
            );
          }}
        >
          <label>
            Tipo de evento confirmado
            <select
              value={eventType}
              onChange={(e) => setEventType(e.target.value)}
            >
              <option value="legacy">Nota / interação sem classificação</option>
              <option value="sent_confirmed">
                Mensagem efetivamente enviada
              </option>
              <option value="response_confirmed">Resposta recebida</option>
              <option value="meeting_held">Reunião realizada</option>
              <option value="proposal_confirmed">Proposta enviada</option>
              <option value="won_confirmed">Venda confirmada</option>
              <option value="lost_confirmed">Venda perdida</option>
              <option value="opted_out">Recusa / não contatar</option>
            </select>
          </label>
          {eventType !== "legacy" && (
            <label>
              Data e hora real do evento{" "}
              <input
                type="datetime-local"
                required
                value={occurred}
                onChange={(e) => setOccurred(e.target.value)}
              />
            </label>
          )}
          <div className="crm-form-grid">
            <label>
              Estágio
              <select
                aria-label="Estágio"
                value={stage}
                onChange={(e) => {
                  setStage(e.target.value);
                  if (isClosed(e.target.value)) {
                    setDue("");
                    setAction("");
                  }
                }}
              >
                {stages
                  .filter(
                    (s) =>
                      contact.stage !== "nao_contatar" || s === "nao_contatar",
                  )
                  .map((s) => (
                    <option key={s} value={s}>
                      {STAGES[s]}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Canal
              <select
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
              >
                {Object.entries(channels).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Objeção relatada
              <select
                aria-label="Objeção relatada"
                value={objection}
                onChange={(e) => {
                  setObjection(e.target.value);
                  if (e.target.value === "refusal") {
                    setStage("nao_contatar");
                    setAction("");
                    setDue("");
                  }
                }}
              >
                {Object.entries(objections).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Data do retorno (fuso do dispositivo)
              <input
                type="datetime-local"
                value={due}
                disabled={isClosed(stage) || closed}
                onChange={(e) => setDue(e.target.value)}
              />
            </label>
          </div>
          <label>
            Resumo real da interação
            <textarea
              required
              rows={3}
              maxLength={800}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </label>
          <label>
            Próxima ação (opcional)
            <input
              maxLength={240}
              value={action}
              disabled={isClosed(stage) || closed}
              onChange={(e) => setAction(e.target.value)}
              placeholder="Ex.: confirmar reunião"
            />
          </label>
          <button className="primary" disabled={busy}>
            Registrar interação
          </button>
        </form>
      </section>
      <ConversationPanel
        key={root + "/conversation"}
        root={root}
        contact={contact}
        onChange={() => {
          doWork(async () => updated(await api<Contact>(root)));
        }}
      />
      <DiscoveryPanel key={root} root={root} />
      <section className="card crm-form">
        <div className="section-title">
          <div>
            <h2>Guia comercial e mensagem</h2>
            <p>Etapa, serviço e objeção registrada + referências do RAG.</p>
          </div>
        </div>
        <button
          className="primary"
          disabled={busy || closed}
          onClick={() =>
            doWork(async () => {
              const g = await post<Guide>(root + "/guide", {});
              setGuide(g);
              setMessage(g.draft || "");
              setReviewed(false);
            })
          }
        >
          Preparar guia personalizado
        </button>
        {guide?.status === "blocked" && <p className="error">{guide.reason}</p>}
        {guide?.status === "review_required" && (
          <>
            <h3>Diferencial a demonstrar</h3>
            <p>{guide.differential}</p>
            {guide.focus && (
              <p className="muted">Tema de descoberta: {guide.focus}</p>
            )}
            {!!guide.steps?.length && (
              <>
                <h3>Como conduzir a conversa</h3>
                <ol>
                  {guide.steps.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              </>
            )}
            {guide.service && (
              <details>
                <summary>Escopo de {guide.service.name}</summary>
                <p>Entregas: {guide.service.deliverables.join(" · ")}</p>
                <p>Pré-requisitos: {guide.service.prerequisites.join(" · ")}</p>
                <p>Exclusões: {guide.service.exclusions.join(" · ")}</p>
              </details>
            )}
            {guide.context && (
              <p className="note">
                Contexto declarado: {guide.context} · {guide.context_source}
              </p>
            )}
            <p className="muted">{guide.caution}</p>
            <label>
              Mensagem personalizada para revisão
              <textarea
                rows={6}
                maxLength={1200}
                value={message}
                onChange={(e) => {
                  setMessage(e.target.value);
                  setReviewed(false);
                }}
              />
            </label>
            <div className="crm-actions">
              <button
                className="secondary"
                disabled={!message.trim()}
                onClick={() =>
                  doWork(async () => {
                    await navigator.clipboard.writeText(message);
                    setNotice("Mensagem copiada.");
                  })
                }
              >
                Copiar mensagem
              </button>
              <select
                aria-label="Canal para mensagem"
                value={delivery}
                onChange={(e) => {
                  setDelivery(e.target.value);
                  setReviewed(false);
                }}
              >
                <option value="whatsapp">WhatsApp</option>
                <option value="instagram">Instagram</option>
              </select>
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={reviewed}
                onChange={(e) => setReviewed(e.target.checked)}
              />
              Revisei a mensagem e confirmo autorização.
            </label>
            <button
              className="primary"
              disabled={
                busy ||
                closed ||
                !reviewed ||
                !message.trim() ||
                !(delivery === "whatsapp"
                  ? contact.profile.whatsapp_permission
                  : contact.profile.instagram_permission)
              }
              onClick={open}
            >
              Abrir canal manualmente <ArrowUpRight size={16} />
            </button>
            <p>Próximo passo: {guide.next_action}</p>
            <details>
              <summary>
                Referências do playbook ({guide.sources?.length || 0})
              </summary>
              {guide.sources?.map((s) => (
                <div key={s.id} className="crm-source">
                  <strong>
                    {s.id} · {s.title}
                  </strong>
                  <p>{s.principle}</p>
                  <small>Referências: {s.references.join(", ")}</small>
                </div>
              ))}
            </details>
          </>
        )}
      </section>
      <section className="card">
        <h2>Histórico de interações</h2>
        {history.map((h) => (
          <div className="crm-event" key={h.id}>
            <strong>
              {STAGES[h.stage]} · {channels[h.channel] || h.channel}
            </strong>
            <small>{fmt(h.created_at)}</small>
            <p>{h.note}</p>
            {h.objection !== "none" && (
              <p className="muted">Objeção: {objections[h.objection]}</p>
            )}
          </div>
        ))}
      </section>
    </div>
  );
}
