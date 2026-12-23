# The Bible System

Aplicativo para baixar palestras bíblicas, assistir a gravações locais com legendas, exportar cortes verticais e ler a Bíblia Livre offline.

## Abrir no Fedora

Use a versão de Node indicada em `.nvmrc`. Com Rust, a CLI Tauri e as dependências nativas instaladas, execute:

```sh
cd "/home/matheus/Documents/Projects/The Bible System"
npm ci
npm run desktop:dev
```

As dependências de download e exportação incluem Python, yt-dlp, Pillow e FFmpeg. Consulte a [preparação do ambiente](docs/engenharia/ambiente.md).

| No aplicativo | Uso |
| --- | --- |
| Baixar mídia | Escolha vídeos do YouTube, qualidade e pasta. Há opção de somente áudio e legendas disponíveis. [Download](docs/guias/baixar-midia.md) |
| Materiais | Abra a pasta de uma gravação, assista, marque o intervalo e exporte o MP4 legendado. [Player e cortes](docs/guias/player-e-cortes.md) |
| Bíblia | Escolha a passagem, busque palavras e retome a leitura local. [Leitor BLIVRE](docs/guias/biblia-blivre.md) |

Para contribuir, comece pelas [instruções do projeto](AGENTS.md). O [escopo](docs/escopo.md) define o produto e o [plano](docs/planejamento/plano.md) registra o estado das entregas e plataformas.
