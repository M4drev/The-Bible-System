"""Casos de uso de preparação e obtenção; independentes da interface Tk."""

from dataclasses import asdict
from pathlib import Path
import shutil

from .domain import Options, Source, select_transcript_tracks, size_label, video_source
from .process import Cancelled, RateLimited
from .storage import Extraction


class MaterialService:
    def __init__(self, runner, emit):
        self.runner = runner
        self.emit = emit

    def playlist(self, source: Source) -> dict:
        return self.runner.request({"action": "playlist", "url": source.url})

    def inspect(self, source: Source, options: Options) -> dict:
        result = self.runner.request({"action": "inspect", "url": source.url,
                                      "options": asdict(options)})
        if result["info"].get("id") != source.id:
            raise ValueError("A fonte retornou um identificador diferente do vídeo solicitado.")
        result["options"] = asdict(options)
        return result

    def prepare(self, sources: list[Source], options: Options) -> tuple[list[dict], list[str]]:
        plans, failures = [], []
        for index, source in enumerate(sources, 1):
            self.runner.check()
            self.emit("status", f"Consultando formatos e faixas: {index}/{len(sources)}")
            try:
                plans.append(self.inspect(source, options))
            except Cancelled:
                raise
            except RateLimited:
                raise
            except Exception as error:
                failures.append(f"{source.url}: {error}")
                self.emit("log", failures[-1])
        return plans, failures

    def download(self, plans: list[dict], root: Path) -> dict:
        totals = {"complete": 0, "partial": 0, "failed": 0, "not_started": 0, "rate_limited": False}
        root = root.expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        for index, plan in enumerate(plans, 1):
            self.runner.check()
            plan = {**plan, "tracks": select_transcript_tracks(plan["tracks"], plan["info"].get("language"))}
            info = plan["info"]
            video_source(info["id"])
            self.emit("status", f"Vídeo {index}/{len(plans)}: {info.get('title', info['id'])}")
            run = Extraction(root, plan)
            rate_limited = False
            self.emit("log", f"Pasta da extração: {run.path}")
            try:
                jobs = []
                for kind, selection in plan["media"].items():
                    jobs.append((kind, kind, {"format_id": selection["format_id"],
                                              "audio": plan["options"]["audio"],
                                              "video": plan["options"]["video"]},
                                 {"selection": selection, "language": info.get("language")}))
                if plan["options"]["subtitles"]:
                    for track_index, track in enumerate(plan["tracks"], 1):
                        relative = f"transcripts/{track['kind']}/{track_index:04d}"
                        metadata = {k: v for k, v in track.items() if k not in {"variants", "kind"}}
                        metadata["track_kind"] = track["kind"]
                        metadata["track_id"] = f"youtube:{info['id']}:{track['kind']}:{track['language']}"
                        jobs.append(("transcript", relative, {"track": track}, metadata))
                    if not plan["tracks"]:
                        issue = "O YouTube não anunciou uma transcrição compatível com português do Brasil para este vídeo."
                        run.manifest["issues"].append(issue)
                        self.emit("log", issue)
                if "video" in plan["media"]:
                    thumbnail = info.get("thumbnail")
                    jobs.append(("thumbnail", "thumbnail", {"thumbnail": thumbnail},
                                 {"source_url": thumbnail}))
                for job_index, (kind, relative, extra, metadata) in enumerate(jobs, 1):
                    self.runner.check()
                    directory = run.path / relative
                    directory.mkdir(parents=True)
                    label = {"audio": "áudio", "video": "vídeo", "transcript": "VTT",
                             "thumbnail": "miniatura"}[kind]
                    origin = {"published": "publicada", "automatic": "automática"}.get(
                        metadata.get("track_kind"), "")
                    self.emit("status", f"Vídeo {index}/{len(plans)} · arquivo {job_index}/{len(jobs)} · "
                              f"{label} {origin} {metadata.get('language') or ''}")
                    self.emit("progress", 0)
                    try:
                        response = self.runner.request({"action": "fetch", "info": info, "kind": kind,
                                                        "destination": str(directory), **extra})
                        if isinstance(response, dict):
                            refreshed = response.get("info")
                            if isinstance(refreshed, dict) and refreshed.get("id") == info["id"]:
                                info = refreshed
                            if kind in {"audio", "video"} and isinstance(response.get("selection"), dict):
                                metadata = {**metadata, "selection": response["selection"]}
                                run.manifest["media_selection"][kind] = response["selection"]
                        run.record_files(directory, kind, metadata, self.runner.check)
                    except Cancelled:
                        raise
                    except RateLimited as error:
                        run.manifest["issues"].append(f"{relative}: {error}")
                        run.manifest["not_attempted"] = [job[1] for job in jobs[job_index:]]
                        rate_limited = True
                        self.emit("log", "Lote interrompido por HTTP 429. Aguarde antes de tentar novamente; "
                                  "os arquivos já obtidos foram preservados.")
                        break
                    except Exception as error:
                        issue = f"{relative}: {error}"
                        run.manifest["issues"].append(issue)
                        run.save()
                        self.emit("log", "Falha: " + issue)
                status = "complete" if not run.manifest["issues"] else (
                    "partial" if run.manifest["files"] else "failed")
                run.finish(status)
                totals[status] += 1
                if rate_limited:
                    totals["rate_limited"] = True
                    totals["not_started"] = len(plans) - index
                    return totals
            except Cancelled:
                run.finish("cancelled")
                raise
            except Exception as error:
                run.manifest["issues"].append(str(error))
                run.finish("failed")
                totals["failed"] += 1
                self.emit("log", f"Erro neste vídeo: {error}")
        return totals


def estimate(plans: list[dict]) -> str:
    lines = []
    totals = {"audio": 0, "video": 0}
    unknown = {"audio": 0, "video": 0}
    for plan in plans:
        parts = []
        for kind, selection in plan["media"].items():
            size = selection["size"]
            if size is None:
                unknown[kind] += 1
            else:
                totals[kind] += size
            qualifier = "aprox. " if selection["approximate"] else ""
            label = {"audio": "áudio", "video": "vídeo"}[kind]
            parts.append(f"{label}: {qualifier}{size_label(size)}")
        captions = len(plan["tracks"]) if plan["options"]["subtitles"] else 0
        parts.append(f"{captions} VTT (tamanho desconhecido)")
        if "video" in plan["media"]:
            parts.append("miniatura do vídeo")
        lines.append(f"• {plan['info'].get('title', plan['info']['id'])}\n  " + " · ".join(parts))
        if plan["options"]["subtitles"]:
            if not captions:
                lines.append("  Transcrição em português do Brasil indisponível; a extração ficará incompleta.")
            else:
                origins = {"published": "publicada", "automatic": "automática"}
                lines.append("  Faixas: " + "; ".join(f"{origins[t['kind']]} ({t['language']})" for t in plan["tracks"]))
    lines.append(f"\nÁudio a transferir: {size_label(totals['audio'])}; "
                 f"vídeo adicional a transferir: {size_label(totals['video'])}.")
    if any(unknown.values()):
        lines.append("Há mídias sem tamanho informado; o total acima está incompleto.")
    mp3_total = sum(int(float(p["info"].get("duration") or 0) * int(p["options"]["audio"].split()[1]) * 1000 / 8)
                    for p in plans if p["options"]["audio"].startswith("MP3"))
    if mp3_total:
        lines.append(f"MP3 final estimado: {size_label(mp3_total)}. A fonte também é baixada para conversão.")
    lines.append("Vídeo inclui áudio e ocupa espaço adicional ao áudio separado. "
                 "Conversão/união exige espaço temporário extra; estimativas não são limites máximos.")
    lines.append("Cada execução cria uma nova revisão. Arquivos anteriores permanecem intactos.")
    return "\n".join(lines)


def check_tools(options: Options) -> None:
    import importlib.util

    if importlib.util.find_spec("yt_dlp") is None:
        raise ValueError('Instale as dependências: python3 -m pip install -r requirements.txt')
    if options.video != "Não baixar vídeo" and importlib.util.find_spec("PIL") is None:
        raise ValueError("Instale o Pillow para baixar a miniatura: python3 -m pip install -r requirements.txt")
    import os
    needed = ["qjs" if os.environ.get("TBS_ANDROID_RUNTIME") else "deno"]
    if options.audio.startswith("MP3") or options.video != "Não baixar vídeo" or options.subtitles:
        needed += ["ffmpeg", "ffprobe"]
    missing = [name for name in needed if shutil.which(name) is None]
    if missing:
        raise ValueError("Ferramentas ausentes no PATH: " + ", ".join(missing))
