"""Testes de contratos, schemas JSON, envelope headless do `agy` e smoke test LanceDB/Torch CPU."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sermon_rag.agy_client import (
    DEFAULT_AGY_MODEL,
    AgyCliError,
    build_agy_headless_command,
    parse_agy_json_envelope,
)
from sermon_rag.contracts import (
    EMBEDDING_DIMENSION,
    REFUSAL_MESSAGE,
    USFM_BOOK_IDS,
    Answer,
    BibleReference,
    Chunk,
    SearchHit,
    TranscriptSegment,
    validate_against_schema,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN_PATH = REPO_ROOT / "tests/fixtures/sermon-rag/contracts_golden.json"
CANON_PROFILES_PATH = REPO_ROOT / "content/packages/blivre/canon-profiles.json"


class ContractsAndEnvironmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        cls.canon_profiles = json.loads(CANON_PROFILES_PATH.read_text(encoding="utf-8"))

    def test_usfm_book_ids_match_blivre_profiles(self) -> None:
        expected = {
            book["book_id"]
            for profile in self.canon_profiles
            for book in profile["books"]
        }
        self.assertEqual(len(USFM_BOOK_IDS), len(expected))
        self.assertEqual(set(USFM_BOOK_IDS), expected)

    def test_fixture_vtt_and_manifest_integrity(self) -> None:
        manifest_path = REPO_ROOT / self.golden["manifest_relpath"]
        vtt_path = REPO_ROOT / self.golden["vtt_relpath"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        vtt_sha = hashlib.sha256(vtt_path.read_bytes()).hexdigest()

        self.assertEqual(vtt_sha, self.golden["source_hash"])
        self.assertEqual(manifest["source"]["id"], self.golden["video_id"])
        self.assertEqual(manifest["source"]["title"], self.golden["video_title"])
        self.assertEqual(manifest["source"]["channel"], self.golden["preacher_name"])
        self.assertEqual(manifest["files"][0]["sha256"], vtt_sha)

    def test_valid_contracts_and_json_schemas(self) -> None:
        segments = [TranscriptSegment.from_dict(s) for s in self.golden["segments"]]
        self.assertEqual(len(segments), 5)
        self.assertLess(segments[0].start_sec, segments[0].end_sec)

        validate_against_schema(self.golden["llm_chunking_output"], "chunking")

        chunks = [Chunk.from_dict(c) for c in self.golden["chunks"]]
        self.assertEqual(len(chunks), 2)
        for chunk in chunks:
            self.assertEqual(chunk.embedding_dim, EMBEDDING_DIMENSION)
            self.assertEqual(len(chunk.embedding), EMBEDDING_DIMENSION)

        hits = [SearchHit.from_dict(h) for h in self.golden["search_hits"]]
        self.assertEqual(len(hits), 1)

        answered = Answer.from_dict(self.golden["answers"]["answered"])
        self.assertEqual(answered.status, "answered")
        self.assertEqual(len(answered.citations), 1)

        refused = Answer.from_dict(self.golden["answers"]["refused"])
        self.assertEqual(refused.status, "insufficient_evidence")
        self.assertEqual(refused.answer, REFUSAL_MESSAGE)
        self.assertEqual(len(refused.citations), 0)

    def test_rejects_invalid_contract_samples(self) -> None:
        inv = self.golden["invalid_samples"]
        with self.assertRaises(ValueError):
            TranscriptSegment.from_dict(inv["segment_inverted_time"])
        with self.assertRaises(ValueError):
            BibleReference.from_dict(inv["reference_invalid_usfm"])
        with self.assertRaises(ValueError):
            Chunk.from_dict(inv["chunk_gap_segments"])
        with self.assertRaises(ValueError):
            Chunk.from_dict(inv["chunk_wrong_dim"])
        with self.assertRaises(ValueError):
            Answer.from_dict(inv["answer_without_citation"])
        with self.assertRaises(ValueError):
            Answer.from_dict(inv["refusal_wrong_message"])
        with self.assertRaises(ValueError):
            validate_against_schema({"chunks": []}, "chunking")

    def test_agy_headless_command_and_envelope_parser(self) -> None:
        cmd = build_agy_headless_command("Pergunta de teste", "synthesis", timeout_seconds=45)
        self.assertIn("--output-format", cmd)
        self.assertIn("json", cmd)
        self.assertIn("--json-schema", cmd)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertIn("--mode", cmd)
        self.assertIn("plan", cmd)
        self.assertIn("--model", cmd)
        self.assertIn(DEFAULT_AGY_MODEL, cmd)

        raw_envelope = json.dumps(self.golden["agy_synthesis_envelope"], ensure_ascii=False)
        parsed = parse_agy_json_envelope(raw_envelope, 0, "", "synthesis")
        self.assertEqual(parsed.status, "SUCCESS")
        self.assertEqual(parsed.structured_output["status"], "answered")
        self.assertIsNotNone(parsed.usage)
        assert parsed.usage is not None
        self.assertEqual(parsed.usage.total_tokens, 1605)

        with self.assertRaises(AgyCliError):
            parse_agy_json_envelope("", 1, "falha simulada", "synthesis")
        with self.assertRaises(AgyCliError):
            bad_status = {**self.golden["agy_synthesis_envelope"], "status": "ERROR"}
            parse_agy_json_envelope(json.dumps(bad_status), 0, "", "synthesis")
        with self.assertRaises(AgyCliError):
            bad_output = {
                **self.golden["agy_synthesis_envelope"],
                "structured_output": {"status": "answered", "answer": "x", "extra": 1, "citations": []},
            }
            parse_agy_json_envelope(json.dumps(bad_output), 0, "", "synthesis")

    def test_cpu_torch_and_lancedb_hybrid_fts_smoke(self) -> None:
        import lancedb
        from lancedb.index import FTS
        from lancedb.rerankers import RRFReranker
        import pyarrow as pa
        import sentence_transformers
        import torch

        self.assertFalse(torch.cuda.is_available())
        self.assertTrue(sentence_transformers.__version__)

        chunks = [Chunk.from_dict(c) for c in self.golden["chunks"]]
        schema = pa.schema([
            pa.field("chunk_id", pa.string()),
            pa.field("video_id", pa.string()),
            pa.field("text_search", pa.string()),
            pa.field("embedding", pa.list_(pa.float32(), EMBEDDING_DIMENSION)),
        ])
        rows = [
            {
                "chunk_id": c.chunk_id,
                "video_id": c.video_id,
                "text_search": c.text_search,
                "embedding": list(c.embedding),
            }
            for c in chunks
        ]

        with tempfile.TemporaryDirectory() as tmp:
            db = lancedb.connect(tmp)
            table = db.create_table("sermon_chunks", data=rows, schema=schema)
            table.create_index(
                "text_search",
                config=FTS(language="Portuguese", stem=True, ascii_folding=True),
                replace=True,
            )

            fts_hits = table.search("prodigo arrependimentos", query_type="fts").limit(5).to_list()
            self.assertGreaterEqual(len(fts_hits), 1)
            self.assertEqual(fts_hits[0]["chunk_id"], "PrdG01Lc15X_0001")

            vec_hits = (
                table.search(list(chunks[1].embedding), vector_column_name="embedding")
                .limit(2)
                .to_list()
            )
            self.assertEqual(vec_hits[0]["chunk_id"], "PrdG01Lc15X_0002")

            hybrid_hits = (
                table.search(
                    query_type="hybrid",
                    vector_column_name="embedding",
                    fts_columns="text_search",
                )
                .vector(list(chunks[0].embedding))
                .text("lucas arrependimento")
                .rerank(RRFReranker())
                .limit(2)
                .to_list()
            )
            self.assertEqual(hybrid_hits[0]["chunk_id"], "PrdG01Lc15X_0001")


if __name__ == "__main__":
    unittest.main()
