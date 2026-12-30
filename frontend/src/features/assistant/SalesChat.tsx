import { useEffect, useRef, useState } from "react";
import {
  MessageSquare,
  ArrowUp,
  RotateCcw,
  Loader2,
  Upload,
} from "lucide-react";
import { api, post } from "../../services/api";
import { err } from "../../lib/constants";
import type { Contact } from "../crm/model";
import type { SalesReply, Turn, Channel } from "./model";
import { ReplyCard } from "./ReplyCard";
import { ConversationPanel } from "../crm/ConversationPanel";
import { NewContact } from "../crm/ContactForm";
import type { Service } from "../../types/models";
import type { GuideRequest } from "../guide/actions";

const examples = [
  "O cliente disse que achou caro o site. Como respondo?",
  "Crie uma abordagem consultiva para oferecer automação de agendamentos a uma psicóloga.",
  "Prepare um follow-up de proposta de criativos sem pressionar.",
  "Como aplicar perguntas SPIN em uma reunião de descoberta?",
];

export function SalesChat({
  llmConfigured,
  initial,
  brandId,
  brandContactId,
  guideRequest,
  onGuideHandled,
}: {
  llmConfigured: boolean;
  initial?: { question: string; crm_contact_id: string };
  brandId?: string;
  brandContactId?: string;
  guideRequest?: GuideRequest;
  onGuideHandled?: () => void;
}) {
  const [turns, setTurns] = useState<Turn[]>([]),
    [query, setQuery] = useState(initial?.question || ""),
    [contacts, setContacts] = useState<Contact[]>([]),
    [contactId, setContactId] = useState(
      brandContactId || initial?.crm_contact_id || "",
    ),
    [channel, setChannel] = useState<Channel>("whatsapp"),
    [useModel, setUseModel] = useState(false),
    [useConversation, setUseConversation] = useState(true),
    [loading, setLoading] = useState(false),
    [error, setError] = useState(""),
    [draft, setDraft] = useState(""),
    [importing, setImporting] = useState(false),
    [creating, setCreating] = useState(false),
    [services, setServices] = useState<Service[]>([]);
  const sequence = useRef(0);
  const [suggestedQuestion, setSuggestedQuestion] = useState("");
  useEffect(() => {
    if (!guideRequest || loading) return;
    if (guideRequest.action === "whatsapp") {
      setChannel("whatsapp");
      setImporting(true);
      setCreating(false);
    } else if (guideRequest.question) {
      setImporting(false);
      setSuggestedQuestion(guideRequest.question);
    }
    onGuideHandled?.();
  }, [guideRequest, loading, onGuideHandled]);
  const brandRoot = brandId
    ? "/brands/" + encodeURIComponent(brandId) + "/chat"
    : "";
  const [historyReady, setHistoryReady] = useState(!brandId);
  useEffect(() => {
    if (!brandRoot) {
      setHistoryReady(true);
      return;
    }
    let live = true;
    setHistoryReady(false);
    api<Turn[]>(brandRoot)
      .then((r) => {
        if (live) {
          setTurns(r);
          sequence.current = r.at(-1)?.id || 0;
          setDraft(r.at(-1)?.response.draft || "");
          setHistoryReady(true);
        }
      })
      .catch((e) => {
        if (live) setError(err(e));
      });
    return () => {
      live = false;
    };
  }, [brandRoot]);
  const latest = useRef<HTMLDivElement>(null);
  const threadBlocked = turns.some((t) => t.response.status === "blocked");
  const contact = contacts.find((c) => c.id === contactId);
  useEffect(() => {
    let alive = true;
    api<Contact[]>("/crm/contacts")
      .then((r) => {
        if (alive) setContacts(r);
      })
      .catch((e) => {
        if (alive) setError(err(e));
      });
    return () => {
      alive = false;
    };
  }, []);
  const clear = () => {
    setTurns([]);
    setDraft("");
    setError("");
  };
  async function reset() {
    if (brandRoot) {
      if (
        !window.confirm(
          "Limpar as perguntas e respostas do chat desta marca? O CRM e a conversa importada não serão excluídos.",
        )
      )
        return;
      try {
        await api(brandRoot, { method: "DELETE" });
      } catch (e) {
        setError(err(e));
        return;
      }
    }
    clear();
  }
  async function ask(text = query) {
    if (!text.trim() || loading || importing || !historyReady) return;
    setLoading(true);
    setError("");
    try {
      const result = await post<SalesReply>(brandRoot || "/assistant/chat", {
        question: text.trim(),
        history: turns.slice(-12).map((t) => t.question),
        previous_draft: draft,
        crm_contact_id: contactId,
        channel,
        llm_consent: !brandId && llmConfigured && useModel,
        use_conversation: useConversation,
      });
      const id = ++sequence.current;
      setTurns((old) => [
        ...old,
        { id, question: text.trim(), response: result, channel },
      ]);
      setDraft(result.draft);
      setQuery("");
      requestAnimationFrame(() =>
        latest.current?.scrollIntoView({
          block: "nearest",
          behavior: "smooth",
        }),
      );
    } catch (e) {
      setError(err(e));
    } finally {
      setLoading(false);
    }
  }
  return (
    <section
      className="card sales-chat"
      data-task-view={importing ? "whatsapp" : "sales"}
    >
      <div className="chat-controls">
        <div className="section-title">
          <h2>
            <MessageSquare size={20} /> Copiloto comercial
          </h2>
          <button
            type="button"
            className="secondary small"
            disabled={loading || importing || !turns.length}
            onClick={() => void reset()}
          >
            <RotateCcw size={15} /> Nova conversa
          </button>
        </div>
        <div className="chat-options">
          <label>
            {brandId
              ? "Contato da marca (altere no projeto)"
              : "Contato do CRM (opcional)"}
            <select
              aria-label="Contato do CRM"
              disabled={loading || !!brandId}
              value={contactId}
              onChange={(e) => {
                setContactId(e.target.value);
                setCreating(false);
                clear();
              }}
            >
              <option value="">
                {brandId
                  ? "Marca sem contato vinculado"
                  : "Conversa geral de vendas"}
              </option>
              {contacts
                .filter(
                  (c) =>
                    c.id === brandContactId ||
                    !["nao_contatar", "perdido"].includes(c.stage),
                )
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} · {c.company}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Canal da mensagem
            <select
              aria-label="Canal da mensagem"
              disabled={loading || importing || !historyReady}
              value={channel}
              onChange={(e) => setChannel(e.target.value as Channel)}
            >
              <option value="whatsapp">WhatsApp</option>
              <option value="instagram">Instagram</option>
              <option value="email">E-mail</option>
              <option value="other">Outro</option>
            </select>
          </label>
        </div>
        <div className="toolbar">
          <button
            type="button"
            data-task-action={importing ? undefined : "whatsapp"}
            className={importing ? "secondary" : "primary"}
            disabled={loading}
            onClick={() => {
              if (!importing) setChannel("whatsapp");
              setImporting(!importing);
              setCreating(false);
            }}
          >
            <Upload size={16} />{" "}
            {importing ? "Voltar à conversa" : "Importar conversa (TXT/ZIP)"}
          </button>
          {!importing && (
            <small className="muted">
              Adicione o histórico exportado do WhatsApp para personalizar as
              respostas.
            </small>
          )}
        </div>
        {importing && !contact && brandId && (
          <p className="note">
            Vincule ou cadastre o contato no espaço da marca antes de importar a
            conversa.
          </p>
        )}
        {importing && !contact && !brandId && (
          <div className="note">
            <p>
              Selecione o contato do CRM acima ou cadastre o cliente desta
              conversa. O histórico ficará vinculado ao mesmo contato, sem
              misturar empresas.
            </p>
            {!creating && (
              <button
                type="button"
                className="secondary"
                onClick={async () => {
                  try {
                    setServices(await api<Service[]>("/crm/services"));
                    setCreating(true);
                  } catch (e) {
                    setError(err(e));
                  }
                }}
              >
                Cadastrar contato para importação
              </button>
            )}
            {creating && (
              <NewContact
                services={services}
                candidates={[]}
                done={(c) => {
                  setContacts((previous) => [
                    ...previous.filter((x) => x.id !== c.id),
                    c,
                  ]);
                  setContactId(c.id);
                  setCreating(false);
                  clear();
                }}
                cancel={() => setCreating(false)}
              />
            )}
          </div>
        )}
        {importing && contact && (
          <ConversationPanel
            key={contact.id}
            root={"/crm/contacts/" + encodeURIComponent(contact.id)}
            contact={contact}
            importOnly
            onChange={() => {
              if (!brandId) clear();
              setUseConversation(true);
            }}
          />
        )}
        {contactId && channel === "whatsapp" && (
          <label className="check">
            <input
              type="checkbox"
              checked={useConversation}
              disabled={loading || importing || !historyReady}
              onChange={(e) => {
                setUseConversation(e.target.checked);
                if (!brandId) clear();
              }}
            />{" "}
            Usar histórico importado deste contato (quando disponível)
          </label>
        )}
        {llmConfigured && !brandId ? (
          <label className="check">
            <input
              type="checkbox"
              checked={useModel}
              disabled={loading}
              onChange={(e) => setUseModel(e.target.checked)}
            />
            Usar modelo local opcional para redigir (sem API externa)
          </label>
        ) : (
          <p className="note">
            Modo local: RAG e playbook comercial, sem modelo generativo.
          </p>
        )}
        {initial?.question && !turns.length && (
          <p className="note">
            Contexto do diagnóstico revisado de branding. Confira a pergunta e o
            contato antes de enviar ao assistente.
          </p>
        )}
        <small className="muted">
          As respostas usam o playbook comercial e exigem revisão. Não cole
          informações de pacientes ou dados sensíveis de terceiros.
        </small>
      </div>
      {!turns.length && (
        <div className="chat-welcome">
          <h2>Vamos trabalhar uma oportunidade?</h2>
          <p>
            Conte a situação, o serviço que deseja vender ou a objeção do
            cliente. Receba uma estratégia fundamentada e uma mensagem para
            enviar.
          </p>
          <div className="chat-suggestions">
            {examples.map((q) => (
              <button
                type="button"
                className="secondary"
                key={q}
                disabled={loading || importing || !historyReady}
                onClick={() => ask(q)}
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="chat-thread" aria-live="polite" hidden={importing}>
        {turns.map((turn, i) => (
          <div className="chat-turn" key={turn.id}>
            <div className="chat-user">
              <small>Você</small>
              <p>{turn.question}</p>
            </div>
            <ReplyCard
              turn={turn}
              contact={contact}
              latest={i === turns.length - 1}
              onDraft={setDraft}
              threadBlocked={threadBlocked}
              onHoldResolved={() => {
                if (!brandId) clear();
              }}
            />
          </div>
        ))}
        {loading && (
          <p className="note" role="status">
            <Loader2 className="spin" size={16} /> Recuperando a base comercial
            e preparando a resposta...
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div ref={latest} />
      </div>
      {suggestedQuestion && (
        <div className="note">
          <strong>Pergunta encaminhada pelo agente interativo</strong>
          <p>{suggestedQuestion}</p>
          <button
            className="secondary small"
            type="button"
            disabled={loading || importing || !historyReady}
            onClick={() => {
              if (
                query.trim() &&
                query !== suggestedQuestion &&
                !window.confirm("Substituir a pergunta não enviada?")
              )
                return;
              setQuery(suggestedQuestion);
              setSuggestedQuestion("");
            }}
          >
            Usar pergunta
          </button>
          <button
            className="secondary small"
            type="button"
            onClick={() => setSuggestedQuestion("")}
          >
            Dispensar
          </button>
        </div>
      )}
      <form
        className="chat-composer"
        onSubmit={(e) => {
          e.preventDefault();
          ask();
        }}
      >
        <label>
          Mensagem ao assistente
          <textarea
            aria-label="Mensagem ao assistente"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ex.: deixe a mensagem mais curta, com uma pergunta de qualificação..."
            rows={3}
            maxLength={1800}
            disabled={loading || importing || !historyReady}
          />
        </label>
        <button
          className="primary"
          disabled={!query.trim() || loading || importing}
          type="submit"
        >
          {loading ? (
            <Loader2 size={18} className="spin" />
          ) : (
            <ArrowUp size={18} />
          )}{" "}
          Enviar ao assistente
        </button>
      </form>
      <small className="muted">
        Contexto mantido nesta conversa, sem enviar automaticamente a clientes.
        A troca de contato inicia nova conversa.
      </small>
    </section>
  );
}
