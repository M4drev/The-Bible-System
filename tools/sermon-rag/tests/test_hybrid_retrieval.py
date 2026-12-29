"""Testes da T20: recuperação híbrida (BM25 + vetor + RRF), deduplicação de overlap, filtros e proveniência."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import resource
import tempfile
import threading
import time
from typing import Sequence
import unittest
from unittest.mock import patch

import numpy as np

from sermon_rag import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_RRF_K,
    EMBEDDING_DIMENSION,
    BibleReference,
    ChunkDraft,
    IndexCompatibilityError,
    LanceDbSearchRepository,
    LlmChunkBoundary,
    LocalExtractionTranscriptSource,
    RetrievalResult,
    SearchHit,
    SentenceTransformerEmbeddingProvider,
    SermonSearchService,
    SermonVideoIndexer,
    assemble_chunks_from_boundaries,
    chunks_overlap,
    compute_chunk_overlap_ratio,
    deduplicate_overlapping_hits,
    embed_chunk_drafts,
    fuse_rankings_rrf,
)
from sermon_rag.ports import ChunkingOptions, SearchFilters, SearchQuery

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN_PATH = REPO_ROOT / "tests/fixtures/sermon-rag/contracts_golden.json"
FIXTURE_EXTRACTION_DIR = REPO_ROOT / "tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X"


class _WhitespaceTokenizer:
    def encode(
        self,
        text: str,
        add_special_tokens: bool = True,
        truncation: bool = False,
    ) -> list[int]:
        base = [idx + 10 for idx, _ in enumerate(text.split())]
        return [1, *base, 2] if add_special_tokens else base


class _ConceptAxisEncoderBackend:
    """Backend 768D controlado com eixos ortogonais para testar paráfrases semânticas sem match léxico."""

    _CONCEPT_AXES: dict[int, tuple[str, ...]] = {
        # Eixo 0: arrependimento / conversão / metanoia (paráfrase sem repetir palavras do chunk)
        0: ("arrependimento", "pródigo", "metanoia", "contrição", "quebrantamento", "retorno"),
        # Eixo 1: graça / dom imerecido / justificação gratuita
        1: ("graça", "efésios", "imerecido", "gratuidade", "dádiva", "favor"),
        # Eixo 2: provação / consolo / sofrimento (Romanos 8)
        2: ("condenação", "romanos", "tribulação", "intercessão", "angústia", "consolo"),
        # Eixo 3: descanso / pastor / cuidado (Salmo 23)
        3: ("pastor", "salmo", "refrigério", "aprisco", "cajado", "descanso"),
    }

    def __init__(self, *, max_seq_length: int = 2048) -> None:
        self._tokenizer = _WhitespaceTokenizer()
        self._max_seq_length = max_seq_length
        self.doc_calls = 0
        self.query_calls = 0

    @property
    def tokenizer(self) -> _WhitespaceTokenizer:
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
        rows: list[np.ndarray] = []
        for raw in texts:
            lowered = raw.lower()
            if lowered.startswith("task: search result | query:"):
                self.query_calls += 1
                payload = lowered.split("query:", 1)[1]
            else:
                self.doc_calls += 1
                payload = lowered.split("text:", 1)[1] if "text:" in lowered else lowered

            vec = np.zeros(EMBEDDING_DIMENSION, dtype=np.float32)
            matched_any = False
            for axis_idx, keywords in self._CONCEPT_AXES.items():
                weight = sum(1.0 for kw in keywords if kw in payload)
                if weight > 0.0:
                    vec[axis_idx] = weight
                    matched_any = True

            # Pequena assinatura determinística nos eixos altos para diferenciar documentos sem colapsar cosseno
            h_val = sum((i + 1) * ord(ch) for i, ch in enumerate(payload[:120]))
            vec[16 + (h_val % 64)] += 0.05 if matched_any else 1.0
            vec /= np.linalg.norm(vec)
            rows.append(vec)
        return np.vstack(rows).astype(np.float32)


def _make_draft(
    *,
    video_id: str,
    chunk_num: int,
    segment_ids: tuple[str, ...],
    start_sec: float,
    end_sec: float,
    text_original: str,
    text_clean: str | None = None,
    topic: str = "Tópico Expositor",
    preacher_name: str = "Igreja Bíblica Bereia",
    video_title: str | None = None,
    context_description: str = "Contexto auxiliar de busca que não pode vazar na citação.",
    bible_references: tuple[BibleReference, ...] = (),
    source_hash: str | None = None,
    index_version: str = "v1",
) -> ChunkDraft:
    clean = text_clean if text_clean is not None else text_original
    title = video_title if video_title is not None else f"Pregação {video_id}"
    s_hash = source_hash if source_hash is not None else (f"{abs(hash(video_id)):064x}"[:64])
    refs_label = ", ".join(r.label for r in bible_references)
    header_parts = [preacher_name, topic]
    if refs_label:
        header_parts.append(refs_label)
    header = " | ".join(header_parts)
    return ChunkDraft(
        video_id=video_id,
        video_title=title,
        preacher_name=preacher_name,
        chunk_id=f"{video_id}_{chunk_num:04d}",
        segment_ids=segment_ids,
        start_sec=start_sec,
        end_sec=end_sec,
        language="pt-BR",
        topic=topic,
        bible_references=bible_references,
        text_original=text_original,
        text_clean=clean,
        context_description=context_description,
        text_search=f"{header} | {context_description} {clean}",
        text_embedding=f"title: {title} - {topic} | text: {context_description} {clean}",
        source_hash=s_hash,
        index_version=index_version,
        created_at="2026-12-29T12:00:00Z",
    )


class HybridRetrievalAndDedupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))

    def _make_hit(
        self,
        *,
        chunk_id: str,
        video_id: str = "VidA",
        segment_ids: tuple[str, ...] = ("s1", "s2"),
        start_sec: float = 0.0,
        end_sec: float = 20.0,
        score: float = 1.0,
        lexical_rank: int | None = 1,
        vector_rank: int | None = None,
        lexical_score: float | None = 1.0,
        vector_score: float | None = None,
    ) -> SearchHit:
        return SearchHit(
            chunk_id=chunk_id,
            video_id=video_id,
            video_title=f"Título {video_id}",
            preacher_name="Canal Exemplo",
            segment_ids=segment_ids,
            start_sec=start_sec,
            end_sec=end_sec,
            language="pt-BR",
            topic="Subtópico",
            bible_references=(),
            text_original=f"Texto literal imutável de {chunk_id}.",
            score=score,
            lexical_rank=lexical_rank,
            vector_rank=vector_rank,
            lexical_score=lexical_score,
            vector_score=vector_score,
        )

    def test_rrf_fusion_math_consensus_promotion_and_deterministic_tie_breaking(self) -> None:
        # 1) Fórmula exata k=60: rank 1 em ambas as rotas => 2 / 61 ~= 0.032787 (igual ao golden)
        lex_top = self._make_hit(
            chunk_id="PrdG01Lc15X_0001",
            video_id="PrdG01Lc15X",
            score=8.42,
            lexical_rank=1,
            vector_rank=None,
            lexical_score=8.42,
            vector_score=None,
        )
        vec_top = self._make_hit(
            chunk_id="PrdG01Lc15X_0001",
            video_id="PrdG01Lc15X",
            score=0.91,
            lexical_rank=None,
            vector_rank=1,
            lexical_score=None,
            vector_score=0.91,
        )
        fused_single = fuse_rankings_rrf([lex_top], [vec_top], rrf_k=DEFAULT_RRF_K)
        self.assertEqual(len(fused_single), 1)
        self.assertAlmostEqual(fused_single[0].score, 2.0 / 61.0, places=12)
        self.assertEqual(round(fused_single[0].score, 6), self.golden["search_hits"][0]["score"])
        self.assertEqual(fused_single[0].lexical_rank, 1)
        self.assertEqual(fused_single[0].vector_rank, 1)
        self.assertEqual(fused_single[0].lexical_score, 8.42)
        self.assertEqual(fused_single[0].vector_score, 0.91)

        # Round-trip de serialização de SearchHit
        as_dict = fused_single[0].to_dict()
        self.assertEqual(SearchHit.from_dict(as_dict), fused_single[0])

        # 2) Promoção por consenso: Chunk consenso (#2 léxico + #2 vetor = 2/62) supera #1 isolados (1/61)
        lex_only_1 = self._make_hit(
            chunk_id="VidNoise_0001",
            video_id="VidNoise",
            score=14.0,
            lexical_rank=1,
            vector_rank=None,
            lexical_score=14.0,
        )
        consensus_lex_2 = self._make_hit(
            chunk_id="VidTarget_0001",
            video_id="VidTarget",
            score=9.5,
            lexical_rank=2,
            vector_rank=None,
            lexical_score=9.5,
        )
        vec_only_1 = self._make_hit(
            chunk_id="VidDrift_0001",
            video_id="VidDrift",
            score=0.88,
            lexical_rank=None,
            vector_rank=1,
            lexical_score=None,
            vector_score=0.88,
        )
        consensus_vec_2 = self._make_hit(
            chunk_id="VidTarget_0001",
            video_id="VidTarget",
            score=0.86,
            lexical_rank=None,
            vector_rank=2,
            lexical_score=None,
            vector_score=0.86,
        )

        fused = fuse_rankings_rrf(
            [lex_only_1, consensus_lex_2],
            [vec_only_1, consensus_vec_2],
        )
        self.assertEqual([h.chunk_id for h in fused], ["VidTarget_0001", "VidNoise_0001", "VidDrift_0001"])
        self.assertAlmostEqual(fused[0].score, 2.0 / 62.0, places=12)
        self.assertAlmostEqual(fused[1].score, 1.0 / 61.0, places=12)
        self.assertAlmostEqual(fused[2].score, 1.0 / 61.0, places=12)
        self.assertEqual((fused[0].lexical_rank, fused[0].vector_rank), (2, 2))
        self.assertEqual((fused[1].lexical_rank, fused[1].vector_rank), (1, None))
        self.assertEqual((fused[2].lexical_rank, fused[2].vector_rank), (None, 1))

        # 3) Rejeita chunk_id duplicado na mesma rota ou rrf_k inválido
        with self.assertRaises(ValueError):
            fuse_rankings_rrf([lex_only_1, lex_only_1], [])
        for bad_k in (0, -5, True):
            with self.assertRaises(ValueError):
                fuse_rankings_rrf([], [], rrf_k=bad_k)  # type: ignore[arg-type]

    def test_overlap_deduplication_suppresses_neighbors_and_preserves_touching_or_other_videos(self) -> None:
        # 1) Vizinhos do mesmo vídeo com overlap de 1 segmento ('s3', 19.0..24.0s)
        c1 = self._make_hit(
            chunk_id="VidA_0001",
            video_id="VidA",
            segment_ids=("s1", "s2", "s3"),
            start_sec=2.0,
            end_sec=24.0,
            score=0.032,
        )
        c2_overlapping = self._make_hit(
            chunk_id="VidA_0002",
            video_id="VidA",
            segment_ids=("s3", "s4", "s5"),
            start_sec=19.0,
            end_sec=39.8,
            score=0.030,
        )
        # 2) Chunk adjacente SEM overlap cuja borda temporal encosta exatamente em 39.8s == 39.8s
        c3_touching_no_overlap = self._make_hit(
            chunk_id="VidA_0003",
            video_id="VidA",
            segment_ids=("s6", "s7"),
            start_sec=39.8,
            end_sec=58.0,
            score=0.028,
        )
        # 3) Outro vídeo com exatamente os mesmos segment_ids ('s1', 's2', 's3') e mesmos segundos
        other_video_same_local_ids = self._make_hit(
            chunk_id="VidB_0001",
            video_id="VidB",
            segment_ids=("s1", "s2", "s3"),
            start_sec=2.0,
            end_sec=24.0,
            score=0.029,
        )

        self.assertGreater(compute_chunk_overlap_ratio(c1, c2_overlapping), 0.30)
        self.assertTrue(chunks_overlap(c1, c2_overlapping))
        self.assertEqual(compute_chunk_overlap_ratio(c2_overlapping, c3_touching_no_overlap), 0.0)
        self.assertFalse(chunks_overlap(c2_overlapping, c3_touching_no_overlap))
        self.assertEqual(compute_chunk_overlap_ratio(c1, other_video_same_local_ids), 0.0)
        self.assertFalse(chunks_overlap(c1, other_video_same_local_ids))

        deduped = deduplicate_overlapping_hits(
            [c1, c2_overlapping, other_video_same_local_ids, c3_touching_no_overlap],
            top_k=3,
        )
        # VidA_0002 deve ser suprimido por overlap com VidA_0001; VidB_0001 e VidA_0003 permanecem!
        self.assertEqual([h.chunk_id for h in deduped], ["VidA_0001", "VidB_0001", "VidA_0003"])
        # E o text_original / tempos do vencedor VidA_0001 permanecem 100% intactos
        self.assertEqual(deduped[0].start_sec, 2.0)
        self.assertEqual(deduped[0].end_sec, 24.0)
        self.assertEqual(deduped[0].text_original, c1.text_original)

    def test_isolated_routes_combined_rrf_parallel_execution_provenance_and_filters(self) -> None:
        backend = _ConceptAxisEncoderBackend()
        provider = SentenceTransformerEmbeddingProvider(DEFAULT_EMBEDDING_MODEL, backend=backend)

        with tempfile.TemporaryDirectory() as tmp:
            repo = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")
            service = SermonSearchService(repository=repo, embedding_provider=provider)

            # Vídeo 1: 3 chunks (0001 e 0002 compartilham 's3' pelo overlap; 0003 encosta em 39.8s sem overlap)
            v1_drafts = [
                _make_draft(
                    video_id="VidProd01",
                    video_title="O Filho Pródigo e a Graça",
                    preacher_name="Igreja Bíblica Bereia",
                    chunk_num=1,
                    segment_ids=("s1", "s2", "s3"),
                    start_sec=2.0,
                    end_sec=24.0,
                    topic="Arrependimento genuíno",
                    text_original="RAW_V1_C1: Irmãos, em Lucas 15 o filho pródigo caiu em si. O arrependimento bíblico não é remorso vazio, mas retorno real ao Pai.",
                    text_clean="Irmãos, em Lucas 15 o filho pródigo caiu em si. O arrependimento bíblico não é remorso vazio, mas retorno real ao Pai.",
                    bible_references=(
                        BibleReference("LUK", 15, 17, 20, "Lucas 15:17-20", "explicit"),
                    ),
                    source_hash="1" * 64,
                ),
                _make_draft(
                    video_id="VidProd01",
                    video_title="O Filho Pródigo e a Graça",
                    preacher_name="Igreja Bíblica Bereia",
                    chunk_num=2,
                    segment_ids=("s3", "s4", "s5"),
                    start_sec=19.0,
                    end_sec=39.8,
                    topic="Compaixão paterna e graça",
                    text_original="RAW_V1_C2: O arrependimento bíblico não é remorso vazio, mas retorno real ao Pai. E pela graça sois salvos mediante a fé, sem mérito de obras.",
                    text_clean="O arrependimento bíblico não é remorso vazio, mas retorno real ao Pai. E pela graça sois salvos mediante a fé, sem mérito de obras.",
                    bible_references=(
                        BibleReference("LUK", 15, 17, 20, "Lucas 15:17-20", "explicit"),
                        BibleReference("EPH", 2, 8, 9, "Efésios 2:8-9", "thematic"),
                    ),
                    source_hash="1" * 64,
                ),
                _make_draft(
                    video_id="VidProd01",
                    video_title="O Filho Pródigo e a Graça",
                    preacher_name="Igreja Bíblica Bereia",
                    chunk_num=3,
                    segment_ids=("s6", "s7"),
                    start_sec=39.8,
                    end_sec=59.0,
                    topic="Festa da reconciliação",
                    text_original="RAW_V1_C3: Houve reconciliação festiva na casa paterna com anel e sandálias.",
                    text_clean="Houve reconciliação festiva na casa paterna com anel e sandálias.",
                    bible_references=(
                        BibleReference("LUK", 15, 22, 24, "Lucas 15:22-24", "explicit"),
                    ),
                    source_hash="1" * 64,
                ),
            ]
            # Vídeo 2: canal com apóstrofo para testar escape SQL seguro + Romanos 8
            v2_drafts = [
                _make_draft(
                    video_id="VidRom08",
                    video_title="Segurança Eterna em Cristo",
                    preacher_name="Ministério D'Aliança",
                    chunk_num=1,
                    segment_ids=("s1", "s2"),
                    start_sec=5.0,
                    end_sec=31.5,
                    topic="Nenhuma condenação em Cristo",
                    text_original="RAW_V2_C1: Agora nenhuma condenação há para os que estão em Cristo Jesus diante das lutas.",
                    text_clean="Agora nenhuma condenação há para os que estão em Cristo Jesus diante das lutas.",
                    bible_references=(
                        BibleReference("ROM", 8, 1, 2, "Romanos 8:1-2", "explicit"),
                    ),
                    source_hash="2" * 64,
                ),
            ]
            # Vídeo 3: Salmo 23
            v3_drafts = [
                _make_draft(
                    video_id="VidPsa23",
                    video_title="O Bom Pastor",
                    preacher_name="Comunidade Reforma",
                    chunk_num=1,
                    segment_ids=("s1", "s2"),
                    start_sec=1.0,
                    end_sec=28.0,
                    topic="Cuidado pastoral no vale",
                    text_original="RAW_V3_C1: O Senhor é o meu pastor e guia minhas veredas em águas tranquilas.",
                    text_clean="O Senhor é o meu pastor e guia minhas veredas em águas tranquilas.",
                    bible_references=(
                        BibleReference("PSA", 23, 1, 3, "Salmos 23:1-3", "explicit"),
                    ),
                    source_hash="3" * 64,
                ),
            ]

            repo.upsert_video_chunks("VidProd01", embed_chunk_drafts(v1_drafts, provider))
            repo.upsert_video_chunks("VidRom08", embed_chunk_drafts(v2_drafts, provider))
            repo.upsert_video_chunks("VidPsa23", embed_chunk_drafts(v3_drafts, provider))

            # --- A) Rota isolada LEXICAL_BM25 ---
            query_calls_before = backend.query_calls
            lex_res = service.retrieve("reconciliacoes sandalias", mode="lexical_bm25", top_k=3)
            self.assertIsInstance(lex_res, RetrievalResult)
            self.assertEqual(lex_res.mode, "lexical_bm25")
            self.assertEqual(lex_res.embedding_ms, 0.0)
            self.assertEqual(backend.query_calls, query_calls_before)  # Zero inferência de embedding!
            self.assertGreaterEqual(len(lex_res.hits), 1)
            self.assertEqual(lex_res.hits[0].chunk_id, "VidProd01_0003")
            self.assertEqual(lex_res.hits[0].lexical_rank, 1)
            self.assertIsNone(lex_res.hits[0].vector_rank)
            self.assertIsNotNone(lex_res.hits[0].lexical_score)
            self.assertIsNone(lex_res.hits[0].vector_score)
            # Proveniência preservando text_original literal (com marcador RAW_V1_C3 intacto e sem contexto vazado)
            self.assertTrue(lex_res.hits[0].text_original.startswith("RAW_V1_C3:"))
            self.assertNotIn("Contexto auxiliar", lex_res.hits[0].text_original)

            # Deduplicação na rota lexical quando a frase buscada ('remorso vazio') está no overlap 's3' de 0001 e 0002
            raw_fts_both = repo.probe_fts("remorso vazio", limit=5)
            self.assertEqual(
                {h.chunk_id for h in raw_fts_both},
                {"VidProd01_0001", "VidProd01_0002"},
            )
            dedup_lex = service.retrieve("remorso vazio", mode="lexical_bm25", top_k=5)
            returned_prod_ids = [h.chunk_id for h in dedup_lex.hits if h.video_id == "VidProd01"]
            self.assertEqual(
                len(returned_prod_ids),
                1,
                "Apenas um dos vizinhos sobrepostos (0001 ou 0002) pode permanecer após deduplicação!",
            )

            # --- B) Rota isolada VECTOR (paráfrase semântica sem nenhuma palavra em comum!) ---
            paraphrase_query = "tribulação angústia intercessão consolo"
            # Confirma que a rota lexical não encontra nenhuma dessas palavras nos textos indexados
            self.assertEqual(service.retrieve(paraphrase_query, mode="lexical_bm25").hits, ())

            vec_res = service.retrieve(paraphrase_query, mode="vector", top_k=3)
            self.assertEqual(vec_res.mode, "vector")
            self.assertGreater(vec_res.embedding_ms, 0.0)
            self.assertEqual(backend.query_calls, query_calls_before + 1)
            self.assertEqual(vec_res.hits[0].chunk_id, "VidRom08_0001")
            self.assertIsNone(vec_res.hits[0].lexical_rank)
            self.assertEqual(vec_res.hits[0].vector_rank, 1)
            self.assertIsNone(vec_res.hits[0].lexical_score)
            self.assertGreater(vec_res.hits[0].vector_score or 0.0, 0.8)
            self.assertEqual(vec_res.hits[0].preacher_name, "Ministério D'Aliança")
            self.assertEqual(vec_res.hits[0].bible_references[0].book_id, "ROM")

            # --- C) Rota combinada HYBRID_RRF + prova de paralelismo real com Barrier(2) ---
            barrier = threading.Barrier(2, timeout=2.0)
            orig_lex = repo._search_lexical_candidates
            orig_vec = repo._search_vector_candidates
            thread_ids: list[int] = []

            def wrapped_lex(*args: object, **kwargs: object) -> tuple[SearchHit, ...]:
                thread_ids.append(threading.get_ident())
                barrier.wait()
                return orig_lex(*args, **kwargs)  # type: ignore[arg-type]

            def wrapped_vec(*args: object, **kwargs: object) -> tuple[SearchHit, ...]:
                thread_ids.append(threading.get_ident())
                barrier.wait()
                return orig_vec(*args, **kwargs)  # type: ignore[arg-type]

            with (
                patch.object(repo, "_search_lexical_candidates", side_effect=wrapped_lex),
                patch.object(repo, "_search_vector_candidates", side_effect=wrapped_vec),
            ):
                hyb_res = service.retrieve(
                    "Lucas 15:17-20 metanoia contrição pródigo",
                    mode="hybrid_rrf",
                    top_k=4,
                )

            # Barrier(2) não estourou timeout e executou em 2 threads distintas!
            self.assertEqual(len(set(thread_ids)), 2)
            self.assertEqual(hyb_res.hits[0].chunk_id, "VidProd01_0001")
            self.assertIsNotNone(hyb_res.hits[0].lexical_rank)
            self.assertIsNotNone(hyb_res.hits[0].vector_rank)
            # Vizinho sobreposto VidProd01_0002 foi deduplicado, mas VidProd01_0003 (sem overlap com 0001!) pôde entrar!
            hyb_ids = [h.chunk_id for h in hyb_res.hits]
            self.assertNotIn("VidProd01_0002", hyb_ids)
            self.assertIn("VidProd01_0003", hyb_ids)

            # Resiliência híbrida quando a consulta contém apenas símbolos para o FTS (rota vetorial sustenta)
            punct_vec = provider.embed_query("cajado refrigério aprisco")
            sym_hits = repo.search(
                SearchQuery(
                    text='??? "(["',
                    mode="hybrid_rrf",
                    top_k=2,
                    query_embedding=punct_vec,
                )
            )
            self.assertEqual(sym_hits[0].chunk_id, "VidPsa23_0001")
            self.assertIsNone(sym_hits[0].lexical_rank)
            self.assertEqual(sym_hits[0].vector_rank, 1)

            # --- D) Pré-filtros seguros (video_ids, preacher_names com apóstrofo, book_id e chapter USFM) ---
            # Mesmo com candidate_pool_size=1, prefilter=True encontra o único chunk de EPH cap. 2!
            eph_filtered = service.retrieve(
                "salvação graça",
                mode="hybrid_rrf",
                top_k=3,
                candidate_pool_size=1,
                filters=SearchFilters(book_id="EPH", chapter=2),
            )
            self.assertEqual([h.chunk_id for h in eph_filtered.hits], ["VidProd01_0002"])

            apostrophe_filtered = service.retrieve(
                "lutas tribulação",
                mode="vector",
                top_k=3,
                candidate_pool_size=1,
                filters=SearchFilters(preacher_names=("Ministério D'Aliança",)),
            )
            self.assertEqual([h.chunk_id for h in apostrophe_filtered.hits], ["VidRom08_0001"])

            vid_filtered = service.retrieve(
                "pastor águas",
                mode="lexical_bm25",
                top_k=3,
                filters=SearchFilters(video_ids=("VidPsa23",)),
            )
            self.assertEqual([h.chunk_id for h in vid_filtered.hits], ["VidPsa23_0001"])

            empty_chapter = service.retrieve(
                "Lucas",
                mode="hybrid_rrf",
                filters=SearchFilters(book_id="LUK", chapter=99),
            )
            self.assertEqual(empty_chapter.hits, ())
            self.assertEqual(
                service.retrieve("pastor", mode="lexical_bm25", filters=SearchFilters(video_ids=())).hits,
                (),
            )

            # --- E) Validações estritas de fronteira ---
            with self.assertRaises(ValueError):
                service.retrieve("   ", mode="hybrid_rrf")
            with self.assertRaises(ValueError):
                repo.search(SearchQuery(text="graça", mode="vector", query_embedding=None))
            with self.assertRaises(ValueError):
                repo.search(
                    SearchQuery(
                        text="graça",
                        mode="lexical_bm25",
                        filters=SearchFilters(book_id="INVALID"),
                    )
                )
            with self.assertRaises(ValueError):
                repo.search(
                    SearchQuery(
                        text="graça",
                        mode="lexical_bm25",
                        filters=SearchFilters(chapter=15),
                    )
                )
            with self.assertRaises(ValueError):
                repo.search(
                    SearchQuery(
                        text="graça",
                        mode="lexical_bm25",
                        filters=SearchFilters(video_ids=("vid' OR '1'='1",)),
                    )
                )
            with self.assertRaises(IndexCompatibilityError):
                other_provider = SentenceTransformerEmbeddingProvider(
                    "intfloat/multilingual-e5-base",
                    backend=backend,
                )
                SermonSearchService(repository=repo, embedding_provider=other_provider)

    @unittest.skipUnless(
        os.environ.get("TBS_RUN_LIVE_EMBEDDING_TESTS") == "1",
        "Defina TBS_RUN_LIVE_EMBEDDING_TESTS=1 para executar o smoke test real de recuperação híbrida com EmbeddingGemma 300M.",
    )
    def test_live_embeddinggemma_hybrid_retrieval_and_dedup_cpu(self) -> None:
        t0 = time.perf_counter()
        provider = SentenceTransformerEmbeddingProvider(
            DEFAULT_EMBEDDING_MODEL,
            batch_size=4,
            local_files_only=os.environ.get("HF_HUB_OFFLINE") == "1",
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
        drafts_v1 = assemble_chunks_from_boundaries(
            doc,
            boundaries,
            ChunkingOptions(mode="llm_contextual", index_version="v1", hard_token_ceiling=1800),
            token_counter=provider.make_token_counter(),
            created_at="2026-12-29T12:30:00Z",
        )
        # Confirma que os 2 chunks da fixture realmente compartilham o segmento de overlap 's3'
        self.assertEqual(set(drafts_v1[0].segment_ids) & set(drafts_v1[1].segment_ids), {"s3"})

        extra_draft = _make_draft(
            video_id="Rom08Consolo",
            video_title="Esperança nas Aflições Presentes",
            preacher_name="Igreja Bíblica Bereia",
            chunk_num=1,
            segment_ids=("s1", "s2"),
            start_sec=10.0,
            end_sec=44.5,
            topic="Segurança do amor de Cristo na tribulação",
            context_description="Exposição de Romanos 8 sobre a certeza de que nem tribulação nem angústia nos separam do amor de Deus.",
            text_original="Nem a morte, nem a vida, nem a tribulação presente poderão nos separar do amor de Deus que está em Cristo Jesus.",
            bible_references=(
                BibleReference("ROM", 8, 35, 39, "Romanos 8:35-39", "explicit"),
            ),
            source_hash="f" * 64,
        )

        with tempfile.TemporaryDirectory() as tmp:
            repo = LanceDbSearchRepository.open_versioned(tmp, index_version="v1")
            indexer = SermonVideoIndexer(repository=repo, embedding_provider=provider)
            indexer.index_chunk_drafts(doc.video_id, drafts_v1)
            indexer.index_chunk_drafts("Rom08Consolo", (extra_draft,))

            service = SermonSearchService(repository=repo, embedding_provider=provider)

            # 1) Rota lexical_bm25 isolada sobre frase do overlap ('remorso vazio'): deduplica vizinho!
            lex_res = service.retrieve("arrependimento remorso vazio", mode="lexical_bm25", top_k=5)
            self.assertEqual(lex_res.embedding_ms, 0.0)
            prd_lex_ids = [h.chunk_id for h in lex_res.hits if h.video_id == doc.video_id]
            self.assertEqual(len(prd_lex_ids), 1)

            # 2) Rota vector isolada (paráfrase sem termos literais sobre perseverança no sofrimento -> Rom08Consolo)
            vec_res = service.retrieve(
                "Qual promessa bíblica garante que o sofrimento não destrói a comunhão do cristão com o Salvador?",
                mode="vector",
                top_k=3,
            )
            self.assertEqual(vec_res.hits[0].chunk_id, "Rom08Consolo_0001")

            # 3) Rota hybrid_rrf combinada + deduplicação + proveniência completa
            hyb_res = service.retrieve(
                "Lucas 15:17-20 o que significa o filho pródigo cair em si?",
                mode="hybrid_rrf",
                top_k=5,
            )
            self.assertEqual(hyb_res.hits[0].chunk_id, "PrdG01Lc15X_0001")
            self.assertEqual(hyb_res.hits[0].lexical_rank, 1)
            self.assertEqual(hyb_res.hits[0].vector_rank, 1)
            self.assertAlmostEqual(hyb_res.hits[0].score, 2.0 / 61.0, places=6)
            # Vizinho PrdG01Lc15X_0002 suprimido pelo overlap 's3', enquanto Rom08Consolo_0001 não-sobreposto permanece elegível
            self.assertNotIn("PrdG01Lc15X_0002", [h.chunk_id for h in hyb_res.hits])
            self.assertEqual(hyb_res.hits[0].text_original, drafts_v1[0].text_original)

            total_elapsed_ms = (time.perf_counter() - t0) * 1000.0
            rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
            print(
                f"\n[LIVE T20 HYBRID SMOKE] lex_search={lex_res.search_ms:.2f}ms "
                f"vec_embed={vec_res.embedding_ms:.1f}ms vec_search={vec_res.search_ms:.2f}ms "
                f"hyb_embed={hyb_res.embedding_ms:.1f}ms hyb_search={hyb_res.search_ms:.2f}ms "
                f"hyb_total={hyb_res.total_ms:.1f}ms suite_elapsed={total_elapsed_ms:.1f}ms "
                f"peak_rss={rss_mb:.1f}MiB"
            )


if __name__ == "__main__":
    unittest.main()
