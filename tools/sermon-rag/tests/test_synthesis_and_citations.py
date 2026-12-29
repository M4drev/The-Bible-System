"""Testes da T21: síntese via `agy` headless sobre `text_original`, validação de citações e recusa."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any, Literal, Sequence
import unittest
from unittest.mock import patch

from sermon_rag import (
    DEFAULT_CHUNKING_AGY_MODEL,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_SYNTHESIS_AGY_MODEL,
    EMBEDDING_DIMENSION,
    REFUSAL_MESSAGE,
    AgyChunkingConfig,
    AgyCliError,
    AgyEnvelope,
    Answer,
    AntigravitySynthesisConfig,
    AntigravitySynthesisProvider,
    Chunk,
    DeterministicCitationValidator,
    LanceDbSearchRepository,
    RawLlmCitation,
    RawSynthesisOutput,
    SearchHit,
    SermonQaService,
    SermonSearchService,
    SynthesisProviderError,
    TokenUsage,
    build_synthesis_prompt,
    format_synthesis_evidence_block,
    hit_to_synthesis_evidence,
    select_evidence_within_token_budget,
    validate_against_schema,
)
from sermon_rag.ports import (
    RawSynthesisResult,
    SearchQuery,
    SynthesisRequest,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN_PATH = REPO_ROOT / "tests/fixtures/sermon-rag/contracts_golden.json"


def _make_usage(inp: int = 900, out: int = 120, think: int = 30) -> TokenUsage:
    return TokenUsage(
        input_tokens=inp,
        output_tokens=out,
        thinking_tokens=think,
        cache_read_tokens=0,
        total_tokens=inp + out + think,
    )


class _CountingRepositoryProxy:
    """Proxy sobre `LanceDbSearchRepository` para auditar chamadas de busca vs. resolução por ID."""

    def __init__(self, inner: LanceDbSearchRepository) -> None:
        self._inner = inner
        self.search_calls = 0
        self.get_by_ids_calls = 0

    @property
    def index_version(self) -> str:
        return self._inner.index_version

    @property
    def embedding_model(self) -> str:
        return self._inner.embedding_model

    def get_video_source_hash(self, video_id: str) -> str | None:
        return self._inner.get_video_source_hash(video_id)

    def upsert_video_chunks(self, video_id: str, chunks: Sequence[Chunk]) -> None:
        self._inner.upsert_video_chunks(video_id, chunks)

    def remove_video(self, video_id: str) -> None:
        self._inner.remove_video(video_id)

    def search(self, query: SearchQuery) -> Sequence[SearchHit]:
        self.search_calls += 1
        return self._inner.search(query)

    def get_chunks_by_ids(self, chunk_ids: Sequence[str]) -> Sequence[SearchHit]:
        self.get_by_ids_calls += 1
        return self._inner.get_chunks_by_ids(chunk_ids)


class _FixedQueryEmbeddingProvider:
    """Provedor determinístico 768D sem rede para alimentar a busca híbrida nos testes da T21."""

    def __init__(self, query_vec: Sequence[float]) -> None:
        self._vec = tuple(float(v) for v in query_vec)
        self.query_calls = 0

    @property
    def model_id(self) -> str:
        return DEFAULT_EMBEDDING_MODEL

    @property
    def dimension(self) -> int:
        return EMBEDDING_DIMENSION

    @property
    def max_tokens(self) -> int:
        return 2048

    def embed_documents(self, texts: Sequence[str]) -> Sequence[tuple[float, ...]]:
        return tuple(self._vec for _ in texts)

    def embed_query(self, query: str) -> tuple[float, ...]:
        self.query_calls += 1
        return self._vec


class _DummyCodexProvider:
    """Dublê de `SynthesisProvider` (`provider_id='codex'`) validando desacoplamento de CLI."""

    @property
    def provider_id(self) -> Literal["antigravity", "codex"]:
        return "codex"

    def synthesize(self, request: SynthesisRequest) -> RawSynthesisResult:
        first = request.evidence[0]
        return RawSynthesisResult(
            output=RawSynthesisOutput(
                status="answered",
                answer="Síntese verificada via protocolo agnóstico SynthesisProvider.",
                citations=(
                    RawLlmCitation(
                        chunk_id=first.chunk_id,
                        video_id=first.video_id,
                    ),
                ),
            ),
            usage=_make_usage(400, 60, 0),
            duration_ms=12.5,
        )


class SynthesisAndCitationValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        cls.golden_chunks = tuple(Chunk.from_dict(c) for c in cls.golden["chunks"])
        cls.golden_hit_1 = SearchHit.from_dict(cls.golden["search_hits"][0])
        chunk_2 = cls.golden_chunks[1]
        cls.golden_hit_2 = SearchHit(
            chunk_id=chunk_2.chunk_id,
            video_id=chunk_2.video_id,
            video_title=chunk_2.video_title,
            preacher_name=chunk_2.preacher_name,
            segment_ids=chunk_2.segment_ids,
            start_sec=chunk_2.start_sec,
            end_sec=chunk_2.end_sec,
            language=chunk_2.language,
            topic=chunk_2.topic,
            bible_references=chunk_2.bible_references,
            text_original=chunk_2.text_original,
            score=0.016129,
            lexical_rank=2,
            vector_rank=2,
            lexical_score=5.1,
            vector_score=0.84,
        )

    def _create_populated_repo(self, tmp_dir: str) -> LanceDbSearchRepository:
        repo = LanceDbSearchRepository.open_versioned(
            Path(tmp_dir),
            index_version="v1",
            embedding_model=DEFAULT_EMBEDDING_MODEL,
        )
        repo.upsert_video_chunks(self.golden["video_id"], self.golden_chunks)
        return repo

    def test_prompt_exposes_only_text_original_and_manifest_provenance(self) -> None:
        hit_with_llm_metadata = SearchHit(
            chunk_id="VidSec_0001",
            video_id="VidSec",
            video_title="Sermão de Teste",
            preacher_name="Canal Fiel",
            segment_ids=("s1", "s2"),
            start_sec=10.0,
            end_sec=28.5,
            language="pt-BR",
            topic="TOPICO_SECRETO_GERADO_POR_LLM_NAO_ENVIAR",
            bible_references=self.golden_hit_2.bible_references,
            text_original="Fala literal imutável do pregador no púlpito.",
            score=0.5,
            lexical_rank=1,
            vector_rank=1,
            lexical_score=4.0,
            vector_score=0.88,
        )

        evidence = hit_to_synthesis_evidence(hit_with_llm_metadata)
        prompt = build_synthesis_prompt(
            SynthesisRequest(
                question="O que o pregador afirmou literalmente?",
                evidence=(evidence,),
            )
        )

        self.assertIn("Fala literal imutável do pregador no púlpito.", prompt)
        self.assertIn("chunk_id: VidSec_0001", prompt)
        self.assertIn("video_id: VidSec", prompt)
        self.assertIn("video_title: Sermão de Teste", prompt)
        self.assertIn("preacher_name: Canal Fiel", prompt)
        self.assertIn(REFUSAL_MESSAGE, prompt)
        self.assertIn("<<<QUESTION_START>>>", prompt)
        self.assertIn("<<<TEXT_ORIGINAL_START>>>", prompt)

        # Metadados auxiliares de recuperação/chunking jamais podem vazar para a síntese
        self.assertNotIn("TOPICO_SECRETO_GERADO_POR_LLM_NAO_ENVIAR", prompt)
        self.assertNotIn("Efésios 2:8-9", prompt)
        self.assertNotIn("thematic", prompt)
        self.assertNotIn("context_description", prompt)

    def test_token_budget_cuts_only_on_complete_chunk_boundaries(self) -> None:
        hit_3 = SearchHit(
            chunk_id="OtherVid_0003",
            video_id="OtherVid",
            video_title="Outro Sermão",
            preacher_name="Canal Bereia",
            segment_ids=("s1",),
            start_sec=5.0,
            end_sec=40.0,
            language="pt-BR",
            topic="Perseverança",
            bible_references=(),
            text_original=" ".join(["palavra_longa_sem_corte"] * 60),
            score=0.01,
            lexical_rank=3,
            vector_rank=None,
            lexical_score=2.0,
            vector_score=None,
        )

        ev1_tokens = len(format_synthesis_evidence_block(1, hit_to_synthesis_evidence(self.golden_hit_1)).split())
        ev2_tokens = len(format_synthesis_evidence_block(2, hit_to_synthesis_evidence(self.golden_hit_2)).split())
        budget_for_two = ev1_tokens + ev2_tokens + 2

        selected_hits, selected_ev = select_evidence_within_token_budget(
            (self.golden_hit_1, self.golden_hit_2, hit_3),
            max_chunks=8,
            max_evidence_tokens=budget_for_two,
            token_counter=lambda txt: len(txt.split()),
        )

        self.assertEqual([h.chunk_id for h in selected_hits], ["PrdG01Lc15X_0001", "PrdG01Lc15X_0002"])
        self.assertEqual([e.chunk_id for e in selected_ev], ["PrdG01Lc15X_0001", "PrdG01Lc15X_0002"])
        self.assertEqual(selected_ev[0].text_original, self.golden_hit_1.text_original)
        self.assertEqual(selected_ev[1].text_original, self.golden_hit_2.text_original)

        # Orçamento insuficiente para qualquer bloco completo retorna vazio sem truncar string
        empty_hits, empty_ev = select_evidence_within_token_budget(
            (self.golden_hit_1,),
            max_chunks=5,
            max_evidence_tokens=3,
            token_counter=lambda txt: len(txt.split()),
        )
        self.assertEqual(empty_hits, ())
        self.assertEqual(empty_ev, ())

    def test_antigravity_provider_isolation_flags_and_single_turn_guard(self) -> None:
        evidence = (hit_to_synthesis_evidence(self.golden_hit_1),)
        req = SynthesisRequest(question="Qual é a definição de arrependimento?", evidence=evidence)

        with patch("sermon_rag.synthesis.run_agy_headless") as mock_run:
            mock_run.return_value = AgyEnvelope(
                conversation_id="conv-ok",
                status="SUCCESS",
                structured_output=self.golden["agy_synthesis_envelope"]["structured_output"],
                duration_seconds=1.1,
                usage=_make_usage(),
                num_turns=1,
            )
            provider = AntigravitySynthesisProvider(
                AntigravitySynthesisConfig(timeout_seconds=60, effort="low")
            )
            res = provider.synthesize(req)
            self.assertEqual(provider.provider_id, "antigravity")
            self.assertEqual(res.output.status, "answered")
            mock_run.assert_called_once()
            _, kwargs = mock_run.call_args
            self.assertEqual(mock_run.call_args.args[1], "synthesis")
            self.assertTrue(kwargs["sandbox"])
            self.assertTrue(kwargs["isolate_cwd"])
            self.assertEqual(kwargs["timeout_seconds"], 60)
            self.assertEqual(kwargs["model"], DEFAULT_SYNTHESIS_AGY_MODEL)
            self.assertEqual(DEFAULT_SYNTHESIS_AGY_MODEL, "gemini-helium-low")
            self.assertEqual(AgyChunkingConfig().model, DEFAULT_CHUNKING_AGY_MODEL)
            self.assertEqual(AgyChunkingConfig().effort, "high")
            self.assertEqual(DEFAULT_CHUNKING_AGY_MODEL, "gemini-helium-high")

        # Schema enxuto de saída da IA rejeita start_sec/end_sec para evitar geração inútil de números
        with self.assertRaises(ValueError):
            validate_against_schema(
                {
                    "status": "answered",
                    "answer": "Resposta",
                    "citations": [
                        {
                            "chunk_id": "PrdG01Lc15X_0001",
                            "video_id": "PrdG01Lc15X",
                            "start_sec": 2.0,
                            "end_sec": 24.0,
                        }
                    ],
                },
                "synthesis",
            )

        # Se o agy executar > 1 turno (uso de ferramenta ou loop agêntico), deve bloquear deterministicamente
        multi_turn_provider = AntigravitySynthesisProvider(
            agy_runner=lambda _prompt: AgyEnvelope(
                conversation_id="conv-loop",
                status="SUCCESS",
                structured_output=self.golden["agy_synthesis_envelope"]["structured_output"],
                duration_seconds=3.5,
                usage=_make_usage(1200, 150, 200),
                num_turns=2,
            )
        )
        with self.assertRaises(SynthesisProviderError) as ctx:
            multi_turn_provider.synthesize(req)
        self.assertIn("num_turns=2", str(ctx.exception))
        self.assertIsNotNone(ctx.exception.usage)
        assert ctx.exception.usage is not None
        self.assertEqual(ctx.exception.usage.total_tokens, 1550)

    def test_validator_resolves_canonical_timestamps_from_lancedb_and_deduplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_populated_repo(tmp)
            validator = DeterministicCitationValidator(repository=repo)

            # IA envia apenas chunk_id e video_id (mesmo repetido); banco resolve start_sec=2.0 e end_sec=24.0
            raw = RawSynthesisOutput(
                status="answered",
                answer=self.golden["agy_synthesis_envelope"]["structured_output"]["answer"],
                citations=(
                    RawLlmCitation(
                        chunk_id="PrdG01Lc15X_0001",
                        video_id="PrdG01Lc15X",
                    ),
                    RawLlmCitation(
                        chunk_id="PrdG01Lc15X_0001",
                        video_id="PrdG01Lc15X",
                    ),
                ),
            )

            result = validator.validate(raw, (self.golden_hit_1,))
            self.assertTrue(result.ok)
            self.assertIsNotNone(result.answer)
            assert result.answer is not None
            self.assertEqual(result.answer.to_dict(), self.golden["answers"]["answered"])
            self.assertEqual(len(result.answer.citations), 1)
            self.assertEqual(result.answer.citations[0].start_sec, 2.0)
            self.assertEqual(result.answer.citations[0].end_sec, 24.0)

    def test_validator_rejects_unallowed_db_chunks_wrong_video_and_contradictions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_populated_repo(tmp)
            validator = DeterministicCitationValidator(repository=repo)

            # 1) PrdG01Lc15X_0002 existe no LanceDB, mas NÃO foi enviado em allowed_hits (apenas _0001 foi enviado)
            unallowed_db_chunk = RawSynthesisOutput(
                status="answered",
                answer="Resposta citando chunk do banco que não estava no prompt.",
                citations=(
                    RawLlmCitation(
                        chunk_id="PrdG01Lc15X_0002",
                        video_id="PrdG01Lc15X",
                    ),
                ),
            )
            res_unallowed = validator.validate(unallowed_db_chunk, (self.golden_hit_1,))
            self.assertFalse(res_unallowed.ok)
            self.assertIn("não pertence ao lote efetivamente enviado", res_unallowed.errors[0])

            # 2) chunk_id permitido, mas com video_id de outro vídeo
            wrong_video = RawSynthesisOutput(
                status="answered",
                answer="Resposta com video_id trocado.",
                citations=(
                    RawLlmCitation(
                        chunk_id="PrdG01Lc15X_0001",
                        video_id="VideoErrado999",
                    ),
                ),
            )
            res_wrong_vid = validator.validate(wrong_video, (self.golden_hit_1,))
            self.assertFalse(res_wrong_vid.ok)
            self.assertIn("diverge do video_id real", res_wrong_vid.errors[0])

            # 3) status='answered' sem nenhuma citação
            answered_no_cit = RawSynthesisOutput(
                status="answered",
                answer="Afirmação solta sem citações.",
                citations=(),
            )
            res_no_cit = validator.validate(answered_no_cit, (self.golden_hit_1,))
            self.assertFalse(res_no_cit.ok)
            self.assertIn("sem citações", res_no_cit.errors[0])

            # 4) status='answered' trazendo texto de recusa canônica
            answered_refusal_text = RawSynthesisOutput(
                status="answered",
                answer=REFUSAL_MESSAGE,
                citations=(
                    RawLlmCitation(
                        chunk_id="PrdG01Lc15X_0001",
                        video_id="PrdG01Lc15X",
                    ),
                ),
            )
            res_contradiction_1 = validator.validate(answered_refusal_text, (self.golden_hit_1,))
            self.assertFalse(res_contradiction_1.ok)

            # 5) status='insufficient_evidence' acompanhado de citações preenchidas
            refusal_with_cit = RawSynthesisOutput(
                status="insufficient_evidence",
                answer=REFUSAL_MESSAGE,
                citations=(
                    RawLlmCitation(
                        chunk_id="PrdG01Lc15X_0001",
                        video_id="PrdG01Lc15X",
                    ),
                ),
            )
            res_contradiction_2 = validator.validate(refusal_with_cit, (self.golden_hit_1,))
            self.assertFalse(res_contradiction_2.ok)

            # 6) status='insufficient_evidence' com texto livre especulativo -> normaliza para REFUSAL_MESSAGE
            speculative_refusal = RawSynthesisOutput(
                status="insufficient_evidence",
                answer="Não achei na pregação, mas historicamente isso ocorreu no século IV.",
                citations=(),
            )
            res_clean_refusal = validator.validate(speculative_refusal, (self.golden_hit_1,))
            self.assertTrue(res_clean_refusal.ok)
            assert res_clean_refusal.answer is not None
            self.assertEqual(res_clean_refusal.answer.answer, REFUSAL_MESSAGE)
            self.assertEqual(res_clean_refusal.answer.refusal_reason, "model_insufficient_evidence")
            self.assertEqual(res_clean_refusal.answer.citations, ())

            # 7) Vídeo removido do banco antes da resolução canônica -> rejeita citação órfã no banco
            repo.remove_video("PrdG01Lc15X")
            valid_raw = RawSynthesisOutput.from_dict(
                self.golden["agy_synthesis_envelope"]["structured_output"]
            )
            res_deleted = validator.validate(valid_raw, (self.golden_hit_1,))
            self.assertFalse(res_deleted.ok)
            self.assertIn("não foi encontrado no repositório LanceDB", res_deleted.errors[0])

    def test_qa_service_short_circuits_on_no_hits_without_calling_agy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw_repo = LanceDbSearchRepository.open_versioned(
                Path(tmp),
                index_version="v1",
                embedding_model=DEFAULT_EMBEDDING_MODEL,
            )
            repo = _CountingRepositoryProxy(raw_repo)
            emb = _FixedQueryEmbeddingProvider(self.golden_chunks[0].embedding)
            search_svc = SermonSearchService(repository=repo, embedding_provider=emb)

            agy_calls = 0

            def _should_not_be_called(_prompt: str) -> AgyEnvelope:
                nonlocal agy_calls
                agy_calls += 1
                raise AssertionError("agy não deve ser invocado quando a busca retorna 0 hits.")

            qa = SermonQaService(
                search_service=search_svc,
                synthesis_provider=AntigravitySynthesisProvider(agy_runner=_should_not_be_called),
            )
            answer = qa.ask("Qual o ensino sobre arrependimento?", mode="hybrid_rrf")

            self.assertEqual(agy_calls, 0)
            self.assertEqual(repo.search_calls, 1)
            self.assertEqual(answer.status, "insufficient_evidence")
            self.assertEqual(answer.answer, REFUSAL_MESSAGE)
            self.assertEqual(answer.refusal_reason, "no_hits")
            self.assertEqual(answer.citations, ())
            self.assertIsNone(answer.usage)
            assert answer.latency_ms is not None
            self.assertEqual(answer.latency_ms.synthesis_ms, 0.0)

    def test_qa_service_recovers_on_single_controlled_retry_without_new_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _CountingRepositoryProxy(self._create_populated_repo(tmp))
            emb = _FixedQueryEmbeddingProvider(self.golden_chunks[0].embedding)
            search_svc = SermonSearchService(repository=repo, embedding_provider=emb)

            prompts_seen: list[str] = []

            def _runner_fail_once_then_fix(prompt: str) -> AgyEnvelope:
                prompts_seen.append(prompt)
                if len(prompts_seen) == 1:
                    # 1ª tentativa inventa um chunk_id inexistente
                    return AgyEnvelope(
                        conversation_id="c1",
                        status="SUCCESS",
                        structured_output={
                            "status": "answered",
                            "answer": "O arrependimento bíblico é mudança real de direção rumo ao Pai.",
                            "citations": [
                                {
                                    "chunk_id": "PrdG01Lc15X_9999",
                                    "video_id": "PrdG01Lc15X",
                                }
                            ],
                        },
                        duration_seconds=0.8,
                        usage=_make_usage(800, 100, 20),
                        num_turns=1,
                    )
                # 2ª tentativa corrige o chunk_id; timestamps são resolvidos diretamente no LanceDB
                return AgyEnvelope(
                    conversation_id="c2",
                    status="SUCCESS",
                    structured_output={
                        "status": "answered",
                        "answer": "O arrependimento bíblico é mudança real de direção rumo ao Pai.",
                        "citations": [
                            {
                                "chunk_id": "PrdG01Lc15X_0001",
                                "video_id": "PrdG01Lc15X",
                            }
                        ],
                    },
                    duration_seconds=0.9,
                    usage=_make_usage(950, 90, 10),
                    num_turns=1,
                )

            qa = SermonQaService(
                search_service=search_svc,
                synthesis_provider=AntigravitySynthesisProvider(agy_runner=_runner_fail_once_then_fix),
            )
            answer = qa.ask("O que é arrependimento em Lucas 15?", mode="lexical_bm25")

            self.assertEqual(repo.search_calls, 1, "Retry de síntese jamais pode disparar nova busca.")
            self.assertEqual(len(prompts_seen), 2)
            self.assertIn("CORREÇÃO OBRIGATÓRIA DA TENTATIVA ANTERIOR", prompts_seen[1])
            self.assertIn("PrdG01Lc15X_9999", prompts_seen[1])

            self.assertEqual(answer.status, "answered")
            self.assertIsNone(answer.refusal_reason)
            self.assertEqual(len(answer.citations), 1)
            self.assertEqual(answer.citations[0].chunk_id, "PrdG01Lc15X_0001")
            self.assertEqual(answer.citations[0].start_sec, 2.0)
            self.assertEqual(answer.citations[0].end_sec, 24.0)
            assert answer.usage is not None
            self.assertEqual(answer.usage.total_tokens, (800 + 100 + 20) + (950 + 90 + 10))
            assert qa.last_trace is not None
            self.assertEqual(qa.last_trace.synthesis_calls, 2)
            self.assertTrue(qa.last_trace.retried)

    def test_qa_service_refuses_explicitly_when_invalid_citations_or_schema_failures_persist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _CountingRepositoryProxy(self._create_populated_repo(tmp))
            emb = _FixedQueryEmbeddingProvider(self.golden_chunks[0].embedding)
            search_svc = SermonSearchService(repository=repo, embedding_provider=emb)

            # Cenário A: citações inválidas nas 2 chamadas -> refusal_reason='invalid_citations_after_retry'
            bad_cit_calls = 0

            def _always_orphan_citation(_prompt: str) -> AgyEnvelope:
                nonlocal bad_cit_calls
                bad_cit_calls += 1
                return AgyEnvelope(
                    conversation_id=f"orphan-{bad_cit_calls}",
                    status="SUCCESS",
                    structured_output={
                        "status": "answered",
                        "answer": "Afirmação com citação inventada.",
                        "citations": [
                            {
                                "chunk_id": "Inexistente_0001",
                                "video_id": "PrdG01Lc15X",
                            }
                        ],
                    },
                    duration_seconds=0.5,
                    usage=_make_usage(500, 50, 0),
                    num_turns=1,
                )

            qa_bad_cit = SermonQaService(
                search_service=search_svc,
                synthesis_provider=AntigravitySynthesisProvider(agy_runner=_always_orphan_citation),
            )
            ans_orphan = qa_bad_cit.ask("Lucas 15 arrependimento", mode="lexical_bm25")

            self.assertEqual(bad_cit_calls, 2, "Deve executar 1 chamada + no máximo 1 tentativa de correção.")
            self.assertEqual(repo.search_calls, 1)
            self.assertEqual(ans_orphan.status, "insufficient_evidence")
            self.assertEqual(ans_orphan.answer, REFUSAL_MESSAGE)
            self.assertEqual(ans_orphan.citations, ())
            self.assertEqual(ans_orphan.refusal_reason, "invalid_citations_after_retry")
            assert ans_orphan.usage is not None
            self.assertEqual(ans_orphan.usage.total_tokens, 1100)

            # Cenário B: falha estrutural/JSON/CLI nas 2 chamadas -> refusal_reason='synthesis_validation_failed'
            cli_fail_calls = 0

            def _always_malformed(_prompt: str) -> AgyEnvelope:
                nonlocal cli_fail_calls
                cli_fail_calls += 1
                raise AgyCliError("Saída estruturada do agy violou o schema: campo ausente")

            qa_cli_fail = SermonQaService(
                search_service=search_svc,
                synthesis_provider=AntigravitySynthesisProvider(agy_runner=_always_malformed),
            )
            ans_cli_fail = qa_cli_fail.ask("Lucas 15 arrependimento", mode="lexical_bm25")

            self.assertEqual(cli_fail_calls, 2)
            self.assertEqual(repo.search_calls, 2)
            self.assertEqual(ans_cli_fail.status, "insufficient_evidence")
            self.assertEqual(ans_cli_fail.answer, REFUSAL_MESSAGE)
            self.assertEqual(ans_cli_fail.citations, ())
            self.assertEqual(ans_cli_fail.refusal_reason, "synthesis_validation_failed")

    def test_qa_service_supports_alternative_synthesis_provider_protocol_and_ts_contract_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_populated_repo(tmp)
            emb = _FixedQueryEmbeddingProvider(self.golden_chunks[0].embedding)
            search_svc = SermonSearchService(repository=repo, embedding_provider=emb)

            qa_codex = SermonQaService(
                search_service=search_svc,
                synthesis_provider=_DummyCodexProvider(),
            )
            answered = qa_codex.ask("Lucas 15 arrependimento", mode="hybrid_rrf")
            self.assertEqual(answered.status, "answered")
            self.assertEqual(answered.citations[0].start_sec, 2.0)
            self.assertEqual(answered.citations[0].end_sec, 24.0)

            samples: list[dict[str, Any]] = [
                answered.to_dict(),
                Answer(
                    status="insufficient_evidence",
                    answer=REFUSAL_MESSAGE,
                    citations=(),
                    refusal_reason="no_hits",
                ).to_dict(),
                Answer(
                    status="insufficient_evidence",
                    answer=REFUSAL_MESSAGE,
                    citations=(),
                    refusal_reason="model_insufficient_evidence",
                    usage=_make_usage(600, 30, 0),
                ).to_dict(),
                Answer(
                    status="insufficient_evidence",
                    answer=REFUSAL_MESSAGE,
                    citations=(),
                    refusal_reason="invalid_citations_after_retry",
                ).to_dict(),
                Answer(
                    status="insufficient_evidence",
                    answer=REFUSAL_MESSAGE,
                    citations=(),
                    refusal_reason="synthesis_validation_failed",
                ).to_dict(),
            ]

            for sample in samples:
                roundtrip = Answer.from_dict(sample)
                self.assertEqual(roundtrip.to_dict(), sample)

            node_script = (
                "import assert from 'node:assert/strict';"
                "import { validateAnswer } from './src/features/sermon-search/domain/contracts.ts';"
                "const items = JSON.parse(process.argv[1]);"
                "for (const item of items) { assert.equal(validateAnswer(item), true); }"
            )
            completed = subprocess.run(
                ["node", "--input-type=module", "-e", node_script, json.dumps(samples, ensure_ascii=False)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                completed.returncode,
                0,
                f"Falha na paridade Python -> TypeScript validateAnswer: {completed.stderr}",
            )

    @unittest.skipUnless(
        os.environ.get("TBS_RUN_LIVE_AGY_TESTS") == "1",
        "Defina TBS_RUN_LIVE_AGY_TESTS=1 para executar o smoke test real com `agy` headless sem TTY.",
    )
    def test_live_agy_headless_synthesis_answer_and_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._create_populated_repo(tmp)
            emb = _FixedQueryEmbeddingProvider(self.golden_chunks[0].embedding)
            search_svc = SermonSearchService(repository=repo, embedding_provider=emb)
            provider = AntigravitySynthesisProvider(
                AntigravitySynthesisConfig(timeout_seconds=90, effort="low")
            )
            qa = SermonQaService(
                search_service=search_svc,
                synthesis_provider=provider,
            )

            # 1) Pergunta respondível pelo texto original de Lucas 15:17-20
            answered = qa.ask(
                "Segundo a pregação sobre Lucas 15:17-20, o que o arrependimento bíblico é e não é?",
                mode="hybrid_rrf",
                top_k=2,
            )
            self.assertEqual(answered.status, "answered")
            self.assertIsNone(answered.refusal_reason)
            self.assertGreaterEqual(len(answered.citations), 1)
            self.assertEqual(answered.citations[0].video_id, "PrdG01Lc15X")
            self.assertIn(answered.citations[0].chunk_id, ("PrdG01Lc15X_0001", "PrdG01Lc15X_0002"))
            if answered.citations[0].chunk_id == "PrdG01Lc15X_0001":
                self.assertEqual((answered.citations[0].start_sec, answered.citations[0].end_sec), (2.0, 24.0))
            else:
                self.assertEqual((answered.citations[0].start_sec, answered.citations[0].end_sec), (25.0, 39.8))
            self.assertIsNotNone(answered.usage)
            assert answered.usage is not None
            self.assertGreater(answered.usage.total_tokens, 0)

            # 2) Pergunta sem resposta no acervo (forçando envio dos chunks via rota vetorial para testar recusa do modelo)
            refused = qa.ask(
                "Em qual ano ocorreu o Concílio de Niceia e quantos bispos assinaram o credo segundo o pregador?",
                mode="vector",
                top_k=2,
            )
            assert qa.last_trace is not None
            self.assertGreaterEqual(qa.last_trace.synthesis_calls, 1)
            self.assertEqual(refused.status, "insufficient_evidence")
            self.assertEqual(refused.answer, REFUSAL_MESSAGE)
            self.assertEqual(refused.citations, ())
            self.assertEqual(refused.refusal_reason, "model_insufficient_evidence")


if __name__ == "__main__":
    unittest.main()
