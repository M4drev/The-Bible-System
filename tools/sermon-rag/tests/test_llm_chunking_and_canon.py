"""Testes de comportamento da T18: cânon USFM/BLIVRE, lotes deslizantes, cache atômico, retries e `agy` headless."""

from __future__ import annotations

from collections import defaultdict
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unittest

from sermon_rag import (
    CANON_BOOKS,
    USFM_BOOK_IDS,
    AgyChunkBoundaryProvider,
    AgyChunkingConfig,
    AgyCliError,
    AgyEnvelope,
    ChunkingBatchCache,
    LocalExtractionTranscriptSource,
    SermonChunkingError,
    SermonChunkingService,
    TokenUsage,
    TranscriptDocument,
    TranscriptSegment,
    build_agy_headless_command,
    compute_batch_hash,
    estimate_subword_tokens,
    format_canonical_bible_label,
    is_valid_canon_passage,
    normalize_and_filter_bible_references,
    reconstruct_segments_without_overlap,
    run_agy_headless,
)
from sermon_rag.ports import ChunkingOptions

REPO_ROOT = Path(__file__).resolve().parents[3]
BLIVRE_DIR = REPO_ROOT / "content/packages/blivre"
GOLDEN_EXTRACTION_DIR = REPO_ROOT / "tests/fixtures/sermon-rag/extractions/youtube-PrdG01Lc15X"


def _make_multi_segment_document(segment_count: int = 12) -> TranscriptDocument:
    segments: list[TranscriptSegment] = []
    for idx in range(1, segment_count + 1):
        start = float((idx - 1) * 7)
        end = start + 6.2
        text = (
            f"No trecho {idx}, meditamos sobre a graça soberana revelada em Lucas capítulo 15 "
            f"e aplicada à perseverança diária da comunidade cristã."
        )
        segments.append(
            TranscriptSegment(
                segment_id=f"s{idx}",
                video_id="SlideVid001",
                index=idx,
                start_sec=start,
                end_sec=end,
                text_original=text,
                text_clean=text,
                language="pt-BR",
                source_cue_indices=(idx,),
            )
        )
    return TranscriptDocument(
        video_id="SlideVid001",
        video_title="Exposição de Lucas 15 e a Graça",
        preacher_name="Igreja Bíblica Bereia",
        language="pt-BR",
        source_hash="b" * 64,
        manifest_path="/tmp/manifest.json",
        vtt_path="/tmp/content.pt-BR.vtt",
        segments=tuple(segments),
    )


def _usage(total: int = 400) -> TokenUsage:
    return TokenUsage(
        input_tokens=total - 100,
        output_tokens=80,
        thinking_tokens=20,
        cache_read_tokens=0,
        total_tokens=total,
    )


class LlmChunkingAndCanonTests(unittest.TestCase):
    def test_blivre_canon_exact_parity_with_package_records(self) -> None:
        canon_profiles = json.loads((BLIVRE_DIR / "canon-profiles.json").read_text(encoding="utf-8"))
        manifest = json.loads((BLIVRE_DIR / "manifest.json").read_text(encoding="utf-8"))

        profile_codes = {
            book["book_id"]
            for profile in canon_profiles
            for book in profile["books"]
        }
        self.assertEqual(set(CANON_BOOKS.keys()), set(USFM_BOOK_IDS))
        self.assertEqual(set(CANON_BOOKS.keys()), profile_codes)

        books_in_records: dict[str, tuple[str, str]] = {}
        max_chapter: dict[str, int] = defaultdict(int)
        verses_by_chapter: dict[tuple[str, int], set[int]] = defaultdict(set)

        with (BLIVRE_DIR / "records.jsonl").open("r", encoding="utf-8") as stream:
            for line in stream:
                rec = json.loads(line)
                rtype = rec["type"]
                if rtype == "book":
                    books_in_records[rec["code"]] = (rec["title"], rec["abbreviation"])
                elif rtype == "chapter":
                    bcode = rec["book_code"]
                    max_chapter[bcode] = max(max_chapter[bcode], int(rec["number"]))
                elif rtype == "verse":
                    verses_by_chapter[(rec["book_code"], int(rec["chapter"]))].add(
                        int(rec["label"])
                    )

        blivre_specs = {code: spec for code, spec in CANON_BOOKS.items() if spec.in_blivre}
        self.assertEqual(len(blivre_specs), 66)
        self.assertEqual(set(blivre_specs.keys()), set(books_in_records.keys()))

        total_chapters = 0
        total_verses = 0
        for code, spec in blivre_specs.items():
            title_expected, abbr_expected = books_in_records[code]
            self.assertEqual(spec.title_pt, title_expected)
            self.assertEqual(spec.abbreviation_pt, abbr_expected)
            self.assertEqual(spec.chapter_count, max_chapter[code])
            self.assertEqual(spec.chapter_count, manifest["coverage"][code]["chapters"])

            book_verses = 0
            for ch in range(1, spec.chapter_count + 1):
                actual_set = verses_by_chapter[(code, ch)]
                expected_max = spec.max_verse(ch)
                self.assertIsNotNone(expected_max)
                assert expected_max is not None
                self.assertEqual(actual_set, set(range(1, expected_max + 1)))
                book_verses += expected_max

            self.assertEqual(book_verses, manifest["coverage"][code]["verses"])
            total_chapters += spec.chapter_count
            total_verses += book_verses

        self.assertEqual(total_chapters, 1189)
        self.assertEqual(total_verses, 31102)

    def test_bible_reference_validation_normalization_deduplication_and_discard(self) -> None:
        self.assertTrue(is_valid_canon_passage("LUK", 15, 17, 20))
        self.assertTrue(is_valid_canon_passage("ROM", 8, None, None))
        self.assertFalse(is_valid_canon_passage("LUK", 15, 17, 33))  # Lucas 15 vai até 32
        self.assertFalse(is_valid_canon_passage("JHN", 3, 40, 40))   # João 3 vai até 36
        self.assertFalse(is_valid_canon_passage("JUD", 2, 1, 1))     # Judas só tem 1 cap.
        self.assertTrue(is_valid_canon_passage("SIR", 2, 1, 5, require_blivre_coverage=False))
        self.assertFalse(is_valid_canon_passage("SIR", 2, 1, 5, require_blivre_coverage=True))

        self.assertEqual(format_canonical_bible_label("LUK", 15, 17, 20), "Lucas 15:17-20")
        self.assertEqual(format_canonical_bible_label("JHN", 3, 16, 16), "João 3:16")
        self.assertEqual(format_canonical_bible_label("ROM", 8, None, None), "Romanos 8")

        raw_inputs = [
            # Versículo único enviado com verse_end=None + rótulo não padronizado: deve normalizar
            {
                "book_id": "jhn",
                "chapter": 3,
                "verse_start": 16,
                "verse_end": None,
                "label": "Jo. 3,16",
                "mention_type": "thematic",
            },
            # Mesma passagem citada depois explicitamente: deve deduplicar promovendo para 'explicit'
            {
                "book_id": "JHN",
                "chapter": 3,
                "verse_start": 16,
                "verse_end": 16,
                "label": "João 3:16",
                "mention_type": "explicit",
            },
            # Capítulo inteiro válido
            {
                "book_id": "ROM",
                "chapter": 8,
                "verse_start": None,
                "verse_end": None,
                "label": "Rm 8",
                "mention_type": "explicit",
            },
            # Versículo alucinado fora de Lucas 15 (máx 32) -> descartado
            {
                "book_id": "LUK",
                "chapter": 15,
                "verse_start": 30,
                "verse_end": 35,
                "label": "Lucas 15:30-35",
                "mention_type": "explicit",
            },
            # Capítulo inexistente (Salmos 151) -> descartado
            {
                "book_id": "PSA",
                "chapter": 151,
                "verse_start": 1,
                "verse_end": 2,
                "label": "Salmo 151",
                "mention_type": "thematic",
            },
            # Intervalo invertido -> descartado
            {
                "book_id": "EPH",
                "chapter": 2,
                "verse_start": 9,
                "verse_end": 8,
                "label": "Efésios 2:9-8",
                "mention_type": "explicit",
            },
            # Campo inventado -> descartado
            {
                "book_id": "GEN",
                "chapter": 1,
                "verse_start": 1,
                "verse_end": 1,
                "label": "Gênesis 1:1",
                "mention_type": "explicit",
                "invented_confidence": 0.99,
            },
        ]

        valid, discarded = normalize_and_filter_bible_references(raw_inputs)
        self.assertEqual(len(valid), 2)
        self.assertEqual(len(discarded), 4)

        self.assertEqual(valid[0].book_id, "JHN")
        self.assertEqual(valid[0].chapter, 3)
        self.assertEqual(valid[0].verse_start, 16)
        self.assertEqual(valid[0].verse_end, 16)
        self.assertEqual(valid[0].label, "João 3:16")
        self.assertEqual(valid[0].mention_type, "explicit")

        self.assertEqual(valid[1].book_id, "ROM")
        self.assertEqual(valid[1].chapter, 8)
        self.assertIsNone(valid[1].verse_start)
        self.assertIsNone(valid[1].verse_end)
        self.assertEqual(valid[1].label, "Romanos 8")

    def test_sliding_window_carry_over_and_zero_loss_end_to_end(self) -> None:
        doc = _make_multi_segment_document(10)
        prompts_seen: list[str] = []

        def fake_agy_runner(prompt: str) -> AgyEnvelope:
            prompts_seen.append(prompt)
            call_no = len(prompts_seen)
            if call_no == 1:
                # Lote 1 cobre s1..s4; s3..s4 fica aberto na borda para deslizar ao próximo lote!
                self.assertIn("DE s1 ATÉ s4", prompt)
                self.assertNotIn("[CONTEXTO ANTERIOR JÁ FECHADO", prompt)
                return AgyEnvelope(
                    conversation_id="conv-1",
                    status="SUCCESS",
                    duration_seconds=1.1,
                    usage=_usage(500),
                    structured_output={
                        "chunks": [
                            {
                                "segment_start_id": "s1",
                                "segment_end_id": "s2",
                                "topic": "Introdução à parábola em Lucas 15",
                                "context_description": (
                                    "Abertura da exposição situando a parábola de Lucas 15 "
                                    "no ensino de Jesus sobre arrependimento e graça soberana."
                                ),
                                "boundary_reason": "Fecha a abertura antes do argumento principal.",
                                "bible_references": [
                                    {
                                        "book_id": "LUK",
                                        "chapter": 15,
                                        "verse_start": 1,
                                        "verse_end": 7,
                                        "label": "Lc 15:1-7",
                                        "mention_type": "explicit",
                                    }
                                ],
                            },
                            {
                                "segment_start_id": "s3",
                                "segment_end_id": "s4",
                                "topic": "Argumento em andamento na borda",
                                "context_description": (
                                    "Início da explicação sobre como a graça alcança o pecador "
                                    "arrependido na caminhada diária da comunidade."
                                ),
                                "boundary_reason": "Fim parcial da janela.",
                                "bible_references": [],
                            },
                        ]
                    },
                )
            if call_no == 2:
                # Deslizou para s3..s6 com s1..s2 como contexto anterior somente-leitura!
                self.assertIn("DE s3 ATÉ s6", prompt)
                self.assertIn("[CONTEXTO ANTERIOR JÁ FECHADO", prompt)
                self.assertIn("(s2 |", prompt)
                return AgyEnvelope(
                    conversation_id="conv-2",
                    status="SUCCESS",
                    duration_seconds=1.2,
                    usage=_usage(550),
                    structured_output={
                        "chunks": [
                            {
                                "segment_start_id": "s3",
                                "segment_end_id": "s5",
                                "topic": "Desenvolvimento completo do argumento s3-s5",
                                "context_description": (
                                    "Explicação completa unindo os segmentos s3 a s5 sobre "
                                    "a atuação da graça divina na restauração do pecador."
                                ),
                                "boundary_reason": "Conclui o argumento iniciado em s3 após atravessar s4.",
                                "bible_references": [
                                    {
                                        "book_id": "LUK",
                                        "chapter": 15,
                                        "verse_start": 17,
                                        "verse_end": 20,
                                        "label": "Lucas 15:17-20",
                                        "mention_type": "explicit",
                                    },
                                    {
                                        # Referência alucinada que deve ser descartada sem erro
                                        "book_id": "LUK",
                                        "chapter": 15,
                                        "verse_start": 90,
                                        "verse_end": 95,
                                        "label": "Lucas 15:90-95",
                                        "mention_type": "thematic",
                                    },
                                ],
                            },
                            {
                                "segment_start_id": "s6",
                                "segment_end_id": "s6",
                                "topic": "Transição para aplicação pastoral",
                                "context_description": (
                                    "Início da aplicação pastoral sobre perseverança da igreja local "
                                    "diante da misericórdia recebida em Cristo."
                                ),
                                "boundary_reason": "Borda do segundo lote.",
                                "bible_references": [],
                            },
                        ]
                    },
                )
            # Lote 3 final: desliza a partir de s6 e absorve até s10!
            self.assertEqual(call_no, 3)
            self.assertIn("DE s6 ATÉ s10", prompt)
            return AgyEnvelope(
                conversation_id="conv-3",
                status="SUCCESS",
                duration_seconds=1.3,
                usage=_usage(600),
                structured_output={
                    "chunks": [
                        {
                            "segment_start_id": "s6",
                            "segment_end_id": "s8",
                            "topic": "Aplicação pastoral à comunidade cristã",
                            "context_description": (
                                "Aplicação prática da parábola de Lucas 15 à comunhão, "
                                "acolhimento e perseverança mútua na igreja local."
                            ),
                            "boundary_reason": "Encerra a aplicação comunitária antes da exortação final.",
                            "bible_references": [
                                {
                                    "book_id": "EPH",
                                    "chapter": 2,
                                    "verse_start": 8,
                                    "verse_end": 9,
                                    "label": "Ef 2.8-9",
                                    "mention_type": "thematic",
                                }
                            ],
                        },
                        {
                            "segment_start_id": "s9",
                            "segment_end_id": "s10",
                            "topic": "Exortação final e doxologia",
                            "context_description": (
                                "Conclusão da mensagem exortando os ouvintes à gratidão constante "
                                "pela fidelidade e graça soberana do Pai."
                            ),
                            "boundary_reason": "Encerramento da transcrição.",
                            "bible_references": [],
                        },
                    ]
                },
            )

        cfg = AgyChunkingConfig(
            batch_target_tokens=500,
            max_batch_segments=4,
            context_window_segments=2,
            retry_backoff_seconds=0.0,
        )
        provider = AgyChunkBoundaryProvider(cfg, agy_runner=fake_agy_runner)
        service = SermonChunkingService(
            boundary_provider=provider,
            clock=lambda: "2026-12-28T18:00:00Z",
        )
        options = ChunkingOptions(
            mode="llm_contextual",
            index_version="v1",
            target_min_tokens=35,
            target_max_tokens=45,
            overlap_min_tokens=20,
            overlap_max_tokens=45,
            hard_token_ceiling=350,
        )
        drafts = service.build_chunks(doc, options)

        self.assertEqual(len(prompts_seen), 3)
        self.assertEqual(len(drafts), 4)
        self.assertEqual(drafts[0].topic, "Introdução à parábola em Lucas 15")
        self.assertEqual(drafts[0].bible_references[0].label, "Lucas 15:1-7")
        # Confirma que o argumento s3..s5 cruzou a borda s4 do lote 1 sem ser partido!
        self.assertEqual(drafts[1].topic, "Desenvolvimento completo do argumento s3-s5")
        self.assertIn("s5", drafts[1].segment_ids)
        self.assertEqual(len(drafts[1].bible_references), 1)
        self.assertEqual(drafts[1].bible_references[0].label, "Lucas 15:17-20")
        self.assertEqual(drafts[2].bible_references[0].label, "Efésios 2:8-9")

        reconstructed = reconstruct_segments_without_overlap(doc, drafts)
        self.assertEqual(reconstructed, doc.segments)

        telemetry = service.last_telemetry
        self.assertIsNotNone(telemetry)
        assert telemetry is not None
        self.assertEqual(telemetry.batches_total, 3)
        self.assertEqual(telemetry.agy_calls, 3)
        self.assertEqual(telemetry.cache_hits, 0)
        self.assertEqual(telemetry.retries, 0)
        self.assertEqual(telemetry.usage.total_tokens, 1650)
        self.assertEqual(len(telemetry.discarded_references), 1)

    def test_retries_on_gap_and_prolix_context_injecting_correction_feedback(self) -> None:
        doc = _make_multi_segment_document(4)
        prompts_seen: list[str] = []

        def flaky_runner(prompt: str) -> AgyEnvelope:
            prompts_seen.append(prompt)
            attempt = len(prompts_seen)
            if attempt == 1:
                # Falha 1: lacuna (pula s2)
                return AgyEnvelope(
                    conversation_id="c1",
                    status="SUCCESS",
                    duration_seconds=0.5,
                    usage=_usage(200),
                    structured_output={
                        "chunks": [
                            {
                                "segment_start_id": "s1",
                                "segment_end_id": "s1",
                                "topic": "Parte 1",
                                "context_description": "Descrição contextual curta e factual sobre o primeiro trecho da exposição.",
                                "boundary_reason": "Corte.",
                                "bible_references": [],
                            },
                            {
                                "segment_start_id": "s3",
                                "segment_end_id": "s4",
                                "topic": "Parte 2 com lacuna",
                                "context_description": "Descrição contextual curta e factual sobre a parte final do lote.",
                                "boundary_reason": "Fim.",
                                "bible_references": [],
                            },
                        ]
                    },
                )
            if attempt == 2:
                # Deve ter recebido o feedback da lacuna em 's2'
                self.assertIn("[CORREÇÃO OBRIGATÓRIA DA TENTATIVA ANTERIOR", prompt)
                self.assertIn("s2", prompt)
                # Falha 2: context_description prolixa (> 110 tokens)
                huge_context = " ".join(["contexto excessivamente prolixo e repetitivo"] * 35)
                self.assertGreater(estimate_subword_tokens(huge_context), 110)
                return AgyEnvelope(
                    conversation_id="c2",
                    status="SUCCESS",
                    duration_seconds=0.5,
                    usage=_usage(250),
                    structured_output={
                        "chunks": [
                            {
                                "segment_start_id": "s1",
                                "segment_end_id": "s4",
                                "topic": "Exposição contínua",
                                "context_description": huge_context,
                                "boundary_reason": "Bloco único.",
                                "bible_references": [],
                            }
                        ]
                    },
                )
            # Tentativa 3: recebe feedback do excesso de tokens e corrige!
            self.assertIn("longa demais", prompt)
            return AgyEnvelope(
                conversation_id="c3",
                status="SUCCESS",
                duration_seconds=0.5,
                usage=_usage(300),
                structured_output={
                    "chunks": [
                        {
                            "segment_start_id": "s1",
                            "segment_end_id": "s4",
                            "topic": "Exposição fiel de Lucas 15",
                            "context_description": (
                                "Exposição contínua dos segmentos s1 a s4 destacando a graça "
                                "soberana em Lucas 15 e a perseverança cristã."
                            ),
                            "boundary_reason": "Unidade temática única.",
                            "bible_references": [],
                        }
                    ]
                },
            )

        cfg = AgyChunkingConfig(max_retries=2, retry_backoff_seconds=0.0)
        provider = AgyChunkBoundaryProvider(cfg, agy_runner=flaky_runner)
        service = SermonChunkingService(boundary_provider=provider)
        drafts = service.build_chunks(doc, ChunkingOptions(mode="llm_contextual", index_version="v1"))

        self.assertEqual(len(drafts), 1)
        self.assertEqual(len(prompts_seen), 3)
        assert provider.last_telemetry is not None
        self.assertEqual(provider.last_telemetry.retries, 2)
        self.assertEqual(provider.last_telemetry.agy_calls, 3)
        self.assertEqual(provider.last_telemetry.usage.total_tokens, 750)

    def test_explicit_resumable_failure_with_atomic_batch_cache_and_no_silent_fallback(self) -> None:
        doc = _make_multi_segment_document(8)
        options = ChunkingOptions(
            mode="llm_contextual",
            index_version="v1",
            target_min_tokens=30,
            target_max_tokens=40,
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            cache_dir = Path(tmp_dir) / "batch-cache"
            first_run_calls = 0

            def failing_on_second_batch(prompt: str) -> AgyEnvelope:
                nonlocal first_run_calls
                first_run_calls += 1
                if "DE s1 ATÉ s4" in prompt:
                    return AgyEnvelope(
                        conversation_id="ok-1",
                        status="SUCCESS",
                        duration_seconds=0.8,
                        usage=_usage(400),
                        structured_output={
                            "chunks": [
                                {
                                    "segment_start_id": "s1",
                                    "segment_end_id": "s2",
                                    "topic": "Bloco confirmado 1",
                                    "context_description": (
                                        "Primeira seção confirmada sobre a graça soberana "
                                        "exposta em Lucas capítulo 15."
                                    ),
                                    "boundary_reason": "Fecha primeiro ponto.",
                                    "bible_references": [],
                                },
                                {
                                    "segment_start_id": "s3",
                                    "segment_end_id": "s4",
                                    "topic": "Bloco deslizante aberto",
                                    "context_description": (
                                        "Segunda seção iniciada na borda do primeiro lote "
                                        "para continuar no próximo lote."
                                    ),
                                    "boundary_reason": "Borda do lote.",
                                    "bible_references": [],
                                },
                            ]
                        },
                    )
                raise AgyCliError("Timeout ou falha de rede simulada no lote 2")

            cfg = AgyChunkingConfig(
                cache_dir=cache_dir,
                batch_target_tokens=500,
                max_batch_segments=4,
                max_retries=1,
                retry_backoff_seconds=0.0,
            )
            provider_fail = AgyChunkBoundaryProvider(cfg, agy_runner=failing_on_second_batch)
            service_fail = SermonChunkingService(boundary_provider=provider_fail)

            with self.assertRaises(SermonChunkingError) as ctx:
                service_fail.build_chunks(doc, options)

            err = ctx.exception
            self.assertEqual(err.video_id, doc.video_id)
            self.assertEqual(err.batch_index, 2)
            self.assertEqual(err.batch_start_id, "s3")
            self.assertEqual(err.completed_batches, 1)
            self.assertEqual(err.attempts, 2)
            self.assertIn("sem fallback silencioso", str(err))
            # Lote 1 rodou 1 vez + Lote 2 tentou 2 vezes (1 + max_retries=1) = 3 chamadas
            self.assertEqual(first_run_calls, 3)

            # Confirma que exatamente 1 arquivo válido de cache foi persistido no disco (lote 1)
            cached_files = list(cache_dir.rglob("*.json"))
            self.assertEqual(len(cached_files), 1)

            # Retomada após restabelecer o agy: o Lote 1 DEVE vir 100% do cache (0 chamadas para s1..s4)!
            resumed_prompts: list[str] = []

            def recovered_runner(prompt: str) -> AgyEnvelope:
                resumed_prompts.append(prompt)
                self.assertNotIn("DE s1 ATÉ s4", prompt)
                if "DE s3 ATÉ s6" in prompt:
                    return AgyEnvelope(
                        conversation_id="rec-2",
                        status="SUCCESS",
                        duration_seconds=0.9,
                        usage=_usage(420),
                        structured_output={
                            "chunks": [
                                {
                                    "segment_start_id": "s3",
                                    "segment_end_id": "s6",
                                    "topic": "Bloco único s3-s6 recuperado",
                                    "context_description": (
                                        "Desenvolvimento contínuo dos segmentos s3 a s6 "
                                        "retomado com sucesso após falha temporária."
                                    ),
                                    "boundary_reason": "Unidade temática completa do lote.",
                                    "bible_references": [],
                                }
                            ]
                        },
                    )
                self.assertIn("DE s7 ATÉ s8", prompt)
                return AgyEnvelope(
                    conversation_id="rec-3",
                    status="SUCCESS",
                    duration_seconds=0.7,
                    usage=_usage(310),
                    structured_output={
                        "chunks": [
                            {
                                "segment_start_id": "s7",
                                "segment_end_id": "s8",
                                "topic": "Conclusão s7-s8",
                                "context_description": (
                                    "Encerramento da exposição nos segmentos finais s7 e s8 "
                                    "aplicando a perseverança à igreja."
                                ),
                                "boundary_reason": "Fim do documento.",
                                "bible_references": [],
                            }
                        ]
                    },
                )

            provider_ok = AgyChunkBoundaryProvider(cfg, agy_runner=recovered_runner)
            service_ok = SermonChunkingService(boundary_provider=provider_ok)
            drafts = service_ok.build_chunks(doc, options)

            self.assertEqual(len(resumed_prompts), 2)
            assert provider_ok.last_telemetry is not None
            self.assertEqual(provider_ok.last_telemetry.batches_total, 3)
            self.assertEqual(provider_ok.last_telemetry.cache_hits, 1)
            self.assertEqual(provider_ok.last_telemetry.agy_calls, 2)
            self.assertEqual(
                reconstruct_segments_without_overlap(doc, drafts),
                doc.segments,
            )

            # Corrupção de arquivo de cache no disco deve ser descartada com segurança na leitura
            cache = ChunkingBatchCache(cache_dir)
            corrupt_hash = "f" * 64
            corrupt_path = cache._entry_path(doc.video_id, corrupt_hash)
            assert corrupt_path is not None
            corrupt_path.parent.mkdir(parents=True, exist_ok=True)
            corrupt_path.write_text("{json truncado...", encoding="utf-8")
            self.assertIsNone(cache.load(doc.video_id, corrupt_hash))
            self.assertFalse(corrupt_path.exists())

            # Mudança em prompt_version ou segmento altera deterministicamente o batch_hash
            h1 = compute_batch_hash(
                prompt_version="v1",
                schema_sha256="a" * 64,
                video_id=doc.video_id,
                video_title=doc.video_title,
                preacher_name=doc.preacher_name,
                language=doc.language,
                target_min_tokens=300,
                target_max_tokens=500,
                context_max_tokens=110,
                require_blivre_coverage=False,
                previous_topic=None,
                context_segments=(),
                target_segments=doc.segments[:3],
            )
            h2 = compute_batch_hash(
                prompt_version="v2",
                schema_sha256="a" * 64,
                video_id=doc.video_id,
                video_title=doc.video_title,
                preacher_name=doc.preacher_name,
                language=doc.language,
                target_min_tokens=300,
                target_max_tokens=500,
                context_max_tokens=110,
                require_blivre_coverage=False,
                previous_topic=None,
                context_segments=(),
                target_segments=doc.segments[:3],
            )
            self.assertNotEqual(h1, h2)

    def test_isolated_headless_subprocess_cwd_and_timeout_cleanup(self) -> None:
        cmd = build_agy_headless_command("Prompt", "chunking", timeout_seconds=30)
        self.assertIn("--sandbox", cmd)
        self.assertIn("--mode", cmd)
        self.assertIn("plan", cmd)
        self.assertIn("--disable-slash-commands", cmd)

        with tempfile.TemporaryDirectory() as tmp_dir:
            bin_dir = Path(tmp_dir)
            fake_ok = bin_dir / "fake_agy_ok.py"
            fake_ok.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, sys\n"
                "# Garante que o cwd está vazio e isolado de AGENTS.md do repositório\n"
                "if os.listdir(os.getcwd()):\n"
                "    sys.stderr.write('cwd nao esta isolado!\\n')\n"
                "    sys.exit(2)\n"
                "out = {\n"
                "  'conversation_id': 'isolated-1',\n"
                "  'status': 'SUCCESS',\n"
                "  'duration_seconds': 0.05,\n"
                "  'num_turns': 1,\n"
                "  'usage': {'input_tokens': 10, 'output_tokens': 20, 'thinking_tokens': 0, 'cache_read_tokens': 0, 'total_tokens': 30},\n"
                "  'structured_output': {\n"
                "    'chunks': [{\n"
                "      'segment_start_id': 's1',\n"
                "      'segment_end_id': 's1',\n"
                "      'topic': 'Teste isolado',\n"
                "      'context_description': 'Contexto validado em subprocesso isolado.',\n"
                "      'boundary_reason': 'Fim.',\n"
                "      'bible_references': []\n"
                "    }]\n"
                "  }\n"
                "}\n"
                "print(json.dumps(out))\n",
                encoding="utf-8",
            )
            fake_ok.chmod(fake_ok.stat().st_mode | stat.S_IEXEC)

            env = run_agy_headless(
                "Prompt de teste",
                "chunking",
                timeout_seconds=5,
                agy_executable=str(fake_ok),
            )
            self.assertEqual(env.status, "SUCCESS")
            self.assertEqual(env.num_turns, 1)

            fake_hang = bin_dir / "fake_agy_hang.py"
            fake_hang.write_text(
                "#!/usr/bin/env python3\n"
                "import time\n"
                "time.sleep(60)\n",
                encoding="utf-8",
            )
            fake_hang.chmod(fake_hang.stat().st_mode | stat.S_IEXEC)

            # timeout_seconds=1 -> hard_timeout=16s? Para testar rápido, validamos build/kill
            # com timeout_seconds=1 apenas se solicitado ou verificamos _terminate_process_group diretamente.
            import subprocess as sp
            from sermon_rag.agy_client import _terminate_process_group

            proc = sp.Popen(
                [str(fake_hang)],
                stdin=sp.DEVNULL,
                stdout=sp.DEVNULL,
                stderr=sp.DEVNULL,
                start_new_session=True,
            )
            self.assertIsNone(proc.poll())
            _terminate_process_group(proc)
            self.assertIsNotNone(proc.poll())

    @unittest.skipUnless(
        os.environ.get("TBS_RUN_LIVE_AGY_TESTS") == "1" and shutil.which("agy") is not None,
        "Defina TBS_RUN_LIVE_AGY_TESTS=1 com 'agy' autenticado para rodar o smoke test real.",
    )
    def test_live_agy_headless_semantic_chunking_and_cache_hit(self) -> None:
        source = LocalExtractionTranscriptSource()
        doc = source.load_from_extraction_folder(GOLDEN_EXTRACTION_DIR)
        options = ChunkingOptions(
            mode="llm_contextual",
            index_version="v1",
            target_min_tokens=40,
            target_max_tokens=90,
            overlap_min_tokens=15,
            overlap_max_tokens=35,
            hard_token_ceiling=512,
        )

        with tempfile.TemporaryDirectory() as tmp_cache:
            service = SermonChunkingService.with_agy(
                cache_dir=Path(tmp_cache),
                timeout_seconds=120,
                max_retries=2,
            )
            drafts_first = service.build_chunks(doc, options)
            self.assertGreaterEqual(len(drafts_first), 1)
            reconstructed = reconstruct_segments_without_overlap(doc, drafts_first)
            self.assertEqual(reconstructed, doc.segments)

            all_refs = [r for d in drafts_first for r in d.bible_references]
            self.assertTrue(
                any(r.book_id == "LUK" and r.chapter == 15 for r in all_refs),
                f"Esperava referência a Lucas 15 extraída pelo agy, obtido: {all_refs}",
            )

            t1 = service.last_telemetry
            self.assertIsNotNone(t1)
            assert t1 is not None
            self.assertGreaterEqual(t1.agy_calls, 1)
            self.assertEqual(t1.cache_hits, 0)

            # Segunda chamada idêntica: 100% cache hit, zero chamadas ao agy!
            drafts_cached = service.build_chunks(doc, options)
            t2 = service.last_telemetry
            assert t2 is not None
            self.assertEqual(t2.agy_calls, 0)
            self.assertEqual(t2.cache_hits, t1.batches_total)
            self.assertEqual(
                [(d.chunk_id, d.segment_ids, d.topic, d.bible_references) for d in drafts_cached],
                [(d.chunk_id, d.segment_ids, d.topic, d.bible_references) for d in drafts_first],
            )


if __name__ == "__main__":
    unittest.main()
