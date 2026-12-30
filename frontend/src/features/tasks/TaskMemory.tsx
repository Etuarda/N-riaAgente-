import { useEffect, useRef, useState } from "react";
import { api, post } from "../../services/api";
import {
  demonstratedAction,
  isTaskAction,
  requiresReview,
  taskActions,
  waitForTaskView,
  type TaskAction,
} from "./registry";

type Task = {
  id: string;
  name: string;
  steps: TaskAction[];
  revision: number;
  updated_at: string;
};
type Run = {
  id: string;
  revision: number;
  total_steps: number;
  completed_steps: number;
  status: "running" | "completed" | "cancelled" | "failed";
  created_at: string;
};
type Draft = {
  name: string;
  steps: TaskAction[];
  id?: string;
  revision?: number;
};
type Checkpoint = { action: TaskAction; message: string };
const statusLabel = {
  running: "Iniciada, sem conclusão registrada",
  completed: "Concluída",
  cancelled: "Interrompida",
  failed: "Falhou",
};
const errorText = (e: unknown) =>
  e instanceof Error ? e.message : "Não foi possível concluir.";

export function TaskMemory({
  visible,
  blocked,
  open,
  execute,
}: {
  visible: boolean;
  blocked: boolean;
  open: () => void;
  execute: (action: TaskAction, query?: string) => void;
}) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [recording, setRecording] = useState(false);
  const [steps, setSteps] = useState<TaskAction[]>([]);
  const [draft, setDraft] = useState<Draft>();
  const [selected, setSelected] = useState<Task>();
  const [history, setHistory] = useState<Run[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [progress, setProgress] = useState<{
    name: string;
    step: number;
    total: number;
    action: TaskAction;
  }>();
  const [checkpoint, setCheckpoint] = useState<Checkpoint>();
  const [query, setQuery] = useState("");
  const controller = useRef<AbortController | null>(null);
  const resume = useRef<((query: string) => void) | null>(null);
  const recorded = useRef<TaskAction[]>([]);
  const authEpoch = useRef(0);
  const executor = useRef(execute);
  useEffect(() => {
    executor.current = execute;
  }, [execute]);
  const refreshed = async () => {
    const epoch = authEpoch.current;
    const values = await api<Task[]>("/learned-tasks");
    if (epoch === authEpoch.current) setTasks(values);
  };

  useEffect(() => {
    if (!visible || blocked) return;
    let live = true;
    api<Task[]>("/learned-tasks")
      .then((data) => {
        if (live) setTasks(data);
      })
      .catch((e) => {
        if (live) setError(errorText(e));
      });
    return () => {
      live = false;
    };
  }, [visible, blocked]);

  useEffect(() => {
    if (!recording || blocked) return;
    function observe(event: MouseEvent) {
      const action = demonstratedAction(event);
      if (!action) return;
      const previous = recorded.current;
      if (previous.length >= 30 || previous.at(-1) === action) return;
      recorded.current = [...previous, action];
      setSteps(recorded.current);
    }
    document.addEventListener("click", observe, true);
    return () => document.removeEventListener("click", observe, true);
  }, [recording, blocked]);

  useEffect(() => {
    const reset = () => {
      authEpoch.current++;
      controller.current?.abort();
      resume.current?.("");
      recorded.current = [];
      setRecording(false);
      setSteps([]);
      setDraft(undefined);
      setSelected(undefined);
      setTasks([]);
      setHistory([]);
      setNotice("");
    };
    window.addEventListener("auth-needed", reset);
    return () => {
      window.removeEventListener("auth-needed", reset);
      controller.current?.abort();
      resume.current?.("");
    };
  }, []);

  function startRecording() {
    recorded.current = [];
    setSteps([]);
    setDraft(undefined);
    setNotice("");
    setError("");
    setRecording(true);
  }
  function stopRecording() {
    setRecording(false);
    setDraft({ name: "", steps: [...recorded.current] });
    open();
  }
  async function save() {
    if (!draft?.name.trim() || !draft.steps.length || busy) return;
    setBusy(true);
    setError("");
    const epoch = authEpoch.current;
    try {
      const body = { name: draft.name.trim(), steps: draft.steps };
      const task = draft.id
        ? await api<Task>("/learned-tasks/" + draft.id, {
            method: "PUT",
            body: JSON.stringify({ ...body, revision: draft.revision }),
          })
        : await post<Task>("/learned-tasks", body);
      if (epoch !== authEpoch.current) return;
      setDraft(undefined);
      setSelected(undefined);
      setNotice("Tarefa gravada na memória privada: " + task.name);
      await refreshed();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function inspect(task: Task) {
    setSelected(task);
    setHistory([]);
    setBusy(true);
    setError("");
    try {
      const epoch = authEpoch.current;
      const values = await api<Run[]>("/learned-tasks/" + task.id + "/runs");
      if (epoch === authEpoch.current) setHistory(values);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function remove(task: Task) {
    if (!window.confirm("Excluir esta tarefa e seu histórico de execução?"))
      return;
    setBusy(true);
    try {
      await api("/learned-tasks/" + task.id, { method: "DELETE" });
      setSelected(undefined);
      setDraft(undefined);
      await refreshed();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  function waitForOperator(
    action: TaskAction,
    message: string,
  ): Promise<string> {
    setQuery("");
    setCheckpoint({ action, message });
    return new Promise((resolve) => {
      resume.current = resolve;
    });
  }
  function continueRun() {
    const resolve = resume.current;
    resume.current = null;
    setCheckpoint(undefined);
    resolve?.(query.trim());
    setQuery("");
  }
  function cancelRun() {
    controller.current?.abort();
    continueRun();
  }

  async function run(task: Task) {
    if (busy || recording || controller.current || blocked) return;
    if (!task.steps.every(isTaskAction)) {
      setError("A tarefa contém ações incompatíveis com esta versão.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    const ctrl = new AbortController();
    const epoch = authEpoch.current;
    controller.current = ctrl;
    let runId = "";
    let completed = 0;
    const report = async (value: Run["status"]) =>
      api("/learned-tasks/" + task.id + "/runs/" + runId, {
        method: "PUT",
        body: JSON.stringify({ status: value, completed_steps: completed }),
      });
    const check = () => {
      if (ctrl.signal.aborted || epoch !== authEpoch.current)
        throw Error("Execução interrompida.");
    };
    try {
      const started = await post<{ id: string; task: Task }>(
        "/learned-tasks/" + task.id + "/runs",
        { revision: task.revision },
      );
      runId = started.id;
      const total = started.task.steps.length;
      for (const action of started.task.steps) {
        check();
        if (!isTaskAction(action))
          throw Error("Ação incompatível com esta versão.");
        setProgress({ name: task.name, step: completed + 1, total, action });
        let term: string | undefined;
        if (action === "records_filter") {
          term = await waitForOperator(
            action,
            "Informe cidade, CNAE ou termo da base ativa. O valor não será gravado na memória.",
          );
          check();
          if (!term) throw Error("Informe um termo de pesquisa.");
        }
        executor.current(action, term);
        if (requiresReview.has(action)) {
          await waitForOperator(
            action,
            "Confira a área aberta e selecione a marca, base ou contato necessário. Nenhuma alteração ou importação será confirmada automaticamente.",
          );
          check();
        }
        await waitForTaskView(action, ctrl.signal);
        completed++;
        await report(completed === total ? "completed" : "running");
      }
      setNotice(
        "Execução concluída: " +
          completed +
          "/" +
          total +
          " etapas verificadas.",
      );
    } catch (e) {
      const status = ctrl.signal.aborted ? "cancelled" : "failed";
      if (epoch === authEpoch.current) {
        setError(
          status === "cancelled" ? "Execução interrompida." : errorText(e),
        );
        if (runId) {
          try {
            await report(status);
          } catch {
            setError(
              "Execução encerrada, mas não foi possível registrar o resultado. Confira o histórico.",
            );
          }
        }
      }
    } finally {
      controller.current = null;
      resume.current = null;
      setProgress(undefined);
      setCheckpoint(undefined);
      setQuery("");
      setBusy(false);
      if (epoch === authEpoch.current && runId) {
        try {
          setSelected(task);
          const epoch = authEpoch.current;
          const values = await api<Run[]>(
            "/learned-tasks/" + task.id + "/runs",
          );
          if (epoch === authEpoch.current) setHistory(values);
        } catch {
          /* history can be reloaded by the operator */
        }
      }
    }
  }

  return (
    <>
      {!blocked &&
        (recording ||
          progress ||
          (notice && !visible) ||
          (error && !visible)) && (
          <aside className="task-session" aria-label="Sessão de tarefa">
            {recording ? (
              <>
                <strong>Gravando demonstração · {steps.length}/30</strong>
                <small>
                  {steps.length
                    ? "Última ação: " +
                      taskActions[steps[steps.length - 1]].label
                    : "Navegue pelos controles reconhecidos da NÓRIA."}
                </small>
                <button className="primary" onClick={stopRecording}>
                  Parar e revisar
                </button>
              </>
            ) : progress ? (
              <>
                <strong>
                  {progress.name} · {progress.step}/{progress.total}
                </strong>
                <small>{taskActions[progress.action].label}</small>
                {checkpoint && (
                  <>
                    <p>{checkpoint.message}</p>
                    {checkpoint.action === "records_filter" && (
                      <input
                        aria-label="Termo desta execução"
                        placeholder="Ex.: Campina Grande"
                        maxLength={200}
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                    )}
                    <button
                      className="primary"
                      disabled={
                        checkpoint.action === "records_filter" && !query.trim()
                      }
                      onClick={continueRun}
                    >
                      Continuar
                    </button>
                  </>
                )}
                <button className="secondary" onClick={cancelRun}>
                  Interromper
                </button>
              </>
            ) : (
              <>
                <p role="status">{error || notice}</p>
                <button className="secondary" onClick={open}>
                  Ver tarefas
                </button>
                <button
                  className="secondary"
                  onClick={() => {
                    setNotice("");
                    setError("");
                  }}
                >
                  Fechar
                </button>
              </>
            )}
          </aside>
        )}
      {visible && !blocked && (
        <>
          <div className="page-heading">
            <div>
              <h1>Tarefas aprendidas</h1>
              <p>
                Ensine uma rotina interna, revise as etapas e reutilize a
                memória do procedimento.
              </p>
            </div>
            <button
              className="primary"
              disabled={busy || recording}
              onClick={startRecording}
            >
              Ensinar nova tarefa
            </button>
          </div>
          <section className="card">
            <h2>Como funciona</h2>
            <p>
              Ative a gravação e navegue pelo CRM, registros, assistente ou
              áreas da marca. Use o botão Aplicar filtro para ensinar uma
              pesquisa. A gravação só reconhece ações internas autorizadas;
              dados digitados, arquivos e identificadores de clientes não são
              guardados.
            </p>
            <p className="muted">
              A execução abre e verifica as áreas, pesquisa a base ativa e pausa
              quando você precisa escolher contexto ou confirmar uma ação
              manual. Não envia mensagens nem altera cadastros.
            </p>
          </section>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {notice && (
            <p className="note" role="status">
              {notice}
            </p>
          )}
          {draft && (
            <section className="card">
              <h2>Revisar demonstração</h2>
              <label>
                Nome da tarefa
                <input
                  value={draft.name}
                  maxLength={100}
                  placeholder="Ex.: Revisar oportunidades e planejamento"
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                />
              </label>
              {!draft.steps.length && (
                <p className="note">
                  Nenhuma ação reconhecida. Grave novamente.
                </p>
              )}
              <ol className="task-steps">
                {draft.steps.map((action, index) => (
                  <li key={index}>
                    <span>{taskActions[action].label}</span>
                    <button
                      type="button"
                      className="secondary small"
                      disabled={busy}
                      aria-label={"Remover etapa " + (index + 1)}
                      onClick={() =>
                        setDraft({
                          ...draft,
                          steps: draft.steps.filter((_, i) => i !== index),
                        })
                      }
                    >
                      Remover
                    </button>
                  </li>
                ))}
              </ol>
              <div className="toolbar">
                <button
                  className="primary"
                  disabled={busy || !draft.name.trim() || !draft.steps.length}
                  onClick={() => void save()}
                >
                  Salvar na memória
                </button>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => setDraft(undefined)}
                >
                  Descartar
                </button>
              </div>
            </section>
          )}
          <section className="card">
            <h2>Rotinas salvas</h2>
            {!tasks.length && <p className="muted">Nenhuma tarefa salva.</p>}
            {tasks.map((task) => (
              <div key={task.id} className="task-list-row">
                <div>
                  <strong>{task.name}</strong>
                  <small>
                    {task.steps.length} etapas · revisão {task.revision}
                  </small>
                </div>
                <div className="toolbar">
                  <button
                    className="primary small"
                    disabled={busy || recording || !!draft}
                    onClick={() => void run(task)}
                  >
                    Executar
                  </button>
                  <button
                    className="secondary small"
                    disabled={busy || recording}
                    onClick={() => void inspect(task)}
                  >
                    Detalhes
                  </button>
                  <button
                    className="secondary small"
                    disabled={busy || recording}
                    onClick={() => setDraft({ ...task })}
                  >
                    Editar
                  </button>
                  <button
                    className="secondary small"
                    disabled={busy || recording}
                    onClick={() => void remove(task)}
                  >
                    Excluir
                  </button>
                </div>
              </div>
            ))}
          </section>
          {selected && (
            <section className="card">
              <h2>{selected.name}</h2>
              <ol>
                {selected.steps.map((action, i) => (
                  <li key={i}>
                    {taskActions[action]?.label || "Ação indisponível"}
                  </li>
                ))}
              </ol>
              <h3>Últimas execuções</h3>
              {!history.length && (
                <p className="muted">Nenhuma execução registrada.</p>
              )}
              {history.map((run) => (
                <p key={run.id}>
                  {statusLabel[run.status]} · {run.completed_steps}/
                  {run.total_steps} · revisão {run.revision} ·{" "}
                  {new Date(run.created_at).toLocaleString("pt-BR")}
                </p>
              ))}
            </section>
          )}
        </>
      )}
    </>
  );
}
