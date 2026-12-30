import { useEffect, useRef, useState } from "react";
import { Plus, Pencil, Trash2, FolderOpen, ScanSearch } from "lucide-react";
import { api, post } from "../../services/api";
import { err } from "../../lib/constants";
import type { Contact } from "../crm/model";
import { BrandForm, EvidenceForm, RubricForm } from "./BrandForms";
import { BrandOperations } from "./BrandOperations";
import { BrandDashboard } from "./BrandIndicators";
import { BrandReport } from "./BrandReport";
import type {
  Assessment,
  Audit,
  Brand,
  BrandDetail,
  Evidence,
  Handoff,
  Rubric,
} from "./model";
import { evidenceKinds } from "./model";
import type { GuideRequest } from "../guide/actions";

type ProjectForm = { name: string; objective: string; crm_contact_id: string };
export function BrandWorkspace({
  onHandoff,
  initialBrandId,
  guideRequest,
  onSelectedBrand,
}: {
  onHandoff: (value: Handoff) => void;
  initialBrandId?: string;
  guideRequest?: GuideRequest;
  onSelectedBrand?: (id: string) => void;
}) {
  const [brands, setBrands] = useState<Brand[]>([]);
  const [detail, setDetail] = useState<BrandDetail>();
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [rubric, setRubric] = useState<Rubric>();
  const [projectForm, setProjectForm] = useState<"new" | "edit" | "">("");
  const [evidenceForm, setEvidenceForm] = useState<Evidence | "new">();
  const [selected, setSelected] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<"audit" | "strategy">("audit");
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [auditId, setAuditId] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const selectedBrandId = useRef("");

  const old = new Set(
    detail?.evidence.flatMap((e) =>
      e.supersedes_id ? [e.supersedes_id] : [],
    ) || [],
  );
  const current = detail?.evidence.filter((e) => !old.has(e.id)) || [];
  const audit = detail?.audits.find((a) => a.id === auditId);
  async function load(id: string, selectAll = true) {
    const p = await api<BrandDetail>("/brands/" + encodeURIComponent(id));
    setDetail(p);
    selectedBrandId.current = p.id;
    const old = new Set(p.evidence.map((e) => e.supersedes_id).filter(Boolean));
    if (selectAll) {
      setSelected(p.evidence.filter((e) => !old.has(e.id)).map((e) => e.id));
      setAssessments([]);
      setAuditId(p.audits[0]?.id || "");
    }
    return p;
  }
  useEffect(() => {
    let live = true;
    Promise.all([
      api<Brand[]>("/brands"),
      api<Contact[]>("/crm/contacts"),
      api<Rubric>("/branding/rubric"),
    ])
      .then(([bs, cs, r]) => {
        if (!live) return;
        setBrands(bs);
        setContacts(cs);
        setRubric(r);
        if (
          initialBrandId &&
          selectedBrandId.current !== initialBrandId &&
          bs.some((b) => b.id === initialBrandId)
        )
          void load(initialBrandId).catch((e) => {
            if (live) setError(err(e));
          });
      })
      .catch((e) => {
        if (live) setError(err(e));
      })
      .finally(() => {
        if (live) setBusy(false);
      });
    return () => {
      live = false;
    };
  }, [initialBrandId]);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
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
  function selectBrand(id: string) {
    void run(async () => {
      setDetail(undefined);
      selectedBrandId.current = "";
      setProjectForm("");
      setEvidenceForm(undefined);
      setQuestion("");
      if (id) await load(id);
      onSelectedBrand?.(id);
    });
  }
  async function refreshList() {
    setBrands(await api<Brand[]>("/brands"));
  }
  function saveProject(data: ProjectForm) {
    void run(async () => {
      const b =
        projectForm === "edit" && detail
          ? await api<Brand>("/brands/" + detail.id, {
              method: "PUT",
              body: JSON.stringify(data),
            })
          : await post<Brand>("/brands", data);
      await refreshList();
      await load(b.id);
      onSelectedBrand?.(b.id);
      setProjectForm("");
      setEvidenceForm(undefined);
      setNotice("Projeto salvo.");
    });
  }
  function removeBrand() {
    if (
      !detail ||
      !window.confirm(
        "Excluir esta marca, evidências e análises? A operação não altera o CRM.",
      )
    )
      return;
    void run(async () => {
      await api("/brands/" + detail.id, { method: "DELETE" });
      setDetail(undefined);
      selectedBrandId.current = "";
      onSelectedBrand?.("");
      setSelected([]);
      setAssessments([]);
      setAuditId("");
      setEvidenceForm(undefined);
      await refreshList();
      setNotice("Projeto e derivados removidos.");
    });
  }
  function saveEvidence(p: Omit<Evidence, "id" | "created_at">) {
    if (!detail) return;
    void run(async () => {
      await post("/brands/" + detail.id + "/evidence", p);
      await load(detail.id);
      await refreshList();
      setEvidenceForm(undefined);
      setNotice("Evidência registrada e versionada.");
    });
  }
  function removeEvidence(e: Evidence) {
    if (
      !detail ||
      !window.confirm(
        "Excluir esta evidência, as revisões posteriores e as análises derivadas desta marca?",
      )
    )
      return;
    void run(async () => {
      await api("/brands/" + detail.id + "/evidence/" + e.id, {
        method: "DELETE",
      });
      await load(detail.id);
      await refreshList();
      setEvidenceForm(undefined);
      setNotice("Evidência e análises derivadas removidas.");
    });
  }
  function generate() {
    if (!detail || !question.trim()) return;
    void run(async () => {
      const a = await post<Audit>("/brands/" + detail.id + "/audits", {
        question: question.trim(),
        mode,
        evidence_ids: selected,
        assessments: assessments.filter(
          (a) => a.rating !== null || a.not_applicable,
        ),
      });
      await load(detail.id, false);
      setAuditId(a.id);
      setNotice(
        "Análise criada. Confira os materiais, as hipóteses e as recomendações antes de aprovar.",
      );
    });
  }
  function approve() {
    if (!detail || !audit) return;
    void run(async () => {
      await post("/brands/" + detail.id + "/audits/" + audit.id + "/approve", {
        reviewed: true,
      });
      await load(detail.id, false);
      setNotice("Análise revisada. Você pode levar o contexto ao comercial.");
    });
  }
  function handoff() {
    if (!detail || !audit) return;
    void run(async () => {
      const h = await post<Handoff>(
        "/brands/" + detail.id + "/audits/" + audit.id + "/handoff",
        { reviewed: true },
      );
      onHandoff({ ...h, brand_id: detail.id });
    });
  }
  function removeAudit() {
    if (!detail || !audit || !window.confirm("Excluir esta análise?")) return;
    void run(async () => {
      await api("/brands/" + detail.id + "/audits/" + audit.id, {
        method: "DELETE",
      });
      const p = await load(detail.id, false);
      setAuditId(p.audits[0]?.id || "");
      setNotice("Análise excluída.");
    });
  }

  return (
    <div className="brand-workspace">
      {!detail && <BrandDashboard />}
      <section className="card">
        <div className="section-title">
          <h2>
            <FolderOpen size={20} /> Projetos de marca
          </h2>
          <button
            type="button"
            disabled={busy}
            className="secondary"
            onClick={() => {
              setProjectForm("new");
              setEvidenceForm(undefined);
            }}
          >
            <Plus size={16} /> Nova marca
          </button>
        </div>
        <p className="muted">
          Cadastre a marca e cole seus materiais. Nenhum perfil, site ou
          concorrente será pesquisado na internet.
        </p>
        <label>
          Selecionar marca
          <select
            disabled={busy}
            value={detail?.id || ""}
            onChange={(e) => selectBrand(e.target.value)}
          >
            <option value="">Escolha um projeto</option>
            {brands.map((b) => (
              <option value={b.id} key={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        </label>
        {projectForm && (
          <BrandForm
            key={projectForm + (detail?.id || "")}
            brand={projectForm === "edit" ? detail : undefined}
            contacts={contacts}
            busy={busy}
            save={saveProject}
            cancel={() => setProjectForm("")}
          />
        )}
        {!projectForm && detail && (
          <>
            <h3>{detail.name}</h3>
            <p>{detail.objective}</p>
            <div className="brand-actions">
              <button
                type="button"
                disabled={busy}
                className="secondary small"
                onClick={() => setProjectForm("edit")}
              >
                <Pencil size={14} /> Editar projeto
              </button>
              <button
                type="button"
                disabled={busy}
                className="secondary small"
                onClick={removeBrand}
              >
                <Trash2 size={14} /> Excluir projeto
              </button>
            </div>
          </>
        )}
      </section>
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
      {busy && (
        <p role="status" className="muted">
          Processando...
        </p>
      )}
      {detail && !projectForm && (
        <>
          <BrandOperations
            key={detail.id + detail.crm_contact_id}
            brand={detail}
            guideRequest={guideRequest}
            contacts={contacts}
            onContact={(b) => {
              setDetail((d) => (d ? { ...d, ...b } : d));
              void api<Contact[]>("/crm/contacts")
                .then(setContacts)
                .catch((e) => setError(err(e)));
              void refreshList();
            }}
            onChat={() =>
              onHandoff({
                brand_id: detail.id,
                crm_contact_id: detail.crm_contact_id,
                question: "",
                audit_id: "",
                sent: false,
              })
            }
          />
          <section className="card">
            <div className="section-title">
              <h2>Evidências da marca ({current.length})</h2>
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() => setEvidenceForm("new")}
              >
                <Plus size={16} /> Adicionar evidência
              </button>
            </div>
            <p className="muted">
              Selecione o recorte da análise. As evidências ficam no banco
              privado, não no corpus bibliográfico.
            </p>
            {evidenceForm && (
              <EvidenceForm
                key={evidenceForm === "new" ? "new" : evidenceForm.id}
                previous={evidenceForm === "new" ? undefined : evidenceForm}
                busy={busy}
                save={saveEvidence}
                cancel={() => setEvidenceForm(undefined)}
              />
            )}
            {!current.length && (
              <p className="note">
                Nenhuma evidência registrada. Você ainda pode pedir um roteiro
                de coleta.
              </p>
            )}
            {current.map((e) => (
              <div className="brand-evidence" key={e.id}>
                <label className="check">
                  <input
                    type="checkbox"
                    disabled={busy}
                    checked={selected.includes(e.id)}
                    onChange={(event) => {
                      setSelected((s) =>
                        event.target.checked
                          ? [...s, e.id]
                          : s.filter((i) => i !== e.id),
                      );
                      setAssessments([]);
                    }}
                  />
                  <strong>{e.title}</strong>
                </label>
                <small>
                  {evidenceKinds[e.kind]} · {e.source}
                  {e.captured_on ? " · " + e.captured_on : ""}
                </small>
                <p className="brand-quote">{e.content}</p>
                <div className="brand-actions">
                  <button
                    type="button"
                    disabled={busy}
                    className="secondary small"
                    onClick={() => setEvidenceForm(e)}
                  >
                    Nova versão
                  </button>
                  <button
                    type="button"
                    className="secondary small"
                    disabled={busy}
                    onClick={() => removeEvidence(e)}
                  >
                    Excluir
                  </button>
                </div>
              </div>
            ))}
            {old.size > 0 && (
              <details>
                <summary>Versões anteriores ({old.size})</summary>
                {detail.evidence
                  .filter((e) => old.has(e.id))
                  .map((e) => (
                    <div key={e.id} className="brand-evidence">
                      <strong>{e.title}</strong>
                      <small>{e.source}</small>
                      <p className="brand-quote">{e.content}</p>
                      <button
                        type="button"
                        disabled={busy}
                        className="secondary small"
                        onClick={() => removeEvidence(e)}
                      >
                        Excluir versão e derivados
                      </button>
                    </div>
                  ))}
              </details>
            )}
          </section>
          <section className="card">
            <h2>
              <ScanSearch size={20} /> Assistente de branding
            </h2>
            <form
              className="brand-form"
              onSubmit={(e) => {
                e.preventDefault();
                generate();
              }}
            >
              <label>
                Tipo de análise
                <select
                  value={mode}
                  disabled={busy}
                  onChange={(e) =>
                    setMode(e.target.value as "audit" | "strategy")
                  }
                >
                  <option value="audit">Auditoria e plano de melhorias</option>
                  <option value="strategy">
                    Proposta de direção e posicionamento
                  </option>
                </select>
              </label>
              <label>
                O que deseja analisar?
                <textarea
                  required
                  rows={3}
                  maxLength={1800}
                  disabled={busy}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ex.: Qual a prioridade para melhorar a clareza da oferta e o caminho até o contato?"
                />
              </label>
              {rubric && (
                <RubricForm
                  rubric={rubric}
                  evidence={current.filter((e) => selected.includes(e.id))}
                  assessments={assessments}
                  onChange={setAssessments}
                  busy={busy}
                />
              )}
              <button
                type="submit"
                className="primary"
                disabled={busy || !question.trim()}
              >
                Gerar análise de marca
              </button>
            </form>
          </section>
          {detail.audits.length > 0 && (
            <section className="card">
              <label>
                Histórico de análises
                <select
                  disabled={busy}
                  value={auditId}
                  onChange={(e) => setAuditId(e.target.value)}
                >
                  {detail.audits.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.status === "approved" ? "Revisado" : "Rascunho"} ·{" "}
                      {a.question.slice(0, 80)} · v{a.revision}
                    </option>
                  ))}
                </select>
              </label>
            </section>
          )}
          {audit && (
            <BrandReport
              key={audit.id}
              audit={audit}
              revision={detail.revision}
              busy={busy}
              approve={approve}
              handoff={handoff}
              remove={removeAudit}
            />
          )}
        </>
      )}
    </div>
  );
}
