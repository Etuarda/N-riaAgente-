import { useState, useEffect } from "react";
import type { Dataset, Row } from "../types/models";
import { DataAssistant } from "./assistant/DataAssistant";
import { SalesChat } from "./assistant/SalesChat";
import { BrandWorkspace } from "./branding/BrandWorkspace";
import { api } from "../services/api";
import type { Brand, Handoff } from "./branding/model";
import type { GuideRequest } from "./guide/actions";
export function Assistant({
  base,
  active,
  open,
  llmConfigured,
  initialBrandId,
  guideRequest,
  onGuideHandled,
  onBrandScopeChange,
}: {
  base: string;
  active?: Dataset;
  open: (r: Row) => void;
  llmConfigured: boolean;
  initialBrandId?: string;
  guideRequest?: GuideRequest;
  onGuideHandled?: () => void;
  onBrandScopeChange?: (id: string) => void;
}) {
  const [mode, setMode] = useState<"sales" | "data" | "branding">(
    initialBrandId ? "branding" : "sales",
  );
  const [handoff, setHandoff] = useState<Handoff | undefined>();
  const [salesSession, setSalesSession] = useState(0);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [brandId, setBrandId] = useState(initialBrandId || "");
  const [salesGuide, setSalesGuide] = useState<GuideRequest>();
  const [brandGuide, setBrandGuide] = useState<GuideRequest>();
  const [guideNotice, setGuideNotice] = useState("");
  useEffect(() => {
    if (!guideRequest) return;
    if (guideRequest.action === "data") {
      setMode(active ? "data" : "sales");
      setGuideNotice(
        active ? "" : "Importe uma base CSV antes de consultar dados.",
      );
    } else if (
      ["brand", "diagnosis", "metrics", "plan"].includes(guideRequest.action)
    ) {
      setMode("branding");
      setGuideNotice("Acompanhe o projeto selecionado ou escolha outra marca.");
      setBrandGuide(guideRequest);
    } else {
      setMode("sales");
      setGuideNotice("");
      setSalesGuide(guideRequest);
    }
    onGuideHandled?.();
  }, [guideRequest, active, onGuideHandled]);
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
      {guideNotice && (
        <p className="note" role="status">
          {guideNotice}
        </p>
      )}
      <div className="chat-tabs">
        <button
          className={mode === "sales" ? "primary" : "secondary"}
          data-task-action="sales"
          onClick={() => setMode("sales")}
        >
          Chat comercial
        </button>
        <button
          className={mode === "branding" ? "primary" : "secondary"}
          data-task-action="brand"
          onClick={() => setMode("branding")}
        >
          Branding
        </button>
        <button
          className={mode === "data" ? "primary" : "secondary"}
          disabled={!active}
          data-task-action="data"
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
                onBrandScopeChange?.(e.target.value);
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
          guideRequest={salesGuide}
          onGuideHandled={() => setSalesGuide(undefined)}
          brandId={brandId}
          brandContactId={
            scope?.crm_contact_id || handoff?.crm_contact_id || ""
          }
        />
      </div>
      <div hidden={mode !== "branding"} data-task-view="brand">
        <BrandWorkspace
          initialBrandId={initialBrandId}
          guideRequest={brandGuide}
          onSelectedBrand={(id) => {
            if (id !== brandId) {
              setBrandId(id);
              setHandoff(undefined);
              setSalesSession((n) => n + 1);
              onBrandScopeChange?.(id);
            }
          }}
          onHandoff={(h) => {
            setHandoff(h);
            setBrandId(h.brand_id || "");
            onBrandScopeChange?.(h.brand_id || "");
            setSalesSession((n) => n + 1);
            setMode("sales");
          }}
        />
      </div>
      {mode === "data" && active && (
        <div data-task-view="data">
          <DataAssistant base={base} active={active} open={open} />
        </div>
      )}
    </>
  );
}
