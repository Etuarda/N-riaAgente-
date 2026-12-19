import { useState } from "react";
import { Search, ArrowUpRight, Globe } from "lucide-react";
import { err } from "../lib/constants";
import { post } from "../services/api";
export function WebSearch({ enabled }: { enabled: boolean }) {
  const [q, setQ] = useState(""),
    [consent, setConsent] = useState(false),
    [results, setResults] = useState<
      { title: string; url: string; description: string; status: string }[]
    >([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function search() {
    setBusy(true);
    setError("");
    try {
      const r = await post<{ items: typeof results }>("/web/search", {
        query: q,
        consent,
      });
      setResults(r.items);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Busca externa</h1>
          <p>
            Pesquise fontes públicas separadamente. Resultados candidatos exigem
            validação.
          </p>
        </div>
      </div>
      <section className="card">
        <div className="section-title">
          <h2>Pesquisar na internet</h2>
          <Globe />
        </div>
        {!enabled && (
          <div className="note">
            Busca externa desativada. A consulta ao CSV e ao conhecimento local
            continua disponível.
          </div>
        )}
        <label>
          Consulta explícita
          <input
            placeholder="Nome da empresa e cidade, site oficial..."
            value={q}
            onChange={(e) => setQ(e.target.value)}
            maxLength={300}
          />
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
          />{" "}
          Autorizo enviar somente este texto ao provedor. Não incluir dados
          pessoais ou sigilosos.
        </label>
        <button
          className="primary"
          disabled={!enabled || !consent || q.length < 3 || busy}
          onClick={search}
        >
          Pesquisar <Search size={17} />
        </button>
        {error && <p className="error">{error}</p>}
        {results.map((r) => (
          <div className="knowledge-row" key={r.url}>
            <span className="pill candidate_brand">Candidato</span>
            <h3>
              <a href={r.url} target="_blank" rel="noreferrer">
                {r.title}
                <ArrowUpRight size={15} />
              </a>
            </h3>
            <p>{r.description}</p>
          </div>
        ))}
      </section>
    </>
  );
}
