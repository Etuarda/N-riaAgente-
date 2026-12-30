import { useEffect, useState, useCallback, useRef } from "react";
import {
  Database,
  LayoutDashboard,
  Users,
  Search,
  Upload,
  ChevronRight,
  ChevronLeft,
  Menu,
  Plus,
  ArrowUpRight,
  BookOpen,
  Globe,
  ShieldCheck,
  Workflow,
  CheckCircle2,
  X,
  Sparkles,
  SearchCheck,
  Filter,
  ContactRound,
} from "lucide-react";
import type { Dataset, Row, Stats, Health } from "./types/models";
import { STAGES, EVID, num, err } from "./lib/constants";
import { api } from "./services/api";
import { RecordTable } from "./components/RecordTable";
import { Assistant } from "./features/Assistant";
import { ImportModal } from "./features/ImportModal";
import { Detail } from "./features/Detail";
import { Knowledge } from "./features/Knowledge";
import { CRM } from "./features/CRM";
import { WebSearch } from "./features/WebSearch";
import { TaskMemory } from "./features/tasks/TaskMemory";
import type { TaskAction } from "./features/tasks/registry";
import { InteractiveGuide } from "./features/guide/InteractiveGuide";
import type { GuideCommand, GuideRequest } from "./features/guide/actions";
export function App() {
  const [datasets, setDatasets] = useState<Dataset[]>([]),
    [did, setDid] = useState(""),
    [health, setHealth] = useState<Health | null>(null),
    [stats, setStats] = useState<Stats | null>(null);
  const [tab, setTab] = useState("overview"),
    [q, setQ] = useState(""),
    [segment, setSegment] = useState(""),
    [offset, setOffset] = useState(0),
    [rows, setRows] = useState<Row[]>([]),
    [total, setTotal] = useState(0),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [upload, setUpload] = useState(false),
    [selected, setSelected] = useState<Row | null>(null),
    [auth, setAuth] = useState(false),
    [token, setToken] = useState(""),
    [mobile, setMobile] = useState(false);
  const [brandId, setBrandId] = useState("");
  const [loadedFilter, setLoadedFilter] = useState("");
  const [guideRequest, setGuideRequest] = useState<GuideRequest>();
  const guideSequence = useRef(0);
  const rememberedBrand = useRef("");
  function guideNavigate(command: GuideCommand) {
    setSelected(null);
    setMobile(false);
    if (command.action !== "csv") setUpload(false);
    if (command.action === "csv") {
      setUpload(true);
      return;
    }
    const direct = {
      overview: "overview",
      records: "records",
      crm: "crm",
      pipeline: "pipeline",
      knowledge: "catalog",
    } as const;
    if (command.action in direct) {
      setTab(direct[command.action as keyof typeof direct]);
      return;
    }
    setGuideRequest({ ...command, id: ++guideSequence.current });
    setTab("assistant");
  }
  function executeTask(action: TaskAction, query?: string) {
    if (action === "records_filter") {
      if (!did || !query?.trim())
        throw Error("Selecione uma base ativa e informe o filtro.");
      guideNavigate({ action: "records" });
      setQ(query);
      setSegment("");
      setOffset(0);
      return;
    }
    if (["overview", "records", "pipeline", "data"].includes(action) && !did)
      throw Error("Selecione uma base ativa antes de executar.");
    guideNavigate({ action });
  }
  const openBrand = (id: string) => {
    setBrandId(id);
    rememberedBrand.current = id;
    setSelected(null);
    setTab("assistant");
  };
  const currentDataset = useRef(did);
  currentDataset.current = did;
  const rowRequest = useRef(0);
  const active = datasets.find((x) => x.id === did);
  const base = "/datasets/" + encodeURIComponent(did);
  const reload = useCallback(async () => {
    try {
      const list = await api<Dataset[]>("/datasets");
      setDatasets(list);
      setDid((d) => (list.some((x) => x.id === d) ? d : list[0]?.id || ""));
      setHealth(await api<Health>("/health"));
      setError("");
    } catch (e) {
      setError(err(e));
    }
  }, []);
  useEffect(() => {
    const fn = () => setAuth(true);
    window.addEventListener("auth-needed", fn);
    reload();
    return () => window.removeEventListener("auth-needed", fn);
  }, [reload]);
  const refresh = useCallback(async () => {
    if (!did) return;
    try {
      const result = await api<Stats>(base + "/stats");
      if (currentDataset.current === did) setStats(result);
    } catch (e) {
      setError(err(e));
    }
  }, [base, did]);
  useEffect(() => {
    setSelected(null);
    setOffset(0);
    setQ("");
    setSegment("");
    setStats(null);
    setLoadedFilter("");
    setRows([]);
    setTotal(0);
    rowRequest.current++;
    refresh();
  }, [did, refresh]);
  const fetchRows = useCallback(async () => {
    if (!did) return;
    const requestId = ++rowRequest.current;
    setBusy(true);
    try {
      const r = await api<{ items: Row[]; total: number }>(
        base +
          "/records?" +
          new URLSearchParams({
            q,
            segment,
            offset: String(offset),
            limit: "25",
          }),
      );
      if (currentDataset.current !== did || rowRequest.current !== requestId)
        return;
      setRows(r.items);
      setTotal(r.total);
      setLoadedFilter(JSON.stringify([did, q, segment, offset]));
      setError("");
    } catch (e) {
      setError(err(e));
    } finally {
      if (rowRequest.current === requestId) setBusy(false);
    }
  }, [base, did, q, segment, offset]);
  useEffect(() => {
    const t = setTimeout(fetchRows, 180);
    return () => clearTimeout(t);
  }, [fetchRows]);
  function choose(id: string) {
    currentDataset.current = id;
    rowRequest.current++;
    setRows([]);
    setTotal(0);
    setStats(null);
    setDid(id);
    setTab("overview");
    setSelected(null);
  }
  async function open(row: Row) {
    try {
      const result = await api<Row>(
        base + "/records/" + encodeURIComponent(row.record_id),
      );
      if (currentDataset.current === did) setSelected(result);
      setError("");
    } catch (e) {
      setError(err(e));
    }
  }
  const pages = [
    ["overview", LayoutDashboard, "Visão geral"],
    ["records", Users, "Registros"],
    ["assistant", Sparkles, "Assistente"],
    ["pipeline", Workflow, "Pipeline"],
    ["crm", ContactRound, "CRM"],
    ["catalog", BookOpen, "Conhecimento"],
    ["tasks", Workflow, "Tarefas aprendidas"],
    ["web", Globe, "Busca externa"],
  ];
  return (
    <div className="shell">
      <aside className={"sidebar " + (mobile ? "open" : "")}>
        <div className="brand">
          <div className="brandmark">
            N<span>·</span>
          </div>
          <div>
            <span className="brandname">NÓRIA</span>
            <small>INTELLIGENCE</small>
          </div>
        </div>
        <div className="workspace">
          <div className="ws-label">
            <Database size={15} /> BASE ATIVA
          </div>
          <select
            aria-label="Selecionar base ativa"
            value={did}
            onChange={(e) => choose(e.target.value)}
          >
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <button
            className="secondary wide"
            data-task-action="csv"
            onClick={() => setUpload(true)}
          >
            <Plus size={15} /> Importar CSV
          </button>
        </div>
        <nav>
          {pages
            .filter((p) => p[0] !== "web" || health?.web_configured)
            .map(([v, Icon, label]) => {
              const I = Icon as typeof LayoutDashboard;
              return (
                <button
                  key={v as string}
                  data-task-action={
                    v === "catalog"
                      ? "knowledge"
                      : v === "assistant"
                        ? "sales"
                        : ["overview", "records", "crm", "pipeline"].includes(
                              v as string,
                            )
                          ? (v as string)
                          : undefined
                  }
                  className={"nav " + (tab === v ? "active" : "")}
                  onClick={() => {
                    if (v === "assistant") guideNavigate({ action: "sales" });
                    else setTab(v as string);
                    setMobile(false);
                    setSelected(null);
                  }}
                >
                  <I size={18} />
                  {label as string}
                </button>
              );
            })}
        </nav>
        <div className="sidebar-foot">
          <ShieldCheck size={18} />
          <div>
            Ambiente de trabalho<small>Bases privadas · revisão humana</small>
          </div>
        </div>
      </aside>
      <main>
        <header className="top">
          <button
            className="iconbtn mobile-menu"
            aria-label="Menu"
            onClick={() => setMobile(!mobile)}
          >
            <Menu />
          </button>
          <div className="crumb">
            Inteligência comercial <ChevronRight size={14} />{" "}
            <strong>{pages.find((p) => p[0] === tab)?.[2] as string}</strong>
          </div>
          <div className="topright">
            <span className="status-dot" />
            {health?.database === "postgresql" ? "PostgreSQL" : "Banco local"}
            {health?.version && " · v" + health.version}
            <button
              className="primary small"
              data-task-action="csv"
              onClick={() => setUpload(true)}
            >
              <Upload size={16} /> Nova base
            </button>
          </div>
        </header>
        <div
          className="content"
          data-task-view={
            tab === "crm"
              ? "crm"
              : tab === "catalog"
                ? "knowledge"
                : active && ["overview", "records", "pipeline"].includes(tab)
                  ? tab
                  : undefined
          }
        >
          <TaskMemory
            visible={tab === "tasks"}
            blocked={auth}
            open={() => {
              setTab("tasks");
              setUpload(false);
              setSelected(null);
            }}
            execute={executeTask}
          />
          {error && (
            <div className="error" role="alert">
              {error}
              <button
                className="iconbtn"
                aria-label="Fechar erro"
                onClick={() => setError("")}
              >
                <X size={16} />
              </button>
            </div>
          )}
          {tab === "tasks" ? null : tab === "crm" ? (
            <CRM openBrand={openBrand} />
          ) : tab === "assistant" ? (
            <Assistant
              key={did + brandId}
              initialBrandId={rememberedBrand.current}
              guideRequest={guideRequest}
              onGuideHandled={() => setGuideRequest(undefined)}
              onBrandScopeChange={(id) => {
                rememberedBrand.current = id;
              }}
              base={base}
              active={active}
              open={open}
              llmConfigured={!!health?.llm_configured}
            />
          ) : tab === "catalog" ? (
            <Knowledge />
          ) : !active ? (
            <div className="empty">
              <Database size={36} />
              <h2>Nenhuma base aberta</h2>
              <button className="primary" onClick={() => setUpload(true)}>
                Importar CSV
              </button>
            </div>
          ) : (
            <>
              {tab === "overview" && (
                <>
                  <div className="intro">
                    <div>
                      <p className="eyebrow">INTELIGÊNCIA COMERCIAL</p>
                      <h1>Explore suas oportunidades.</h1>
                      <p>
                        {active.name} ·{" "}
                        {active.origin === "reference"
                          ? "Base de referência real"
                          : "Base importada por você"}
                      </p>
                    </div>
                    <button
                      className="primary"
                      onClick={() => setTab("records")}
                    >
                      Explorar base <ArrowUpRight size={18} />
                    </button>
                  </div>
                  <div className="metric-grid">
                    {[
                      [
                        Database,
                        "Registros",
                        stats?.total ?? active.rows_count,
                        "Na base selecionada",
                      ],
                      [
                        SearchCheck,
                        "Pesquisados",
                        stats?.researched ?? 0,
                        "Com evidência de pesquisa",
                      ],
                      [
                        CheckCircle2,
                        "Qualificados",
                        stats?.pipeline.qualificado ?? 0,
                        "Registrados manualmente",
                      ],
                      [
                        Workflow,
                        "Oportunidades em curso",
                        Object.entries(stats?.pipeline ?? {})
                          .filter(([k]) =>
                            ["contatado", "reuniao", "proposta"].includes(k),
                          )
                          .reduce((a, [, v]) => a + v, 0),
                        "Contatos, reuniões e propostas",
                      ],
                    ].map(([Icon, label, v, desc], i) => {
                      const I = Icon as typeof Database;
                      return (
                        <div className="metric" key={i}>
                          <span className="metric-icon">
                            <I size={19} />
                          </span>
                          <span>{label as string}</span>
                          <strong>{num(v as number)}</strong>
                          <small>{desc as string}</small>
                        </div>
                      );
                    })}
                  </div>
                  <div className="dash-grid">
                    <section className="card">
                      <div className="section-title">
                        <div>
                          <h2>Distribuição por segmento</h2>
                          <p>Registros desta base, não do mercado total.</p>
                        </div>
                        <Filter size={18} />
                      </div>
                      {stats?.segments.slice(0, 7).map((s, i) => (
                        <button
                          className="bar-row"
                          key={s.name}
                          onClick={() => {
                            setSegment(s.name);
                            setOffset(0);
                            setTab("records");
                          }}
                        >
                          <span>{s.name}</span>
                          <div className="bar-track">
                            <div
                              style={{
                                width:
                                  Math.max(
                                    2,
                                    (s.count /
                                      (stats.segments[0]?.count || 1)) *
                                      100,
                                  ) + "%",
                                background:
                                  i % 3 === 0
                                    ? "#a0ac94"
                                    : i % 3 === 1
                                      ? "#aa9bb9"
                                      : "#a9a39d",
                              }}
                            />
                          </div>
                          <b>{num(s.count)}</b>
                        </button>
                      ))}
                    </section>
                    <section className="card">
                      <div className="section-title">
                        <div>
                          <h2>Evidências digitais</h2>
                          <p>
                            Presença encontrada não implica necessidade de
                            compra.
                          </p>
                        </div>
                        <Globe size={19} />
                      </div>
                      {Object.entries(stats?.evidence ?? {}).length ? (
                        Object.entries(stats!.evidence).map(([k, v]) => (
                          <div className="evidence-line" key={k}>
                            <span className={"pill " + k}>{EVID[k] || k}</span>
                            <strong>{v}</strong>
                          </div>
                        ))
                      ) : (
                        <div className="empty compact">
                          <Globe size={26} />
                          Nenhuma pesquisa anexada a esta base.
                        </div>
                      )}
                      <div className="note">
                        Desconhecido não significa ausência. O score só é
                        calculado com evidência suficiente.
                      </div>
                    </section>
                  </div>
                  <section className="card next">
                    <div>
                      <h2>Seu próximo passo</h2>
                      <p>
                        Consulte os registros, selecione uma empresa e prepare
                        um diagnóstico com fontes. Ou importe seu próprio CSV.
                      </p>
                    </div>
                    <button
                      className="secondary"
                      onClick={() => setTab("assistant")}
                    >
                      Abrir assistente <ChevronRight size={17} />
                    </button>
                  </section>
                </>
              )}
              {tab === "records" && (
                <>
                  <div className="page-heading">
                    <div>
                      <h1>Registros da base</h1>
                      <p>
                        Pesquise em todas as colunas do CSV; selecione um
                        registro para analisar.
                      </p>
                    </div>
                    <button
                      className="secondary"
                      onClick={() => setUpload(true)}
                    >
                      <Upload size={17} /> Importar CSV
                    </button>
                  </div>
                  <section className="card tablecard">
                    <div className="toolbar">
                      <label className="searchbox">
                        <Search size={18} />
                        <input
                          placeholder="Buscar registros, CNAE, cidade..."
                          value={q}
                          onChange={(e) => {
                            setQ(e.target.value);
                            setOffset(0);
                          }}
                        />
                      </label>
                      <select
                        aria-label="Filtrar segmento"
                        value={segment}
                        onChange={(e) => {
                          setSegment(e.target.value);
                          setOffset(0);
                        }}
                      >
                        <option value="">Todos os segmentos</option>
                        {stats?.segments.map((s) => (
                          <option key={s.name}>{s.name}</option>
                        ))}
                      </select>
                      <button
                        className="secondary small"
                        data-task-action="records_filter"
                        disabled={!q.trim()}
                        onClick={() => void fetchRows()}
                      >
                        Aplicar filtro
                      </button>
                      <span
                        className="muted"
                        data-task-view={
                          !busy &&
                          loadedFilter ===
                            JSON.stringify([did, q, segment, offset])
                            ? "records_filter"
                            : undefined
                        }
                      >
                        {num(total)} registros
                      </span>
                    </div>
                    <RecordTable rows={rows} open={open} busy={busy} />
                    <div className="pagination">
                      <span>
                        {total ? offset + 1 : 0}–{Math.min(total, offset + 25)}{" "}
                        de {num(total)}
                      </span>
                      <div>
                        <button
                          className="secondary small"
                          disabled={offset === 0}
                          onClick={() => setOffset((o) => Math.max(0, o - 25))}
                        >
                          <ChevronLeft size={16} />
                          Anterior
                        </button>
                        <button
                          className="secondary small"
                          disabled={offset + 25 >= total}
                          onClick={() => setOffset((o) => o + 25)}
                        >
                          Próxima
                          <ChevronRight size={16} />
                        </button>
                      </div>
                    </div>
                  </section>
                </>
              )}
              {tab === "pipeline" && (
                <>
                  <div className="page-heading">
                    <div>
                      <h1>Pipeline comercial</h1>
                      <p>
                        Eventos reais registrados por você, sem conversões
                        simuladas.
                      </p>
                    </div>
                    <button
                      className="primary"
                      onClick={() => setTab("records")}
                    >
                      Selecionar registro
                    </button>
                  </div>
                  <div className="pipeline-grid">
                    {Object.entries(STAGES).map(([k, v]) => (
                      <div className="metric" key={k}>
                        <span>{v}</span>
                        <strong>{num(stats?.pipeline[k] || 0)}</strong>
                      </div>
                    ))}
                  </div>
                  <div className="note">
                    Para mudar o estágio ou registrar uma interação, abra um
                    registro. O estágio “Não contatar” bloqueia sugestões de
                    abordagem.
                  </div>
                </>
              )}
              {tab === "web" && (
                <WebSearch enabled={!!health?.web_configured} />
              )}
            </>
          )}
        </div>
      </main>
      {selected && (
        <Detail
          key={selected.record_id}
          row={selected}
          openBrand={openBrand}
          base={base}
          llm={!!health?.llm_configured}
          close={() => setSelected(null)}
          updated={(r) => {
            setSelected(r);
            refresh();
            fetchRows();
          }}
        />
      )}
      {upload && (
        <ImportModal
          close={() => setUpload(false)}
          imported={(d) => {
            setDatasets((previous) => [
              ...previous.filter((x) => x.id !== d.id),
              d,
            ]);
            choose(d.id);
            setUpload(false);
          }}
        />
      )}
      <InteractiveGuide
        onNavigate={guideNavigate}
        onTasks={() => {
          setTab("tasks");
          setSelected(null);
        }}
        disabled={auth || upload || !!selected}
      />
      {auth && (
        <div className="overlay">
          <div className="modal">
            <h2>Acesso ao ambiente</h2>
            <p>Informe o token de acesso configurado no servidor.</p>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Token de acesso"
            />
            <button
              className="primary"
              onClick={() => {
                sessionStorage.setItem("noria-token", token);
                setAuth(false);
                reload();
              }}
            >
              Entrar
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
