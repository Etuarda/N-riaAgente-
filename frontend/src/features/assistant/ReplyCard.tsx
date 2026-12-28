import { useState } from "react";
import { BookOpen, Copy, ArrowUpRight } from "lucide-react";
import { post } from "../../services/api";
import { err } from "../../lib/constants";
import type { Turn, CommercialState } from "./model";
import type { Contact } from "../crm/model";

export function ReplyCard({
  turn,
  contact,
  latest,
  onDraft,
  threadBlocked,
  onHoldResolved,
}: {
  turn: Turn;
  contact: Contact | undefined;
  latest: boolean;
  onDraft: (draft: string) => void;
  threadBlocked: boolean;
  onHoldResolved: () => void;
}) {
  const { response } = turn;
  const [draft, setDraft] = useState(response.draft),
    [editing, setEditing] = useState(false),
    [reviewed, setReviewed] = useState(false),
    [confirmedFalsePositive, setConfirmedFalsePositive] = useState(false),
    [url, setUrl] = useState(""),
    [busy, setBusy] = useState(false),
    [notice, setNotice] = useState(""),
    [error, setError] = useState("");
  const linked = latest && contact && response.crm_contact_id === contact.id;
  const channel = turn.channel;
  const permission =
    linked &&
    (channel === "whatsapp"
      ? contact.profile.whatsapp_permission && contact.profile.whatsapp
      : channel === "instagram"
        ? contact.profile.instagram_permission && contact.profile.instagram
        : false);
  const canOpen =
    !threadBlocked &&
    !response.historical &&
    linked &&
    permission &&
    reviewed &&
    draft.trim();
  const state = response.commercial_state;
  async function resolveHold() {
    if (!linked || !contact || !confirmedFalsePositive) return;
    setBusy(true);
    setError("");
    try {
      await post<CommercialState>(
        "/crm/contacts/" + encodeURIComponent(contact.id) + "/hold/review",
        { confirmed_false_positive: true },
      );
      onHoldResolved();
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function prepare() {
    if (!canOpen || !contact) return;
    setBusy(true);
    setError("");
    setUrl("");
    try {
      const r = await post<{ url: string; sent: false }>(
        "/crm/contacts/" +
          encodeURIComponent(contact.id) +
          (response.conversation_revision ? "/conversation/open" : "/open"),
        {
          channel,
          message: draft,
          reviewed,
          ...(response.conversation_revision
            ? { conversation_revision: response.conversation_revision }
            : {}),
        },
      );
      setUrl(r.url);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(draft);
      setNotice("Mensagem copiada.");
    } catch {
      setNotice("Selecione o texto e copie manualmente (Ctrl+C).");
    }
  }
  const status =
    response.status === "needs_clarification"
      ? "Precisa de contexto"
      : response.mode === "llm_validated"
        ? "Ollama local + RAG"
        : response.mode === "blocked"
          ? "Contato interrompido"
          : "RAG local · composição controlada";
  const intentLabels: Record<string, string> = {
    discovery: "Diagnóstico SPIN",
    results: "Objeção de resultado/retorno",
    price: "Objeção de preço",
    followup: "Follow-up",
    small_business: "Objeção de porte",
    objectives: "Objetivos",
    time: "Objeção de tempo",
    trust: "Confiança",
    provider: "Fornecedor atual",
    initial: "Prospecção",
    proposal: "Proposta",
    closing: "Fechamento",
    strategy: "Estratégia",
  };
  const sectorLabels: Record<string, string> = {
    architecture: "Arquitetura",
    health: "Atendimento",
    food: "Alimentação",
    retail: "Varejo",
  };
  const contextText = [
    intentLabels[response.intent || ""],
    sectorLabels[response.context_used?.sector || ""],
    response.context_used?.service,
    response.context_used?.tone ? "Tom " + response.context_used.tone : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const modelNotice: Record<string, string> = {
    model_unconfigured: "Ollama não está configurado. Usando o playbook local.",
    model_unavailable:
      "Ollama indisponível ou com tempo excedido. Usando o playbook local.",
    model_busy: "Ollama está ocupado. Usando o playbook local.",
    model_rejected:
      "A resposta do modelo não passou pela validação. Usando o playbook local.",
  };
  return (
    <article className="chat-reply">
      <div className="chat-reply-heading">
        <strong>NÓRIA</strong>
        <small className="pill">{status}</small>
      </div>
      {response.model_status && modelNotice[response.model_status] && (
        <p className="note">{modelNotice[response.model_status]}</p>
      )}
      {contextText && response.status === "review_required" && (
        <small className="muted">Contexto aplicado: {contextText}</small>
      )}
      {response.historical && (
        <p className="muted">
          Registro de resposta anterior. Consulte o estado atual e gere uma nova
          mensagem antes de enviar.
        </p>
      )}
      {response.brand_context && (
        <details className="note">
          <summary>Contexto: {response.brand_context.name}</summary>
          <p>
            {response.brand_context.objective} ·{" "}
            {response.brand_context.segment || "Segmento não informado"}
          </p>
          <p>
            Inventário: {response.brand_context.coverage}/
            {response.brand_context.total}; evidências da marca:{" "}
            {response.brand_context.evidence_count}.
          </p>
          {response.brand_context.facts.map((f) => (
            <p key={f}>{f}</p>
          ))}
        </details>
      )}
      <p className="chat-text">{response.answer}</p>
      {!!response.suggested_assets?.length && (
        <details>
          <summary>Inventário sugerido: confirmar no diagnóstico</summary>
          {response.suggested_assets.map((a) => (
            <p key={a.dimension}>
              <strong>
                {a.dimension} ·{" "}
                {a.presence === "present"
                  ? "Relato de existência"
                  : a.presence === "absent"
                    ? "Relato de ausência"
                    : "Relatos conflitantes"}
              </strong>
              <br />
              {a.excerpt}
            </p>
          ))}
        </details>
      )}
      {!!response.evidence?.length && (
        <details>
          <summary>Evidências privadas da conversa</summary>
          {response.evidence.map((e) => (
            <p key={e.message_id}>
              <small>
                {e.occurred_at} · {e.message_id.slice(0, 8)}
              </small>
              <br />
              {e.excerpt}
            </p>
          ))}
        </details>
      )}
      {response.corpus_mode === "lab" && (
        <p className="muted">Playbook em revisão; uso de laboratório.</p>
      )}
      {response.discovery && (
        <div className="note">
          <strong>Diagnóstico consultivo</strong>
          <p>
            Inventário: {Math.round(response.discovery.coverage * 100)}%
            preenchido. Etapa: {response.discovery.stage}.
          </p>
          {response.discovery.recommendations.map((s) => (
            <p key={s.service_id}>
              {s.name} — {s.reason}
            </p>
          ))}
          <p>{response.discovery.accounting}</p>
        </div>
      )}
      {latest && state && (
        <div className="note">
          <strong>Estado comercial registrado</strong>
          <p>
            Etapa: {state.stage.replaceAll("_", " ")} · Revisão {state.revision}
            {state.followup_pending && state.due_at
              ? " · Retorno: " + new Date(state.due_at).toLocaleString("pt-BR")
              : ""}
          </p>
          {state.blocked && (
            <p>Contato bloqueado. Não prepare nem envie mensagens.</p>
          )}
          {state.hold?.signal === "refusal" && (
            <p>Recusa registrada. Confirme a etapa Não contatar no CRM.</p>
          )}
          {linked && state.hold?.signal === "review" && (
            <>
              <label className="check">
                <input
                  type="checkbox"
                  checked={confirmedFalsePositive}
                  onChange={(e) => setConfirmedFalsePositive(e.target.checked)}
                />
                Verifiquei o relato e confirmo que não houve recusa de contato.
              </label>
              <button
                type="button"
                className="secondary"
                disabled={!confirmedFalsePositive || busy}
                onClick={resolveHold}
              >
                Liberar somente após revisão
              </button>
              {error && (
                <p className="error" role="alert">
                  {error}
                </p>
              )}
            </>
          )}
        </div>
      )}
      {response.recommendations.length > 0 && (
        <>
          <h3>Estratégia recomendada</h3>
          <ul className="chat-techniques">
            {response.recommendations.map((r, i) => (
              <li key={i}>
                {r.text}{" "}
                <a
                  href={"#source-" + turn.id + "-" + r.card_id}
                  className="chat-citation"
                >
                  {r.card_id}
                </a>
              </li>
            ))}
          </ul>
        </>
      )}
      {response.draft && !threadBlocked && (
        <div className="chat-draft">
          <div className="section-title">
            <h3>Mensagem pronta para revisão</h3>
            <button type="button" className="secondary small" onClick={copy}>
              <Copy size={15} /> Copiar mensagem
            </button>
          </div>
          {editing ? (
            <textarea
              aria-label="Mensagem comercial pronta"
              value={draft}
              maxLength={1200}
              rows={5}
              onChange={(e) => {
                setDraft(e.target.value);
                setReviewed(false);
                setUrl("");
                if (latest) onDraft(e.target.value);
              }}
            />
          ) : (
            <p className="chat-text" aria-label="Mensagem comercial pronta">
              {draft}
            </p>
          )}
          <button
            type="button"
            className="secondary small"
            onClick={() => setEditing(!editing)}
          >
            {editing ? "Concluir edição" : "Editar mensagem"}
          </button>
          {notice && (
            <p className="muted" role="status">
              {notice}
            </p>
          )}
          <small className="muted">
            Técnicas aplicadas:{" "}
            {response.draft_card_ids.map((id) => (
              <a
                className="chat-citation"
                href={"#source-" + turn.id + "-" + id}
                key={id}
              >
                {id}{" "}
              </a>
            ))}
          </small>
          {linked && (channel === "whatsapp" || channel === "instagram") && (
            <div className="chat-delivery">
              {!permission ? (
                <p className="note">
                  O contato precisa de canal comercial e autorização registrados
                  no CRM para abrir a conversa. Você pode copiar o texto.
                </p>
              ) : (
                <>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={reviewed}
                      onChange={(e) => {
                        setReviewed(e.target.checked);
                        setUrl("");
                      }}
                    />
                    Revisei a mensagem e confirmo autorização do contato.
                  </label>
                  <button
                    className="primary"
                    type="button"
                    disabled={!canOpen || busy}
                    onClick={prepare}
                  >
                    {busy
                      ? "Validando..."
                      : "Preparar link do " +
                        (channel === "whatsapp" ? "WhatsApp" : "Instagram")}
                  </button>
                  {url && (
                    <a
                      className="primary chat-channel-link"
                      href={url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Abrir{" "}
                      {channel === "whatsapp"
                        ? "WhatsApp com mensagem"
                        : "perfil no Instagram"}{" "}
                      <ArrowUpRight size={15} />
                    </a>
                  )}
                  {url && (
                    <small className="muted">
                      O envio é manual.{" "}
                      {channel === "instagram"
                        ? "Copie e cole a mensagem na conversa."
                        : "Se o navegador bloquear a abertura, copie o texto."}
                    </small>
                  )}
                </>
              )}
            </div>
          )}
          {!linked && latest && (
            <small className="muted">
              Você pode copiar agora ou selecionar um contato do CRM antes de
              pedir uma mensagem para ele.
            </small>
          )}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
        </div>
      )}
      {response.sources.length > 0 && (
        <div className="chat-sources">
          <h3>
            <BookOpen size={17} /> Fontes e referências conceituais
          </h3>
          {response.sources.map((s) => (
            <div
              className="chat-source"
              id={"source-" + turn.id + "-" + s.id}
              key={s.id}
            >
              <strong>
                {s.id} · {s.title}
              </strong>
              <p>{s.principle}</p>
              <ul>
                {s.references.map((r) => (
                  <li key={r.reference_id}>
                    {r.url ? (
                      <a href={r.url} target="_blank" rel="noopener noreferrer">
                        {r.author} — {r.title}
                      </a>
                    ) : (
                      <span>
                        {r.author} — {r.title}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
          <small className="muted">
            {response.reference_policy ||
              "Referências conceituais do playbook original; não são citações literais."}
          </small>
        </div>
      )}
      {response.next_question && (
        <p className="chat-next">{response.next_question}</p>
      )}
    </article>
  );
}
