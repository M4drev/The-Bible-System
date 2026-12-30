"""Testes determinísticos da bridge NDJSON desktop, registro de fontes e cancelamento cooperativo."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Sequence
import unittest

import sermon_rag as sr
from sermon_rag.contracts import EMBEDDING_DIMENSION

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_EXTRACTION = (
    REPO_ROOT / "tests" / "fixtures" / "sermon-rag" / "extractions" / "youtube-PrdG01Lc15X"
)


class _DeterministicEmbeddingProvider:
    """Provedor 768D determinístico e leve para testes offline da sessão da bridge."""

    model_id = sr.DEFAULT_EMBEDDING_MODEL
    dimension = EMBEDDING_DIMENSION
    max_tokens = 2048

    def _vector_for(self, text: str) -> tuple[float, ...]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw = [
            ((digest[i % len(digest)] / 255.0) * 2.0 - 1.0) + (0.05 if "lucas" in text.lower() and i == 0 else 0.0)
            for i in range(EMBEDDING_DIMENSION)
        ]
        norm = math.sqrt(sum(v * v for v in raw)) or 1.0
        return tuple(v / norm for v in raw)

    def embed_documents(
        self,
        texts: Sequence[str],
        *,
        cancel_event: threading.Event | None = None,
    ) -> tuple[tuple[float, ...], ...]:
        out: list[tuple[float, ...]] = []
        for item in texts:
            if cancel_event is not None and cancel_event.is_set():
                raise sr.RagOperationCancelled("Cancelado no embedding.")
            out.append(self._vector_for(item))
        return tuple(out)

    def embed_query(self, query: str) -> tuple[float, ...]:
        return self._vector_for(query)


def _create_synthetic_extraction(
    base_dir: Path,
    *,
    video_id: str,
    title: str,
    channel: str,
    vtt_body: str,
) -> Path:
    mat_dir = base_dir / f"youtube-{video_id}" / "extractions" / "20261229T120000Z"
    (mat_dir / "transcripts" / "published").mkdir(parents=True, exist_ok=True)
    vtt_bytes = vtt_body.encode("utf-8")
    vtt_rel = "transcripts/published/content.pt-BR.vtt"
    (mat_dir / vtt_rel).write_bytes(vtt_bytes)
    manifest = {
        "schema_version": 1,
        "created_at": "2026-12-29T12:00:00Z",
        "source": {
            "id": video_id,
            "title": title,
            "channel": channel,
            "language": "pt-BR",
        },
        "files": [
            {
                "kind": "transcript",
                "representation": "source",
                "track_kind": "published",
                "language": "pt-BR",
                "path": vtt_rel,
                "sha256": hashlib.sha256(vtt_bytes).hexdigest(),
            }
        ],
    }
    (mat_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return base_dir / f"youtube-{video_id}"


class BridgeAndCancellationTests(unittest.TestCase):
    def test_run_agy_headless_cancels_running_subprocess_promptly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_agy = Path(tmp) / "fake-slow-agy"
            pid_file = Path(tmp) / "child.pid"
            fake_agy.write_text(
                "#!/usr/bin/env python3\n"
                "import os, pathlib, time\n"
                f"pathlib.Path({str(pid_file)!r}).write_text(str(os.getpid()))\n"
                "time.sleep(30)\n",
                encoding="utf-8",
            )
            fake_agy.chmod(0o755)

            cancel = threading.Event()

            def _trigger_cancel() -> None:
                for _ in range(100):
                    if pid_file.exists():
                        break
                    time.sleep(0.02)
                cancel.set()

            timer_thread = threading.Thread(target=_trigger_cancel, daemon=True)
            timer_thread.start()

            t0 = time.perf_counter()
            with self.assertRaises(sr.RagOperationCancelled):
                sr.run_agy_headless(
                    "Teste de cancelamento",
                    "synthesis",
                    timeout_seconds=30,
                    agy_executable=str(fake_agy),
                    cancel_event=cancel,
                )
            elapsed = time.perf_counter() - t0
            self.assertLess(elapsed, 2.5)
            self.assertTrue(pid_file.exists())
            child_pid = int(pid_file.read_text(encoding="utf-8").strip())
            # Confirma que o processo filho não ficou órfão em execução.
            time.sleep(0.05)
            with self.assertRaises(ProcessLookupError):
                os.kill(child_pid, 0)

    def test_discover_extraction_folders_handles_revision_material_root_and_blocks_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            downloads = Path(tmp) / "downloads"
            downloads.mkdir()
            mat_a = _create_synthetic_extraction(
                downloads,
                video_id="VidAlpha001",
                title="Pregação Alfa",
                channel="Canal Alfa",
                vtt_body="WEBVTT\n\n00:00:01.000 --> 00:00:06.000\nGraça e paz a todos.\n",
            )
            mat_b = _create_synthetic_extraction(
                downloads,
                video_id="VidBravo002",
                title="Pregação Bravo",
                channel="Canal Bravo",
                vtt_body="WEBVTT\n\n00:00:02.000 --> 00:00:08.000\nA fé vem pelo ouvir.\n",
            )
            # Symlink dentro de downloads deve ser ignorado na varredura em lote e rejeitado se escolhido direto.
            symlink_dir = downloads / "youtube-symlink"
            symlink_dir.symlink_to(mat_a)

            from_root = sr.discover_extraction_folders(downloads)
            self.assertEqual(len(from_root), 2)

            from_material = sr.discover_extraction_folders(mat_b)
            self.assertEqual(len(from_material), 1)
            self.assertTrue((from_material[0] / "manifest.json").is_file())

            from_revision = sr.discover_extraction_folders(from_material[0])
            self.assertEqual(from_revision, from_material)

            with self.assertRaises(ValueError):
                sr.discover_extraction_folders(symlink_dir)

    def test_bridge_session_indexes_queries_cancels_cleanly_and_tracks_source_availability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data_dir = tmp_path / "rag-data"
            downloads = tmp_path / "downloads"
            downloads.mkdir()
            shutil.copytree(FIXTURE_EXTRACTION, downloads / FIXTURE_EXTRACTION.name)
            mat_extra = _create_synthetic_extraction(
                downloads,
                video_id="Rom8Gra0001",
                title="Nenhuma Condenação em Cristo",
                channel="Canal Romanos",
                vtt_body=(
                    "WEBVTT\n\n"
                    "00:00:03.000 --> 00:00:12.000\n"
                    "Portanto agora nenhuma condenação há para os que estão em Cristo Jesus.\n\n"
                    "00:00:12.500 --> 00:00:22.000\n"
                    "Porque a lei do Espírito de vida me livrou da lei do pecado e da morte.\n"
                ),
            )

            events: list[tuple[str, Any]] = []
            cond = threading.Condition()

            def emit(event: str, value: Any) -> None:
                with cond:
                    events.append((event, value))
                    cond.notify_all()

            def wait_for(target_event: str, timeout: float = 10.0) -> Any:
                deadline = time.monotonic() + timeout
                with cond:
                    while True:
                        for idx, (ev, val) in enumerate(events):
                            if ev == target_event:
                                events.pop(idx)
                                return val
                            if ev == "error" and target_event != "error":
                                events.pop(idx)
                                self.fail(f"Sessão emitiu erro inesperado: {val}")
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            self.fail(f"Timeout aguardando evento '{target_event}'.")
                        cond.wait(remaining)

            class _FakeSynthesisProvider:
                provider_id = "antigravity"

                def synthesize(self, request: sr.ports.SynthesisRequest) -> sr.ports.RawSynthesisResult:
                    if "salomão" in request.question.lower():
                        return sr.ports.RawSynthesisResult(
                            output=sr.RawSynthesisOutput(
                                status="insufficient_evidence",
                                answer=sr.REFUSAL_MESSAGE,
                                citations=(),
                            ),
                            usage=None,
                            duration_ms=12.0,
                        )
                    first_ev = request.evidence[0]
                    return sr.ports.RawSynthesisResult(
                        output=sr.RawSynthesisOutput(
                            status="answered",
                            answer="O arrependimento envolve cair em si e retornar ao Pai.",
                            citations=(
                                sr.RawLlmCitation(
                                    chunk_id=first_ev.chunk_id,
                                    video_id=first_ev.video_id,
                                ),
                            ),
                        ),
                        usage=None,
                        duration_ms=18.5,
                    )

            session = sr.RagBridgeSession(
                emit,
                data_dir=data_dir,
                embedding_provider_factory=_DeterministicEmbeddingProvider,
                synthesis_provider_factory=lambda _cancel: _FakeSynthesisProvider(),
                clock=lambda: "2026-12-29T20:00:00Z",
            )
            try:
                initial = session.build_state_snapshot()
                self.assertEqual(initial["total_videos"], 0)
                self.assertEqual(initial["total_chunks"], 0)

                session.start({
                    "action": "index",
                    "folder": str(downloads),
                    "mode": "deterministic_baseline",
                    "force": False,
                })
                completed = wait_for("index_complete")
                self.assertEqual(completed["indexed"], 2)
                self.assertEqual(completed["skipped"], 0)
                self.assertEqual(completed["state"]["total_videos"], 2)
                self.assertTrue(all(v["folder_available"] for v in completed["state"]["videos"]))

                # Reindexar sem force deve pular ambos por idempotência (source_hash idêntico).
                events.clear()
                session.start({
                    "action": "index",
                    "folder": str(downloads),
                    "mode": "deterministic_baseline",
                    "force": False,
                })
                completed_again = wait_for("index_complete")
                self.assertEqual(completed_again["indexed"], 0)
                self.assertEqual(completed_again["skipped"], 2)

                # Consulta verificada com citação resolvida do LanceDB.
                events.clear()
                session.start({
                    "action": "ask",
                    "question": "O que o filho pródigo fez ao cair em si em Lucas 15?",
                    "mode": "hybrid_rrf",
                    "top_k": 5,
                })
                ask_res = wait_for("ask_complete")
                self.assertEqual(ask_res["answer"]["status"], "answered")
                self.assertEqual(len(ask_res["answer"]["citations"]), 1)
                cit = ask_res["answer"]["citations"][0]
                self.assertGreater(cit["end_sec"], cit["start_sec"])

                # Pergunta sem evidência retorna recusa explícita sem citações.
                events.clear()
                session.start({
                    "action": "ask",
                    "question": "Qual foi o orçamento em ouro do templo de Salomão?",
                    "mode": "hybrid_rrf",
                    "top_k": 5,
                })
                refused = wait_for("ask_complete")
                self.assertEqual(refused["answer"]["status"], "insufficient_evidence")
                self.assertEqual(refused["answer"]["answer"], sr.REFUSAL_MESSAGE)
                self.assertEqual(refused["answer"]["citations"], [])

                # Remover a pasta física do disco reflete folder_available=False no snapshot.
                shutil.rmtree(mat_extra)
                snap_after_move = session.build_state_snapshot()
                by_id = {v["video_id"]: v for v in snap_after_move["videos"]}
                self.assertFalse(by_id["Rom8Gra0001"]["folder_available"])
                self.assertTrue(by_id["PrdG01Lc15X"]["folder_available"])

                # Remoção atômica de um vídeo do índice e do registro.
                events.clear()
                session.start({"action": "remove_video", "video_id": "Rom8Gra0001"})
                removed = wait_for("video_removed")
                self.assertEqual(removed["video_id"], "Rom8Gra0001")
                self.assertEqual(removed["state"]["total_videos"], 1)

                # Cancelamento durante um chunking LLM lento não grava chunks parciais do novo vídeo.
                mat_slow = _create_synthetic_extraction(
                    downloads,
                    video_id="SlowCancel1",
                    title="Pregação Lenta Cancelada",
                    channel="Canal Lento",
                    vtt_body="WEBVTT\n\n00:00:01.000 --> 00:00:09.000\nTrecho que será cancelado antes de gravar.\n",
                )
                entered_llm = threading.Event()

                def _slow_runner(_prompt: str) -> sr.AgyEnvelope:
                    entered_llm.set()
                    for _ in range(100):
                        if session._stop.is_set():
                            raise sr.RagOperationCancelled("Cancelado durante agy.")
                        time.sleep(0.02)
                    raise AssertionError("Deveria ter sido cancelado.")

                session._chunking_agy_runner = _slow_runner
                events.clear()
                session.start({
                    "action": "index",
                    "folder": str(mat_slow),
                    "mode": "llm_contextual",
                    "force": True,
                })
                self.assertTrue(entered_llm.wait(timeout=5.0))
                session.start({"action": "cancel"})
                cancelled_msg = wait_for("cancelled")
                self.assertIn("cancelada", cancelled_msg.lower())
                # Aguarda a thread encerrar e confirma que SlowCancel1 não entrou no LanceDB.
                if session._thread is not None:
                    session._thread.join(timeout=3.0)
                final_snap = session.build_state_snapshot()
                self.assertEqual([v["video_id"] for v in final_snap["videos"]], ["PrdG01Lc15X"])
            finally:
                session.close()

            # Reabrir uma nova sessão da bridge sobre o mesmo diretório de dados (reproduz fechar/reabrir a aba desktop)
            reopened_session = sr.RagBridgeSession(
                emit,
                data_dir=data_dir,
                embedding_provider_factory=_DeterministicEmbeddingProvider,
                synthesis_provider_factory=lambda _cancel: _FakeSynthesisProvider(),
                clock=lambda: "2026-12-29T20:05:00Z",
            )
            try:
                reopened_snap = reopened_session.build_state_snapshot()
                self.assertEqual(reopened_snap["total_videos"], 1)
                self.assertEqual([v["video_id"] for v in reopened_snap["videos"]], ["PrdG01Lc15X"])
                events.clear()
                reopened_session.start({
                    "action": "search",
                    "query": "arrependimento em Lucas 15",
                    "mode": "hybrid_rrf",
                    "top_k": 3,
                })
                reopened_search = wait_for("search_complete")
                self.assertGreaterEqual(len(reopened_search["hits"]), 1)
            finally:
                reopened_session.close()

    def test_cli_bridge_ndjson_protocol_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                **os.environ,
                "PYTHONPATH": str(REPO_ROOT / "tools" / "sermon-rag"),
                "TBS_RAG_DATA_DIR": str(Path(tmp) / "bridge-cli-data"),
            }
            for attempt in range(2):
                proc = subprocess.Popen(
                    [sys.executable, "-B", "-u", "-m", "sermon_rag.bridge"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    env=env,
                )
                try:
                    assert proc.stdout is not None and proc.stdin is not None
                    first_line = proc.stdout.readline()
                    ready = json.loads(first_line)
                    self.assertEqual(
                        ready["event"],
                        "ready",
                        f"Falha ao iniciar subprocesso bridge na tentativa #{attempt + 1}: {ready}",
                    )
                    self.assertEqual(ready["value"]["total_videos"], 0)

                    # Busca léxica BM25 em índice vazio funciona sem carregar PyTorch nem rede.
                    proc.stdin.write(
                        json.dumps({"action": "search", "query": "arrependimento", "mode": "lexical_bm25"})
                        + "\n"
                    )
                    proc.stdin.flush()

                    received_events: list[dict[str, Any]] = []
                    for _ in range(5):
                        line = proc.stdout.readline()
                        if not line:
                            break
                        msg = json.loads(line)
                        received_events.append(msg)
                        if msg["event"] in ("search_complete", "error"):
                            break

                    self.assertEqual(received_events[-1]["event"], "search_complete")
                    self.assertEqual(received_events[-1]["value"]["hits"], [])
                finally:
                    if proc.stdin is not None:
                        proc.stdin.close()
                    proc.wait(timeout=5)
                    if proc.stderr is not None:
                        proc.stderr.close()
                    if proc.stdout is not None:
                        proc.stdout.close()


if __name__ == "__main__":
    unittest.main()
