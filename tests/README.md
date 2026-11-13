# Testes de comportamento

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
