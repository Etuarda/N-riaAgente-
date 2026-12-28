import { useEffect, useState } from "react";
import { api } from "../../services/api";
import { err } from "../../lib/constants";
export type Indicators = {
  brands?: number;
  per_service?: {
    service_id: string;
    name: string;
    unexplored: number;
    stages: Record<string, number>;
    win_rate: number | null;
  }[];
  coverage: number;
  total: number;
  unexplored: number;
  stages: Record<string, number>;
  win_rate: number | null;
  planned: number;
  delivered: number;
};
export function BrandIndicators({ data }: { data: Indicators }) {
  const stats = [
    ...(data.brands === undefined ? [] : [["Marcas", data.brands]]),
    ["Diagnóstico", data.coverage + "/" + data.total],
    ["Não exploradas", data.unexplored],
    ["Ofertas / negociação", data.stages.offered + data.stages.negotiating],
    ["Contratados", data.stages.won],
    ["Perdidos", data.stages.lost],
    [
      "Conversão decidida",
      data.win_rate === null ? "—" : Math.round(data.win_rate * 100) + "%",
    ],
    ["Entregas", data.delivered + "/" + data.planned],
  ];
  return (
    <>
      <div className="metric-grid brand-metrics">
        {stats.map(([label, value]) => (
          <div className="metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <small className="muted">
        Conversão = contratados ÷ (contratados + perdidos), entre oportunidades
        com decisão registrada. Não exploradas = necessidades recomendadas ainda
        não discutidas.
      </small>
    </>
  );
}
export function BrandDashboard() {
  const [data, setData] = useState<Indicators>();
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    api<Indicators>("/brand-dashboard")
      .then((v) => {
        if (live) setData(v);
      })
      .catch((e) => {
        if (live) setError(err(e));
      });
    return () => {
      live = false;
    };
  }, []);
  return (
    <section className="card">
      <h2>Inteligência comercial e execução das marcas</h2>
      {error ? (
        <p className="error">{error}</p>
      ) : data ? (
        <>
          <BrandIndicators data={data} />
          <details>
            <summary>Desempenho por serviço</summary>
            <div className="brand-table-wrap">
              <table className="brand-table">
                <thead>
                  <tr>
                    <th>Serviço</th>
                    <th>Não exploradas</th>
                    <th>Em andamento</th>
                    <th>Ganhos</th>
                    <th>Perdas</th>
                    <th>Conversão</th>
                  </tr>
                </thead>
                <tbody>
                  {data.per_service?.map((s) => (
                    <tr key={s.service_id}>
                      <td>{s.name}</td>
                      <td>{s.unexplored}</td>
                      <td>{s.stages.offered + s.stages.negotiating}</td>
                      <td>{s.stages.won}</td>
                      <td>{s.stages.lost}</td>
                      <td>
                        {s.win_rate === null
                          ? "—"
                          : Math.round(s.win_rate * 100) + "%"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      ) : (
        <p>Carregando indicadores…</p>
      )}
    </section>
  );
}
