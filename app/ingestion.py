import csv, io, re, collections
from .config import MAX_ROWS, MAX_COLUMNS, MAX_CELL, MAX_UPLOAD
from .storage import norm

ALIASES = {
    "name": [
        "empresa",
        "company",
        "name",
        "nome",
        "nome_fantasia",
        "razao_social",
        "business_name",
        "cliente",
        "lead",
        "organization",
    ],
    "fallback_name": ["razao_social", "legal_name"],
    "segment": [
        "segmento",
        "setor",
        "industry",
        "segment",
        "cnae_secao_descricao",
        "categoria",
        "category",
        "cnae",
    ],
    "city": ["municipio", "cidade", "city", "localidade"],
    "cnpj": ["cnpj", "documento", "tax_id"],
    "whatsapp": ["whatsapp", "whatsapp_comercial", "wpp", "telefone_comercial"],
    "instagram": ["instagram", "instagram_comercial", "perfil_instagram"],
    "sdr_observation": ["observacao_comercial", "evidencia_comercial"],
    "sdr_source": ["fonte_evidencia", "origem_evidencia"],
}


def parse_csv(content):
    if len(content.encode("utf-8")) > MAX_UPLOAD:
        raise ValueError("CSV supera 5 MB.")
    content = content.lstrip("\ufeff")
    if not content.strip() or "\x00" in content:
        raise ValueError("CSV vazio ou inválido.")
    sample = content[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(content, newline=""), dialect=dialect, strict=True)
    try:
        headers = [h.strip() for h in next(reader)]
    except (StopIteration, csv.Error):
        raise ValueError("Cabeçalho ausente.")
    if (
        not 1 <= len(headers) <= MAX_COLUMNS
        or any(not h or len(h) > 120 for h in headers)
        or len(set(headers)) != len(headers)
    ):
        raise ValueError("Cabeçalhos vazios, duplicados ou acima do limite.")
    rows = []
    skipped = 0
    for i, row in enumerate(reader, 2):
        if not any(x.strip() for x in row):
            skipped += 1
            continue
        if len(row) != len(headers):
            raise ValueError(f"Linha {i}: número de colunas diferente do cabeçalho.")
        if len(rows) >= MAX_ROWS:
            raise ValueError("Limite de 20.000 registros.")
        if any(len(x) > MAX_CELL for x in row):
            raise ValueError(f"Linha {i}: célula supera {MAX_CELL} caracteres.")
        rows.append(dict(zip(headers, (x.strip() for x in row))))
    if not rows:
        raise ValueError("O CSV não contém registros.")
    return headers, rows, skipped


def mapping_suggestions(headers):
    table = {re.sub(r"\W+", "_", norm(h)): h for h in headers}
    return {
        k: next((table[a] for a in aliases if a in table), None) for k, aliases in ALIASES.items()
    }


def profile(headers, rows):
    return [
        {
            "name": h,
            "populated": sum(bool(r[h]) for r in rows),
            "distinct_nonempty": len({r[h] for r in rows if r[h]}),
        }
        for h in headers
    ]
