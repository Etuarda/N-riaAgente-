# Validação v0.4 — SDR local
Data: 2026-12-19.

- Regressão Python: 33 testes aprovados, incluindo 5 testes SDR (R22–R26).
- Ruff: análise e formatação; frontend: lint, TypeScript, Prettier e build Vite.
- E2E Chromium: importação de CSV genérico, referência 5.000, consulta, diagnóstico, interação simulada, isolamento de bases, estratégia de busca, perfil SDR, autorização e preparação de links dos dois canais; mobile sem overflow. Os destinos externos são interceptados por Playwright, com contatos de teste sintéticos; nenhuma conversa aberta em conta real nem enviada.
- Base de referência e corpus mantidos sem alterações. Nenhuma base importada de usuários, contato real novo ou banco de execução incluído na mudança.

Limites da verificação: a sessão real de WhatsApp/Instagram, o envio, a entrega e o vínculo do contato não foram testados. O novo fluxo foi exercitado com fallback local; não é uma nova avaliação do Ollama real ou PostgreSQL. Métricas v0.3 continuam históricas. Não há benchmark de eficácia comercial, homologação de produção pública ou revisão independente desta versão.
