"""Adaptador yt-dlp em subprocesso. JSON na entrada e eventos JSON na saída."""

import copy
import json
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

from .domain import (Options, format_size, select_transcript_tracks, supports_transcript_language,
                     video_selector, video_source)
from .process import is_rate_limit_error


def emit(event, value, **details):
    print(json.dumps({"event": event, "value": value, **details}, ensure_ascii=False), flush=True)


class Logger:
    def debug(self, message):
        if not message.startswith("[debug]"):
            emit("log", message)

    def info(self, message):
        emit("log", message)

    def warning(self, message):
        emit("log", "Aviso: " + message)

    def error(self, message):
        emit("log", "Erro: " + message)


def progress(data):
    total = data.get("total_bytes") or data.get("total_bytes_estimate")
    if total:
        emit("progress", min(100, data.get("downloaded_bytes", 0) / total * 100))


def base_options():
    options = {"logger": Logger(), "noprogress": True, "socket_timeout": 20,
            "retries": 2, "fragment_retries": 2, "extractor_retries": 2,
            "windowsfilenames": True, "noplaylist": True,
            "overwrites": False, "continuedl": True, "cachedir": False}
    if os.environ.get("TBS_ANDROID_RUNTIME"):
        options["js_runtimes"] = {"quickjs": {"path": str(Path(os.environ["TBS_ANDROID_RUNTIME"]) / "bin/qjs")}}
        options["merge_output_format"] = "mp4"
    return options


def tracks_from(info):
    tracks = []
    for field, kind in (("subtitles", "published"), ("automatic_captions", "automatic")):
        for language, variants in (info.get(field) or {}).items():
            if not supports_transcript_language(language, info.get("language")) or not variants:
                continue
            # Preferir VTT nativo. Outros formatos são convertidos explicitamente.
            variant = next((v for v in variants if v.get("ext") == "vtt"), variants[0])
            query = parse_qs(urlparse(variant.get("url", "")).query)
            translated = bool(query.get("tlang"))
            asr = query.get("kind") == ["asr"]
            generation = "automatic_translation" if translated else (
                "automatic_transcription" if asr else ("unknown" if kind == "automatic" else "published"))
            tracks.append({"language": language, "kind": kind, "name": variant.get("name"),
                           "generation": generation, "source_language": query.get("lang", [None])[0],
                           "source_format": variant.get("ext"), "variants": variants})
    return select_transcript_tracks(tracks, info.get("language"))


def selected_summary(info):
    size, approximate = format_size(info)
    return {"format_id": info["format_id"], "size": size, "approximate": approximate,
            "ext": info.get("ext"), "height": info.get("height"),
            "acodec": info.get("acodec"), "vcodec": info.get("vcodec")}


def fetch_thumbnail(ydl, url, destination: Path):
    from io import BytesIO
    from PIL import Image, UnidentifiedImageError

    max_bytes = 16 * 1024 * 1024
    if not isinstance(url, str) or urlparse(url).scheme not in {"https", "http"}:
        raise ValueError("A fonte não informou uma miniatura disponível.")
    with ydl.urlopen(url) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("A miniatura ultrapassa 16 MB.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 20_000_000:
                raise ValueError("A resolução da miniatura é maior que o limite suportado.")
            extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image.format]
            image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("A fonte retornou uma miniatura inválida.") from error
    (destination / f"content.{extension}").write_bytes(data)


def execute(request):
    import yt_dlp
    from yt_dlp.globals import plugin_dirs

    plugin_dirs.value = []
    options = base_options()
    action = request["action"]
    if action == "playlist":
        options.update(extract_flat="in_playlist", ignoreerrors=True, noplaylist=False)
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(request["url"], download=False)
        if not info or info.get("_type") not in {"playlist", "multi_video"}:
            raise ValueError("Não foi possível listar a playlist.")
        entries = []
        for index, item in enumerate(info.get("entries") or [], 1):
            if not item:
                continue
            try:
                source = video_source(item.get("id", ""))
            except ValueError:
                continue
            entries.append({"id": source.id, "title": item.get("title") or source.id,
                            "index": index, "availability": item.get("availability")})
        return {"title": info.get("title") or "Playlist", "entries": entries}
    if action == "inspect":
        chosen = Options(**request["options"])
        options["format"] = "bestaudio/best"
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(request["url"], download=False)
            if not info or info.get("_type", "video") != "video":
                raise ValueError("A fonte não é um vídeo disponível.")
            if info.get("is_live") or info.get("live_status") == "is_upcoming":
                raise ValueError("Aguarde o encerramento da transmissão para preservar a linha do tempo.")
            media = {}
            if chosen.audio != "Não baixar áudio":
                media["audio"] = selected_summary(info)
            if chosen.video != "Não baixar vídeo":
                selector = video_selector(chosen.video)
                if os.environ.get("TBS_ANDROID_RUNTIME"):
                    # H.264/AAC em MP4 pode ser decodificado por hardware nos aparelhos de referência.
                    video_part, fallback = selector.split("/")
                    selector = (video_part.replace("+bestaudio", "[vcodec^=avc1]+bestaudio[acodec^=mp4a]")
                                + "/" + fallback + "[vcodec^=avc1]/" + selector)
                video_options = base_options() | {"format": selector}
                with yt_dlp.YoutubeDL(video_options) as video_ydl:
                    selected = video_ydl.process_ie_result(copy.deepcopy(info), download=False)
                    media["video"] = selected_summary(selected)
            return {"info": ydl.sanitize_info(info), "media": media, "tracks": tracks_from(info),
                    "extractor_version": yt_dlp.version.__version__}
    if action == "fetch":
        if request["kind"] == "thumbnail":
            with yt_dlp.YoutubeDL(options) as ydl:
                fetch_thumbnail(ydl, request.get("thumbnail"), Path(request["destination"]))
            return {"ok": True}
        info = request["info"]
        # Nenhuma configuração global do yt-dlp é lida e nenhum plugin é carregado.
        info.pop("requested_subtitles", None)
        info.pop("requested_downloads", None)
        info.pop("requested_formats", None)
        info["subtitles"] = {}
        info["automatic_captions"] = {}
        destination = Path(request["destination"])
        options.update(outtmpl=str(destination / "content.%(ext)s"),
                       progress_hooks=[progress])
        if request["kind"] == "transcript":
            track = request["track"]
            if not select_transcript_tracks([track], info.get("language")):
                raise ValueError("As transcrições estão limitadas a português do Brasil (pt-BR).")
            field = "subtitles" if track["kind"] == "published" else "automatic_captions"
            info[field] = {track["language"]: track["variants"]}
            options.update(skip_download=True, writesubtitles=field == "subtitles",
                           writeautomaticsub=field == "automatic_captions",
                           subtitleslangs=["all"], subtitlesformat="vtt/best",
                           sleep_interval_subtitles=5, retries=0,
                           postprocessors=[{"key": "FFmpegSubtitlesConvertor", "format": "vtt"}])
        else:
            options["format"] = request["format_id"]
            options["merge_output_format"] = "mp4" if os.environ.get("TBS_ANDROID_RUNTIME") else "mkv"
            audio = request.get("audio", "")
            if request["kind"] == "audio":
                options["postprocessors"] = [{"key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3" if audio.startswith("MP3") else "best",
                    "preferredquality": audio.split()[1] if audio.startswith("MP3") else "5"}]
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.process_ie_result(info, download=True)
        return {"ok": True}
    raise ValueError("Operação desconhecida.")


def main():
    try:
        result = execute(json.load(sys.stdin))
        emit("result", result)
    except Exception as error:
        emit("error", str(error), code="rate_limited" if is_rate_limit_error(error) else "extraction_failed")
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
