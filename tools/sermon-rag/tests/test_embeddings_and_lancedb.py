"""Testes da T19: embeddings locais 768D em CPU, zero truncamento silencioso e persistência LanceDB."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import resource
import tempfile
import time
from typing import Sequence
import unittest

import numpy as np

from sermon_rag import (
    BASELINE_EMBEDDING_MODEL,
    DEFAULT_EMBEDDING_MODEL,
    EMBEDDINGGEMMA_PROFILE,
    EMBEDDING_DIMENSION,
    MULTILINGUAL_E5_BASE_PROFILE,
    BibleReference,
    Chunk,
    ChunkDraft,
    EmbeddingError,
    EmbeddingModelLoadError,
    EmbeddingTokenLimitError,
    IndexCompatibilityError,
    LanceDbSearchRepository,
    LlmChunkBoundary,
    LocalExtractionTranscriptSource,
    SentenceTransformerEmbeddingProvider,
    SermonChunkingService,
    SermonVideoIndexer,
    adapt_chunking_options_for_provider,
    assemble_chunks_from_boundaries,
    embed_chunk_drafts,
    format_document_prompt,
    format_query_prompt,
)
from sermon_rag.embeddings import _translate_model_load_exception
from sermon_rag.ports import ChunkingOptions, SearchQuery

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN_PATH = REPO_ROOT / "tests/fixtures/sermon-rag/contracts_golden.json"
FIXTURE_EXTRACTION_DIR = REPO_ROOT / "tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X"


class _DeterministicWhitespaceTokenizer:
    """Tokenizador sintético previsível (+2 tokens especiais BOS/EOS quando solicitado)."""

    def encode(
        self,
        text: str,
        add_special_tokens: bool = True,
        truncation: bool = False,
    ) -> list[int]:
        base = [idx + 10 for idx, _ in enumerate(text.split())]
        if add_special_tokens:
            return [1, *base, 2]
        return base


class _DeterministicEncoderBackend:
    """Backend determinístico de 768D normalizado em L2 para testes rápidos sem rede."""

    def __init__(
        self,
        *,
        max_seq_length: int = 2048,
        override_output: np.ndarray | None = None,
    ) -> None:
        self._tokenizer = _DeterministicWhitespaceTokenizer()
        self._max_seq_length = max_seq_length
        self._override_output = override_output
        self.recorded_batches: list[list[str]] = []

    @property
    def tokenizer(self) -> _DeterministicWhitespaceTokenizer:
        return self._tokenizer

    @property
    def max_seq_length(self) -> int:
        return self._max_seq_length

    def encode_batches(
        self,
        texts: Sequence[str],
        *,
        batch_size: int,
    ) -> np.ndarray:
        self.recorded_batches.append(list(texts))
        if self._override_output is not None:
            return self._override_output

        rows: list[np.ndarray] = []
        for item in texts:
            digest = hashlib.sha256(item.encode("utf-8")).digest()
            rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))
            vec = rng.standard_normal(EMBEDDING_DIMENSION).astype(np.float32)
            vec /= np.linalg.norm(vec)
            rows.append(vec)
        return np.vstack(rows).astype(np.float32)


def _make_sample_draft(
    *,
    video_id: str = "VidAlpha01",
    idx: int = 1,
    topic: str = "Arrependimento verdadeiro",
    text_clean: str = "O filho pródigo caiu em si e voltou arrependido aos braços do Pai.",
    source_hash: str = "a" * 64,
    index_version: str = "v1",
    bible_references: tuple[BibleReference, ...] = (
        BibleReference(
            book_id="LUK",
            chapter=15,
            verse_start=17,
            verse_end=20,
            label="Lucas 15:17-20",
            mention_type="explicit",
        ),
    ),
) -> ChunkDraft:
    chunk_id = f"{video_id}_{idx:04d}"
    start_sec = float((idx - 1) * 30 + 5)
    end_sec = start_sec + 24.5
    refs_str = ", ".join(r.label for r in bible_references)
    header = f"Pregador Exemplo | {topic}" + (f" | {refs_str}" if refs_str else "")
    return ChunkDraft(
        video_id=video_id,
        video_title=f"Sermão {video_id}",
        preacher_name="Pregador Exemplo",
        chunk_id=chunk_id,
        segment_ids=(f"s{idx}",),
        start_sec=start_sec,
        end_sec=end_sec,
        language="pt-BR",
        topic=topic,
        bible_references=bible_references,
        text_original=text_clean,
        text_clean=text_clean,
        context_description="Contextualização curta sobre a parábola.",
        text_search=f"{header} | Contextualização curta sobre a parábola. {text_clean}",
        text_embedding=f"title: Sermão {video_id} - {topic} | text: Contextualização curta sobre a parábola. {text_clean}",
        source_hash=source_hash,
        index_version=index_version,
        created_at="2026-12-28T20:00:00Z",
    )


class EmbeddingsAndLanceDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))

    def test_official_prompts_and_no_double_prefixing(self) -> None:
        # 1) EmbeddingGemma 300M: preserva title/text do ChunkDraft sem duplicar prefixo.
        already_formatted = "title: O Filho Pródigo - Graça | text: Ele correu e o abraçou."
        self.assertEqual(
            format_document_prompt(already_formatted, EMBEDDINGGEMMA_PROFILE),
            already_formatted,
        )
        self.assertEqual(
            format_document_prompt("Texto puro sem cabeçalho.", EMBEDDINGGEMMA_PROFILE),
            "title: none | text: Texto puro sem cabeçalho.",
        )
        self.assertEqual(
            format_query_prompt("O que é arrependimento em Lucas 15?", EMBEDDINGGEMMA_PROFILE),
            "task: search result | query: O que é arrependimento em Lucas 15?",
        )
        self.assertEqual(
            format_query_prompt(
                "task: search result | query: O que é arrependimento?",
                EMBEDDINGGEMMA_PROFILE,
            ),
            "task: search result | query: O que é arrependimento?",
        )

        # 2) Multilingual E5 Base: converte formato Gemma para 'passage: ' sem sobras de tag.
        self.assertEqual(
            format_document_prompt(already_formatted, MULTILINGUAL_E5_BASE_PROFILE),
            "passage: O Filho Pródigo - Graça | Ele correu e o abraçou.",
        )
        self.assertEqual(
            format_document_prompt("title: none | text: Corpo isolado.", MULTILINGUAL_E5_BASE_PROFILE),
            "passage: Corpo isolado.",
        )
        self.assertEqual(
            format_document_prompt("passage: Já prefixado.", MULTILINGUAL_E5_BASE_PROFILE),
            "passage: Já prefixado.",
        )
        self.assertEqual(
            format_query_prompt("Pergunta de teste", MULTILINGUAL_E5_BASE_PROFILE),
            "query: Pergunta de teste",
        )

        # 3) Entradas vazias devem falhar na fronteira.
        for bad in ("", "   ", "task: search result | query:    "):
            with self.assertRaises(ValueError):
                format_query_prompt(bad, EMBEDDINGGEMMA_PROFILE)
        for bad_doc in ("", "   ", "title: Algo | text:   "):
            with self.assertRaises(ValueError):
                format_document_prompt(bad_doc, EMBEDDINGGEMMA_PROFILE)

    def test_batching_zero_silent_truncation_and_vector_validation(self) -> None:
        backend = _DeterministicEncoderBackend(max_seq_length=40)
        provider = SentenceTransformerEmbeddingProvider(
            DEFAULT_EMBEDDING_MODEL,
            batch_size=3,
            backend=backend,
        )
        self.assertEqual(provider.model_id, DEFAULT_EMBEDDING_MODEL)
        self.assertEqual(provider.dimension, EMBEDDING_DIMENSION)
        self.assertEqual(provider.max_tokens, 2048)

        docs = [f"Documento curto número {i} sobre graça." for i in range(7)]
        vectors = provider.embed_documents(docs)
        self.assertEqual(len(vectors), 7)
        self.assertEqual([len(b) for b in backend.recorded_batches], [3, 3, 1])
        self.assertTrue(
            backend.recorded_batches[0][0].startswith("title: none | text: Documento curto")
        )
        for vec in vectors:
            self.assertEqual(len(vec), EMBEDDING_DIMENSION)
            norm = math.sqrt(sum(v * v for v in vec))
            self.assertAlmostEqual(norm, 1.0, places=4)

        q_vec = provider.embed_query("graça e perdão")
        self.assertEqual(len(q_vec), EMBEDDING_DIMENSION)
        self.assertEqual(
            backend.recorded_batches[-1],
            ["task: search result | query: graça e perdão"],
        )

        # Estouro de janela (> 40 tokens no backend) deve lançar EmbeddingTokenLimitError
        # ANTES de invocar encode_batches (zero truncamento silencioso).
        calls_before = len(backend.recorded_batches)
        oversized_doc = " ".join(f"palavra{i}" for i in range(45))
        with self.assertRaises(EmbeddingTokenLimitError):
            provider.embed_documents([oversized_doc])
        with self.assertRaises(EmbeddingTokenLimitError):
            provider.embed_query(oversized_doc)
        self.assertEqual(len(backend.recorded_batches), calls_before)

        # Validação de batch_size seguro para 15 GiB RAM.
        for bad_batch in (0, -2, 65, True):
            with self.assertRaises(ValueError):
                SentenceTransformerEmbeddingProvider(batch_size=bad_batch, backend=backend)  # type: ignore[arg-type]

        # Rejeição de vetores inválidos (dimensão errada, NaN e norma não unitária).
        wrong_dim_backend = _DeterministicEncoderBackend(
            override_output=np.ones((1, 384), dtype=np.float32)
        )
        with self.assertRaises(EmbeddingError):
            SentenceTransformerEmbeddingProvider(backend=wrong_dim_backend).embed_query("teste")

        nan_vec = np.zeros((1, EMBEDDING_DIMENSION), dtype=np.float32)
        nan_vec[0, 0] = np.nan
        nan_backend = _DeterministicEncoderBackend(override_output=nan_vec)
        with self.assertRaises(EmbeddingError):
            SentenceTransformerEmbeddingProvider(backend=nan_backend).embed_query("teste")

        unnorm_vec = np.ones((1, EMBEDDING_DIMENSION), dtype=np.float32) * 5.0
        unnorm_backend = _DeterministicEncoderBackend(override_output=unnorm_vec)
        with self.assertRaises(EmbeddingError):
            SentenceTransformerEmbeddingProvider(backend=unnorm_backend).embed_query("teste")

        # Tradução clara de erro para repositório gated (401/403) e cache local ausente.
        gated_err = _translate_model_load_exception(
            RuntimeError("401 Client Error: Cannot access gated repo for url"),
            EMBEDDINGGEMMA_PROFILE,
            local_files_only=False,
        )
        self.assertIsInstance(gated_err, EmbeddingModelLoadError)
        self.assertIn("hf auth login", str(gated_err))
        self.assertIn("https://huggingface.co/google/embeddinggemma-300m", str(gated_err))

        offline_err = _translate_model_load_exception(
            FileNotFoundError("local_files_only=True and file not found in cache"),
            EMBEDDINGGEMMA_PROFILE,
            local_files_only=True,
        )
        self.assertIsInstance(offline_err, EmbeddingModelLoadError)
        self.assertIn("cache local", str(offline_err))

    def test_index_version_and_model_isolation_and_path_safety(self) -> None:
        backend = _DeterministicEncoderBackend()
        gemma_provider = SentenceTransformerEmbeddingProvider(DEFAULT_EMBEDDING_MODEL, backend=backend)

        with tempfile.TemporaryDirectory() as tmp:
            base_dir = Path(tmp)
            repo_v1 = LanceDbSearchRepository.open_versioned(
                base_dir,
                index_version="v1",
                embedding_model=DEFAULT_EMBEDDING_MODEL,
            )
            self.assertEqual(repo_v1.index_version, "v1")
            self.assertEqual(repo_v1.embedding_model, DEFAULT_EMBEDDING_MODEL)
            self.assertEqual(repo_v1.db_dir, (base_dir / "v1.lancedb").resolve())

            # Abrir o mesmo diretório físico com outra index_version ou outro modelo deve falhar.
            with self.assertRaises(IndexCompatibilityError):
                LanceDbSearchRepository(
                    repo_v1.db_dir,
                    index_version="v2",
                    embedding_model=DEFAULT_EMBEDDING_MODEL,
                )
            with self.assertRaises(IndexCompatibilityError):
                LanceDbSearchRepository(
                    repo_v1.db_dir,
                    index_version="v1",
                    embedding_model=BASELINE_EMBEDDING_MODEL,
                )

            # Outra index_version em open_versioned usa diretório isolado sem conflito.
            repo_e5 = LanceDbSearchRepository.open_versioned(
                base_dir,
                index_version="v1-e5",
                embedding_model=BASELINE_EMBEDDING_MODEL,
            )
            self.assertNotEqual(repo_v1.db_dir, repo_e5.db_dir)

            # Tentar gravar chunk de modelo ou versão diferente no repo_v1 falha antes de persistir.
            bad_version_draft = _make_sample_draft(index_version="v2")
            bad_version_chunk = embed_chunk_drafts([bad_version_draft], gemma_provider)[0]
            with self.assertRaises(IndexCompatibilityError):
                repo_v1.upsert_video_chunks("VidAlpha01", [bad_version_chunk])

            e5_provider = SentenceTransformerEmbeddingProvider(BASELINE_EMBEDDING_MODEL, backend=backend)
            bad_model_chunk = embed_chunk_drafts([_make_sample_draft(index_version="v1")], e5_provider)[0]
            with self.assertRaises(IndexCompatibilityError):
                repo_v1.upsert_video_chunks("VidAlpha01", [bad_model_chunk])
            self.assertEqual(repo_v1.count_chunks(), 0)

            # Bloqueia path traversal em index_version, injeção em video_id e symlinks.
            for unsafe_ver in ("../escape", "v1/sub", "", "v1;drop"):
                with self.assertRaises(ValueError):
                    LanceDbSearchRepository.open_versioned(base_dir, index_version=unsafe_ver)

            for unsafe_id in ("vid' OR '1'='1", "../vid", "vid; DROP TABLE", ""):
                with self.assertRaises(ValueError):
                    repo_v1.get_video_source_hash(unsafe_id)
                with self.assertRaises(ValueError):
                    repo_v1.remove_video(unsafe_id)

            real_dir = base_dir / "real_target"
            real_dir.mkdir()
            sym_dir = base_dir / "symlink.lancedb"
            sym_dir.symlink_to(real_dir)
            with self.assertRaises(ValueError):
                LanceDbSearchRepository(sym_dir, index_version="v1")

    def test_atomic_video_upsert_orphan_cleanup_fts_and_removal(self) -> None:
        backend = _DeterministicEncoderBackend()
        provider = SentenceTransformerEmbeddingProvider(DEFAULT_EMBEDDING_MODEL, backend=backend)

        with tempfile.TemporaryDirectory() as tmp:
            repo = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")

            # Vídeo A com 3 chunks (incluindo referência bíblica de capítulo inteiro sem versículos)
            vid_a_drafts_v1 = [
                _make_sample_draft(
                    video_id="VidA",
                    idx=1,
                    topic="Parábola do filho pródigo",
                    text_clean="O filho pródigo despertou e buscou arrependimento sincero.",
                    source_hash="1" * 64,
                ),
                _make_sample_draft(
                    video_id="VidA",
                    idx=2,
                    topic="Capítulo inteiro de Romanos",
                    text_clean="Nenhuma condenação resta para os que estão em Cristo Jesus.",
                    source_hash="1" * 64,
                    bible_references=(
                        BibleReference(
                            book_id="ROM",
                            chapter=8,
                            verse_start=None,
                            verse_end=None,
                            label="Romanos 8",
                            mention_type="thematic",
                        ),
                    ),
                ),
                _make_sample_draft(
                    video_id="VidA",
                    idx=3,
                    topic="Trecho antigo que ficará obsoleto",
                    text_clean="Este argumento final antigo sobre hipocrisia será removido na revisão.",
                    source_hash="1" * 64,
                    bible_references=(),
                ),
            ]
            # Vídeo B com 2 chunks que nunca devem ser afetados por operações em VidA
            vid_b_drafts = [
                _make_sample_draft(
                    video_id="VidB",
                    idx=1,
                    topic="Graça salvadora em Efésios",
                    text_clean="Pela graça sois salvos mediante a fé, dom gratuito de Deus.",
                    source_hash="2" * 64,
                    bible_references=(
                        BibleReference(
                            book_id="EPH",
                            chapter=2,
                            verse_start=8,
                            verse_end=9,
                            label="Efésios 2:8-9",
                            mention_type="explicit",
                        ),
                    ),
                ),
                _make_sample_draft(
                    video_id="VidB",
                    idx=2,
                    topic="Boas obras preparadas",
                    text_clean="Fomos criados em Cristo para caminhar em boas obras.",
                    source_hash="2" * 64,
                    bible_references=(),
                ),
            ]

            vid_a_chunks_v1 = embed_chunk_drafts(vid_a_drafts_v1, provider)
            vid_b_chunks = embed_chunk_drafts(vid_b_drafts, provider)

            repo.upsert_video_chunks("VidA", vid_a_chunks_v1)
            repo.upsert_video_chunks("VidB", vid_b_chunks)

            self.assertEqual(repo.count_chunks(), 5)
            self.assertEqual(repo.count_chunks("VidA"), 3)
            self.assertEqual(repo.count_chunks("VidB"), 2)
            self.assertEqual(repo.list_video_ids(), ("VidA", "VidB"))
            self.assertEqual(repo.get_video_source_hash("VidA"), "1" * 64)
            self.assertEqual(repo.get_video_source_hash("VidB"), "2" * 64)
            self.assertIsNone(repo.get_video_source_hash("VidInexistente"))

            # Round-trip completo de metadados, referências USFM (inclusive verse_start=None) e vetores 768D
            stored_a = repo.get_video_chunks("VidA")
            self.assertEqual(len(stored_a), 3)
            self.assertEqual(stored_a[1].bible_references[0].book_id, "ROM")
            self.assertIsNone(stored_a[1].bible_references[0].verse_start)
            for orig, loaded in zip(vid_a_chunks_v1, stored_a, strict=True):
                self.assertEqual(loaded.chunk_id, orig.chunk_id)
                self.assertEqual(loaded.text_original, orig.text_original)
                self.assertEqual(loaded.bible_references, orig.bible_references)
                for c1, c2 in zip(loaded.embedding, orig.embedding, strict=True):
                    self.assertAlmostEqual(c1, c2, places=6)

            # get_chunks_by_ids respeita a ordem pedida e ignora IDs ausentes
            fetched_hits = repo.get_chunks_by_ids(["VidB_0001", "NaoExiste_0009", "VidA_0002"])
            self.assertEqual([h.chunk_id for h in fetched_hits], ["VidB_0001", "VidA_0002"])

            # FTS em português com stemming + ASCII folding sobre text_search
            fts_hits = repo.probe_fts("prodigos arrependimentos")
            self.assertGreaterEqual(len(fts_hits), 1)
            self.assertEqual(fts_hits[0].chunk_id, "VidA_0001")

            fts_obsolete_before = repo.probe_fts("hipocrisias")
            self.assertEqual([h.chunk_id for h in fts_obsolete_before], ["VidA_0003"])

            # Falha de validação no lote NÃO pode alterar nada do que já está persistido em VidA
            contaminated_chunk = embed_chunk_drafts(
                [_make_sample_draft(video_id="OutroVideo", idx=1, source_hash="9" * 64)],
                provider,
            )[0]
            with self.assertRaises(ValueError):
                repo.upsert_video_chunks("VidA", [vid_a_chunks_v1[0], contaminated_chunk])
            self.assertEqual(repo.count_chunks("VidA"), 3)
            self.assertEqual(repo.get_video_source_hash("VidA"), "1" * 64)

            # Reindexação atômica de VidA encolhendo de 3 chunks para apenas 1 chunk:
            # VidA_0002 e VidA_0003 devem desaparecer sem deixar órfãos, e VidB deve permanecer intacto!
            vid_a_drafts_v2 = [
                _make_sample_draft(
                    video_id="VidA",
                    idx=1,
                    topic="Reconciliação plena com o Pai",
                    text_clean="A reconciliação graciosa restaurou a comunhão filial.",
                    source_hash="3" * 64,
                ),
            ]
            vid_a_chunks_v2 = embed_chunk_drafts(vid_a_drafts_v2, provider)
            repo.upsert_video_chunks("VidA", vid_a_chunks_v2)

            self.assertEqual(repo.count_chunks("VidA"), 1)
            self.assertEqual(repo.count_chunks("VidB"), 2)
            self.assertEqual(repo.get_video_source_hash("VidA"), "3" * 64)
            self.assertEqual(repo.get_chunks_by_ids(["VidA_0002", "VidA_0003"]), ())
            self.assertEqual(repo.probe_fts("hipocrisias"), ())
            self.assertEqual([h.chunk_id for h in repo.probe_fts("reconciliacoes")], ["VidA_0001"])
            self.assertEqual([h.chunk_id for h in repo.probe_fts("efesios graca")], ["VidB_0001"])

            # Remoção atômica de VidA preserva VidB; remoção de VidB zera a tabela com segurança
            repo.remove_video("VidA")
            self.assertEqual(repo.count_chunks("VidA"), 0)
            self.assertIsNone(repo.get_video_source_hash("VidA"))
            self.assertEqual(repo.count_chunks("VidB"), 2)
            self.assertEqual(repo.probe_fts("reconciliacoes"), ())

            repo.remove_video("VidB")
            self.assertEqual(repo.count_chunks(), 0)
            self.assertEqual(repo.list_video_ids(), ())
            self.assertEqual(repo.probe_fts("graca"), ())
            self.assertEqual(repo.probe_vector(vid_b_chunks[0].embedding), ())

            # Em tabela vazia, search() valida query_embedding em modos vetoriais e retorna () quando válido
            with self.assertRaises(ValueError):
                repo.search(SearchQuery(text="graça", mode="hybrid_rrf"))
            self.assertEqual(
                repo.search(
                    SearchQuery(
                        text="graça",
                        mode="hybrid_rrf",
                        query_embedding=vid_b_chunks[0].embedding,
                    )
                ),
                (),
            )

    def test_reopen_existing_lancedb_across_sessions_and_reject_corrupted_schema(self) -> None:
        import lancedb
        import pyarrow as pa

        backend = _DeterministicEncoderBackend()
        provider = SentenceTransformerEmbeddingProvider(DEFAULT_EMBEDDING_MODEL, backend=backend)

        with tempfile.TemporaryDirectory() as tmp:
            # 1) Criar índice vazio e reabrir imediatamente em nova sessão
            repo_initial = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")
            self.assertEqual(repo_initial.count_chunks(), 0)

            repo_reopened_empty = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")
            self.assertEqual(repo_reopened_empty.count_chunks(), 0)

            # 2) Gravar chunks 768D + FTS e reabrir em nova instância (fluxo real de fechar/reabrir aba)
            chunks = embed_chunk_drafts(
                [
                    _make_sample_draft(
                        video_id="VidReopen1",
                        idx=1,
                        topic="Perseverança e graça",
                        text_clean="A graça sustenta o fiel em meio às tribulações.",
                        source_hash="7" * 64,
                        bible_references=(),
                    ),
                    _make_sample_draft(
                        video_id="VidReopen1",
                        idx=2,
                        topic="Retorno ao Pai em Lucas 15",
                        text_clean="O filho pródigo caiu em si e buscou reconciliação.",
                        source_hash="7" * 64,
                    ),
                ],
                provider,
            )
            repo_reopened_empty.upsert_video_chunks("VidReopen1", chunks)

            repo_reopened_populated = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")
            self.assertEqual(repo_reopened_populated.count_chunks(), 2)
            self.assertEqual(repo_reopened_populated.list_video_ids(), ("VidReopen1",))
            q_vec = provider.embed_query("reconciliação do filho pródigo")
            hits = repo_reopened_populated.search(
                SearchQuery(
                    text="reconciliacoes prodigo",
                    mode="hybrid_rrf",
                    top_k=2,
                    query_embedding=q_vec,
                )
            )
            self.assertGreaterEqual(len(hits), 1)
            self.assertEqual(hits[0].video_id, "VidReopen1")

            # 3) Remover vídeo e reabrir novamente em nova sessão
            repo_reopened_populated.remove_video("VidReopen1")
            repo_after_delete = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")
            self.assertEqual(repo_after_delete.count_chunks(), 0)

        # 4) Se uma tabela 'sermon_chunks' realmente tiver schema adulterado/incompatível, continua recusando
        with tempfile.TemporaryDirectory() as bad_tmp:
            repo_valid = LanceDbSearchRepository.open_versioned(bad_tmp, index_version="v1")
            db = lancedb.connect(str(repo_valid.db_dir))
            db.drop_table("sermon_chunks")
            db.create_table(
                "sermon_chunks",
                schema=pa.schema([pa.field("chunk_id", pa.string(), nullable=False)]),
            )
            with self.assertRaises(IndexCompatibilityError):
                LanceDbSearchRepository.open_versioned(bad_tmp, index_version="v1")

    def test_incremental_video_indexer_idempotency_and_e5_option_adaptation(self) -> None:
        backend = _DeterministicEncoderBackend()
        provider = SentenceTransformerEmbeddingProvider(DEFAULT_EMBEDDING_MODEL, backend=backend)
        chunking_service = SermonChunkingService(
            token_counter=provider.make_token_counter(),
            clock=lambda: "2026-12-28T20:15:00Z",
        )
        options = ChunkingOptions(
            mode="deterministic_baseline",
            index_version="v1-base",
            target_min_tokens=40,
            target_max_tokens=90,
            overlap_min_tokens=15,
            overlap_max_tokens=35,
            hard_token_ceiling=512,
        )

        with tempfile.TemporaryDirectory() as tmp:
            repo = LanceDbSearchRepository.open_versioned(tmp, index_version="v1-base")
            indexer = SermonVideoIndexer(
                repository=repo,
                embedding_provider=provider,
                chunking_service=chunking_service,
            )

            first = indexer.index_extraction_folder(FIXTURE_EXTRACTION_DIR, options)
            self.assertEqual(first.status, "indexed")
            self.assertGreaterEqual(first.chunk_count, 2)
            batches_after_first = len(backend.recorded_batches)
            self.assertGreaterEqual(batches_after_first, 1)

            # Segunda chamada com mesmo source_hash deve pular chunking e inferência de embeddings!
            second = indexer.index_extraction_folder(FIXTURE_EXTRACTION_DIR, options)
            self.assertEqual(second.status, "skipped_up_to_date")
            self.assertEqual(second.chunk_count, first.chunk_count)
            self.assertEqual(second.embedding_ms, 0.0)
            self.assertEqual(len(backend.recorded_batches), batches_after_first)

            # Com force=True, reprocessa e atualiza atomicamente.
            forced = indexer.index_extraction_folder(FIXTURE_EXTRACTION_DIR, options, force=True)
            self.assertEqual(forced.status, "indexed")
            self.assertGreater(len(backend.recorded_batches), batches_after_first)

            # Ajuste automático de teto ao usar modelo baseline de 512 tokens (multilingual-e5-base).
            e5_provider = SentenceTransformerEmbeddingProvider(
                BASELINE_EMBEDDING_MODEL,
                backend=_DeterministicEncoderBackend(max_seq_length=512),
            )
            default_opts = ChunkingOptions(mode="deterministic_baseline", index_version="v1-e5")
            adapted = adapt_chunking_options_for_provider(default_opts, e5_provider)
            self.assertLessEqual(adapted.hard_token_ceiling, 512)
            self.assertLessEqual(adapted.target_max_tokens, adapted.hard_token_ceiling)

    @unittest.skipUnless(
        os.environ.get("TBS_RUN_LIVE_EMBEDDING_TESTS") == "1",
        "Defina TBS_RUN_LIVE_EMBEDDING_TESTS=1 para executar o smoke test real do EmbeddingGemma 300M em CPU.",
    )
    def test_live_embeddinggemma_cpu_and_lancedb_end_to_end(self) -> None:
        import torch

        self.assertFalse(torch.cuda.is_available())

        t_load = time.perf_counter()
        provider = SentenceTransformerEmbeddingProvider(
            DEFAULT_EMBEDDING_MODEL,
            batch_size=4,
        )
        source = LocalExtractionTranscriptSource()
        doc = source.load_from_extraction_folder(FIXTURE_EXTRACTION_DIR)

        boundaries = [
            LlmChunkBoundary(
                segment_start_id=item["segment_start_id"],
                segment_end_id=item["segment_end_id"],
                topic=item["topic"],
                context_description=item["context_description"],
                bible_references=item["bible_references"],
                boundary_reason=item.get("boundary_reason"),
            )
            for item in self.golden["llm_chunking_output"]["chunks"]
        ]
        real_counter = provider.make_token_counter()
        options = ChunkingOptions(
            mode="llm_contextual",
            index_version="v1",
            hard_token_ceiling=1800,
        )
        drafts = assemble_chunks_from_boundaries(
            doc,
            boundaries,
            options,
            token_counter=real_counter,
            created_at="2026-12-28T20:30:00Z",
        )

        with tempfile.TemporaryDirectory() as tmp:
            repo = LanceDbSearchRepository.open_versioned(
                tmp,
                index_version="v1",
                embedding_model=DEFAULT_EMBEDDING_MODEL,
            )
            indexer = SermonVideoIndexer(repository=repo, embedding_provider=provider)
            result = indexer.index_chunk_drafts(doc.video_id, drafts)
            load_and_index_ms = (time.perf_counter() - t_load) * 1000.0

            self.assertEqual(result.status, "indexed")
            self.assertEqual(result.chunk_count, 2)
            self.assertEqual(repo.count_chunks(doc.video_id), 2)

            stored_chunks = repo.get_video_chunks(doc.video_id)
            for chunk in stored_chunks:
                self.assertEqual(chunk.embedding_model, DEFAULT_EMBEDDING_MODEL)
                self.assertEqual(chunk.embedding_dim, EMBEDDING_DIMENSION)
                self.assertEqual(len(chunk.embedding), EMBEDDING_DIMENSION)
                norm = math.sqrt(sum(v * v for v in chunk.embedding))
                self.assertAlmostEqual(norm, 1.0, places=3)

            # Consulta vetorial real 1: arrependimento / cair em si -> deve ranquear chunk 0001 em 1º
            t_q1 = time.perf_counter()
            q1_vec = provider.embed_query(
                "O que significa o filho pródigo cair em si e voltar arrependido?"
            )
            q1_ms = (time.perf_counter() - t_q1) * 1000.0
            vec_hits_1 = repo.probe_vector(q1_vec, limit=2)
            self.assertEqual(vec_hits_1[0].chunk_id, "PrdG01Lc15X_0001")

            # Consulta vetorial real 2: salvação pela graça e não por obras -> deve ranquear chunk 0002 em 1º
            q2_vec = provider.embed_query(
                "A salvação depende de mérito humano e obras ou da graça mediante a fé?"
            )
            vec_hits_2 = repo.probe_vector(q2_vec, limit=2)
            self.assertEqual(vec_hits_2[0].chunk_id, "PrdG01Lc15X_0002")

            # Consulta FTS real em português com stemming + ASCII folding
            fts_hits = repo.probe_fts("prodigos arrependimentos", limit=2)
            self.assertEqual(fts_hits[0].chunk_id, "PrdG01Lc15X_0001")

            # Bloqueio real de truncamento silencioso acima de 2048 tokens no tokenizador oficial Gemma
            huge_text = " ".join(["arrependimento graça redenção aliança"] * 700)
            self.assertGreater(provider.count_tokens(huge_text), 2048)
            with self.assertRaises(EmbeddingTokenLimitError):
                provider.embed_documents([huge_text])

            rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
            print(
                f"\n[LIVE EMBEDDINGGEMMA SMOKE] load+index={load_and_index_ms:.1f}ms "
                f"embed_chunks={result.embedding_ms:.1f}ms persist={result.persist_ms:.1f}ms "
                f"query_embed={q1_ms:.1f}ms peak_rss={rss_mb:.1f}MiB"
            )


if __name__ == "__main__":
    unittest.main()
