import { useState } from "react";
import type { Dataset, Row } from "../types/models";
import { DataAssistant } from "./assistant/DataAssistant";
import { SalesChat } from "./assistant/SalesChat";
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
  const [mode, setMode] = useState<"sales" | "data">("sales");
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Assistente NÓRIA</h1>
          <p>
            Inteligência comercial com respostas fundamentadas e mensagens
            personalizadas.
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
          className={mode === "data" ? "primary" : "secondary"}
          disabled={!active}
          onClick={() => setMode("data")}
        >
          Consultar base
        </button>
      </div>
      <div hidden={mode !== "sales"}>
        <SalesChat llmConfigured={llmConfigured} />
      </div>
      {mode === "data" && active && (
        <DataAssistant base={base} active={active} open={open} />
      )}
    </>
  );
}
