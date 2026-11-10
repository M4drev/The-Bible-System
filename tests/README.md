# Estratégia de testes

Os testes de comportamento serão adicionados junto às funcionalidades. Ainda não há
suíte funcional: `npm run check` verifica tipos e lint, não substitui testes de execução.

- Testes unitários ficam próximos ao domínio/caso de uso (`*.test.ts`).
- Integração SQLite verifica consultas, migrações, referências e importação atômica.
- Fluxos completos desktop virão em `tests/desktop/`, com WebdriverIO sobre o Tauri no Fedora 44.
- Depois, `tests/mobile/` terá Appium/UiAutomator2 sobre o APK no A20.
- Fixtures pequenas e sintéticas, com versificações divergentes e livros ausentes;
  nunca afirmar que uma referência desconhecida foi mapeada por números iguais.

Não criar testes que só confirmem tipos/interfaces ou um componente estático. Incluir
casos de falha reais ao implementar comportamento; não usar aprovação sem testes
(`passWithNoTests`) para apresentar esta estrutura como validada funcionalmente.
