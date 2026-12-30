"""Browser end-to-end with synthetic CSV exclusively in temporary database."""

import os, tempfile, subprocess, time, sys, pathlib, urllib.request
from io import BytesIO
from zipfile import ZipFile
from playwright.sync_api import expect
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as scratch:
    env = {
        **os.environ,
        "NORIA_DB_PATH": str(pathlib.Path(scratch) / "e2e.sqlite3"),
        "NORIA_API_TOKEN": "",
        "NORIA_WORKSPACE_TOKENS_JSON": "",
        "NORIA_PUBLIC": "0",
        "NORIA_LLM_ENABLED": "0",
        "NORIA_SEED_REFERENCE": "1",
        "NORIA_KNOWLEDGE_MODE": "lab",
        "DATABASE_URL": "",
    }
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8765",
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("API failed to start")
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.getenv("CHROMIUM_EXECUTABLE"),
                headless=True,
                args=["--no-sandbox"],
            )
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            errors = []
            page.on(
                "pageerror",
                lambda e: (errors.append(str(e)), print("Browser error:", str(e), flush=True)),
            )
            page.goto("http://127.0.0.1:8765/", wait_until="networkidle")
            page.get_by_role("heading", name="Explore suas oportunidades.").wait_for()
            assert page.get_by_text("5.000", exact=True).count() >= 1

            # The guide uses an allowlisted UI action, never a mutation or external send.
            def guide(command):
                page.get_by_role("button", name="Abrir agente interativo", exact=True).click()
                page.get_by_label("Pergunta ao agente interativo").fill(command)
                page.get_by_role("button", name="Enviar pergunta ao agente interativo").click()
                page.get_by_role("button", name="Continuar", exact=True).click()

            guide("abrir CRM")
            page.get_by_role("heading", name="CRM de relacionamento").wait_for()
            guide("importar conversa do WhatsApp")
            page.get_by_role("button", name="Voltar à conversa", exact=True).wait_for()
            page.get_by_role("button", name="Voltar à conversa", exact=True).click()
            guide("diagnóstico para um arquiteto")
            page.get_by_role("button", name="Usar pergunta", exact=True).click()
            expect(page.get_by_label("Mensagem ao assistente")).to_have_value(
                "diagnóstico para um arquiteto"
            )
            guide("visão geral")
            page.get_by_role("heading", name="Explore suas oportunidades.").wait_for()
            page.screenshot(path=str(ROOT / "docs" / "dashboard-preview.png"), full_page=True)
            page.get_by_role("button", name="Importar CSV", exact=True).click()
            page.get_by_label("Arquivo CSV").set_input_files(
                {
                    "name": "e2e-fixture.csv",
                    "mimeType": "text/csv",
                    "buffer": b"empresa;segmento;cidade;whatsapp;instagram;observacao_comercial;fonte_evidencia\nACME TEST FIXTURE;Servicos;Recife;(83) 90000-0000;@fixture_only;Atendimento por WhatsApp;Fonte fixture\nBETA TEST FIXTURE;Comercio;Campina Grande;;;;",
                }
            )
            page.get_by_text("2 registros · 7 colunas", exact=False).wait_for()
            page.get_by_role("button", name="Importar base", exact=True).click()
            page.get_by_role("heading", name="Explore suas oportunidades.").wait_for()
            page.get_by_role("button", name="Registros", exact=True).click()
            # Procedural memory: demonstrate trusted DOM controls, reload, then replay
            # a search with a new parameter. Only action IDs are stored.
            page.get_by_role("button", name="Tarefas aprendidas", exact=True).click()
            page.get_by_role("button", name="Ensinar nova tarefa").click()
            page.get_by_role("button", name="CRM", exact=True).click()
            page.get_by_role("button", name="Registros", exact=True).click()
            page.get_by_placeholder("Buscar registros, CNAE, cidade...").fill("ACME")
            page.get_by_role("button", name="Aplicar filtro").click()
            page.get_by_role("button", name="Parar e revisar").click()
            page.get_by_label("Nome da tarefa").fill("Rotina E2E")
            page.get_by_role("button", name="Salvar na memória").click()
            page.get_by_text("Tarefa gravada na memória privada: Rotina E2E").wait_for()
            fixture_id = page.get_by_label("Selecionar base ativa").input_value()
            page.reload(wait_until="networkidle")
            page.get_by_label("Selecionar base ativa").select_option(fixture_id)
            page.get_by_role("button", name="Tarefas aprendidas", exact=True).click()
            page.get_by_role("button", name="Executar", exact=True).click()
            page.get_by_label("Termo desta execução").fill("BETA")
            page.get_by_role("button", name="Continuar", exact=True).click()
            page.get_by_text("Execução concluída: 3/3 etapas verificadas.").wait_for()
            page.get_by_text("BETA TEST FIXTURE", exact=True).wait_for()
            page.get_by_role("button", name="Fechar", exact=True).click()
            page.get_by_placeholder("Buscar registros, CNAE, cidade...").fill("ACME")
            page.get_by_text("ACME TEST FIXTURE", exact=True).wait_for()
            page.get_by_role("button", name="Analisar ACME TEST FIXTURE").click()
            page.get_by_role("heading", name="ACME TEST FIXTURE").wait_for()
            # R64–R69: adaptive discovery starts with an unknown inventory and remains local.
            page.get_by_label("Objetivo da empresa", exact=True).fill("Organizar atendimento")
            page.get_by_label("Principal área a investigar").select_option("conversion")
            page.get_by_role("button", name="Salvar diagnóstico e próxima pergunta").click()
            page.get_by_role("heading", name="Próxima pergunta SPIN").wait_for()
            expect(
                page.get_by_role("heading", name="Próxima pergunta SPIN").locator(
                    "xpath=following-sibling::p[1]"
                )
            ).to_have_text("Como a equipe acompanha solicitações até a decisão do cliente?")
            # R22–R25: SDR fixture. Intercept both external destinations; never send or open a real account.
            links = []

            def intercept(route):
                links.append(route.request.url)
                route.fulfill(status=200, body="Synthetic intercepted channel")

            page.context.route("https://wa.me/**", intercept)
            page.context.route("https://www.instagram.com/**", intercept)
            page.get_by_label("WhatsApp comercial", exact=True).wait_for()
            assert (
                page.get_by_label("WhatsApp comercial", exact=True).input_value()
                == "(83) 90000-0000"
            )
            page.get_by_role("button", name="Preparar abordagem SDR").click()
            page.get_by_label("Mensagem SDR").wait_for()
            assert not page.get_by_role("button", name="Abrir WhatsApp com mensagem").is_enabled()
            page.get_by_text("Contato autorizado no WhatsApp", exact=True).click()
            page.get_by_text("Contato autorizado no Instagram", exact=True).click()
            page.get_by_label("Origem da autorização").fill("Fixture: autorização simulada")
            page.get_by_role("button", name="Salvar contatos e evidências").click()
            page.get_by_text("Contatos e evidências salvos localmente.").wait_for()
            page.get_by_role("button", name="Preparar abordagem SDR").click()
            page.get_by_label("Mensagem SDR").wait_for()
            assert "WhatsApp" in page.get_by_label("Mensagem SDR").input_value()
            page.get_by_text(
                "Revisei a mensagem e confirmo o contato autorizado", exact=True
            ).click()
            with page.expect_popup() as popped:
                page.get_by_role("button", name="Abrir WhatsApp com mensagem").click()
            popup = popped.value
            popup.wait_for_url("https://wa.me/**")
            assert links and "text=" in links[-1]
            popup.close()
            page.get_by_label("Canal SDR").select_option("instagram")
            page.get_by_role("button", name="Preparar abordagem SDR").click()
            page.get_by_label("Mensagem SDR").wait_for()
            page.get_by_text(
                "Revisei a mensagem e confirmo o contato autorizado", exact=True
            ).click()
            with page.expect_popup() as popped:
                page.get_by_role("button", name="Abrir perfil no Instagram").click()
            popup = popped.value
            popup.wait_for_url("https://www.instagram.com/fixture_only/")
            popup.close()
            assert links[-1] == "https://www.instagram.com/fixture_only/"
            page.get_by_role("button", name="Gerar diagnóstico").click()
            page.get_by_role("heading", name="Plano de diagnóstico").wait_for()
            assert page.get_by_text("Modo local sem inferência LLM", exact=False).count() > 0
            page.get_by_placeholder("Anote apenas o evento realmente ocorrido...").fill(
                "TESTE E2E: interação sintética"
            )
            page.get_by_label("Estágio", exact=True).select_option("pesquisa")
            page.get_by_role("button", name="Salvar interação").click()
            page.get_by_text("TESTE E2E: interação sintética", exact=True).wait_for()
            page.get_by_role("button", name="Fechar diagnóstico").click()
            page.get_by_role("button", name="Assistente", exact=True).click()
            page.get_by_role("heading", name="Assistente NÓRIA").wait_for()
            page.get_by_label("Mensagem ao assistente").fill(
                "Crie uma primeira mensagem oferecendo site para uma clínica."
            )
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_label("Mensagem comercial pronta").wait_for()
            first_draft = page.get_by_label("Mensagem comercial pronta").inner_text()
            assert "NÓRIA" in first_draft
            page.get_by_role("heading", name="Fontes e referências conceituais").wait_for()
            assert page.get_by_role("link", name="Jeb Blount", exact=False).count() > 0
            page.get_by_label("Mensagem ao assistente").fill("Deixe mais curta")
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_label("Mensagem comercial pronta").nth(1).wait_for()
            assert len(page.get_by_label("Mensagem comercial pronta").nth(1).inner_text()) < len(
                first_draft
            )
            page.get_by_role("button", name="Nova conversa", exact=True).click()
            drafts = []
            for i, question in enumerate(
                (
                    "como eu faria um diagnistico de um aqrquiteto",
                    "mais informal",
                    "exemplos dos objetivos",
                    "contorno de  onjeção o meu negocio é peequeno",
                )
            ):
                page.get_by_label("Mensagem ao assistente").fill(question)
                page.get_by_role("button", name="Enviar ao assistente").click()
                node = page.get_by_label("Mensagem comercial pronta").nth(i)
                node.wait_for()
                drafts.append(node.inner_text())
            assert len(set(drafts)) == 4 and "Insta" in drafts[1]
            page.get_by_role("button", name="Nova conversa", exact=True).click()
            drafts = []
            for i, question in enumerate(
                (
                    "Como aplicar perguntas SPIN em uma reunião de descoberta?",
                    "mais informal pra um arquiteto",
                    "contorno de objeção site não dar retorno",
                    "cliente falou que ta muito caro",
                )
            ):
                page.get_by_label("Mensagem ao assistente").fill(question)
                page.get_by_role("button", name="Enviar ao assistente").click()
                node = page.get_by_label("Mensagem comercial pronta").nth(i)
                node.wait_for()
                drafts.append(node.inner_text())
            assert len(set(drafts)) == 4 and "Insta" in drafts[1]
            assert "portfólio" in drafts[2] and "visitas" in drafts[2]
            assert "portfólio" in drafts[3] and "retorno" in drafts[3]
            page.get_by_text(
                "Contexto aplicado: Objeção de resultado/retorno", exact=False
            ).wait_for()
            page.get_by_role("button", name="Nova conversa", exact=True).click()
            page.get_by_role("button", name="Consultar base", exact=True).click()
            page.get_by_role("button", name="Resumo da base", exact=True).click()
            page.get_by_text("A base selecionada contém 2 registros.", exact=False).wait_for()
            page.get_by_label("Selecionar base ativa").select_option("noria-cg-202611")
            page.get_by_role("heading", name="Explore suas oportunidades.").wait_for()
            assert page.get_by_text("5.000", exact=True).count() >= 1
            page.get_by_role("button", name="Conhecimento", exact=True).click()
            page.get_by_label("Estratégia de recuperação").select_option("decomposed")
            page.get_by_label("Consulta ao playbook").fill(
                "Como qualificar e como prospectar oportunidades?"
            )
            page.get_by_role("button", name="Buscar", exact=True).click()
            page.get_by_text("decomposed_rerank_", exact=False).first.wait_for()
            # R27–R31: CRM relationship with synthetic completed contact. No message is sent.
            page.get_by_role("button", name="CRM", exact=True).click()
            page.get_by_role("heading", name="CRM de relacionamento").wait_for()
            page.get_by_role("button", name="Novo contato").click()
            page.get_by_label("Nome do contato", exact=True).fill("CRM E2E FIXTURE")
            page.get_by_label("Empresa", exact=True).fill("EMPRESA E2E FIXTURE")
            page.get_by_label("Serviço de interesse").select_option("MK-01")
            page.get_by_label("WhatsApp comercial", exact=True).fill("5583900000000")
            page.get_by_label("Contato autorizado no WhatsApp").check()
            page.get_by_label("Origem da autorização").fill("Autorização sintética")
            page.get_by_label("Resumo da interação já realizada").fill(
                "Contato sintético realizado"
            )
            page.get_by_role("button", name="Salvar contato", exact=True).click()
            page.get_by_role("heading", name="CRM E2E FIXTURE").wait_for()
            page.get_by_label("Estágio", exact=True).select_option("proposta")
            page.get_by_label("Objeção relatada").select_option("price")
            page.get_by_label("Resumo real da interação").fill("Cliente sintético perguntou preço")
            page.get_by_label("Data do retorno", exact=False).fill("2020-01-01T09:00")
            page.get_by_label("Próxima ação (opcional)").fill("Retorno sintético agendado")
            page.get_by_role("button", name="Registrar interação").click()
            page.locator(".crm-notice").get_by_text("CRM E2E FIXTURE", exact=False).wait_for()
            page.get_by_role("button", name="Preparar guia personalizado").click()
            page.get_by_label("Mensagem personalizada para revisão").wait_for()
            assert (
                "investimento"
                in page.get_by_label("Mensagem personalizada para revisão").input_value()
            )
            assert page.get_by_role("button", name="Abrir canal manualmente").is_disabled()
            page.get_by_label("Revisei a mensagem e confirmo autorização.").check()
            with page.expect_popup() as popped:
                page.get_by_role("button", name="Abrir canal manualmente").click()
            popup = popped.value
            popup.wait_for_url("https://wa.me/**")
            assert links[-1].startswith("https://wa.me/5583900000000?")
            popup.close()
            page.screenshot(path=str(ROOT / "docs" / "crm-preview.png"), full_page=True)
            # Chat can draft against the authorized CRM contact and prepare a usable link.
            page.get_by_role("button", name="Assistente", exact=True).click()
            page.get_by_label("Contato do CRM", exact=True).select_option(
                label="CRM E2E FIXTURE · EMPRESA E2E FIXTURE"
            )
            page.get_by_label("Mensagem ao assistente").fill(
                "Cliente achou caro os criativos. Responda com empatia."
            )
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_label("Mensagem comercial pronta").wait_for()
            assert "investimento" in page.get_by_label("Mensagem comercial pronta").inner_text()
            page.get_by_label("Revisei a mensagem e confirmo autorização do contato.").check()
            page.get_by_role("button", name="Preparar link do WhatsApp").click()
            anchor = page.get_by_role("link", name="Abrir WhatsApp com mensagem")
            anchor.wait_for()
            with page.expect_popup() as popped:
                anchor.click()
            popup = popped.value
            popup.wait_for_url("https://wa.me/**")
            assert links[-1].startswith("https://wa.me/5583900000000?")
            popup.close()
            page.screenshot(path=str(ROOT / "docs" / "chat-preview.png"), full_page=True)
            # R37–R41: textual branding workspace, approved handoff and no network fetch.
            page.get_by_role("button", name="Branding", exact=True).click()
            page.get_by_role("button", name="Nova marca", exact=True).click()
            page.get_by_label("Nome da marca", exact=True).fill("MARCA E2E FIXTURE")
            page.get_by_label("Objetivo do projeto", exact=True).fill(
                "Facilitar pedidos de orçamento"
            )
            page.get_by_label("Vincular contato do CRM (opcional)").select_option(
                label="EMPRESA E2E FIXTURE · CRM E2E FIXTURE"
            )
            page.get_by_role("button", name="Salvar marca").click()
            page.get_by_role("heading", name="MARCA E2E FIXTURE").wait_for()
            page.get_by_role("heading", name="Inteligência da marca").wait_for()
            row = page.get_by_role("row").filter(has_text="Criativos e conteúdo visual")
            row.get_by_role("button", name="Registrar").click()
            page.get_by_role("heading", name="Criativos e conteúdo visual", exact=True).wait_for()
            page.get_by_label("Situação do ativo", exact=True).select_option("partial")
            page.get_by_label("Necessidade", exact=True).select_option("recommended")
            page.get_by_label("Observação verificável").fill(
                "Cliente confirma necessidade de melhorar conteúdo."
            )
            page.get_by_label("Fonte da informação").fill("Reunião sintética")
            page.get_by_label("Justificativa da decisão").fill("Prioridade declarada de divulgação")
            page.get_by_label(
                "Confirmo que este registro e a etapa refletem o contato real."
            ).check()
            page.get_by_role("button", name="Salvar diagnóstico e decisão").click()
            expect(row).to_contain_text("Oportunidade não discutida")
            guide("metas e métricas")
            page.get_by_label("Serviço medido").select_option("MK-01")
            page.get_by_label("Indicador", exact=True).select_option("leads")
            page.get_by_label("Período", exact=True).fill("2025-12")
            page.get_by_label("Valor observado").fill("12")
            page.get_by_label("Meta do período (opcional)").fill("15")
            page.get_by_label("Fonte da métrica").fill("Relatório fixture")
            page.get_by_label("Confirmo os valores e a fonte.").check()
            page.get_by_role("button", name="Registrar métrica").click()
            page.get_by_role("row").filter(has_text="Leads recebidos").wait_for()
            guide("planejamento mensal")
            page.get_by_role("button", name="Novo material").click()
            page.get_by_label("Título do material").fill("Calendário editorial fixture")
            page.get_by_label("Planejamento / conteúdo / referência").fill(
                "Conteúdo mensal sintético"
            )
            page.get_by_label("Confirmo o registro.", exact=True).check()
            page.get_by_role("button", name="Salvar material mensal").click()
            page.get_by_text("Calendário editorial fixture", exact=True).wait_for()
            page.get_by_role("button", name="Diagnóstico 360°").click()

            page.get_by_label("O que deseja analisar?").fill("Analise a marca pelo site")
            page.get_by_role("button", name="Gerar análise de marca").click()
            page.get_by_text("Não há material analisável.", exact=False).wait_for()
            assert page.get_by_role("button", name="Aprovar diagnóstico").count() == 0
            page.get_by_role("button", name="Adicionar evidência").click()
            page.get_by_label("Tipo de evidência").select_option("bio")
            page.get_by_label("Título da evidência").fill("Bio fixture")
            page.get_by_label("Material colado / descrição").fill(
                "Qualidade, inovação e excelência"
            )
            page.get_by_label("Origem declarada (texto ou URL)").fill(
                "https://exemplo.invalid/fixture"
            )
            page.get_by_role("button", name="Salvar evidência").click()
            page.get_by_text("Evidência registrada e versionada.").wait_for()
            page.get_by_label("O que deseja analisar?").fill(
                "Qual a prioridade para melhorar a bio?"
            )
            page.get_by_role("button", name="Gerar análise de marca").click()
            page.get_by_role("heading", name="Clareza da oferta no recorte").wait_for()
            page.get_by_role("heading", name="Fontes conceituais").wait_for()
            assert page.get_by_text("Sem nota", exact=True).is_visible()
            page.get_by_label("Revisei as evidências e as recomendações.").check()
            page.get_by_role("button", name="Aprovar diagnóstico").click()
            page.get_by_role("button", name="Levar contexto ao chat comercial").wait_for()
            page.screenshot(path=str(ROOT / "docs" / "branding-preview.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(350)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2"), (
                page.evaluate(
                    """Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > window.innerWidth + 2;
                }).slice(0, 20).map(el => [el.tagName, el.className?.baseVal ?? el.className,
                                          Math.round(el.getBoundingClientRect().right)])"""
                )
            )
            page.set_viewport_size({"width": 1440, "height": 900})
            page.get_by_role("button", name="Levar contexto ao chat comercial").click()
            page.get_by_text(
                "Contexto do diagnóstico revisado de branding.", exact=False
            ).wait_for()
            assert (
                "Facilitar pedidos de orçamento"
                in page.get_by_label("Mensagem ao assistente").input_value()
            )
            assert (
                "CRM E2E FIXTURE"
                in page.get_by_label("Contato do CRM").locator("option:checked").inner_text()
            )
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_label("Mensagem comercial pronta").wait_for()
            assert "marca" in page.get_by_label("Mensagem comercial pronta").inner_text()
            # No real destination opened by branding or handoff; the existing manual link gate remains.
            assert page.get_by_role("button", name="Preparar link do WhatsApp").is_disabled()
            # R42/R44: an indirect refusal suppresses old drafts and blocks future messages.
            page.get_by_label("Mensagem ao assistente").fill(
                "O cliente pediu para não ser mais contatado."
            )
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_text("Recusa registrada. Confirme a etapa Não contatar no CRM.").wait_for()
            assert page.get_by_label("Mensagem comercial pronta").count() == 0
            assert page.get_by_role("link", name="Abrir WhatsApp com mensagem").count() == 0
            page.once("dialog", lambda d: d.accept())
            page.get_by_role("button", name="Nova conversa").click()
            page.get_by_label("Mensagem ao assistente").fill("Prepare outra mensagem")
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_text("Recusa registrada. Confirme a etapa Não contatar no CRM.").wait_for()
            assert page.get_by_label("Mensagem comercial pronta").count() == 0
            # Persisted project and report survive reload.
            page.reload(wait_until="networkidle")
            page.get_by_role("button", name="Assistente", exact=True).click()
            page.get_by_role("button", name="Branding", exact=True).click()
            page.get_by_label("Selecionar marca").select_option(label="MARCA E2E FIXTURE")
            page.get_by_role("heading", name="MARCA E2E FIXTURE").wait_for()
            page.get_by_role("heading", name="Clareza da oferta no recorte").wait_for()
            page.get_by_role("button", name="Chat comercial", exact=True).click()
            # Verify chat remains available and responsive on mobile.
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(350)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2"), (
                page.evaluate(
                    """Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > window.innerWidth + 2;
                }).slice(0, 20).map(el => [el.tagName, el.className?.baseVal ?? el.className,
                                          Math.round(el.getBoundingClientRect().right)])"""
                )
            )
            page.set_viewport_size({"width": 1440, "height": 900})
            # R70–R76: separate synthetic contact; repeated TXT re-export, contextual reply, no real sending.
            page.get_by_role("button", name="Importar conversa (TXT/ZIP)").click()
            page.get_by_role("button", name="Cadastrar contato para importação").click()
            page.get_by_label("Nome do contato", exact=True).fill("CONVERSA E2E FIXTURE")
            page.get_by_label("Empresa", exact=True).fill("EMPRESA CONVERSA FIXTURE")
            page.get_by_label("Resumo da interação já realizada").fill(
                "Histórico sintético autorizado"
            )
            page.get_by_role("button", name="Salvar contato", exact=True).click()
            page.get_by_role("heading", name="Importar conversa do WhatsApp").wait_for()
            history_txt = "01/12/2026 09:00 - Operador Fixture: Olá\n01/12/2026 09:01 - Cliente Fixture: Acho caro o tráfego pago.\n".encode()

            def import_history(name, content=history_txt):
                page.get_by_label("Arquivo de conversa").set_input_files(
                    {
                        "name": name,
                        "mimeType": "application/zip" if name.endswith(".zip") else "text/plain",
                        "buffer": content,
                    }
                )
                page.get_by_role("button", name="Conferir arquivo").click()
                page.get_by_label("Qual participante é o cliente?").select_option("Cliente Fixture")
                page.get_by_label(
                    "Confirmo identidade, fuso, papel dos participantes e autorização para armazenamento privado desta conversa."
                ).check()
                page.get_by_role("button", name="Importar e atualizar memória").click()

            import_history("chat.txt")
            page.get_by_text("2 novas · 0 já conhecidas · 2 únicas no CRM").wait_for()
            page.get_by_role("button", name="Voltar à conversa").click()
            page.get_by_label("Mensagem ao assistente").fill("O que respondo?")
            page.get_by_role("button", name="Enviar ao assistente").click()
            page.get_by_label("Mensagem comercial pronta").wait_for()
            assert "investimento" in page.get_by_label("Mensagem comercial pronta").inner_text()
            page.get_by_text("Evidências privadas da conversa", exact=True).wait_for()
            page.get_by_role("button", name="CRM", exact=True).click()
            page.get_by_role("button", name="CONVERSA E2E FIXTURE", exact=False).click()
            page.get_by_role("heading", name="Copiloto WhatsApp").wait_for()
            import_history("reexport.txt")
            page.get_by_text("0 novas · 2 já conhecidas · 2 únicas no CRM").wait_for()
            extended = (
                history_txt
                + "01/12/2026 09:02 - Cliente Fixture: Preciso entender o investimento.\n".encode()
            )
            buf = BytesIO()
            with ZipFile(buf, "w") as archive:
                archive.writestr("historico.txt", extended)
            import_history("reexport.zip", buf.getvalue())
            page.get_by_text("1 novas · 2 já conhecidas · 3 únicas no CRM").wait_for()
            import_history("reexport-renomeado.zip", buf.getvalue())
            page.get_by_text("0 novas · 3 já conhecidas · 3 únicas no CRM").wait_for()
            page.get_by_role("button", name="Ver mensagens").click()
            page.get_by_text("Preciso entender o investimento.", exact=True).wait_for()
            page.get_by_role("button", name="Analisar conversa e preparar orientação").click()
            page.get_by_label("Mensagem pronta para revisão").wait_for()
            assert "investimento" in page.get_by_label("Mensagem pronta para revisão").input_value()
            assert page.get_by_role("button", name="Abrir WhatsApp", exact=True).is_disabled()
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(250)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2"), (
                page.evaluate(
                    """Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > window.innerWidth + 2;
                }).slice(0, 20).map(el => [el.tagName, el.className?.baseVal ?? el.className,
                                          Math.round(el.getBoundingClientRect().right)])"""
                )
            )
            page.set_viewport_size({"width": 1440, "height": 900})
            refusal = (
                extended
                + "01/12/2026 09:03 - Cliente Fixture: Não me mande mais mensagens.\n".encode()
            )
            import_history("recusa.txt", refusal)
            page.get_by_text("1 novas · 3 já conhecidas · 4 únicas no CRM").wait_for()
            page.get_by_text("Contato bloqueado ou em revisão.", exact=False).wait_for()
            assert page.get_by_role(
                "button", name="Analisar conversa e preparar orientação"
            ).is_disabled()
            assert page.get_by_label("Mensagem pronta para revisão").count() == 0
            page.get_by_text("Excluir histórico importado", exact=True).click()
            page.get_by_label("Confirmo a exclusão do histórico.").check()
            page.get_by_role("button", name="Excluir histórico", exact=True).click()
            page.get_by_text("0 mensagens", exact=True).wait_for()
            page.get_by_text("Contato bloqueado ou em revisão.", exact=False).wait_for()
            page.get_by_role("button", name="Visão geral", exact=True).click()
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(350)
            assert page.locator(".sidebar").evaluate(
                "el => getComputedStyle(el).visibility === 'hidden'"
            )
            page.screenshot(path=str(ROOT / "docs" / "mobile-preview.png"), full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+2"), (
                page.evaluate(
                    """Array.from(document.querySelectorAll('body *')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.right > window.innerWidth + 2;
                }).slice(0, 20).map(el => [el.tagName, el.className?.baseVal ?? el.className,
                                          Math.round(el.getBoundingClientRect().right)])"""
                )
            )
            browser.close()
            assert not errors, errors
        print(
            "PASS E2E: referência 5000, importação CSV, busca, diagnóstico, interação real simulada apenas no fixture, consulta delimitada por base, retorno à referência, busca experimental, SDR e CRM autorizados (links interceptados), guia de objeção, lembrete interno, chat comercial multi-turn com referências, link autorizado, workspace branding, abstenção, revisão, handoff e persistência; mobile sem overflow."
        )
    except Exception:
        # Synthetic-only screenshot; do not emit DOM dumps containing real data.
        if "page" in locals() and not page.is_closed():
            try:
                page.screenshot(path=str(ROOT / "docs" / "e2e-failure.png"), full_page=True)
            except Exception:
                pass
        raise
    finally:
        server.terminate()
        server.wait(timeout=5)
