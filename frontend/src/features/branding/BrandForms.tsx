import { useState } from "react";
import type { FormEvent } from "react";
import type { Contact } from "../crm/model";
import type { Assessment, Brand, Evidence, Rubric } from "./model";
import { evidenceKinds } from "./model";

export function BrandForm({
  brand,
  contacts,
  busy,
  save,
  cancel,
}: {
  brand?: Brand;
  contacts: Contact[];
  busy: boolean;
  save: (p: {
    name: string;
    objective: string;
    crm_contact_id: string;
  }) => void;
  cancel: () => void;
}) {
  const [name, setName] = useState(brand?.name || "");
  const [objective, setObjective] = useState(brand?.objective || "");
  const [contact, setContact] = useState(brand?.crm_contact_id || "");
  return (
    <form
      className="brand-form"
      onSubmit={(e) => {
        e.preventDefault();
        save({
          name: name.trim(),
          objective: objective.trim(),
          crm_contact_id: contact,
        });
      }}
    >
      <label>
        Nome da marca
        <input
          required
          maxLength={120}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <label>
        Objetivo do projeto
        <textarea
          required
          maxLength={500}
          rows={3}
          value={objective}
          onChange={(e) => setObjective(e.target.value)}
          placeholder="Ex.: facilitar pedidos de orçamento"
        />
      </label>
      <label>
        Vincular contato do CRM (opcional)
        <select value={contact} onChange={(e) => setContact(e.target.value)}>
          <option value="">Sem vínculo comercial</option>
          {contacts.map((c) => (
            <option key={c.id} value={c.id}>
              {c.company} · {c.name}
            </option>
          ))}
        </select>
      </label>
      <div className="brand-actions">
        <button
          className="primary"
          type="submit"
          disabled={busy || !name.trim() || !objective.trim()}
        >
          Salvar marca
        </button>
        <button
          className="secondary"
          type="button"
          disabled={busy}
          onClick={cancel}
        >
          Cancelar
        </button>
      </div>
    </form>
  );
}

export function EvidenceForm({
  previous,
  busy,
  save,
  cancel,
}: {
  previous?: Evidence;
  busy: boolean;
  save: (p: Omit<Evidence, "id" | "created_at">) => void;
  cancel: () => void;
}) {
  const [kind, setKind] = useState(previous?.kind || "briefing");
  const [title, setTitle] = useState(previous?.title || "");
  const [content, setContent] = useState(previous?.content || "");
  const [source, setSource] = useState(previous?.source || "");
  const [date, setDate] = useState(previous?.captured_on || "");
  function submit(e: FormEvent) {
    e.preventDefault();
    save({
      kind,
      title: title.trim(),
      content: content.trim(),
      source: source.trim(),
      captured_on: date || null,
      supersedes_id: previous?.id || "",
    });
  }
  return (
    <form className="brand-form" onSubmit={submit}>
      <label>
        Tipo de evidência
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          {Object.entries(evidenceKinds).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <label>
        Título da evidência
        <input
          required
          maxLength={120}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Ex.: Bio atual"
        />
      </label>
      <label>
        Material colado / descrição
        <textarea
          required
          maxLength={5000}
          rows={6}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="Cole aqui o conteúdo real. Não inclua dados pessoais sensíveis."
        />
      </label>
      <label>
        Origem declarada (texto ou URL)
        <input
          required
          maxLength={500}
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="Ex.: material enviado pela marca; URL apenas como referência"
        />
      </label>
      <label>
        Data da captura (opcional)
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
      </label>
      <p className="muted">
        Somente texto e descrições fornecidas. Links nunca são acessados pelo
        agente. {previous ? "A versão anterior ficará no histórico." : ""}
      </p>
      <div className="brand-actions">
        <button
          className="primary"
          type="submit"
          disabled={busy || !title.trim() || !content.trim() || !source.trim()}
        >
          {previous ? "Salvar nova versão" : "Salvar evidência"}
        </button>
        <button
          className="secondary"
          type="button"
          disabled={busy}
          onClick={cancel}
        >
          Cancelar
        </button>
      </div>
    </form>
  );
}

export function RubricForm({
  rubric,
  evidence,
  assessments,
  onChange,
  busy,
}: {
  rubric: Rubric;
  evidence: Evidence[];
  assessments: Assessment[];
  onChange: (items: Assessment[]) => void;
  busy: boolean;
}) {
  const state = (id: string): Assessment =>
    assessments.find((a) => a.criterion_id === id) || {
      criterion_id: id,
      rating: null,
      evidence_ids: [],
      justification: "",
      confirmed: false,
      not_applicable: false,
    };
  function update(id: string, props: Partial<Assessment>) {
    onChange([
      ...assessments.filter((a) => a.criterion_id !== id),
      { ...state(id), ...props },
    ]);
  }
  return (
    <details className="brand-rubric">
      <summary>Rubrica opcional — avaliação humana</summary>
      <p>
        Escala de 0 a 4. Sem evidência suficiente, mantenha sem avaliação. Nota
        geral somente com cobertura mínima de 70% e quatro critérios avaliados.
        Critérios excluídos requerem confirmação.
      </p>
      {rubric.criteria.map((c) => {
        const a = state(c.criterion_id);
        const mode = a.not_applicable
          ? "na"
          : a.rating === null
            ? ""
            : String(a.rating);
        return (
          <div className="brand-criterion" key={c.criterion_id}>
            <strong>
              {c.label} · {c.weight}%
            </strong>
            <small>{c.evidence_requirements.join(" · ")}</small>
            <label>
              Nota — {c.label}
              <select
                disabled={busy}
                value={mode}
                onChange={(e) =>
                  update(c.criterion_id, {
                    rating:
                      e.target.value === "" || e.target.value === "na"
                        ? null
                        : Number(e.target.value),
                    not_applicable: e.target.value === "na",
                    confirmed: false,
                  })
                }
              >
                <option value="">Sem avaliação</option>
                {Object.entries(c.anchors).map(([n, t]) => (
                  <option key={n} value={n}>
                    {n} — {t}
                  </option>
                ))}
                <option value="na">Fora do escopo</option>
              </select>
            </label>
            {mode && (
              <>
                {!a.not_applicable && (
                  <div className="brand-choice">
                    {evidence.map((item) => (
                      <label className="check" key={item.id}>
                        <input
                          disabled={busy}
                          type="checkbox"
                          checked={a.evidence_ids.includes(item.id)}
                          onChange={(e) =>
                            update(c.criterion_id, {
                              evidence_ids: e.target.checked
                                ? [...a.evidence_ids, item.id]
                                : a.evidence_ids.filter((x) => x !== item.id),
                              confirmed: false,
                            })
                          }
                        />
                        {item.title}
                      </label>
                    ))}
                  </div>
                )}
                <label>
                  Justificativa — {c.label}
                  <textarea
                    disabled={busy}
                    maxLength={500}
                    rows={2}
                    value={a.justification}
                    onChange={(e) =>
                      update(c.criterion_id, {
                        justification: e.target.value,
                        confirmed: false,
                      })
                    }
                  />
                </label>
                <label className="check">
                  <input
                    disabled={busy}
                    type="checkbox"
                    checked={a.confirmed}
                    onChange={(e) =>
                      update(c.criterion_id, { confirmed: e.target.checked })
                    }
                  />{" "}
                  Confirmo esta avaliação ou exclusão
                </label>
              </>
            )}
          </div>
        );
      })}
    </details>
  );
}
