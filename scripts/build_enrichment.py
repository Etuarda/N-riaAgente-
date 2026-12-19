"""Reconstruct the reviewed, real pilot. No crawler or simulated values."""

import csv, json, pathlib, collections

BASE = pathlib.Path(__file__).resolve().parents[1] / "data"
companies = {
    r["cnpj"]: r for r in csv.DictReader((BASE / "companies.csv").open(encoding="utf-8-sig"))
}
registry = json.loads((BASE / "sample_registry_sources.json").read_text())
# Statuses separate exact identity from candidate digital presence.
# Published pages were inspected 2026-12-19; observations are paraphrases.
digital = {
    "18517238000154": (
        "candidate_brand",
        "https://saborsertanejo.com/",
        "Catálogo, menu de contato e formulário exibidos; marca e cidade coincidentes, CNPJ não exibido na página.",
        "formulario_visivel",
        None,
        None,
    ),
    "07575881000118": (
        "corroborated_address",
        "https://simengenharia.com.br/nossos-servicos/",
        "Site de serviços, contato e área do cliente; unidade em Campina Grande corroborada pelo endereço em fonte cadastral e perfil institucional.",
        "area_cliente",
        None,
        None,
    ),
    "56160175000110": (
        "corroborated_address",
        "https://www.jrcaseminovos.com.br/contato",
        "Página da rede lista unidade local na Rua Antenor Navarro, 1004, consistente com o cadastro; link de WhatsApp comercial na página.",
        "contato",
        True,
        None,
    ),
    "00343915000361": (
        "candidate_brand",
        "https://www.transbirday.com.br/unidades",
        "Site lista unidade em Campina Grande, área do cliente e links sociais; múltiplos CNPJs de grupo, confirmar vínculo da filial.",
        "area_cliente",
        None,
        True,
    ),
    "38163054000140": (
        "verified_cnpj",
        "https://beetellergroup.com/termos-e-condicoes/brt",
        "Termos identificam razão social e CNPJ 38.163.054/0001-40, além da plataforma; não aferimos conversão.",
        "termos",
        None,
        None,
    ),
    "08584526000178": (
        "verified_cnpj",
        "https://redeglobo.globo.com/tvparaiba/noticia/regulamento-do-concurso-cultural-sao-joao-na-casa-do-povo-2023.ghtml",
        "Página institucional identifica razão social e CNPJ; seção comercial da emissora acessível em página própria.",
        "institucional",
        None,
        None,
    ),
    "15334650000140": (
        "verified_cnpj",
        "https://www.simcontabil.com/",
        "Rodapé institucional informa o CNPJ, contato e perfil Instagram da empresa.",
        "contato",
        None,
        True,
    ),
    "04199933000100": (
        "corroborated_address",
        "https://colegiomotiva.com.br/",
        "Site inclui unidade Jardim Ambiental em Rua Luiza Bezerra Motta, 589, endereço compatível com cadastro consultado.",
        "contato",
        None,
        None,
    ),
    "59201821000139": (
        "candidate_brand",
        "https://faculdadereboucas.com.br/institucional/",
        "Página institucional da Faculdade Rebouças de Campina Grande; mesma marca, vínculo com CNPJ específico requer revisão.",
        "institucional",
        None,
        None,
    ),
    "06699817000186": (
        "candidate_brand",
        "https://clinicavitta.com.br/",
        "Site apresenta unidade de Campina Grande e chamada de agendamento; CNPJ específico ainda não confirmado.",
        "agendamento_visivel",
        None,
        None,
    ),
    "27984225000186": (
        "candidate_brand",
        "https://sorrifacil.com.br/clinicas/campina-grande-especialidades/",
        "Página de unidade da rede em Campina Grande; vínculo jurídico desta unidade com o CNPJ específico não confirmado.",
        "institucional",
        None,
        None,
    ),
}
# Prefer non-litigation registry sources; CNPJ matched in title/URL/snippet.
out = []
for x in registry:
    c = companies[x["cnpj"]]
    ss = [
        s
        for s in x["register_sources"]
        if "jusbrasil" not in s["url"] and "comunidadepiox" not in s["url"]
    ]
    if not ss:
        ss = x["register_sources"]
    # CBN has exact listed affiliate in search; retain source but not assert independent official verification.
    status, url, obs, feature, whats, ig = digital.get(
        c["cnpj"],
        (
            "not_confirmed",
            None,
            "Pesquisa pública executada; nenhum site vinculado com segurança nesta amostra.",
            None,
            None,
            None,
        ),
    )
    confirmed = status in ("verified_cnpj", "corroborated_address")
    out.append(
        dict(
            cnpj=c["cnpj"],
            nome_fantasia=c["nome_fantasia"],
            razao_social=c["razao_social"],
            cnae_principal=c["cnae_principal"],
            cnae_secao=c["cnae_secao"],
            municipio=c["municipio"],
            collected_on="2026-12-19",
            registry_status="reference_found" if ss else "unconfirmed",
            registry_url=ss[0]["url"] if ss else None,
            registry_sources=[{k: s[k] for k in ("url", "title")} for s in ss],
            website_status=status,
            website_url=url if confirmed else None,
            candidate_website_url=url if status == "candidate_brand" else None,
            site_feature=feature if confirmed else None,
            candidate_site_feature=feature if status == "candidate_brand" else None,
            website_evidence=obs,
            whatsapp_business=whats if confirmed else None,
            instagram_business=ig if confirmed else None,
            google_business=None,
            public_reviews=None,
            conversion_path_verified=None,
            pain_verified=None,
            priority_declared=None,
            budget_confirmed=None,
            score=None,
            review_required=True,
        )
    )
assert len(out) == 50 and len({r["cnpj"] for r in out}) == 50
(BASE / "enrichment.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
with (BASE / "enrichment.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=out[0].keys())
    w.writeheader()
    for r in out:
        w.writerow(
            {
                **r,
                "registry_sources": json.dumps(r["registry_sources"], ensure_ascii=False),
            }
        )
summary = {
    "sample_size": len(out),
    "selection": "Amostra intencional de 50 estabelecimentos com razão LTDA e nome de fantasia, diferentes setores; não representativa.",
    "registry_reference_found": sum(r["registry_status"] == "reference_found" for r in out),
    "website_status_counts": dict(collections.Counter(r["website_status"] for r in out)),
    "sections": dict(collections.Counter(r["cnae_secao"] for r in out)),
    "date": "2026-12-19",
    "limitations": [
        "Busca pública e páginas indexadas, não verificação de titularidade em domínio ou RFB ao vivo.",
        "Campos desconhecidos = null; não ausência de presença digital.",
        "Nenhum score, dor, intenção de compra, conversão ou orçamento foi observado.",
        "Apenas evidência comercial pública, sem telefone ou contato pessoal.",
    ],
}
(BASE / "enrichment_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(json.dumps(summary, ensure_ascii=False))
