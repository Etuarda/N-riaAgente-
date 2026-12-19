import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import type { Service } from "../types/models";
import { err } from "../lib/constants";
import { api } from "../services/api";
export function Knowledge() {
  const [catalog, setCatalog] = useState<Service[]>([]),
    [q, setQ] = useState("prospecção qualificação"),
    [strategy, setStrategy] = useState<"baseline" | "decomposed">("baseline"),
    [cards, setCards] = useState<
      {
        chunk_id: string;
        title: string;
        principle: string;
        reference_ids: string[];
        retrieval_mode: string;
      }[]
    >([]),
    [error, setError] = useState("");
  useEffect(() => {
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
            <small className="muted">Orçamento sob diagnóstico · {c.id}</small>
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
              "/knowledge?q=" + encodeURIComponent(q) + "&strategy=" + strategy,
            )
              .then(setCards)
              .catch((e) => setError(err(e)));
          }}
        >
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
