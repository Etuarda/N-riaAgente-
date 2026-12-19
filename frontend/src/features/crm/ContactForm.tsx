import { useState } from "react";
import { post } from "../../services/api";
import { STAGES, err } from "../../lib/constants";
import type { Service } from "../../types/models";
import type { Profile, Fields, Contact, Candidate } from "./model";
import { channels, empty } from "./model";
export function ContactFields({
  value,
  onChange,
  services,
  blocked = false,
}: {
  value: Fields;
  onChange: (v: Fields) => void;
  services: Service[];
  blocked?: boolean;
}) {
  function set<K extends keyof Fields>(key: K, val: Fields[K]) {
    onChange({ ...value, [key]: val });
  }
  function profile<K extends keyof Profile>(key: K, val: Profile[K]) {
    const revoked =
      key === "whatsapp"
        ? { whatsapp_permission: false, permission_source: "" }
        : key === "instagram"
          ? { instagram_permission: false, permission_source: "" }
          : {};
    set("profile", { ...value.profile, ...revoked, [key]: val });
  }
  return (
    <>
      <div className="crm-form-grid">
        <label>
          Nome do contato
          <input
            required
            maxLength={120}
            value={value.name}
            onChange={(e) => set("name", e.target.value)}
          />
        </label>
        <label>
          Empresa
          <input
            required
            maxLength={160}
            value={value.company}
            onChange={(e) => set("company", e.target.value)}
          />
        </label>
        <label>
          Segmento
          <input
            maxLength={100}
            value={value.segment}
            onChange={(e) => set("segment", e.target.value)}
          />
        </label>
        <label>
          Serviço de interesse
          <select
            value={value.service_id}
            onChange={(e) => set("service_id", e.target.value)}
          >
            <option value="">A definir após descoberta</option>
            {services.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          WhatsApp comercial
          <input
            maxLength={40}
            value={value.profile.whatsapp}
            onChange={(e) => profile("whatsapp", e.target.value)}
            placeholder="+55 DDD número"
          />
        </label>
        <label>
          Instagram comercial
          <input
            maxLength={150}
            value={value.profile.instagram}
            onChange={(e) => profile("instagram", e.target.value)}
            placeholder="@perfil"
          />
        </label>
      </div>
      <label>
        Necessidade ou evidência declarada
        <textarea
          rows={2}
          maxLength={400}
          value={value.profile.observation}
          onChange={(e) => profile("observation", e.target.value)}
          placeholder="O que o contato relatou? Não inclua dados de pacientes."
        />
      </label>
      <label>
        Fonte da evidência
        <input
          maxLength={300}
          value={value.profile.source}
          onChange={(e) => profile("source", e.target.value)}
          placeholder="Reunião, mensagem, data ou URL"
        />
      </label>
      <label className="check">
        <input
          type="checkbox"
          disabled={blocked}
          checked={value.profile.whatsapp_permission}
          onChange={(e) => profile("whatsapp_permission", e.target.checked)}
        />
        Contato autorizado no WhatsApp
      </label>
      <label className="check">
        <input
          type="checkbox"
          disabled={blocked}
          checked={value.profile.instagram_permission}
          onChange={(e) => profile("instagram_permission", e.target.checked)}
        />
        Contato autorizado no Instagram
      </label>
      <label>
        Origem da autorização
        <input
          maxLength={300}
          value={value.profile.permission_source}
          onChange={(e) => profile("permission_source", e.target.value)}
          placeholder="Como e quando o contato autorizou o retorno"
        />
      </label>
    </>
  );
}

export function NewContact({
  services,
  candidates,
  done,
  cancel,
}: {
  services: Service[];
  candidates: Candidate[];
  done: (c: Contact) => void;
  cancel: () => void;
}) {
  const [fields, setFields] = useState(empty),
    [source, setSource] = useState(""),
    [note, setNote] = useState(""),
    [channel, setChannel] = useState("other"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const candidate = candidates.find(
    (c) => c.dataset_id + "/" + c.record_id === source,
  );
  return (
    <section className="card crm-form">
      <h2>Adicionar contato já realizado</h2>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          try {
            done(
              await post<Contact>("/crm/contacts", {
                ...fields,
                initial_note: note,
                initial_channel: channel,
                source_dataset: candidate?.dataset_id || "",
                source_record: candidate?.record_id || "",
              }),
            );
          } catch (e) {
            setError(err(e));
          } finally {
            setBusy(false);
          }
        }}
      >
        <label>
          Origem (opcional)
          <select
            value={source}
            onChange={(e) => {
              const v = e.target.value;
              setSource(v);
              const c = candidates.find(
                (x) => x.dataset_id + "/" + x.record_id === v,
              );
              if (c)
                setFields((f) => ({
                  ...f,
                  company: c.display_name,
                  segment: c.segment,
                  profile: empty().profile,
                }));
            }}
          >
            <option value="">Contato cadastrado manualmente</option>
            {candidates.map((c) => (
              <option
                key={c.dataset_id + "/" + c.record_id}
                value={c.dataset_id + "/" + c.record_id}
              >
                {c.display_name} · {c.dataset_name} · {STAGES[c.stage]}
              </option>
            ))}
          </select>
        </label>
        <p className="muted">
          A origem só oferece registros com contato registrado. Telefones e
          perfis continuam manuais; autorização nunca é importada.
        </p>
        <ContactFields
          value={fields}
          onChange={setFields}
          services={services}
        />
        <label>
          Canal do contato realizado
          <select value={channel} onChange={(e) => setChannel(e.target.value)}>
            {Object.entries(channels).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Resumo da interação já realizada
          <textarea
            required
            maxLength={800}
            rows={3}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="O que aconteceu? Registre fatos, sem inventar resposta."
          />
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div className="crm-actions">
          <button className="primary" disabled={busy} type="submit">
            Salvar contato
          </button>
          <button className="secondary" type="button" onClick={cancel}>
            Cancelar
          </button>
        </div>
      </form>
    </section>
  );
}
