import { useState } from "react";
import { post } from "../../services/api";
import { err } from "../../lib/constants";
type Metrics = {
  cohort: string;
  channels: {
    channel: string;
    sent_contacts: number;
    responded_contacts: number;
    response_rate: number | null;
  }[];
  no_confirmed_sends: boolean;
};
export function MetricsPanel() {
  const [start, setStart] = useState(""),
    [end, setEnd] = useState(""),
    [metrics, setMetrics] = useState<Metrics | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true);
    setError("");
    setMetrics(null);
    try {
      const r = await post<{ metrics: Metrics }>("/assistant/adaptive", {
        query: "Métricas de eventos confirmados",
        operation: "analytics",
        start: new Date(start + "T00:00:00").toISOString(),
        end: new Date(end + "T00:00:00").toISOString(),
      });
      setMetrics(r.metrics);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card">
      <h2>Indicadores comerciais confirmados</h2>
      <p className="muted">
        Abertura de link não conta como envio. Período no fuso do dispositivo;
        fim exclusivo.
      </p>
      <div className="crm-form-grid">
        <label>
          Início
          <input
            type="date"
            value={start}
            onChange={(e) => {
              setStart(e.target.value);
              setMetrics(null);
            }}
          />
        </label>
        <label>
          Fim (exclusivo)
          <input
            type="date"
            value={end}
            onChange={(e) => {
              setEnd(e.target.value);
              setMetrics(null);
            }}
          />
        </label>
      </div>
      <button
        type="button"
        className="secondary"
        disabled={busy || !start || !end || start >= end}
        onClick={run}
      >
        Calcular indicadores
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {metrics && (
        <>
          <p>{metrics.cohort}</p>
          {metrics.no_confirmed_sends ? (
            <p>Sem envios confirmados no período. Taxa indisponível.</p>
          ) : (
            metrics.channels.map((c) => (
              <p key={c.channel}>
                <strong>{c.channel}</strong>: {c.responded_contacts}/
                {c.sent_contacts} contatos responderam (
                {c.response_rate === null
                  ? "indisponível"
                  : (100 * c.response_rate).toFixed(1) + "%"}
                )
              </p>
            ))
          )}
        </>
      )}
    </section>
  );
}
