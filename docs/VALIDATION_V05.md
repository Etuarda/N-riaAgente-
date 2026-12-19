# Validação v0.5 — CRM privado
Data: 2026-12-19.

- 38 testes Python aprovados, cinco novos CRM R27–R31 (múltiplos contatos e vínculo manual; histórico/agenda e fuso; guia/RAG, escopo e objeção; revisão e recusa; segregação e validação).
- Ruff análise e formatação, ESLint, TypeScript, Prettier e build Vite aprovados.
- Chromium E2E: regressão da base real de 5.000 registros, CSV sintético e SDR anterior; cadastro CRM sintético, registro de interação, objeção de preço, aviso interno, guia e abertura de link previamente revisado/interceptado, layout mobile sem overflow. Falha inicial de lançamento (binário incompleto no ambiente) contornada com Chromium local disponível; seletor acessível de estágio ajustado e reexecutado com sucesso. Nenhuma mensagem enviada nem conta externa acessada.
- Auto-revisão: acessos CRM por workspace, origem validada, eventos históricos, atualização de revisão concorrente, escopo de serviço, opt-out de contato/origem e ausência de tráfego externo. Nenhum CSV privado, contato real, segredo ou banco de execução incluído. Fixtures somente nos testes.

Limites: não houve nova integração PostgreSQL/Ollama real nesta versão; o guia CRM usa RAG e composição controlada. Lembretes são consultados enquanto CRM aberto, não são push/scheduler ou bot externo. Não há deduplicação global, funis personalizados, validação de identidade, entrega oficial externa, revisão independente, medição de conversão, deploy público ou homologação de produção. Os resultados históricos da v0.3 continuam separados.
