#!/usr/bin/env python3
"""Amostra determinística e auditável de empresas ativas de Campina Grande.
Requer Python 3.10+, duckdb, pandas, pyarrow. Uso: python extrair_noria_cnpj.py --output output
A fonte é fixada em um commit, não na versão mutável main.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import urllib.request
from collections import Counter
from pathlib import Path
import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO = "transformai/cnpj"
REV = "5f53d856903c1b2b971e347ec963254f1cbd154f"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/{REV}"
VERSION = "2026-11"
MUNICIPIO_IBGE = "2504009"
UF = "PB"
SEED = "noria-cnpj-cg-2026-11-v1"
FILES = {
    "pb.parquet": "data/2026-11/estabelecimentos/uf=PB/data_0.parquet",
    "cnaes.json": "servir/2026-11/cnaes.json",
    "procedencia.json": "servir/2026-11/procedencia.json",
}
PB_SHA = "3901cef12cd04f1c4c9914b70176909ccc4e97d8383dbf62f670191cb878b551"
# Rótulos resumidos da estrutura oficial CNAE/CONCLA, divisão -> seção.
SECTIONS = [
    ("A",1,3,"Agropecuária, florestas e pesca"),("B",5,9,"Indústrias extrativas"),
    ("C",10,33,"Indústrias de transformação"),("D",35,35,"Eletricidade e gás"),
    ("E",36,39,"Água, saneamento e resíduos"),("F",41,43,"Construção"),
    ("G",45,47,"Comércio e reparação de veículos"),("H",49,53,"Transporte, armazenagem e correio"),
    ("I",55,56,"Alojamento e alimentação"),("J",58,63,"Informação e comunicação"),
    ("K",64,66,"Finanças e seguros"),("L",68,68,"Atividades imobiliárias"),
    ("M",69,75,"Atividades profissionais, científicas e técnicas"),
    ("N",77,82,"Atividades administrativas e serviços complementares"),
    ("O",84,84,"Administração pública"),("P",85,85,"Educação"),
    ("Q",86,88,"Saúde e serviços sociais"),("R",90,93,"Artes, cultura, esporte e recreação"),
    ("S",94,96,"Outros serviços"),("T",97,97,"Serviços domésticos"),
    ("U",99,99,"Organismos internacionais"),
]
SECT = {f"{d:02}": (s, name) for s, lo, hi, name in SECTIONS for d in range(lo, hi + 1)}

def digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def download(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for fname, rel in FILES.items():
        p=cache/fname
        if not p.exists():
            tmp=p.with_suffix(p.suffix+".part")
            req=urllib.request.Request(f"{BASE}/{rel}",headers={"User-Agent":"NoriaCNPJ/1.0"})
            with urllib.request.urlopen(req,timeout=180) as r, open(tmp,"wb") as out:
                shutil.copyfileobj(r,out)
            tmp.replace(p)
    assert digest(cache/"pb.parquet")==PB_SHA,"Hash incorreto da partição PB"
    return {f:{"url":f"{BASE}/{rel}","sha256":digest(cache/f),"bytes":(cache/f).stat().st_size} for f,rel in FILES.items()}

def valid_cnpj(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}",value) or len(set(value))==1: return False
    def dv(part):
        total=sum((ord(c)-48)*(2+i%8) for i,c in enumerate(reversed(part)))
        rem=total%11
        return str(0 if rem<2 else 11-rem)
    return value[12:]==dv(value[:12])+dv(value[:13])

def tidy(value):
    if pd.isna(value): return None
    value=" ".join(str(value).split())
    return value or None

def csv_safe_name(value):
    # Mantém igualdade CSV/Parquet e neutraliza fórmulas se o CSV for aberto em planilha.
    if value and value[0] in "=+-@": return "'"+value
    return value

def allocate(counts, target):
    """Garante 1 por CNAE quando possível; distribui resto proporcionalmente
    à capacidade residual, com maiores restos e desempate por código.
    """
    counts=counts.astype(int).sort_index()
    if target>=int(counts.sum()): return counts.to_dict()
    if target<len(counts): raise ValueError("Limite menor que o número de CNAEs; não preservaria cobertura.")
    remaining=target-len(counts)
    cap=counts-1
    denom=int(cap.sum())
    alloc={k:1+(remaining*int(v))//denom for k,v in cap.items()}
    residual=target-sum(alloc.values())
    ranking=sorted(cap.index,key=lambda k:(-(remaining*int(cap[k])%denom),k))
    for k in ranking:
        if residual==0: break
        if alloc[k]<int(counts[k]): alloc[k]+=1; residual-=1
    assert residual==0 and sum(alloc.values())==target
    return alloc

def count_dict(series):
    return {str(k):int(v) for k,v in series.value_counts(dropna=False).items()}

def run(cache, out, limit=5000):
    out.mkdir(parents=True,exist_ok=True)
    files=download(cache)
    source=json.loads((cache/"procedencia.json").read_text())
    assert source["versao"]==VERSION and source["amostra"] is False
    cnae_entries=json.loads((cache/"cnaes.json").read_text())
    cnae={v["codigo"]:v["descricao"] for v in cnae_entries}
    assert len(cnae)==len(cnae_entries)
    con=duckdb.connect()
    path=str(cache/"pb.parquet")
    total_pb=con.execute("SELECT count(*) FROM read_parquet(?)",[path]).fetchone()[0]
    city=con.execute("SELECT * FROM read_parquet(?) WHERE municipio_ibge=?",[path,MUNICIPIO_IBGE]).df()
    active=city[city.situacao.eq("ativa")].copy()
    business=active[active.natureza_juridica.str.startswith("2",na=False)].copy()
    assert set(business.fonte_versao)=={VERSION}
    for col in ["razao_social","nome_fantasia"]:
        business[col]=business[col].map(tidy)
    val=business.cnpj.map(valid_cnpj)&business.cnpj.str[:8].eq(business.cnpj_basico)&business.razao_social.notna()&business.cnae_principal.isin(cnae)&business.cnae_principal.str[:2].isin(SECT)&business.matriz_filial.isin(["matriz","filial"])
    valid=business[val].copy()
    # Primeira preferência: matriz local; segunda: menor identificador do estabelecimento.
    valid["priority"]=valid.matriz_filial.map({"matriz":0,"filial":1})
    valid=valid.sort_values(["cnpj_basico","priority","cnpj"],kind="stable")
    uni=valid.drop_duplicates("cnpj_basico",keep="first").copy()
    uni["cnae_secao"]=uni.cnae_principal.str[:2].map(lambda x:SECT[x][0])
    uni["cnae_secao_descricao"]=uni.cnae_principal.str[:2].map(lambda x:SECT[x][1])
    uni["cnae_principal_descricao"]=uni.cnae_principal.map(cnae)
    uni["cnae_divisao"]=uni.cnae_principal.str[:2]
    weights=allocate(uni.cnae_principal.value_counts(),min(limit,len(uni)))
    uni["sample_key"]=uni.cnpj.map(lambda c:hashlib.sha256(f"{SEED}|{c}".encode()).hexdigest())
    ranked=uni.sort_values(["cnae_principal","sample_key","cnpj"])
    ranked["sample_rank"]=ranked.groupby("cnae_principal").cumcount()+1
    sample=ranked[ranked.sample_rank.le(ranked.cnae_principal.map(weights))].copy()
    sample=sample.sort_values(["cnae_principal","cnpj"],kind="stable").reset_index(drop=True)
    names_before=sample[["razao_social","nome_fantasia"]].copy()
    for col in names_before:
        sample[col]=sample[col].map(csv_safe_name)
    escaped=sum(1 for col in names_before for v in names_before[col] if v and v[0] in "=+-@")
    unknown_secondary=Counter()
    def secondary(array):
        values=[]
        for raw in array if array is not None else []:
            code=str(raw).strip()
            if not code: continue
            if code not in cnae:
                unknown_secondary[code]+=1
                continue
            if code not in values: values.append(code)
        return values
    sample["cnae_secundarios"]=sample.cnae_secundarios.map(secondary)
    sample["cnae_secundarios_descricao"]=sample.cnae_secundarios.map(lambda a:[cnae[x] for x in a])
    # JSON em ambos os formatos para preservar listas sem ambiguidade.
    for col in ["cnae_secundarios","cnae_secundarios_descricao"]:
        sample[col]=sample[col].map(lambda a:json.dumps(a,ensure_ascii=False,separators=(",",":")))
    sample["municipio"]="Campina Grande";sample["uf"]=UF
    # Não criar lead score, contatos ou intenção de compra sem evidências.
    columns=["cnpj","cnpj_basico","razao_social","nome_fantasia","matriz_filial",
             "situacao","data_situacao","inicio_atividade","municipio_ibge","municipio","uf",
             "cnae_principal","cnae_principal_descricao","cnae_divisao","cnae_secao","cnae_secao_descricao",
             "cnae_secundarios","cnae_secundarios_descricao","porte","natureza_juridica","capital_social",
             "fonte_versao","fonte_arquivo"]
    sample=sample[columns]
    for col in ["data_situacao","inicio_atividade"]:
        sample[col]=pd.to_datetime(sample[col],errors="coerce").dt.date
    sample["capital_social"]=pd.to_numeric(sample.capital_social,errors="coerce")
    assert sample.capital_social.ge(0).all()
    assert sample.cnpj.is_unique and sample.cnpj_basico.is_unique and sample.cnpj.map(valid_cnpj).all()
    assert sample.cnae_principal.isin(cnae).all() and set(sample.cnae_principal)==set(uni.cnae_principal)
    assert sample.cnae_secao.notna().all()
    assert set(sample.situacao)=={"ativa"} and set(sample.uf)=={UF} and set(sample.municipio_ibge)=={MUNICIPIO_IBGE}
    assert sample.natureza_juridica.str.startswith("2").all() and len(sample)==min(limit,len(uni))
    assert sample.razao_social.notna().all()
    assert sample.inicio_atividade.notna().all() and sample.data_situacao.notna().all()
    assert all(d <= pd.Timestamp("2026-11-30").date() for d in sample.inicio_atividade)
    strings=[c for c in columns if c not in ["capital_social","inicio_atividade","data_situacao"]]
    schema=pa.schema([(c,pa.string() if c in strings else pa.float64() if c=="capital_social" else pa.date32()) for c in columns])
    csv_path=out/"noria_empresas_campina_grande.csv"
    parquet_path=out/"noria_empresas_campina_grande.parquet"
    sample.to_csv(csv_path,index=False,encoding="utf-8-sig",quoting=csv.QUOTE_ALL,float_format="%.2f")
    pq.write_table(pa.Table.from_pandas(sample,schema=schema,preserve_index=False),parquet_path,compression="zstd")
    # Read-back, comparação exata dos tipos relevantes e conteúdo.
    p=pq.read_table(parquet_path).to_pandas()
    q=pd.read_csv(csv_path,dtype=str,keep_default_na=False,encoding="utf-8-sig")
    assert list(q.columns)==columns==list(p.columns)
    assert len(q)==len(p)==len(sample)
    for c in strings:
        assert q[c].tolist()==p[c].fillna("").tolist(),c
    for c in ["inicio_atividade","data_situacao"]:
        assert q[c].tolist()==p[c].astype(str).tolist(),c
    assert (pd.to_numeric(q.capital_social).sub(p.capital_social).abs()<0.00500001).all()
    stats_cnae=pd.DataFrame({"universo_empresas":uni.cnae_principal.value_counts(),
                             "amostra_empresas":sample.cnae_principal.value_counts()}).fillna(0).astype(int)
    stats_cnae.index.name="cnae_principal"
    stats_cnae=stats_cnae.reset_index()
    stats_cnae["descricao"]=stats_cnae.cnae_principal.map(cnae)
    stats_cnae["secao"]=stats_cnae.cnae_principal.str[:2].map(lambda x:SECT[x][0])
    stats_cnae["secao_descricao"]=stats_cnae.cnae_principal.str[:2].map(lambda x:SECT[x][1])
    stats_cnae["pct_universo"]=(100*stats_cnae.universo_empresas/len(uni)).round(4)
    stats_cnae["pct_amostra"]=(100*stats_cnae.amostra_empresas/len(sample)).round(4)
    stats_cnae=stats_cnae.sort_values(["universo_empresas","cnae_principal"],ascending=[False,True])
    stats_cnae.to_csv(out/"noria_distribuicao_cnae.csv",index=False,encoding="utf-8-sig",quoting=csv.QUOTE_ALL)
    section=stats_cnae.groupby(["secao","secao_descricao"],as_index=False)[["universo_empresas","amostra_empresas"]].sum().sort_values("universo_empresas",ascending=False)
    summary={
        "versao":VERSION,"municipio_ibge":MUNICIPIO_IBGE,"uf":UF,"particao_pb_registros":int(total_pb),
        "municipio_todas_situacoes":len(city),"municipio_situacoes":count_dict(city.situacao),
        "ativos_estabelecimentos":len(active),"ativos_raizes":int(active.cnpj_basico.nunique()),
        "ativos_cnae_principal":int(active.cnae_principal.nunique()),
        "ativos_natureza_grupo":count_dict(active.natureza_juridica.str[:1]),
        "estabelecimentos_empresariais_ativos":len(business),
        "excluidos_nao_empresariais":len(active)-len(business),
        "excluidos_validacao":len(business)-len(valid),
        "excluidos_raizes_repetidas":len(valid)-len(uni),
        "universo_empresas":len(uni),"universo_cnae_principal":int(uni.cnae_principal.nunique()),
        "universo_secoes":int(uni.cnae_secao.nunique()),"amostra_empresas":len(sample),
        "amostra_cnae_principal":int(sample.cnae_principal.nunique()),"amostra_secoes":int(sample.cnae_secao.nunique()),
        "cobertura_cnae_pct":100*sample.cnae_principal.nunique()/uni.cnae_principal.nunique(),
        "fracao_amostral_pct":100*len(sample)/len(uni),
        "duplicatas_cnpj":int(sample.cnpj.duplicated().sum()),"duplicatas_raiz":int(sample.cnpj_basico.duplicated().sum()),
        "cnpj_invalidos":int((~sample.cnpj.map(valid_cnpj)).sum()),"cnae_principal_desconhecidos":int((~sample.cnae_principal.isin(cnae)).sum()),
        "cnae_secundarios_desconhecidos_removidos":dict(unknown_secondary),"nomes_neutralizados_csv":escaped,
        "nulos":{k:int(v) for k,v in sample.isna().sum().items()},
        "amostra_porte":count_dict(sample.porte),"universo_porte":count_dict(uni.porte),
        "amostra_matriz_filial":count_dict(sample.matriz_filial),"universo_matriz_filial":count_dict(uni.matriz_filial),
        "amostra_natureza_juridica":count_dict(sample.natureza_juridica),
        "amostra_inicios_por_ano":{str(k):int(v) for k,v in pd.to_datetime(sample.inicio_atividade).dt.year.value_counts().sort_index().items()},
        "universo_inicios_por_ano":{str(k):int(v) for k,v in pd.to_datetime(uni.inicio_atividade).dt.year.value_counts().sort_index().items()},
        "amostra_inicio_min":str(sample.inicio_atividade.min()),"amostra_inicio_max":str(sample.inicio_atividade.max()),
        "capital_social_mediana":float(sample.capital_social.median()),
        "capital_social_q1":float(sample.capital_social.quantile(.25)),"capital_social_q3":float(sample.capital_social.quantile(.75)),
        "secoes":section.to_dict("records"),"top_cnaes":stats_cnae.head(15).to_dict("records"),
        "verificacao_csv_parquet":"OK","seed":SEED
    }
    (out/"noria_qualidade_eda.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    manifest={"dataset_publicador":REPO,"revision":REV,"licenca_publicador":"CC BY 4.0",
              "atribuicao":"Transformaí, a partir dos dados abertos do CNPJ da Receita Federal",
              "particao_tipo":"integral por UF, não amostra","entradas":files,
              "procedencia_declarada_pelo_publicador":source,
              "saida":{p.name:{"sha256":digest(p),"bytes":p.stat().st_size} for p in [csv_path,parquet_path,out/"noria_distribuicao_cnae.csv",out/"noria_qualidade_eda.json"]},
              "versoes": {"duckdb":duckdb.__version__,"pandas":pd.__version__,"pyarrow":pa.__version__}}
    (out/"noria_manifesto_proveniencia.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k not in ["top_cnaes","secoes","amostra_inicios_por_ano","universo_inicios_por_ano","nulos"]},ensure_ascii=False,indent=2))
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache",type=Path,default=Path("work"))
    parser.add_argument("--output",type=Path,default=Path("output"))
    parser.add_argument("--limit",type=int,default=5000)
    args=parser.parse_args()
    if not 1<=args.limit<=5000: parser.error("limite de 1 a 5000")
    run(args.cache,args.output,args.limit)
