import { useEffect, useState } from "react";
import { api, post } from "../../services/api";
import { err } from "../../lib/constants";
import type { Contact } from "./model";
import type { SalesReply } from "../assistant/model";

type State = {
  total: number;
  imports: number;
  first: string | null;
  last: string | null;
  revision: string;
  blocked: boolean;
};
type Preview = {
  participants: { name: string; count: number }[];
  samples: { sender: string; text: string }[];
  parsed_count: number;
  skipped: number;
  first: string;
  last: string;
};
type Result = State & {
  parsed_count: number;
  inserted: number;
  duplicates: number;
  exact_duplicate: boolean;
  ambiguous_buckets: number;
  skipped: number;
};
type Message = {
  id: string;
  occurred_at: string;
  role: "operator" | "customer";
  body: string;
};

function encode(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Não foi possível ler o arquivo."));
    reader.onload = () => {
      const v = String(reader.result || "");
      const i = v.indexOf(",");
      if (i < 0) reject(new Error("Arquivo inválido."));
      else resolve(v.slice(i + 1));
    };
    reader.readAsDataURL(file);
  });
}

export function ConversationPanel({
  root,
  contact,
  onChange,
  importOnly = false,
}: {
  root: string;
  contact: Contact;
  onChange: () => void;
  importOnly?: boolean;
}) {
  const url = root + "/conversation";
  const [state, setState] = useState<State | null>(null),
    [preview, setPreview] = useState<Preview | null>(null),
    [encoded, setEncoded] = useState(""),
    [filename, setFilename] = useState(""),
    [customer, setCustomer] = useState(""),
    [order, setOrder] = useState("DMY"),
    [zone, setZone] = useState("America/Sao_Paulo"),
    [confirmed, setConfirmed] = useState(false),
    [result, setResult] = useState<Result | null>(null),
    [messages, setMessages] = useState<Message[]>([]),
    [offset, setOffset] = useState(0),
    [reply, setReply] = useState<SalesReply | null>(null),
    [draft, setDraft] = useState(""),
    [reviewed, setReviewed] = useState(false),
    [goal, setGoal] = useState<"reply" | "followup" | "diagnosis">("reply"),
    [question, setQuestion] = useState(""),
    [removeConfirmed, setRemoveConfirmed] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  useEffect(() => {
    let live = true;
    api<State>(url)
      .then((r) => {
        if (live) setState(r);
      })
      .catch((e) => {
        if (live) setError(err(e));
      });
    return () => {
      live = false;
    };
  }, [url]);
  const resetDraft = () => {
    setReply(null);
    setDraft("");
    setReviewed(false);
  };
  const invalidatePreview = () => {
    setPreview(null);
    setConfirmed(false);
    setCustomer("");
  };
  async function doWork(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  const filePayload = () => ({
    content_b64: encoded,
    date_order: order,
    timezone_name: zone,
  });
  async function inspect() {
    await doWork(async () => {
      invalidatePreview();
      setPreview(await post<Preview>(url + "/preview", filePayload()));
    });
  }
  async function ingest() {
    if (!preview || !confirmed || !customer) return;
    const operator = preview.participants.find(
      (p) => p.name !== customer,
    )?.name;
    if (!operator) return;
    await doWork(async () => {
      const r = await post<Result>(url + "/import", {
        ...filePayload(),
        customer,
        operator,
        confirmed: true,
      });
      setState(r);
      setResult(r);
      resetDraft();
      setMessages([]);
      setOffset(0);
      invalidatePreview();
      setEncoded("");
      setFilename("");
      onChange();
    });
  }
  async function fetchMessages(next: number) {
    await doWork(async () => {
      const rows = await api<Message[]>(
        url + "/messages?limit=30&offset=" + next,
      );
      setMessages(rows);
      setOffset(next);
    });
  }
  async function advise() {
    await doWork(async () => {
      resetDraft();
      const r = await post<SalesReply>(url + "/advice", { goal, question });
      setReply(r);
      setDraft(r.draft);
      setState(await api<State>(url));
    });
  }
  async function open() {
    if (!reply?.conversation_revision || !reviewed || !draft.trim()) return;
    const win = window.open("about:blank", "_blank");
    if (win) win.opener = null;
    await doWork(async () => {
      try {
        const r = await post<{ url: string; sent: false }>(url + "/open", {
          channel: "whatsapp",
          message: draft,
          reviewed: true,
          conversation_revision: reply.conversation_revision,
        });
        if (win) win.location.replace(r.url);
        else window.location.assign(r.url);
        setNotice(
          "Conversa preparada. O envio acontece manualmente no WhatsApp.",
        );
      } catch (e) {
        win?.close();
        throw e;
      }
    });
  }
  return (
    <section className="card crm-form">
      <div className="section-title">
        <div>
          <h2>
            {importOnly ? "Importar conversa do WhatsApp" : "Copiloto WhatsApp"}
          </h2>
          <p>
            Importe o histórico privado deste contato. Novas exportações
            atualizam a mesma conversa.
          </p>
        </div>
        <span className="pill">{state?.total ?? 0} mensagens</span>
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
      {state?.blocked && (
        <p className="error">
          Contato bloqueado ou em revisão. Nenhuma nova abordagem será
          preparada.
        </p>
      )}
      <p className="muted">
        Exporte uma conversa individual em TXT ou ZIP sem mídias (até 5 MiB).
        Importe exclusivamente conversas comerciais autorizadas, sem dados de
        pacientes, documentos fiscais ou credenciais.
      </p>
      <label>
        Selecionar exportação{" "}
        <input
          aria-label="Arquivo de conversa"
          type="file"
          accept=".txt,.zip"
          disabled={busy}
          onChange={async (e) => {
            const f = e.target.files?.[0];
            e.currentTarget.value = "";
            invalidatePreview();
            setEncoded("");
            setFilename("");
            setResult(null);
            if (!f) return;
            if (f.size > 5 * 1024 * 1024) {
              setError("Arquivo acima de 5 MiB.");
              return;
            }
            await doWork(async () => {
              setEncoded(await encode(f));
              setFilename(f.name);
            });
          }}
        />
      </label>
      {filename && <p className="note">Selecionado: {filename}</p>}
      <div className="crm-form-grid">
        <label>
          Formato de data
          <select
            value={order}
            onChange={(e) => {
              setOrder(e.target.value);
              invalidatePreview();
            }}
          >
            <option value="DMY">Dia/mês/ano</option>
            <option value="MDY">Mês/dia/ano</option>
          </select>
        </label>
        <label>
          Fuso da exportação
          <input
            value={zone}
            maxLength={80}
            onChange={(e) => {
              setZone(e.target.value);
              invalidatePreview();
            }}
          />
        </label>
      </div>
      <button
        className="secondary"
        disabled={!encoded || busy}
        onClick={inspect}
      >
        Conferir arquivo
      </button>
      {preview && (
        <div className="note">
          <strong>
            {preview.parsed_count} mensagens de dois participantes
          </strong>
          <p>
            {preview.skipped} registros de sistema/mídia ou linhas ignoradas.
            Confirme que o arquivo pertence ao contato atual.
          </p>
          {preview.samples.map((s) => (
            <p key={s.sender}>
              <strong>{s.sender}:</strong> {s.text}
            </p>
          ))}
          <label>
            Qual participante é o cliente?
            <select
              value={customer}
              onChange={(e) => {
                setCustomer(e.target.value);
                setConfirmed(false);
              }}
            >
              <option value="">Selecione</option>
              {preview.participants.map((p) => (
                <option key={p.name} value={p.name}>
                  {p.name} ({p.count})
                </option>
              ))}
            </select>
          </label>
          <label className="check-label">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
            />{" "}
            Confirmo identidade, fuso, papel dos participantes e autorização
            para armazenamento privado desta conversa.
          </label>
          <button
            className="primary"
            disabled={busy || !customer || !confirmed}
            onClick={ingest}
          >
            Importar e atualizar memória
          </button>
        </div>
      )}
      {result && (
        <div role="status" className="note">
          <strong>
            {result.inserted} novas · {result.duplicates} já conhecidas ·{" "}
            {result.total} únicas no CRM
          </strong>
          <p>
            {result.exact_duplicate
              ? "Mesmo TXT já importado; nada foi duplicado."
              : "Importação incremental concluída."}{" "}
            {result.ambiguous_buckets > 0 &&
              `${result.ambiguous_buckets} grupos de mensagens idênticas no mesmo minuto; confira ocorrências.`}
          </p>
        </div>
      )}
      {!importOnly && !!state?.total && (
        <>
          <div className="section-title">
            <h3>Histórico e contexto</h3>
            <span className="pill">{state.imports} exportações</span>
          </div>
          <div className="toolbar">
            <button
              className="secondary"
              disabled={busy}
              onClick={() => fetchMessages(0)}
            >
              Ver mensagens
            </button>
            {messages.length > 0 && (
              <>
                <button
                  className="secondary"
                  disabled={busy || offset === 0}
                  onClick={() => fetchMessages(Math.max(offset - 30, 0))}
                >
                  Mais recentes
                </button>
                <button
                  className="secondary"
                  disabled={busy || offset + messages.length >= state.total}
                  onClick={() => fetchMessages(offset + 30)}
                >
                  Mais antigas
                </button>
              </>
            )}
          </div>
          {!!messages.length && (
            <div className="conversation-timeline">
              {messages.map((m) => (
                <article className="note" key={m.id}>
                  <small>
                    {m.role === "customer" ? "Cliente" : "Operador"} ·{" "}
                    {new Date(m.occurred_at).toLocaleString()}
                  </small>
                  <p
                    style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
                  >
                    {m.body}
                  </p>
                </article>
              ))}
            </div>
          )}
          <label>
            Objetivo
            <select
              value={goal}
              onChange={(e) => {
                setGoal(e.target.value as typeof goal);
                resetDraft();
              }}
            >
              <option value="reply">Responder à última mensagem</option>
              <option value="diagnosis">Aprofundar diagnóstico</option>
              <option value="followup">Avaliar follow-up manual</option>
            </select>
          </label>
          <label>
            Foco opcional da consulta
            <input
              value={question}
              maxLength={600}
              placeholder="Ex.: investimento em tráfego pago"
              onChange={(e) => {
                setQuestion(e.target.value);
                resetDraft();
              }}
            />
          </label>
          <button
            className="primary"
            disabled={busy || state.blocked}
            onClick={advise}
          >
            Analisar conversa e preparar orientação
          </button>
          {reply && (
            <>
              <p className="note">{reply.answer}</p>
              {!!reply.suggested_assets?.length && (
                <details open>
                  <summary>
                    Inventário sugerido (a confirmar no diagnóstico)
                  </summary>
                  {reply.suggested_assets.map((a) => (
                    <p key={a.dimension}>
                      <strong>
                        {a.dimension} ·{" "}
                        {a.presence === "present"
                          ? "Relato de existência"
                          : a.presence === "absent"
                            ? "Relato de ausência"
                            : "Relatos conflitantes — revisar"}
                      </strong>
                      <br /> {a.excerpt}
                    </p>
                  ))}
                </details>
              )}
              {!!reply.evidence?.length && (
                <details>
                  <summary>
                    Evidências privadas ({reply.evidence.length})
                  </summary>
                  {reply.evidence.map((e) => (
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
              {!!reply.sources.length && (
                <details open>
                  <summary>Fontes e referências conceituais</summary>
                  {reply.sources.map((s) => (
                    <div key={s.id}>
                      <strong>
                        {s.id} · {s.title}
                      </strong>
                      <p>{s.principle}</p>
                      <ul>
                        {s.references.map((r) => (
                          <li key={r.reference_id}>
                            {r.url ? (
                              <a
                                href={r.url}
                                rel="noopener noreferrer"
                                target="_blank"
                              >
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
                </details>
              )}
              {reply.draft && !state.blocked && (
                <>
                  <label>
                    Mensagem pronta para revisão
                    <textarea
                      rows={5}
                      value={draft}
                      maxLength={1200}
                      onChange={(e) => {
                        setDraft(e.target.value);
                        setReviewed(false);
                      }}
                    />
                  </label>
                  <label className="check-label">
                    <input
                      type="checkbox"
                      checked={reviewed}
                      onChange={(e) => setReviewed(e.target.checked)}
                    />{" "}
                    Revisei a mensagem e confirmo o destinatário.
                  </label>
                  <div className="toolbar">
                    <button
                      className="secondary"
                      disabled={!reviewed || !draft.trim() || busy}
                      onClick={() =>
                        doWork(async () => {
                          await navigator.clipboard.writeText(draft);
                          setNotice("Mensagem copiada.");
                        })
                      }
                    >
                      Copiar
                    </button>
                    <button
                      className="primary"
                      disabled={
                        !reviewed ||
                        !draft.trim() ||
                        busy ||
                        !contact.profile.whatsapp_permission ||
                        !contact.profile.whatsapp
                      }
                      onClick={open}
                    >
                      Abrir WhatsApp
                    </button>
                  </div>
                </>
              )}
            </>
          )}
          <details>
            <summary>Excluir histórico importado</summary>
            <p>
              Apaga as mensagens e os registros de importação deste contato.
              Recusas, bloqueios e eventos comerciais confirmados permanecem
              preservados.
            </p>
            <label className="check-label">
              <input
                type="checkbox"
                checked={removeConfirmed}
                onChange={(e) => setRemoveConfirmed(e.target.checked)}
              />{" "}
              Confirmo a exclusão do histórico.
            </label>
            <button
              className="secondary"
              disabled={!removeConfirmed || busy}
              onClick={() =>
                doWork(async () => {
                  setState(
                    await post<State>(url + "/delete", { confirmed: true }),
                  );
                  setMessages([]);
                  resetDraft();
                  setResult(null);
                  setRemoveConfirmed(false);
                  onChange();
                })
              }
            >
              Excluir histórico
            </button>
          </details>
        </>
      )}
    </section>
  );
}
