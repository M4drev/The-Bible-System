# Decisões do projeto

Registre mudanças de direção em ordem cronológica. Uma entrada contém a decisão aprovada, seu motivo e o efeito sobre o produto ou o plano. Atualize também a referência vigente afetada.

| Data | Decisão e efeito |
| --- | --- |
| 10/11/2026 | Preparar o leitor local com Tauri 2, React, TypeScript, Vite e SQLite. Desenvolver no Fedora, manter Windows e Android como alvos e usar o Galaxy A20 para a validação mínima. [Pesquisa da época](historico/pesquisas/pesquisa-arquitetura.md) |
| 11/11/2026 | Publicar somente BLIVRE. A BPM estava em revisão e a NVA tinha lacunas. Preservar originais, créditos e dados de migração. Cancelada a etapa de dicionários. [Registro original](historico/decisoes-de-escopo.md) |
| 12–14/11/2026 | Antecipar a obtenção de materiais e integrar o núcleo Python à aba Baixar mídia. Restringir novas legendas a pt-BR, distinguindo publicadas e automáticas. [Integração](engenharia/evidencias/integracao-extracao-t14.md) |
| 30/11/2026 | Substituir o piloto de categorização por IA, busca por JSON e relações entre materiais e passagens por reprodução de pasta local e exportação de cortes legendados. Preservar mídia, VTT e manifesto técnico do download. [Entrega do player](engenharia/evidencias/cortes-verticais.md) |
| 01/12/2026 | Testar o player em APK demonstrativo no M32 e antecipar a adaptação do aplicativo completo. A validação final no A20 ficou pendente. [Resultado e limites](engenharia/evidencias/teste-player-m32.md) |
| 21/12/2026 | Pausar a adaptação e a validação Android para refinar o que já existe no PC. [Registro da pausa](historico/decisoes-de-escopo.md#interrupção-da-validação-móvel-para-refino-no-pc--21122026) |
| 23/12/2026 | Concentrar regras de trabalho e testes no AGENTS.md. Manter escopo, plano e decisões em docs/, com guias por fluxo e histórico fora da leitura de rotina. [Instruções para agentes](../AGENTS.md) |
| 23/12/2026 | Adotar regras para acesso a arquivos, publicação de cortes e consumo de mídia. Elas orientam mudanças no downloader e no player para preservar gravações e limitar o uso de memória. [Regras de mídia](engenharia/arquitetura.md#regras-para-operações-de-mídia) |
| 23/12/2026 | Reunir o [plano](planejamento/plano.md) e os PRDs em `docs/planejamento/` para ligar requisitos de grandes mudanças às tarefas. Correções e ajustes pequenos seguem o fluxo habitual. |
| 23/12/2026 | Aprovar o planejamento da busca local em pregações com RAG híbrido (`E10`–`E12`, `T16`–`T23`): LanceDB embutido, embeddings locais 768D com `EmbeddingGemma 300M`, chunking lógico e síntese verificada via `agy` CLI, aproveitando o canal do manifesto e extraindo referências USFM para vínculo futuro com a BLIVRE. [PRD](planejamento/prds/busca-local-em-pregacoes-com-rag.md) |
| 29/12/2026 | Fixar modelos da família Google `Gemini Helium` nas chamadas headless do `agy` (`gemini-helium-high` no chunking semântico/referências bíblicas implícitas e `gemini-helium-low` na síntese extrativa) para evitar herdar o modelo global de `settings.json`, e enxugar o JSON de citação exigido da IA na síntese para `{ chunk_id, video_id }`, resolvendo `start_sec` e `end_sec` exclusivamente no LanceDB. [Evidência T21](engenharia/evidencias/sintese-validacao-t21.md) |
