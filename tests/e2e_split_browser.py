"""Actual cross-origin browser test. Run only against disposable split Compose or local processes."""

import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

assert os.getenv("NORIA_CI_DISPOSABLE") == "1"
PORT = int(os.getenv("NORIA_SPLIT_FRONT_PORT", "4173"))
ROOT = Path(__file__).resolve().parents[1]
front = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "http.server",
        str(PORT),
        "--bind",
        "127.0.0.1",
        "--directory",
        str(ROOT / "frontend/dist"),
    ],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
try:
    for _ in range(50):
        try:
            urlopen(f"http://127.0.0.1:{PORT}", timeout=1).close()
            break
        except OSError:
            time.sleep(0.1)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_EXECUTABLE"), headless=True, args=["--no-sandbox"]
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"http://127.0.0.1:{PORT}", wait_until="networkidle")
        page.get_by_placeholder("Token de acesso").fill(os.environ["NORIA_API_TOKEN"])
        page.get_by_role("button", name="Entrar", exact=True).click()
        page.get_by_role("heading", name="Nenhuma base aberta").wait_for()
        # Knowledge does not depend on a dataset import; cloud seed is intentionally disabled.
        page.get_by_role("button", name="Conhecimento", exact=True).click()
        page.get_by_role("heading", name="Conhecimento comercial").wait_for()
        for collection, query in (
            ("sales", "prospecção"),
            ("branding", "posicionamento"),
            ("specialists", "tráfego pago"),
        ):
            page.get_by_label("Coleção").select_option(collection)
            page.get_by_label("Consulta ao playbook").fill(query)
            with page.expect_response(
                lambda r: "/api/knowledge?" in r.url and r.status == 200
            ) as response:
                page.get_by_role("button", name="Buscar", exact=True).click()
            cards = response.value.json()
            assert cards and cards[0]["retrieval_mode"].startswith("remote_topic_fused_")
            expect(page.locator(".knowledge-row").first).to_be_visible()
        page.get_by_role("button", name="Assistente", exact=True).click()
        page.get_by_role("heading", name="Assistente NÓRIA").wait_for()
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
            draft = page.get_by_label("Mensagem comercial pronta").nth(i)
            draft.wait_for()
            drafts.append(draft.inner_text())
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
        page.get_by_text("Contexto aplicado: Objeção de resultado/retorno", exact=False).wait_for()
        page.get_by_role("button", name="Importar conversa (TXT/ZIP)").click()
        page.get_by_role("button", name="Cadastrar contato para importação").click()
        page.get_by_label("Nome do contato", exact=True).fill("Cliente Split Fixture")
        page.get_by_label("Empresa", exact=True).fill("Empresa Split Fixture")
        page.get_by_label("Resumo da interação já realizada").fill("Interação sintética autorizada")
        page.get_by_role("button", name="Salvar contato", exact=True).click()
        page.get_by_label("Arquivo de conversa").set_input_files(
            {
                "name": "split.txt",
                "mimeType": "text/plain",
                "buffer": "01/12/2026 09:00 - Operador Fixture: Olá\n01/12/2026 09:01 - Cliente Fixture: Meu negócio é pequeno.\n".encode(),
            }
        )
        page.get_by_role("button", name="Conferir arquivo").click()
        page.get_by_label("Qual participante é o cliente?").select_option("Cliente Fixture")
        page.get_by_label(
            "Confirmo identidade, fuso, papel dos participantes e autorização para armazenamento privado desta conversa."
        ).check()
        page.get_by_role("button", name="Importar e atualizar memória").click()
        page.get_by_text("2 novas · 0 já conhecidas · 2 únicas no CRM").wait_for()
        page.get_by_role("button", name="Voltar à conversa").click()
        page.get_by_label("Mensagem ao assistente").fill("O que respondo?")
        page.get_by_role("button", name="Enviar ao assistente").click()
        page.get_by_label("Mensagem comercial pronta").wait_for()
        expect(page.get_by_label("Mensagem comercial pronta")).to_contain_text("pequeno")
        page.get_by_text("Evidências privadas da conversa", exact=True).wait_for()
        page.get_by_role("button", name="Branding", exact=True).click()
        page.get_by_role("button", name="Nova marca", exact=True).click()
        page.get_by_label("Nome da marca", exact=True).fill("MARCA SPLIT BROWSER FIXTURE")
        page.get_by_label("Objetivo do projeto", exact=True).fill("Diagnóstico de marca")
        with page.expect_response(
            lambda r: "/api/brands" in r.url and r.request.method == "POST" and r.status == 200
        ):
            page.get_by_role("button", name="Salvar marca").click()
        page.get_by_role("heading", name="MARCA SPLIT BROWSER FIXTURE").wait_for()
        page.get_by_role("heading", name="Inteligência da marca").wait_for()
        page.get_by_role("button", name="Abrir chat desta marca").click()
        page.get_by_label("Mensagem ao assistente").fill("Quais métricas da marca?")
        page.get_by_role("button", name="Enviar ao assistente").click()
        page.get_by_text("Não há métricas observadas", exact=False).wait_for()
        page.get_by_role("button", name="Branding", exact=True).click()
        page.get_by_role("button", name="Editar projeto").click()
        page.get_by_label("Nome da marca", exact=True).fill("MARCA SPLIT EDITADA")
        with page.expect_response(
            lambda r: "/api/brands/" in r.url and r.request.method == "PUT" and r.status == 200
        ):
            page.get_by_role("button", name="Salvar marca").click()
        page.get_by_role("heading", name="MARCA SPLIT EDITADA").wait_for()
        page.once("dialog", lambda d: d.accept())
        with page.expect_response(
            lambda r: "/api/brands/" in r.url and r.request.method == "DELETE" and r.status == 200
        ):
            page.get_by_role("button", name="Excluir projeto").click()
        page.get_by_text("Projeto e derivados removidos.").wait_for()
        assert not errors, errors
        browser.close()
    print("PASS browser: separate origin, auth, three collections, PUT and DELETE")
finally:
    front.terminate()
    front.wait(timeout=10)
