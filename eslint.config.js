import js from '@eslint/js';
import globals from 'globals';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';
import tseslint from 'typescript-eslint';

const restrict = (patterns) => ['error', {
  patterns: [{ group: patterns, message: 'Respeite as dependências descritas no AGENTS.md.' }],
}];

export default tseslint.config(
  { ignores: ['dist/**', 'coverage/**', '**/.venv/**', 'src-tauri/target/**', 'src-tauri/gen/**', 'tests/mobile-player/dist/**', 'tests/mobile-player/src-tauri/target/**', 'tests/mobile-player/src-tauri/gen/**'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ['**/*.{js,mjs,ts,tsx}'],
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
  },
  {
    files: ['src/**/*.{ts,tsx}'],
    plugins: { 'react-hooks': reactHooks, 'react-refresh': reactRefresh },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'react-refresh/only-export-components': ['error', { allowConstantExport: true }],
      '@typescript-eslint/consistent-type-imports': 'error',
    },
  },
  {
    files: ['src/features/*/domain/**/*.ts'],
    rules: {
      'no-restricted-imports': restrict([
        'react', 'react-*', '@tauri-apps/*', 'node:*',
        '**/application/**', '**/ui/**', '**/infrastructure/**', '**/app/**',
      ]),
    },
  },
  {
    files: ['src/features/*/application/**/*.ts'],
    rules: {
      'no-restricted-imports': restrict([
        'react', 'react-*', '@tauri-apps/*', 'node:*',
        '**/ui/**', '**/infrastructure/**', '**/app/**',
      ]),
    },
  },
  {
    files: ['src/features/*/ui/**/*.{ts,tsx}', 'src/shared/**/*.{ts,tsx}'],
    rules: {
      'no-restricted-imports': restrict(['@tauri-apps/*', 'node:*', '**/infrastructure/**']),
    },
  },
  {
    files: ['src/shared/**/*.{ts,tsx}'],
    rules: {
      'no-restricted-imports': restrict([
        '@tauri-apps/*', 'node:*', '**/infrastructure/**', '**/features/**', '**/app/**',
      ]),
    },
  },
);
