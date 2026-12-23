"""Player e exportação compartilham os mesmos intervalos de legenda da fonte."""
from base64 import b64encode
from collections import defaultdict
from fractions import Fraction
from html import escape, unescape
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from time import monotonic
import uuid

from .readable_vtt import INLINE_TIMESTAMP, MARKUP, TICKS_PER_MS


VISIBLE_WORDS = 15


def latest_words(text: str) -> str:
    parts = text.rsplit(maxsplit=VISIBLE_WORDS)
    if len(parts) > VISIBLE_WORDS:
        # Mantém as quebras de linha e os espaços do trecho que fica em tela.
        return text[len(parts[0]):].lstrip()
    return text


def caption_text(text: str) -> str:
    return "\n".join(line for raw in text.splitlines() if (line := raw.strip()))


def inline_milliseconds(tag: str) -> int:
    clock, millis = tag[1:-1].split(".")
    total = 0
    for part in clock.split(":"):
        total = 60 * total + int(part)
    return 1000 * total + int(millis)


def cue_updates(text: str, start: int, end: int):
    instant = start
    offset = 0
    visible = ""
    for match in INLINE_TIMESTAMP.finditer(text):
        next_time = inline_milliseconds(match[0])
        # O WebVTT exige marcas crescentes e dentro do intervalo do bloco.
        if not instant < next_time < end:
            continue
        visible = latest_words(visible + unescape(MARKUP.sub("", text[offset:match.start()])))
        yield instant, caption_text(visible)
        instant = next_time
        offset = match.end()
    yield instant, caption_text(visible + unescape(MARKUP.sub("", text[offset:])))


def caption_windows(path):
    from yt_dlp.webvtt import CueBlock, parse_fragment

    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("A legenda ultrapassa 16 MB.")
    blocks = parse_fragment(path.read_bytes())
    changes = defaultdict(list)
    progressive = False
    previous_start = -1
    for index, cue in enumerate(blocks):
        if not isinstance(cue, CueBlock):
            continue
        if cue.start < previous_start or cue.end <= cue.start:
            raise ValueError("Há intervalos inválidos ou fora de ordem no VTT.")
        previous_start = cue.start
        start, end = cue.start // TICKS_PER_MS, cue.end // TICKS_PER_MS
        for instant, text in cue_updates(cue.text, start, end):
            progressive |= instant != start
            changes[instant].append((index, text))
        changes[end].append((index, None))
    active = {}
    windows = []
    previous = 0
    for instant in sorted(changes):
        text = "\n".join(filter(None, active.values()))
        if progressive:
            text = latest_words(text)
        if text and previous < instant:
            if windows and windows[-1][1] == previous and windows[-1][2] == text:
                windows[-1][1] = instant
            else:
                windows.append([previous, instant, text])
        for index, text in changes[instant]:
            if text is None:
                active.pop(index, None)
            else:
                active[index] = text
        previous = instant
    if not windows:
        raise ValueError("O VTT não contém legendas com tempo.")
    return windows


def timestamp(ms):
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{ms:03}"


def clip_subtitles(windows, start, end):
    chunks = []
    for left, right, text in windows:
        left, right = max(left, start), min(right, end)
        if left < right:
            chunks.append(f"{timestamp(left-start)} --> {timestamp(right-start)}\n{escape(text, quote=False)}\n\n")
    return "WEBVTT\n\n" + "".join(chunks) if chunks else ""


def probe(video):
    from .clip_design import HEIGHT, VIDEO_HEIGHT, VIDEO_WIDTH

    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries",
        "format=duration:stream=codec_type,width,height,sample_aspect_ratio:stream_side_data=rotation",
        "-of", "json", str(video)]))
    stream = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if not stream:
        raise ValueError("O arquivo não contém vídeo.")
    pixel_ratio = stream.get("sample_aspect_ratio", "1:1")
    if pixel_ratio in ("N/A", "0:1"):
        pixel_ratio = "1:1"
    ratio = Fraction(stream["width"], stream["height"]) * Fraction(pixel_ratio.replace(":", "/"))
    rotation = next((s["rotation"] for s in stream.get("side_data_list", []) if "rotation" in s), 0)
    if abs(rotation) % 180 == 90:
        ratio = 1 / ratio
    fitted_height = max(2, 2 * round(min(VIDEO_HEIGHT, VIDEO_WIDTH / ratio) / 2))
    fitted_width = max(2, 2 * round(min(VIDEO_WIDTH, VIDEO_HEIGHT * ratio) / 2))
    layout = {"caption_bottom": (HEIGHT - fitted_height) // 2 + 20,
              "caption_size": 26, "caption_margin": 58,
              "video_width": fitted_width, "video_height": fitted_height}
    duration = round(float(data["format"]["duration"]) * 1000)
    return duration, any(s["codec_type"] == "audio" for s in data["streams"]), layout


def report_progress(stream, duration, notify):
    started = monotonic()
    processed = 0
    for line in stream:
        key, _, value = line.strip().partition("=")
        if key == "out_time_us" and value.isdigit():
            processed = min(duration, max(processed, int(value)))
        if key != "progress":
            continue
        percent = 99 if value == "end" else min(99, processed * 100 // duration)
        remaining = None
        if 0 < processed < duration and value != "end":
            remaining = max(1, round((monotonic() - started) * (duration - processed) / processed))
        notify(percent, remaining)


def run_encoder(cmd, work, cancelled, notify, duration):
    with (work / "ffmpeg.log").open("w+") as log:
        if cancelled.is_set():
            raise ValueError("Exportação cancelada.")
        process = subprocess.Popen(cmd, cwd=work, stderr=log, stdout=subprocess.PIPE, text=True)
        reader = threading.Thread(target=report_progress,
                                  args=(process.stdout, duration, notify))
        reader.start()
        try:
            while process.poll() is None:
                if cancelled.wait(.1):
                    raise ValueError("Exportação cancelada.")
            if process.returncode:
                log.seek(0)
                raise ValueError("Falha no FFmpeg ao gerar o MP4. " + log.read(1500))
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
            reader.join()
            process.stdout.close()


def render(root, video, audio, track, start, end, cancelled, notify=lambda percent, remaining: None, anchor="", outro=None, caption_position=None, caption_scale=100):
    from .clip_design import HEIGHT, WIDTH, clip_frame

    if type(caption_scale) is not int or not 50 <= caption_scale <= 200:
        raise ValueError("O tamanho da legenda deve ficar entre 50% e 200%.")
    if outro is not None:
        from .clip_outro import validate
        validate(outro)
    notify(0, None)
    if cancelled.is_set():
        raise ValueError("Exportação cancelada.")
    duration, embedded_audio, layout = probe(video)
    if not 0 <= start < end <= duration:
        raise ValueError("Confira o início e o fim do corte dentro da duração do vídeo.")
    subtitles = clip_subtitles(caption_windows(track), start, end)
    encoders = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True)
    codec = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"] if "libx264 " in encoders
             else ["-c:v", "libopenh264", "-b:v", "5M"])
    destination = root / "Cortes"
    if destination.is_symlink():
        raise ValueError("A pasta Cortes precisa estar dentro do material.")
    destination.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        work = Path(tmp)
        clip_frame(root, anchor).save(work / "frame.png")
        foreground = f"[0:v:0]fps=30,scale={layout['video_width']}:{layout['video_height']},setsar=1[video]"
        compose = "[{background}:v:0][video]overlay=(W-w)/2:(H-h)/2:shortest=1"
        if subtitles:
            (work / "captions.vtt").write_text(subtitles, encoding="utf-8")
            margin = layout["caption_margin"]
            # Com Noto Sans, a unidade ASS corresponde à altura da linha, usada também na prévia.
            font_size = layout["caption_size"] * 1.5 * caption_scale / 100
            style = (f"PlayResX={WIDTH},PlayResY={HEIGHT},FontName=Noto Sans,"
                     f"FontSize={font_size:g},MarginL={margin},MarginR={margin},"
                     f"MarginV={layout['caption_bottom']},Alignment=2,WrapStyle=1,"
                     "BorderStyle=3,Outline=3,Shadow=0,OutlineColour=&H40000000")
            subtitle_file = "captions.vtt"
            if caption_position is not None:
                import math
                if (not isinstance(caption_position, dict) or any(
                        type(caption_position.get(axis)) not in (int, float)
                        or not math.isfinite(caption_position[axis]) or not 0 <= caption_position[axis] <= 100
                        for axis in ("x", "y"))):
                    raise ValueError("Posição da legenda inválida.")
                ass = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(work / subtitle_file),
                                               "-f", "ass", "-"], text=True)
                x = (WIDTH - layout["video_width"]) / 2 + layout["video_width"] * caption_position["x"] / 100
                y = (HEIGHT - layout["video_height"]) / 2 + layout["video_height"] * caption_position["y"] / 100
                lines = []
                for line in ass.splitlines():
                    if line.startswith("Dialogue:"):
                        fields = line.split(",", 9)
                        fields[9] = "{\\pos(%g,%g)}" % (x, y) + fields[9]
                        line = ",".join(fields)
                    lines.append(line)
                subtitle_file = "captions.ass"
                (work / subtitle_file).write_text("\n".join(lines) + "\n", encoding="utf-8")
            compose += f",subtitles={subtitle_file}:force_style='{style}'"
        seek = ["-protocol_whitelist", "file", "-ss", f"{start / 1000:.3f}"]
        inputs = [*seek, "-i", str(video)]
        audio_map = "0:a:0?"
        background = 1
        if not embedded_audio and audio:
            inputs.extend([*seek, "-i", str(audio)])
            audio_map = "1:a:0"
            background = 2
        inputs.extend(["-loop", "1", "-framerate", "30", "-i", "frame.png"])
        filters = f"{foreground};{compose.format(background=background)}[out]"
        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
               "-progress", "pipe:1", "-stats_period", "0.25", *inputs,
               "-t", f"{(end-start)/1000:.3f}", "-map", "[out]", "-map", audio_map,
               "-filter_complex", filters, *codec, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", "clip.mp4"]
        run_encoder(cmd, work, cancelled,
                    lambda p, eta: notify(p * 70 // 100, None) if outro is not None else notify(p, eta), (end - start) * 1000)
        if outro is not None:
            from PIL import Image
            from .clip_outro import DURATION, transition_frame, validate
            import os

            validate(outro)
            subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-0.04", "-i", str(work / "clip.mp4"),
                            "-frames:v", "1", str(work / "last.png")], check=True)
            with Image.open(work / "last.png") as last:
                for index in range(round(DURATION * 30)):
                    if cancelled.is_set():
                        raise ValueError("Exportação cancelada.")
                    path = work / f"outro-{index:03}.png"
                    if index > 22:
                        os.link(work / "outro-022.png", path)
                    else:
                        transition_frame(outro, last, index / 30).save(path)
            total = (end - start) / 1000 + DURATION
            finish = ["ffmpeg", "-nostdin", "-v", "error", "-progress", "pipe:1", "-i", "clip.mp4",
                      "-framerate", "30", "-i", "outro-%03d.png", "-filter_complex",
                      "[0:v]setsar=1[v];[1:v]setsar=1[o];[v][o]concat=n=2:v=1:a=0[out]",
                      "-map", "[out]"]
            if embedded_audio or audio:
                finish += ["-map", "0:a:0", "-af", "apad"]
            finish += ["-t", str(total), *codec, "-pix_fmt", "yuv420p", "-c:a", "aac",
                       "-movflags", "+faststart", "finished.mp4"]
            run_encoder(finish, work, cancelled, lambda p, eta: notify(70 + p * 29 // 100, eta),
                        round(total * 1000000))
            (work / "finished.mp4").replace(work / "clip.mp4")
        if cancelled.is_set():
            raise ValueError("Exportação cancelada.")
        output = destination / f"{video.stem}-{start}-{end}-{uuid.uuid4().hex[:10]}.mp4"
        (work / "clip.mp4").rename(output)
        return str(output)


def main():
    action, *args = sys.argv[1:]
    if action == "captions":
        result = caption_windows(Path(args[0]))
    elif action == "probe":
        from .clip_design import credits

        video, root = map(Path, args)
        title, thumbnail = credits(root)
        result = [*probe(video), {"title": title, "has_thumbnail": thumbnail is not None}]
    elif action == "frame":
        from .clip_design import clip_frame

        root, anchor = args
        frame = BytesIO()
        clip_frame(Path(root), anchor).save(frame, format="PNG")
        result = "data:image/png;base64," + b64encode(frame.getvalue()).decode("ascii")
    elif action == "outro":
        from .clip_outro import card
        image = BytesIO()
        from PIL import Image
        selection = json.loads(args[0])
        sheet = Image.new("RGB", (2160, 2560))
        for index in range(24):
            sheet.paste(card(selection, index / 30).resize((360, 640), Image.Resampling.LANCZOS),
                        ((index % 6) * 360, (index // 6) * 640))
        sheet.save(image, format="PNG")
        result = "data:image/png;base64," + b64encode(image.getvalue()).decode("ascii")
    elif action == "render":
        root, video, audio, track, start, end, anchor, outro, caption_position, caption_scale = args
        cancelled = threading.Event()
        def watch():
            # Fechar o pipe ao cancelar, fechar a aba ou sair encerra a renderização.
            sys.stdin.buffer.raw.read(1)
            cancelled.set()
        threading.Thread(target=watch, daemon=True).start()
        def notify(percent, remaining):
            print(json.dumps({"event": "progress", "percent": percent, "remainingSeconds": remaining}), flush=True)

        result = render(Path(root), Path(video), Path(audio) if audio else None,
                        Path(track), int(start), int(end), cancelled, notify, anchor, json.loads(outro), json.loads(caption_position), int(caption_scale))
        result = {"event": "result", "path": result}
    else:
        raise ValueError("Operação desconhecida.")
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as error:
        sys.exit(f"Arquivo ou ferramenta ausente: {error.filename}. Confira FFmpeg e FFprobe.")
    except Exception as error:
        sys.exit(str(error))
