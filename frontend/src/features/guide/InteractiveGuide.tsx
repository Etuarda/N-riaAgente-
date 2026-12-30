import { useState } from "react";
import { ArrowUp, ArrowUpRight, X, Sparkles } from "lucide-react";
import {
  guideActions,
  resolveGuideIntent,
  type GuideAction,
  type GuideCommand,
} from "./actions";

const quickActions: GuideAction[] = [
  "diagnosis",
  "whatsapp",
  "crm",
  "plan",
  "metrics",
  "csv",
  "sales",
  "knowledge",
];

export function InteractiveGuide({
  onNavigate,
  disabled,
  onTasks,
}: {
  onNavigate: (command: GuideCommand) => void;
  disabled?: boolean;
  onTasks: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [pending, setPending] = useState<GuideCommand>();
  const [last, setLast] = useState<string>("");
  function propose(command: GuideCommand) {
    setPending(command);
    setInput("");
  }
  function navigate() {
    if (!pending || disabled) return;
    onNavigate(pending);
    setLast("Abri: " + guideActions[pending.action].label + ".");
    setPending(undefined);
    setOpen(false);
  }
  if (disabled) return null;
  return (
    <div className="interactive-guide">
      {open && (
        <section
          id="noria-guide-panel"
          className="guide-panel"
          aria-label="Agente interativo NÓRIA"
        >
          <header className="guide-header">
            <div className="guide-avatar" aria-hidden="true">
              <span />
              <span />
            </div>
            <div>
              <strong>NÓRIA</strong>
              <small>Agente interativo</small>
            </div>
            <button
              className="guide-close"
              type="button"
              aria-label="Fechar agente interativo"
              onClick={() => setOpen(false)}
            >
              <X size={19} />
            </button>
          </header>
          <div className="guide-body" aria-live="polite">
            <p className="guide-bubble">
              {last ||
                "Olá! O que vamos fazer hoje? Posso te ajudar a navegar pela plataforma, preparar um diagnóstico ou trabalhar uma oportunidade."}
            </p>
            {pending ? (
              <div className="guide-proposal">
                {pending.question && (
                  <p className="guide-question">{pending.question}</p>
                )}
                <strong>{guideActions[pending.action].label}</strong>
                <p>{guideActions[pending.action].description}</p>
                <button
                  className="primary"
                  type="button"
                  data-task-action={pending.action}
                  onClick={navigate}
                >
                  Continuar <ArrowUpRight size={16} />
                </button>
                <button
                  className="secondary"
                  type="button"
                  onClick={() => setPending(undefined)}
                >
                  Escolher outra tarefa
                </button>
              </div>
            ) : (
              <div className="guide-options">
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    onTasks();
                  }}
                >
                  Ensinar ou executar tarefa
                </button>
                {quickActions.map((action) => (
                  <button
                    type="button"
                    key={action}
                    onClick={() => propose({ action })}
                  >
                    {guideActions[action].label}
                  </button>
                ))}
              </div>
            )}
          </div>
          <form
            className="guide-composer"
            onSubmit={(e) => {
              e.preventDefault();
              if (input.trim()) propose(resolveGuideIntent(input));
            }}
          >
            <input
              aria-label="Pergunta ao agente interativo"
              value={input}
              placeholder="Ex.: importar conversa do WhatsApp"
              onChange={(e) => setInput(e.target.value)}
              maxLength={1800}
            />
            <button
              className="primary"
              type="submit"
              aria-label="Enviar pergunta ao agente interativo"
              disabled={!input.trim()}
            >
              <ArrowUp size={18} />
            </button>
          </form>
          <p className="guide-note">
            Navegação segura · ações comerciais exigem revisão
          </p>
        </section>
      )}
      <button
        type="button"
        className="guide-launcher"
        aria-label={
          open ? "Recolher agente interativo" : "Abrir agente interativo"
        }
        aria-expanded={open}
        aria-controls={open ? "noria-guide-panel" : undefined}
        onClick={() => setOpen((v) => !v)}
      >
        <div className="guide-avatar" aria-hidden="true">
          <span />
          <span />
        </div>
        <span>NÓRIA</span>
        <Sparkles size={15} aria-hidden="true" />
      </button>
    </div>
  );
}
