# NÓRIA Intelligence — Base CNPJ de Campina Grande/PB

**Extração:** 19/12/2026. **Competência da fonte:** novembro de 2026. **Versão:** 1.0.0.

## 1. Resultado executivo

- 5.000 empresas distintas (uma raiz de CNPJ por empresa) em Campina Grande/PB.
- 788 subclasses CNAE principais e 20 seções econômicas; 100% de cobertura dos CNAEs principais do universo empresarial elegível após deduplicação.
- Universo elegível: 45.450 empresas; amostra de 11,00% desse universo.
- Zero CNPJs ou raízes duplicados, zero CNPJs com dígito verificador inválido e zero CNAEs principais fora do catálogo.
- 23 colunas; arquivos CSV e Parquet lidos de volta e comparados campo a campo.
- Os dados são cadastrais reais da distribuição indicada, e não dados sintéticos. A presença no cadastro não comprova operação comercial atual, interesse na oferta ou existência de canal de contato.

## 2. Fonte, licença e cadeia de proveniência

| Elemento | Identificação |
|---|---|
| Fonte primária declarada | Receita Federal — Dados Abertos do CNPJ, competência 2026-11 |
| Distribuidor intermediário | Transformaí, dataset público não oficial |
| Dataset | https://huggingface.co/datasets/transformai/cnpj |
| Revisão fixa | https://huggingface.co/datasets/transformai/cnpj/tree/5f53d856903c1b2b971e347ec963254f1cbd154f |
| Partição integral | https://huggingface.co/datasets/transformai/cnpj/resolve/5f53d856903c1b2b971e347ec963254f1cbd154f/data/2026-11/estabelecimentos/uf=PB/data_0.parquet |
| SHA-256 da partição | 3901cef12cd04f1c4c9914b70176909ccc4e97d8383dbf62f670191cb878b551 |
| Catálogo CNAE | https://huggingface.co/datasets/transformai/cnpj/resolve/5f53d856903c1b2b971e347ec963254f1cbd154f/servir/2026-11/cnaes.json |
| Proveniência declarada | https://huggingface.co/datasets/transformai/cnpj/resolve/5f53d856903c1b2b971e347ec963254f1cbd154f/servir/2026-11/procedencia.json |
| Município IBGE | https://www.ibge.gov.br/cidades-e-estados/pb/campina-grande.html — 2504009 |
| Estrutura CNAE | https://cnae.ibge.gov.br/?view=estrutura |
| Validação DV | https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/documentos-tecnicos/cnpj/manual-dv-cnpj.pdf |
| Portal da Receita | https://arquivos.receitafederal.gov.br/ |

**Atribuição:** Transformaí, a partir dos dados abertos do CNPJ da Receita Federal. O publicador informa CC BY 4.0 sobre tratamento e organização. Esta extração não é uma certificação oficial. O hash da partição baixada corresponde ao metadado LFS do repositório. O manifesto inclui os hashes dos arquivos de entrada e saída e, separadamente, a proveniência declarada de todos os ZIPs da Receita. Os ZIPs nacionais originais não foram baixados nem recalculados. Uma tentativa de conferência independente de três CNPJs por BrasilAPI recebeu HTTP 403; não foi possível confirmar os cadastros individualmente por uma segunda API.

## 3. Metodologia e funil de dados

| Etapa | Registros |
|---|---:|
| Partição PB inteira, todas as situações | 953.132 |
| Município IBGE 2504009, todas as situações | 130.355 |
| Estabelecimentos ativos | 49.475 |
| Entidades empresariais (natureza jurídica iniciada em 2) | 47.173 |
| Registros excluídos pela validação cadastral | 0 |
| Estabelecimentos adicionais removidos pela raiz | 1.723 |
| Empresas distintas no universo elegível | 45.450 |
| Amostra final | 5.000 |

**Unidade de análise.** Uma empresa por raiz de CNPJ (8 primeiros caracteres), não uma linha por filial. Preferência pela matriz ativa no município; quando não presente, pelo estabelecimento ativo local com menor identificador completo. Esse CNAE representa o estabelecimento escolhido, não necessariamente todas as atividades da pessoa jurídica. Raízes com matriz fora da cidade continuam elegíveis se houver estabelecimento ativo local. Excluímos 2.302 estabelecimentos de naturezas não empresariais (associações, órgãos públicos, etc.) para alinhar a base à captação de clientes empresariais, sem selecionar apenas um nicho. A natureza jurídica não assegura a semântica do CNAE: algumas combinações raras, como CNAE de administração pública, foram preservadas como constam do cadastro e devem ser investigadas antes da abordagem.

**Limpeza e validação.** CNPJ como texto, normalização de espaços em nomes, preservação de nulos sem imputação, conferência de formato e dígitos verificadores pelo módulo 11 (incluindo alfanumérico), consistência entre raiz e CNPJ completo, identificação dos CNAEs por junção com catálogo (1.359 códigos), remoção de repetições nos CNAEs secundários e mapeamento da divisão para seção econômica. Um nome com prefixo interpretável como fórmula foi neutralizado com apóstrofo nos dois formatos. Nenhum CNAE secundário fora do catálogo foi encontrado na amostra. Não adicionamos dados de contato, sites, scores, faturamento ou leads inventados.

**Amostragem.** Estratificação por CNAE principal: reserva de uma empresa por cada um dos 788 CNAEs presentes no universo deduplicado; 4.212 vagas remanescentes distribuídas proporcionalmente à capacidade residual de cada estrato, com maiores restos e desempate por código. Dentro de cada estrato, ordenação do SHA-256 de `noria-cnpj-cg-2026-11-v1|cnpj` e seleção das primeiras vagas alocadas. Resultado reproduzível com o mesmo snapshot e seed. Todos os CNAEs observados são representados, mas categorias raras são sobrerrepresentadas: para estimativas municipais use a coluna universo_empresas na distribuição CNAE, não a frequência bruta da amostra.

## 4. Análise exploratória

### Por seção econômica (universo elegível x amostra)

| Seção | Segmento (rótulo resumido) | Universo | % universo | Amostra |
|---|---|---:|---:|---:|
| G | Comércio e reparação de veículos | 13.478 | 29,65% | 1.439 |
| H | Transporte, armazenagem e correio | 4.244 | 9,34% | 436 |
| C | Indústrias de transformação | 3.897 | 8,57% | 564 |
| I | Alojamento e alimentação | 3.418 | 7,52% | 337 |
| S | Outros serviços | 3.300 | 7,26% | 336 |
| M | Atividades profissionais, científicas e técnicas | 3.270 | 7,19% | 341 |
| F | Construção | 2.989 | 6,58% | 315 |
| N | Atividades administrativas e serviços complementares | 2.780 | 6,12% | 306 |
| Q | Saúde e serviços sociais | 2.337 | 5,14% | 254 |
| P | Educação | 2.165 | 4,76% | 222 |
| J | Informação e comunicação | 1.424 | 3,13% | 165 |
| R | Artes, cultura, esporte e recreação | 600 | 1,32% | 75 |
| K | Finanças e seguros | 579 | 1,27% | 74 |
| L | Atividades imobiliárias | 462 | 1,02% | 49 |
| T | Serviços domésticos | 298 | 0,66% | 29 |
| E | Água, saneamento e resíduos | 94 | 0,21% | 20 |
| A | Agropecuária, florestas e pesca | 76 | 0,17% | 22 |
| B | Indústrias extrativas | 22 | 0,05% | 9 |
| D | Eletricidade e gás | 16 | 0,04% | 6 |
| O | Administração pública | 1 | 0,00% | 1 |

Comércio e reparação de veículos é a maior seção: 13.478 empresas elegíveis (29,65% do universo). Existem 20 das 21 seções da classificação no universo recortado; U não aparece no recorte.

### CNAEs principais mais frequentes no universo

| CNAE | Atividade | Universo | Amostra |
|---|---|---:|---:|
| 4781400 | Comércio varejista de artigos do vestuário e acessórios | 1.841 | 175 |
| 9602501 | Cabeleireiros, manicure e pedicure | 1.747 | 166 |
| 7319002 | Promoção de vendas | 1.299 | 123 |
| 4712100 | Comércio varejista de mercadorias em geral, com predominância de produtos alimentícios - minimercados, mercearias e armazéns | 1.089 | 104 |
| 5611203 | Lanchonetes, casas de chá, de sucos e similares | 1.015 | 97 |
| 5320201 | Serviços de malote não realizados pelo Correio Nacional | 984 | 94 |
| 5620104 | Fornecimento de alimentos preparados preponderantemente para consumo domiciliar | 817 | 78 |
| 8219999 | Preparação de documentos e serviços especializados de apoio administrativo não especificados anteriormente | 738 | 71 |
| 8630503 | Atividade médica ambulatorial restrita a consultas | 734 | 70 |
| 4120400 | Construção de edifícios | 725 | 69 |
| 8599699 | Outras atividades de ensino não especificadas anteriormente | 694 | 66 |
| 4930201 | Transporte rodoviário de carga, exceto produtos perigosos e mudanças, municipal. | 688 | 66 |
| 4923002 | Serviço de transporte de passageiros - locação de automóveis com motorista | 669 | 64 |
| 5611201 | Restaurantes e similares | 665 | 64 |
| 8599604 | Treinamento em desenvolvimento profissional e gerencial | 620 | 59 |

O CSV de distribuição cobre os 788 CNAEs. A tabela acima é só o recorte dos primeiros quinze.

### Porte e estabelecimento

| Categoria | Universo | Amostra |
|---|---:|---:|
| Microempresa | 41.532 | 4.455 |
| Empresa de pequeno porte | 1.844 | 247 |
| Demais | 2.074 | 298 |
| Matriz | 44.501 | 4.833 |
| Filial | 949 | 167 |

89,1% da amostra é de microempresas. O campo porte segue o cadastro; não equivale a receita, número de empregados ou disponibilidade financeira.

### Início de atividade — anos recentes

| Ano de início do estabelecimento | Universo | Amostra |
|---|---:|---:|
| 2020 | 2.202 | 227 |
| 2021 | 2.818 | 282 |
| 2022 | 3.181 | 329 |
| 2023 | 4.066 | 442 |
| 2024 | 4.270 | 467 |
| 2025 | 6.801 | 726 |
| 2026 | 8.180 | 852 |

Há 2.045 registros iniciados entre 2024 e novembro de 2026 na amostra. O ano de 2026 está incompleto. A idade da empresa não indica intenção de contratar. Capital social mediano na amostra: R$ 10.000,00; 1º quartil R$ 2.000,00; 3º quartil R$ 30.000,00. Capital social não é faturamento, lucro, orçamento nem poder de compra.

## 5. Qualidade e aceitação

| Métrica | Resultado |
|---|---:|
| Linhas finais | 5.000 |
| CNPJs completos distintos | 5.000 |
| Raízes distintas | 5.000 |
| CNPJs com DV inválido | 0 |
| CNAEs principais sem descrição | 0 |
| CNAEs secundários não reconhecidos | 0 |
| Registros fora de Campina Grande/PB ou não ativos | 0 |
| Nulos em nome fantasia | 3.424 (68,48%) |
| Nulos nas demais 22 colunas | 0 |
| Comparação pós-leitura CSV/Parquet | OK (capital social com tolerância de meio centavo) |
| Reexecução: CSV, Parquet, CSV CNAE e JSON EDA | Hash/conteúdo idêntico |

Ausência de nome fantasia é limitação real do cadastro, não erro a ser preenchido artificialmente. Use razão social como fallback de apresentação, sem modificar a informação original. Os campos de origem indicam a competência e o arquivo ZIP de estabelecimento declarado pelo publicador. A validação é estrutural e cadastral do snapshot, não certificação ao vivo.

## 6. Dicionário de dados

| Campo | Formato | Definição |
|---|---|---|
| cnpj | string (14) | Identificador completo do estabelecimento; preserve zeros iniciais |
| cnpj_basico | string (8) | Raiz da empresa, chave única desta amostra |
| razao_social | string | Denominação empresarial; fonte aplica máscara a sequências de CPF |
| nome_fantasia | string ou nulo | Nome fantasia cadastrado |
| matriz_filial | string | matriz ou filial |
| situacao | string | ativa nesta base |
| data_situacao | date | Data da situação cadastral |
| inicio_atividade | date | Início das atividades do estabelecimento |
| municipio_ibge | string (7) | 2504009, código IBGE |
| municipio | string | Campina Grande |
| uf | string (2) | PB, derivado da partição |
| cnae_principal | string (7) | Subclasse CNAE, sem pontuação |
| cnae_principal_descricao | string | Descrição do catálogo |
| cnae_divisao | string (2) | Dois primeiros dígitos do CNAE principal |
| cnae_secao | string (1) | Seção da CNAE |
| cnae_secao_descricao | string | Rótulo resumido da seção |
| cnae_secundarios | string JSON | Array de códigos de atividades secundárias, [] se vazio |
| cnae_secundarios_descricao | string JSON | Array de descrições na mesma ordem |
| porte | string | micro, pequeno_porte ou demais |
| natureza_juridica | string (4) | Código cadastral da natureza jurídica |
| capital_social | float64 | Capital social nominal informado em BRL; CSV em centavos |
| fonte_versao | string | 2026-11 |
| fonte_arquivo | string | ZIP da Receita associado à linha pelo publicador |

CSV: UTF-8 com BOM, separador vírgula, cabeçalho, aspas em todas as células. Nulo como campo vazio. Importar identificadores e códigos como texto, não abrir diretamente em planilha com conversão automática. Parquet: tipos físicos string, date32, float64, compressão Zstandard; preferível para ingestão analítica. Os dois campos multivalorados usam JSON textual nos dois formatos.

## 7. Arquivos e reprodutibilidade

- noria_empresas_campina_grande.csv — amostra comercial.
- noria_empresas_campina_grande.parquet — amostra equivalente com tipos explícitos.
- noria_distribuicao_cnae.csv — dimensão analítica de CNAEs, contagens do universo e da amostra, participações.
- noria_qualidade_eda.json — métricas, nulos, distribuição por ano, seção e porte.
- noria_manifesto_proveniencia.json — revisão, URL, hashes e versões dos pacotes.
- extrair_noria_cnpj.py — pipeline parametrizado e reexecutável.

Reprodução:

```bash
python -m pip install duckdb==2.0.1 pandas==2.2.3 pyarrow==26.0.1
python extrair_noria_cnpj.py --cache work --output output --limit 5000
```

As versões exatas instaladas, inclusive pandas, estão no manifesto. A consulta da partição exige internet para download inicial de aproximadamente 32 MB; a reexecução com cache validado funciona localmente. Em produção, automatizar a atualização mensal com versão e histórico, sem sobrescrever snapshots.

## 8. Aplicação no NÓRIA Intelligence

1. Ingerir Parquet no PostgreSQL usando CNPJ como chave de estabelecimento e raiz como chave de organização.
2. Implementar filtro de prospecção por CNAE, porte e antiguidade cadastral; manter provenance em cada registro.
3. Testar nichos como varejo, beleza, alimentação, saúde, imobiliário e serviços profissionais.
4. Enriquecer por pesquisa autorizada de presença digital e canais comerciais efetivamente públicos; salvar evidências e datas.
5. Aplicar diagnóstico e lead scoring apenas após coletar sinais; não inferir capacidade, intenção ou conversão pelo CNPJ.
6. Manter revisão humana, minimização de dados e registro de opt-out. Não fazer disparos massivos. Dados cadastrais públicos não significam autorização irrestrita de abordagem.

**Limitação principal:** não há contatos, URLs, interações comerciais nem rótulos de conversão nesta base. Ela é um catálogo inicial verificável de organizações, não uma lista de leads pré-qualificados nem conjunto de treinamento supervisionado em conversão.
