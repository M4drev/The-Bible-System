"""Mídia e transcrição autorais para testes, sem conteúdo de terceiros."""
from pathlib import Path
import json
import shutil
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'src-tauri/target/android-fixtures/TBS-Teste/Material'
for name in ['video', 'thumbnail', 'transcripts/automatic/0001']:
    (FIXTURE / name).mkdir(parents=True, exist_ok=True)
shutil.copy2(ROOT / 'tests/mobile-player/public/sample.mp4', FIXTURE / 'video/content.mp4')
shutil.copy2(ROOT / 'tests/mobile-player/public/sample.vtt', FIXTURE / 'transcripts/automatic/0001/content.pt-BR.vtt')
image = Image.new('RGB', (480, 270), '#252932')
ImageDraw.Draw(image).rectangle((30, 30, 450, 240), outline='#4d7cff', width=8)
image.save(FIXTURE / 'thumbnail/content.jpg')
(FIXTURE / 'manifest.json').write_text(json.dumps({
    'source': {'title': 'Vídeo sintético · teste local no Android', 'distribution_permission': 'authored_test_fixture'},
    'files': [{'kind': 'thumbnail', 'path': 'thumbnail/content.jpg'}],
}, ensure_ascii=False), encoding='utf-8')
print(FIXTURE.parent)
