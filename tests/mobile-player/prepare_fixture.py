"""Gera mídia sintética própria; nenhum arquivo pessoal é incluído no APK."""
import json
from pathlib import Path
import subprocess
import sys
import shutil

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tools/material-extraction'))
from material_extraction.clips import caption_windows

public = HERE / 'public'
public.mkdir(exist_ok=True)
video = public / 'sample.mp4'
if not video.exists() or video.stat().st_size == 0:
    encoders = subprocess.check_output(['ffmpeg', '-hide_banner', '-encoders'], text=True)
    codec = (['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', '-profile:v', 'baseline']
             if 'libx264 ' in encoders else ['-c:v', 'libopenh264', '-b:v', '800k'])
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=30:duration=30',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=30', '-af', 'volume=0.04',
                    *codec, '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart',
                    '-y', str(video.with_suffix('.tmp.mp4'))], check=True)
    video.with_suffix('.tmp.mp4').replace(video)
words = ('Este vídeo permite testar a reprodução e acompanhar cada palavra da legenda. '
         'Ajuste o tamanho do texto e arraste a legenda para outra posição. '
         'Entre em tela cheia para assistir na horizontal.').split()
payload = words[0]
for index, word in enumerate(words[1:], 1):
    time = index * 700
    payload += f'<00:{time // 1000:02d}.{time % 1000:03d}><c> {word}</c>'
track = public / 'sample.vtt'
track.write_text('WEBVTT\n\n00:00.000 --> 00:30.000\n' + payload + '\n', encoding='utf-8')
(public / 'captions.json').write_text(json.dumps(caption_windows(track), ensure_ascii=False), encoding='utf-8')
activity = HERE / 'src-tauri/gen/android/app/src/main/java/org/thebiblesystem/playertest/MainActivity.kt'
if activity.parent.exists():
    shutil.copyfile(HERE / 'android/MainActivity.kt', activity)
print('Vídeo H.264/AAC e legenda de teste preparados.')
