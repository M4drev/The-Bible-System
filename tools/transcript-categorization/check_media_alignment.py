#!/usr/bin/env python3
"""Compara linhas do tempo de duas mídias locais; NÃO valida a fala do VTT.

Requer ffmpeg e NumPy. Processa janelas em sequência e aceita Ctrl+C.
O relatório só é gravado ao terminar, sem sobrescrever um resultado anterior.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

import numpy as np

from validate import require, sha256

RATE = 8000


def decode(path, start, duration):
    data = subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-ss', str(start), '-i', str(path),
        '-map', '0:a:0', '-t', str(duration), '-ac', '1', '-ar', str(RATE),
        '-f', 'f32le', 'pipe:1',
    ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    return np.frombuffer(data, dtype='<f4').astype(np.float64)


def correlate(first, second, max_shift_ms):
    count = min(len(first), len(second))
    require(count >= RATE, 'Janela com menos de um segundo de áudio')
    x, y = first[:count], second[:count]
    x, y = x - np.mean(x), y - np.mean(y)
    norm = np.linalg.norm(x) * np.linalg.norm(y)
    if norm < 1e-10:
        return {'status': 'silence_or_unverifiable', 'offset_ms': None, 'correlation': None}
    size = 1 << (2 * count - 1).bit_length()
    values = np.fft.irfft(np.conj(np.fft.rfft(x, size)) * np.fft.rfft(y, size), size)
    limit = min(int(max_shift_ms * RATE / 1000), count - RATE)
    lags = np.arange(-limit, limit + 1)
    lag = int(lags[np.argmax(np.abs(values[lags % size]))])
    a, b = (x[:count - lag], y[lag:]) if lag >= 0 else (x[-lag:], y[:count + lag])
    denominator = np.linalg.norm(a) * np.linalg.norm(b)
    if denominator < 1e-10:
        return {'status': 'silence_or_unverifiable', 'offset_ms': None, 'correlation': None}
    coefficient = float(np.dot(a, b) / denominator)
    return {'status': 'measured', 'offset_ms': lag * 1000 / RATE,
            'correlation': round(coefficient, 6)}


def duration(path):
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                             '-of', 'json', str(path)], check=True, capture_output=True, text=True)
    return float(json.loads(result.stdout)['format']['duration'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audio', type=Path, required=True)
    parser.add_argument('--video', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--window-seconds', type=int, default=30)
    parser.add_argument('--max-shift-ms', type=int, default=2000)
    args = parser.parse_args()
    try:
        require(not args.output.exists(), 'O relatório já existe; escolha outro destino')
        require(5 <= args.window_seconds <= 60, 'Janela deve ter de 5 a 60 segundos')
        require(1 <= args.max_shift_ms <= 5000, 'Deslocamento deve ter de 1 a 5000 ms')
        lengths = [duration(path) for path in (args.audio, args.video)]
        total = min(lengths)
        windows = []
        for start in range(0, int(total), args.window_seconds):
            remaining = total - start
            if remaining < 1:
                break
            length = min(args.window_seconds, remaining)
            row = {'start_seconds': start, 'duration_seconds': length, **correlate(
                decode(args.audio, start, length), decode(args.video, start, length), args.max_shift_ms)}
            windows.append(row)
            print(json.dumps(row), flush=True)
        report = {
            'format': 'tbs.media-correlation', 'schema_version': 1,
            'created_at': datetime.now(timezone.utc).isoformat(),
            'method': 'cross-correlation-8000hz-mono', 'numpy_version': np.__version__,
            'audio': {'path': str(args.audio.resolve()), 'sha256': sha256(args.audio), 'duration_seconds': lengths[0]},
            'video': {'path': str(args.video.resolve()), 'sha256': sha256(args.video), 'duration_seconds': lengths[1]},
            'offset_definition': 'Vídeo no tempo t + offset corresponde ao áudio no tempo t.',
            'limits': ['Mede semelhança de sinal e deslocamento entre mídias. Não reconhece palavras nem valida o alinhamento da transcrição VTT.',
                       'Silêncio, sinais periódicos e codificação podem limitar a medida. O tamanho da janela e a faixa de deslocamento ficam explícitos.'],
            'window_seconds': args.window_seconds, 'max_shift_ms': args.max_shift_ms,
            'windows': windows,
        }
        with args.output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    except KeyboardInterrupt:
        parser.exit(130, 'Comparação cancelada; relatório final não gravado.\n')
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Não foi possível comparar as mídias: {error}\n')


if __name__ == '__main__':
    main()
