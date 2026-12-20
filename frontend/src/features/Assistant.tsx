import { useState } from "react";
import type { Dataset, Row } from "../types/models";
import { DataAssistant } from "./assistant/DataAssistant";
import { SalesChat } from "./assistant/SalesChat";
import { BrandWorkspace } from "./branding/BrandWorkspace";
import type { Handoff } from "./branding/model";
export function Assistant({
  base,
  active,
  open,
  llmConfigured,
}: {
  base: string;
  active?: Dataset;
  open: (r: Row) => void;
  llmConfigured: boolean;
}) {
  const [mode, setMode] = useState<"sales" | "data" | "branding">("sales");
  const [handoff, setHandoff] = useState<Handoff | undefined>();
  const [salesSession, setSalesSession] = useState(0);
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Assistente NÓRIA</h1>
          <p>
            Inteligência comercial e de marca, com evidências e referências
            fundamentadas.
          </p>
        </div>
      </div>
      <div className="chat-tabs">
        <button
          className={mode === "sales" ? "primary" : "secondary"}
          onClick={() => setMode("sales")}
        >
          Chat comercial
        </button>
        <button
          className={mode === "branding" ? "primary" : "secondary"}
          onClick={() => setMode("branding")}
        >
          Branding
        </button>
        <button
          className={mode === "data" ? "primary" : "secondary"}
          disabled={!active}
          onClick={() => setMode("data")}
        >
          Consultar base
        </button>
      </div>
      <div hidden={mode !== "sales"}>
        <SalesChat
          key={salesSession}
          llmConfigured={llmConfigured}
          initial={handoff}
        />
      </div>
      <div hidden={mode !== "branding"}>
        <BrandWorkspace
          onHandoff={(h) => {
            setHandoff(h);
            setSalesSession((n) => n + 1);
            setMode("sales");
          }}
        />
      </div>
      {mode === "data" && active && (
        <DataAssistant base={base} active={active} open={open} />
      )}
    </>
  );
}
