import { ChevronRight } from "lucide-react";
import type { Row } from "../types/models";
import { STAGES, EVID } from "../lib/constants";
export function RecordTable({
  rows,
  open,
  busy = false,
}: {
  rows: Row[];
  open: (r: Row) => void;
  busy?: boolean;
}) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Empresa / registro</th>
            <th>Segmento</th>
            <th>Presença digital</th>
            <th>Estágio</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.record_id}>
              <td>
                <strong>{r.display_name}</strong>
                <small>
                  {r.cnpj || r.record_id} {r.city ? "· " + r.city : ""}
                </small>
              </td>
              <td>{r.segment}</td>
              <td>
                <span
                  className={"pill " + (r.website_status || "not_researched")}
                >
                  {EVID[r.website_status] || "Não pesquisado"}
                </span>
              </td>
              <td>
                <span className="stage">{STAGES[r.stage] || "Novo"}</span>
              </td>
              <td>
                <button
                  className="iconbtn"
                  aria-label={"Analisar " + r.display_name}
                  onClick={() => open(r)}
                >
                  <ChevronRight size={20} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && (
        <div className="empty compact">
          {busy ? "Carregando..." : "Nenhum registro encontrado."}
        </div>
      )}
    </div>
  );
}
