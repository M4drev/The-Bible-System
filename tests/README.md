# Testes de comportamento

A [prévia de encerramento dos cortes](encerramento-cortes/index.html) abre diretamente no navegador. Compara cinco transições em 9:16, com 1,2 s do fim do corte e 4,8 s de cartela com o texto inteiro. O seletor de arquivo permite usar um corte local. A amostra privada existente é opcional e tem um quadro ilustrativo como alternativa. As cenas usam CSS e o renderizador SVG do [Three.js 0.181.0](https://github.com/mrdoob/three.js/tree/r181), incluído localmente com a [licença MIT](encerramento-cortes/vendor/LICENSE-THREE.txt).

As cinco variantes, a reprodução dos últimos quadros de um corte local, a entrada da cartela com todo o texto visível, os saltos na linha do tempo e a parada no final foram conferidos no WebKitGTK do Fedora, em larguras de 1100 e 380 px, com a rede externa isolada.

O fluxo atual de reprodução e corte é exercitado por [clips-fedora.mjs](clips-fedora.mjs) e [test_clips.py](../tools/material-extraction/tests/test_clips.py). Os cenários gráficos de consulta da T09 abaixo documentam a interface anterior.

A T03 cobre três fronteiras.

- [Resolução de passagens](resolve-passage.test.mjs) com fixtures sintéticas e `node --test`.
- Integração nativa para [instalação](../src-tauri/src/package_tests.rs) e [SQLite](../src-tauri/src/reader_tests.rs) com `cargo test`.
- [Leitor no Fedora](reader-fedora.mjs) com WebdriverIO, executável Tauri e acervo local. O teste usa um diretório temporário próprio e exercita a reabertura com rede isolada. Os comandos estão no [registro da T03](../docs/leitor-offline-fedora.md).

A [suíte de preparação](preparation/) verifica a conversão dos pacotes separadamente.
Os testes futuros do APK usarão Appium com UiAutomator2 no Galaxy A20.

Na revisão de 11/11/2026, a suíte Fedora passa a usar somente BLIVRE. O teste nativo
confere migração dos schemas 1/2 para 3, remoção da edição em rascunho e de seu FTS,
e preservação das preferências. O pacote histórico da BPM é fixture arquivada,
sem inclusão no build de produção. A validação mobile ficou por último no plano.

A [suíte da T08](categorization/test_validation.py) valida categorização, seletores e
integridade com dados sintéticos autorais, sem exigir o acervo privado:

```bash
python3 -m unittest discover -s tests/categorization -v
```

O teste independente da skill e a validação do piloto real estão no
[registro da T08](../docs/processamento-transcricoes.md).

A T09 acrescenta testes sintéticos de revisão local, índices, agrupamento,
contagens, timeline, transações e feedback. O transporte HTTP tem testes de
intervalos, tamanho explícito e recusa de caminhos; exige sockets locais.
A [automação de materiais](materials-fedora.mjs) usa uma fixture sintética por
padrão, com dados temporários, e exercita o executável Tauri. `TBS_MATERIAL_PILOT`
permite indicar um artefato de consulta v2 externo quando apropriado.
O [registro da T09](../docs/consulta-materiais-t09.md) distingue os resultados
efetivamente conferidos das verificações pendentes.


A [suíte da área de estudo](workspace.test.mjs) verifica organização das abas,
colapso de painéis vazios, limites, geometria e rejeição de preferências inválidas.
A [automação da UX no Fedora](workspace-fedora.mjs) cobre mídia, consulta e painéis
no Tauri real. `materials-fedora.mjs` é uma entrada compatível para essa mesma suíte.
O modo `TBS_WORKSPACE_NARROW=1`, junto de `TBS_BINARY` com janela nativa de 380 px,
verifica mídia fixa e navegação entre painéis em espaço reduzido. Dados e aprovação
pessoal usados pelos testes ficam em bases temporárias, removidas ao final.
Comandos e evidências no [registro da operação de intuitividade](../docs/operacao-intuitividade-t09.md).


A simplificação de Assuntos remove a classificação do contrato v2 e migra o SQLite
para o schema 5, preservando os demais dados. Os testes da migração conferem que
um alias temático antigo deixa de produzir resultados. A pasta privada anterior
foi esvaziada; a [fixture autoral](fixtures/create_material_pilot.py) gera os dados
e sinais de mídia apenas em diretório temporário, sem chamadas de IA ou rede.
A reprodução de tom e vídeo sólido verifica o player, não o alinhamento de fala.
Resultados em [simplificação](../docs/simplificacao-assuntos.md).

A [automação de extração](extraction-fedora.mjs) usa o Tauri real, recursos Python
empacotados e arquivos VTT autorais temporários. Verifica também a ausência da
seção manual e a preservação dos VTT originais após download. O modo `TBS_EXTRACTION_FIXTURE=1`
substitui apenas a fonte remota e verifica playlist, estimativa, download, manifesto
para português do Brasil, original `pt-orig` e cancelamento. A suíte Python acrescenta `test_bridge.py` para a sessão
JSONL, seleção, falhas e fechamento. Comandos e limitações estão na
[integração da T14](../docs/integracao-extracao-t14.md).
