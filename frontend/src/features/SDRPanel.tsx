import { useEffect, useState } from "react";
import { api, post } from "../services/api";
import { err } from "../lib/constants";
import { ArrowUpRight, MessageCircle, Instagram } from "lucide-react";

type Channel = "whatsapp" | "instagram";
type Purpose = "initial" | "qualification" | "followup" | "objection";
type Profile = {
  whatsapp: string;
  instagram: string;
  observation: string;
  source: string;
  whatsapp_permission: boolean;
  instagram_permission: boolean;
  permission_source: string;
};
type Plan = {
  status: string;
  reason?: string;
  mode?: string;
  draft?: string;
  observation?: string;
  source?: string;
  focus?: string;
  next_action?: string;
  sources?: {
    id: string;
    title: string;
    principle: string;
    references: string[];
  }[];
  services?: { id: string; name: string; problem: string }[];
};

export function SDRPanel({
  root,
  blocked,
  llm,
}: {
  root: string;
  blocked: boolean;
  llm: boolean;
}) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [dirty, setDirty] = useState(false);
  const [purpose, setPurpose] = useState<Purpose>("initial");
  const [channel, setChannel] = useState<Channel>("whatsapp");
  const [useModel, setUseModel] = useState(false);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [message, setMessage] = useState("");
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    let active = true;
    api<Profile>(root + "/sdr")
      .then((p) => {
        if (active) setProfile(p);
      })
      .catch((e) => {
        if (active) setError(err(e));
      });
    return () => {
      active = false;
    };
  }, [root]);
  function clearPlan() {
    setPlan(null);
    setMessage("");
    setReviewed(false);
    setNotice("");
  }
  function edit<K extends keyof Profile>(key: K, value: Profile[K]) {
    if (!profile) return;
    const reset =
      key === "whatsapp"
        ? { whatsapp_permission: false, permission_source: "" }
        : key === "instagram"
          ? { instagram_permission: false, permission_source: "" }
          : {};
    setProfile({ ...profile, ...reset, [key]: value });
    setDirty(true);
    clearPlan();
  }
  async function save() {
    if (!profile) return;
    setBusy(true);
    setError("");
    try {
      setProfile(await post<Profile>(root + "/sdr", profile));
      setDirty(false);
      setNotice("Contatos e evidências salvos localmente.");
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function generate() {
    clearPlan();
    setBusy(true);
    setError("");
    try {
      const p = await post<Plan>(root + "/sdr/plan", {
        purpose,
        channel,
        llm_consent: llm && useModel,
      });
      setPlan(p);
      setMessage(p.draft || "");
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function openChannel() {
    if (!reviewed || blocked || dirty) return;
    // Open only on an explicit user gesture. No network until backend verifies saved permission.
    const win = window.open("about:blank", "_blank");
    if (win) win.opener = null;
    setBusy(true);
    setError("");
    try {
      const result = await post<{ url: string; sent: false }>(
        root + "/sdr/open",
        { channel, message, reviewed },
      );
      if (win) win.location.replace(result.url);
      else window.location.assign(result.url);
      setNotice(
        channel === "whatsapp"
          ? "Conversa preparada. Revise e envie no WhatsApp."
          : "Perfil preparado. Copie a mensagem e cole na conversa do Instagram.",
      );
    } catch (e) {
      win?.close();
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  const authorized =
    profile &&
    (channel === "whatsapp"
      ? profile.whatsapp_permission && profile.whatsapp
      : profile.instagram_permission && profile.instagram);
  return (
    <section className="detail-card sdr-card">
      <div className="section-title">
        <h3>SDR local</h3>
        <span className="pill candidate_brand">Envio manual</span>
      </div>
      <p className="muted">
        Contatos comerciais, evidências e abordagem com fontes do playbook. Sem
        busca externa ou disparos automáticos.
      </p>
      {blocked && (
        <p className="error">Não contatar: abertura e geração bloqueadas.</p>
      )}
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
      {!profile ? (
        <p>Carregando perfil...</p>
      ) : (
        <>
          <label>
            WhatsApp comercial
            <input
              aria-label="WhatsApp comercial"
              placeholder="+55 DDD número"
              value={profile.whatsapp}
              maxLength={40}
              disabled={busy}
              onChange={(e) => edit("whatsapp", e.target.value)}
            />
          </label>
          <label>
            Instagram comercial
            <input
              aria-label="Instagram comercial"
              placeholder="@perfil ou URL do perfil"
              value={profile.instagram}
              maxLength={150}
              disabled={busy}
              onChange={(e) => edit("instagram", e.target.value)}
            />
          </label>
          <label>
            Observação comercial registrada
            <textarea
              rows={2}
              maxLength={400}
              value={profile.observation}
              disabled={busy}
              placeholder="Ex.: anuncia atendimento online. Não inclua informações sobre pacientes."
              onChange={(e) => edit("observation", e.target.value)}
            />
          </label>
          <label>
            Fonte da observação
            <input
              maxLength={300}
              value={profile.source}
              disabled={busy}
              placeholder="URL pública, data ou conversa registrada"
              onChange={(e) => edit("source", e.target.value)}
            />
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={profile.whatsapp_permission}
              disabled={busy || blocked}
              onChange={(e) => edit("whatsapp_permission", e.target.checked)}
            />{" "}
            Contato autorizado no WhatsApp
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={profile.instagram_permission}
              disabled={busy || blocked}
              onChange={(e) => edit("instagram_permission", e.target.checked)}
            />{" "}
            Contato autorizado no Instagram
          </label>
          <label>
            Origem da autorização
            <input
              maxLength={300}
              value={profile.permission_source}
              disabled={busy}
              placeholder="Ex.: solicitou retorno em conversa de 19/12"
              onChange={(e) => edit("permission_source", e.target.value)}
            />
          </label>
          <button className="secondary wide" disabled={busy} onClick={save}>
            Salvar contatos e evidências
          </button>
          {dirty && (
            <small className="muted">
              Salve as alterações para gerar ou abrir uma abordagem.
            </small>
          )}
          <label>
            Etapa da abordagem
            <select
              aria-label="Etapa da abordagem"
              value={purpose}
              disabled={busy}
              onChange={(e) => {
                setPurpose(e.target.value as Purpose);
                clearPlan();
              }}
            >
              <option value="initial">Primeiro contato</option>
              <option value="qualification">Qualificação</option>
              <option value="followup">Follow-up</option>
              <option value="objection">Objeção</option>
            </select>
          </label>
          <label>
            Canal
            <select
              aria-label="Canal SDR"
              value={channel}
              disabled={busy}
              onChange={(e) => {
                setChannel(e.target.value as Channel);
                clearPlan();
              }}
            >
              <option value="whatsapp">WhatsApp</option>
              <option value="instagram">Instagram</option>
            </select>
          </label>
          {llm && (
            <label className="check">
              <input
                type="checkbox"
                checked={useModel}
                disabled={busy}
                onChange={(e) => {
                  setUseModel(e.target.checked);
                  clearPlan();
                }}
              />{" "}
              Usar Ollama para decisão comercial (sem dados brutos ou contatos)
            </label>
          )}
          <button
            className="primary wide"
            disabled={busy || blocked || dirty}
            onClick={generate}
          >
            {busy ? "Processando..." : "Preparar abordagem SDR"}
          </button>
          {plan?.status === "blocked" && (
            <p role="alert" className="error">
              {plan.reason}
            </p>
          )}
          {!blocked && plan?.status === "review_required" && (
            <>
              <h4>Hipótese de descoberta</h4>
              <p>{plan.focus}. Não indica um problema comprovado.</p>
              {plan.observation && (
                <p className="note">
                  Observação declarada: {plan.observation}
                  <small className="block muted">
                    Fonte declarada: {plan.source || "não informada"}
                  </small>
                </p>
              )}
              <p className="muted">
                {plan.mode === "llm_validated"
                  ? "Decisão local Ollama; rascunho controlado"
                  : "Rascunho controlado por regras + recuperação local"}
                . Ajuste o texto somente com fatos confirmados.
              </p>
              <label>
                Mensagem para revisão
                <textarea
                  aria-label="Mensagem SDR"
                  rows={5}
                  maxLength={1200}
                  value={message}
                  disabled={busy}
                  onChange={(e) => {
                    setMessage(e.target.value);
                    setReviewed(false);
                  }}
                />
              </label>
              <button
                className="secondary"
                onClick={() =>
                  navigator.clipboard
                    .writeText(message)
                    .then(() => setNotice("Mensagem copiada."))
                    .catch(() =>
                      setError(
                        "Não foi possível copiar. Selecione o texto manualmente.",
                      ),
                    )
                }
              >
                Copiar mensagem
              </button>
              <label className="check">
                <input
                  type="checkbox"
                  checked={reviewed}
                  disabled={busy || blocked}
                  onChange={(e) => {
                    setReviewed(e.target.checked);
                  }}
                />{" "}
                Revisei a mensagem e confirmo o contato autorizado
              </label>
              <button
                className="primary wide"
                disabled={
                  !authorized ||
                  !reviewed ||
                  blocked ||
                  dirty ||
                  busy ||
                  !message.trim()
                }
                onClick={openChannel}
              >
                {channel === "whatsapp" ? (
                  <MessageCircle size={16} />
                ) : (
                  <Instagram size={16} />
                )}{" "}
                {channel === "whatsapp"
                  ? "Abrir WhatsApp com mensagem"
                  : "Abrir perfil no Instagram"}{" "}
                <ArrowUpRight size={14} />
              </button>
              {!authorized && (
                <p className="muted">
                  O botão será liberado quando o contato e sua autorização forem
                  salvos.
                </p>
              )}
              <details>
                <summary>
                  Base comercial e fontes ({plan.sources?.length || 0})
                </summary>
                {plan.sources?.map((s) => (
                  <p key={s.id}>
                    <strong>
                      {s.id} · {s.title}
                    </strong>
                    <small className="block muted">
                      {s.principle} · Referências: {s.references.join(", ")}
                    </small>
                  </p>
                ))}
                <h4>Soluções possíveis (a validar)</h4>
                {plan.services?.map((s) => (
                  <p key={s.id}>{s.name}</p>
                ))}
                <p>{plan.next_action}</p>
              </details>
            </>
          )}
        </>
      )}
    </section>
  );
}
