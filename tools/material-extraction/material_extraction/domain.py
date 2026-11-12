"""Opções, identidades e validação das entradas de obtenção."""

from dataclasses import dataclass
import re
from urllib.parse import parse_qs, urlparse

VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
PLAYLIST_ID = re.compile(r"[A-Za-z0-9_-]{10,150}\Z")
CANDIDATE = re.compile(
    r"(?<![\w.@/-])(?:https?://)?(?:[\w-]+\.)*(?:youtube\.com|youtube-nocookie\.com|youtu\.be)/[^\s<>\"'`]+",
    re.IGNORECASE,
)
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
         "youtube-nocookie.com", "www.youtube-nocookie.com", "youtu.be", "www.youtu.be"}
TRANSCRIPT_LANGUAGES = ("pt", "es", "en")


def supports_transcript_language(language: str) -> bool:
    """Aceita os três idiomas escolhidos e suas variantes regionais/de origem."""
    return re.fullmatch(r"(?:pt|es|en)(?:[-_][A-Za-z0-9]+)*", language, re.IGNORECASE) is not None


@dataclass(frozen=True)
class Source:
    kind: str
    id: str

    @property
    def url(self) -> str:
        if self.kind == "playlist":
            return f"https://www.youtube.com/playlist?list={self.id}"
        return f"https://www.youtube.com/watch?v={self.id}"


def video_source(video_id: str) -> Source:
    if not VIDEO_ID.fullmatch(video_id):
        raise ValueError("Identificador de vídeo inválido.")
    return Source("video", video_id)


def parse_links(text: str, expand_watch_playlists: bool = True) -> tuple[list[Source], list[str]]:
    sources, ignored = [], []
    for match in CANDIDATE.finditer(text):
        raw = match.group().rstrip(".,;:!?)]}>*")
        url = urlparse(raw if "://" in raw else "https://" + raw)
        if url.hostname not in HOSTS or url.username or url.password or ":" in url.netloc:
            ignored.append(raw)
            continue
        parts = url.path.strip("/").split("/")
        query = parse_qs(url.query)
        playlist = query.get("list", [""])[0]
        video = ""
        if url.hostname in {"youtu.be", "www.youtu.be"}:
            video = parts[0]
        elif parts[0] == "watch":
            video = query.get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed", "v"}:
            video = parts[1]
        source = None
        if PLAYLIST_ID.fullmatch(playlist) and (parts[0] == "playlist" or (video and expand_watch_playlists)):
            source = Source("playlist", playlist)
        elif VIDEO_ID.fullmatch(video):
            source = video_source(video)
        if source is None:
            ignored.append(raw)
        elif source not in sources:
            sources.append(source)
    return sources, ignored


@dataclass(frozen=True)
class Options:
    audio: str = "MP3 192 kbps"
    video: str = "Não baixar vídeo"
    subtitles: bool = True

    def __post_init__(self) -> None:
        if self.audio not in AUDIO_OPTIONS or self.video not in VIDEO_OPTIONS:
            raise ValueError("Opção de qualidade desconhecida.")
        if self.audio == AUDIO_OPTIONS[0] and self.video == VIDEO_OPTIONS[0] and not self.subtitles:
            raise ValueError("Selecione áudio, vídeo ou transcrições.")


AUDIO_OPTIONS = ("Não baixar áudio", "Original (sem reconverter)", "MP3 64 kbps",
                 "MP3 128 kbps", "MP3 192 kbps", "MP3 256 kbps", "MP3 320 kbps")
VIDEO_OPTIONS = ("Não baixar vídeo", "Até 360p", "Até 480p", "Até 720p", "Até 1080p", "Melhor disponível")


def video_selector(quality: str) -> str:
    height = re.search(r"(\d+)p", quality)
    limit = f"[height<={height[1]}]" if height else ""
    return f"bestvideo{limit}+bestaudio/best{limit}[vcodec!=none]"


def format_size(info: dict) -> tuple[int | None, bool]:
    """Soma as faixas selecionadas; distingue tamanho declarado de aproximação."""
    formats = info.get("requested_formats") or [info]
    total, approximate = 0, False
    for item in formats:
        size = item.get("filesize")
        if not size:
            size = item.get("filesize_approx")
            approximate = True
        if not size and item.get("tbr") and info.get("duration"):
            size = item["tbr"] * 1000 * info["duration"] / 8
        if not size:
            return None, True
        total += int(size)
    return total, approximate


def size_label(size: int | None) -> str:
    if size is None:
        return "tamanho desconhecido"
    return f"{size / 1_000_000:.1f} MB"
