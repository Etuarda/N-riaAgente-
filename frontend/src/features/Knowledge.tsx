import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import type { Service } from "../types/models";
import { err } from "../lib/constants";
import { api } from "../services/api";
export function Knowledge() {
  const [catalog, setCatalog] = useState<Service[]>([]),
    [q, setQ] = useState("prospecção qualificação"),
    [strategy, setStrategy] = useState<"baseline" | "decomposed">("baseline"),
    [collection, setCollection] = useState<
      "sales" | "branding" | "specialists"
    >("sales"),
    [cards, setCards] = useState<
      {
        chunk_id: string;
        title: string;
        principle: string;
        reference_ids: string[];
        retrieval_mode: string;
      }[]
    >([]),
    [error, setError] = useState(""),
    [governance, setGovernance] = useState<{
      mode: string;
      collections: {
        collection: string;
        count: number;
        approved_count: number;
      }[];
    } | null>(null);
  useEffect(() => {
    api<NonNullable<typeof governance>>("/knowledge/status")
      .then(setGovernance)
      .catch((e) => setError(err(e)));
    api<Service[]>("/catalog")
      .then(setCatalog)
      .catch((e) => setError(err(e)));
    api<typeof cards>("/knowledge")
      .then(setCards)
      .catch((e) => setError(err(e)));
  }, []);
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Conhecimento comercial</h1>
          <p>
            Catálogo NÓRIA e orientação original baseada nas referências
            conceituais.
          </p>
        </div>
      </div>
      {error && <div className="error">{error}</div>}
      {governance && (
        <section className="card">
          <h2>Estado das bases de conhecimento</h2>
          <p>
            {governance.mode === "lab"
              ? "Laboratório: conteúdo autoral aguarda aprovação."
              : "Piloto: somente conteúdo aprovado."}
          </p>
          {governance.collections.map((c) => (
            <p key={c.collection}>
              {c.collection}: {c.approved_count}/{c.count} cards aprovados
            </p>
          ))}
        </section>
      )}
      <div className="service-grid">
        {catalog.map((c) => (
          <section className="card" key={c.id}>
            <span className="pill">{c.family}</span>
            <h2>{c.name}</h2>
            <p>{c.problem}</p>
            <ul>
              {c.deliverables.slice(0, 4).map((x) => (
                <li key={x}>{x}</li>
              ))}
            </ul>
            <details>
              <summary>Requisitos e exclusões</summary>
              <p>{c.prerequisites.join(" · ")}</p>
              <p>{c.exclusions.join(" · ")}</p>
            </details>
            <small className="muted">
              Orçamento sob diagnóstico · {c.id}{" "}
              {c.scope_status === "proposed_scope_confirm_before_sale"
                ? "· Escopo a confirmar"
                : ""}
            </small>
          </section>
        ))}
      </div>
      <section className="card">
        <h2>Consultar playbook</h2>
        <form
          className="toolbar"
          onSubmit={(e) => {
            e.preventDefault();
            api<typeof cards>(
              "/knowledge?q=" +
                encodeURIComponent(q) +
                "&strategy=" +
                strategy +
                "&collection=" +
                collection,
            )
              .then(setCards)
              .catch((e) => setError(err(e)));
          }}
        >
          <select
            aria-label="Coleção"
            value={collection}
            onChange={(e) =>
              setCollection(
                e.target.value as "sales" | "branding" | "specialists",
              )
            }
          >
            <option value="sales">Vendas</option>
            <option value="branding">Branding</option>
            <option value="specialists">Nove pilares especializados</option>
          </select>
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="Consulta ao playbook"
          />
          <select
            aria-label="Estratégia de recuperação"
            value={strategy}
            onChange={(e) =>
              setStrategy(
                e.target.value === "decomposed" ? "decomposed" : "baseline",
              )
            }
          >
            <option value="baseline">Busca híbrida</option>
            <option value="decomposed">
              Decomposição + reranking (experimental)
            </option>
          </select>
          <button className="primary">
            <Search size={16} />
            Buscar
          </button>
        </form>
        {cards.map((c) => (
          <div className="knowledge-row" key={c.chunk_id}>
            <span className="pill">{c.chunk_id}</span>
            <h3>{c.title}</h3>
            <p>{c.principle}</p>
            <small>
              Referências conceituais: {c.reference_ids.join(", ")} ·{" "}
              {c.retrieval_mode}
            </small>
          </div>
        ))}
      </section>
    </>
  );
}
