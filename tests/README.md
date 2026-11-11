# Testes de comportamento

A T03 cobre três fronteiras.

- [Resolução de passagens](resolve-passage.test.mjs) com fixtures sintéticas e `node --test`.
- Integração nativa para [instalação](../src-tauri/src/package_tests.rs) e [SQLite](../src-tauri/src/reader_tests.rs) com `cargo test`.
- [Leitor no Fedora](reader-fedora.mjs) com WebdriverIO, executável Tauri e acervo local. O teste usa um diretório temporário próprio e exercita a reabertura com rede isolada. Os comandos estão no [registro da T03](../docs/leitor-offline-fedora.md).

A [suíte de preparação](preparation/) verifica a conversão dos pacotes separadamente.
Os testes futuros do APK usarão Appium com UiAutomator2 no Galaxy A20.
