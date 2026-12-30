import { useState } from "react";
import { Upload, X } from "lucide-react";
import type { Dataset, Preview } from "../types/models";
import { num, err } from "../lib/constants";
import { post } from "../services/api";
export function ImportModal({
  close,
  imported,
}: {
  close: () => void;
  imported: (d: Dataset) => void;
}) {
  const [file, setFile] = useState<File | null>(null),
    [name, setName] = useState(""),
    [content, setContent] = useState(""),
    [preview, setPreview] = useState<Preview | null>(null),
    [mapping, setMapping] = useState<Record<string, string | null>>({}),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function load(f: File) {
    setPreview(null);
    setError("");
    if (f.size > 5 * 1024 * 1024) {
      setError("Limite de 5 MB.");
      return;
    }
    setFile(f);
    setName(f.name.replace(/\.csv$/i, ""));
    setBusy(true);
    try {
      const a = await f.arrayBuffer();
      let text;
      try {
        text = new TextDecoder("utf-8", { fatal: true }).decode(a);
      } catch {
        text = new TextDecoder("windows-1252").decode(a);
      }
      setContent(text);
      const p = await post<Preview>("/datasets/preview", { content: text });
      setPreview(p);
      setMapping(p.mapping);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  async function save() {
    setBusy(true);
    setError("");
    try {
      const d = await post<Dataset>("/datasets", {
        content,
        name,
        mapping,
        source: "CSV fornecido: " + (file?.name || "arquivo"),
      });
      imported(d);
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="overlay">
      <div
        className="modal large"
        data-task-view="csv"
        role="dialog"
        aria-modal="true"
        aria-label="Importar CSV"
      >
        <div className="section-title">
          <div>
            <h2>Importar sua base</h2>
            <p>
              Um CSV independente. Os registros originais ficam preservados.
            </p>
          </div>
          <button className="iconbtn" aria-label="Fechar" onClick={close}>
            <X />
          </button>
        </div>
        <label className="drop">
          <Upload size={30} />
          <strong>{file?.name || "Selecione um arquivo CSV"}</strong>
          <span>
            Até 5 MB, 20.000 linhas e 100 colunas · vírgula, ponto e vírgula ou
            tabulação
          </span>
          <input
            type="file"
            accept=".csv,text/csv,.tsv"
            aria-label="Arquivo CSV"
            onChange={(e) => e.target.files?.[0] && load(e.target.files[0])}
          />
        </label>
        {error && <div className="error">{error}</div>}
        {busy && !preview && <p>Validando arquivo...</p>}
        {preview && (
          <>
            <div className="note">
              {num(preview.rows_count)} registros · {preview.headers.length}{" "}
              colunas · {preview.blank_rows_skipped} linhas vazias ignoradas
            </div>
            <label>
              Nome da base
              <input
                maxLength={120}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <h3>Mapeamento opcional</h3>
            <p>
              Use as colunas de referência para a análise comercial. Sem
              mapeamento, os registros ainda podem ser consultados.
            </p>
            <div className="mappings">
              {Object.entries({
                name: "Nome / empresa",
                fallback_name: "Nome alternativo",
                segment: "Segmento",
                city: "Cidade",
                cnpj: "CNPJ",
                whatsapp: "WhatsApp comercial",
                instagram: "Instagram comercial",
                sdr_observation: "Observação comercial",
                sdr_source: "Fonte da observação",
              }).map(([k, v]) => (
                <label key={k}>
                  {v}
                  <select
                    value={mapping[k] || ""}
                    onChange={(e) =>
                      setMapping({ ...mapping, [k]: e.target.value || null })
                    }
                  >
                    <option value="">Não mapear</option>
                    {preview.headers.map((h) => (
                      <option key={h}>{h}</option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <h3>Prévia do arquivo</h3>
            <div className="table-wrap preview">
              <table>
                <thead>
                  <tr>
                    {preview.headers.map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {preview.preview.map((r, i) => (
                    <tr key={i}>
                      {preview.headers.map((h) => (
                        <td key={h}>{r[h]}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted">
              Use somente dados que você tem autorização para tratar. Nenhuma
              linha será enviada à busca externa automaticamente.
            </p>
          </>
        )}
        <div className="modal-actions">
          <button className="secondary" onClick={close}>
            Cancelar
          </button>
          <button
            className="primary"
            disabled={busy || !preview || !name.trim()}
            onClick={save}
          >
            Importar base
          </button>
        </div>
      </div>
    </div>
  );
}
