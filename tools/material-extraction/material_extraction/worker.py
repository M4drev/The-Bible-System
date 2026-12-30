"""Adaptador yt-dlp em subprocesso. JSON na entrada e eventos JSON na saída."""

import copy
import json
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

from .domain import (Options, format_size, select_transcript_tracks, supports_transcript_language,
                     video_selector, video_source)
from .process import is_forbidden_media_error, is_rate_limit_error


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


def media_format_selector(kind: str, video_quality: str = "Não baixar vídeo") -> str:
    if kind == "audio":
        return "bestaudio/best"
    quality = video_quality if video_quality != "Não baixar vídeo" else "Melhor disponível"
    selector = video_selector(quality)
    if os.environ.get("TBS_ANDROID_RUNTIME"):
        # H.264/AAC em MP4 pode ser decodificado por hardware nos aparelhos de referência.
        video_part, fallback = selector.split("/")
        return (video_part.replace("+bestaudio", "[vcodec^=avc1]+bestaudio[acodec^=mp4a]")
                + "/" + fallback + "[vcodec^=avc1]/" + selector)
    return selector


def is_youtube_video_info(info: dict) -> bool:
    extractor = str(info.get("extractor_key") or info.get("extractor") or "").lower()
    if extractor != "youtube":
        return False
    try:
        video_source(str(info.get("id", "")))
    except ValueError:
        return False
    return True


def prepare_cached_info(info: dict) -> dict:
    cached = copy.deepcopy(info)
    cached.pop("requested_subtitles", None)
    cached.pop("requested_downloads", None)
    cached.pop("requested_formats", None)
    cached["subtitles"] = {}
    cached["automatic_captions"] = {}
    return cached


def clear_partial_files(destination: Path) -> None:
    for entry in destination.iterdir():
        if entry.is_file():
            entry.unlink()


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
                selector = media_format_selector("video", chosen.video)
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
        cached_info = prepare_cached_info(info)
        destination = Path(request["destination"])
        options.update(outtmpl=str(destination / "content.%(ext)s"),
                       progress_hooks=[progress])
        if request["kind"] == "transcript":
            track = request["track"]
            if not select_transcript_tracks([track], cached_info.get("language")):
                raise ValueError("As transcrições estão limitadas a português do Brasil (pt-BR).")
            field = "subtitles" if track["kind"] == "published" else "automatic_captions"
            cached_info[field] = {track["language"]: track["variants"]}
            options.update(skip_download=True, writesubtitles=field == "subtitles",
                           writeautomaticsub=field == "automatic_captions",
                           subtitleslangs=["all"], subtitlesformat="vtt/best",
                           sleep_interval_subtitles=5, retries=0,
                           postprocessors=[{"key": "FFmpegSubtitlesConvertor", "format": "vtt"}])
            with yt_dlp.YoutubeDL(options) as ydl:
                ydl.process_ie_result(cached_info, download=True)
            return {"ok": True}
        youtube_media = is_youtube_video_info(info)
        fallback_selector = media_format_selector(request["kind"], request.get("video", "Melhor disponível"))
        options["format"] = f"{request['format_id']}/{fallback_selector}" if youtube_media else request["format_id"]
        options["merge_output_format"] = "mp4" if os.environ.get("TBS_ANDROID_RUNTIME") else "mkv"
        audio = request.get("audio", "")
        if request["kind"] == "audio":
            options["postprocessors"] = [{"key": "FFmpegExtractAudio",
                "preferredcodec": "mp3" if audio.startswith("MP3") else "best",
                "preferredquality": audio.split()[1] if audio.startswith("MP3") else "5"}]
        try:
            selection = None
            if youtube_media:
                with yt_dlp.YoutubeDL(base_options() | {"format": options["format"]}) as selector_ydl:
                    preview = selector_ydl.process_ie_result(copy.deepcopy(cached_info), download=False)
                    if preview.get("format_id") != request["format_id"]:
                        selection = selected_summary(preview)
            with yt_dlp.YoutubeDL(options) as ydl:
                ydl.process_ie_result(cached_info, download=True)
            return {"ok": True, **({"selection": selection} if selection else {})}
        except Exception as error:
            if not (youtube_media and is_forbidden_media_error(error)):
                raise
            clear_partial_files(destination)
            emit("log", "Sessão de mídia recusada pelo YouTube (HTTP 403); renovando URLs do vídeo para nova tentativa…")
            source = video_source(str(info["id"]))
            refresh_options = copy.deepcopy(options)
            refresh_options["format"] = f"{request['format_id']}/{fallback_selector}"
            with yt_dlp.YoutubeDL(refresh_options) as refresh_ydl:
                fresh_raw = refresh_ydl.extract_info(source.url, download=False)
                if not fresh_raw or fresh_raw.get("_type", "video") != "video":
                    raise ValueError("A fonte não é um vídeo disponível.")
                if fresh_raw.get("id") != source.id:
                    raise ValueError("A fonte retornou um identificador diferente do vídeo solicitado.")
                if fresh_raw.get("is_live") or fresh_raw.get("live_status") == "is_upcoming":
                    raise ValueError("Aguarde o encerramento da transmissão para preservar a linha do tempo.")
                selection = selected_summary(fresh_raw)
                sanitized_fresh = refresh_ydl.sanitize_info(fresh_raw)
                refresh_ydl.process_ie_result(prepare_cached_info(fresh_raw), download=True)
            return {"ok": True, "selection": selection, "info": sanitized_fresh}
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
