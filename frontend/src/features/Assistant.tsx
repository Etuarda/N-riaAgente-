import { useState, useEffect } from "react";
import type { Dataset, Row } from "../types/models";
import { DataAssistant } from "./assistant/DataAssistant";
import { SalesChat } from "./assistant/SalesChat";
import { BrandWorkspace } from "./branding/BrandWorkspace";
import { api } from "../services/api";
import type { Brand, Handoff } from "./branding/model";
export function Assistant({
  base,
  active,
  open,
  llmConfigured,
  initialBrandId,
}: {
  base: string;
  active?: Dataset;
  open: (r: Row) => void;
  llmConfigured: boolean;
  initialBrandId?: string;
}) {
  const [mode, setMode] = useState<"sales" | "data" | "branding">(
    initialBrandId ? "branding" : "sales",
  );
  const [handoff, setHandoff] = useState<Handoff | undefined>();
  const [salesSession, setSalesSession] = useState(0);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [brandId, setBrandId] = useState("");
  useEffect(() => {
    let live = true;
    api<Brand[]>("/brands")
      .then((b) => {
        if (live) setBrands(b);
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [mode, handoff]);
  const scope = brands.find((b) => b.id === brandId);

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
        <section className="card">
          <label>
            Contexto comercial
            <select
              value={brandId}
              onChange={(e) => {
                setBrandId(e.target.value);
                setHandoff(undefined);
                setSalesSession((n) => n + 1);
              }}
            >
              <option value="">Chat comercial geral</option>
              {brands.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </label>
        </section>
        <SalesChat
          key={salesSession + ":" + brandId + ":" + scope?.crm_contact_id}
          llmConfigured={llmConfigured}
          initial={handoff}
          brandId={brandId}
          brandContactId={
            scope?.crm_contact_id || handoff?.crm_contact_id || ""
          }
        />
      </div>
      <div hidden={mode !== "branding"}>
        <BrandWorkspace
          initialBrandId={initialBrandId}
          onHandoff={(h) => {
            setHandoff(h);
            setBrandId(h.brand_id || "");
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
