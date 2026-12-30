"""Testes de comportamento da T17: ingestão VTT/manifesto, original imutável, pré-agrupamento e montador."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from sermon_rag import (
    LlmChunkBoundary,
    LocalExtractionTranscriptSource,
    SermonChunkingService,
    TranscriptDocument,
    TranscriptSegment,
    assemble_chunks_from_boundaries,
    clean_transcript_text,
    estimate_subword_tokens,
    make_hf_token_counter,
    parse_vtt_to_segments,
    reconstruct_segments_without_overlap,
)
from sermon_rag.ports import ChunkingOptions

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN_PATH = REPO_ROOT / "tests/fixtures/sermon-rag/contracts_golden.json"

ROLLING_YOUTUBE_VTT = """WEBVTT
Kind: captions
Language: pt-BR

00:00:00.000 --> 00:00:01.990 align:start position:0%
 
Graça<00:00:00.250><c> e paz,</c><00:00:00.900><c> irmãos.</c>

00:00:01.990 --> 00:00:02.000 align:start position:0%
Graça e paz, irmãos.
 

00:00:02.000 --> 00:00:04.490 align:start position:0%
Graça e paz, irmãos.
Hoje<00:00:02.400><c> estudaremos</c><00:00:03.200><c> Romanos 8.</c>

00:00:04.490 --> 00:00:04.500 align:start position:0%
Hoje estudaremos Romanos 8.
 

00:00:05.200 --> 00:00:07.800 align:start position:0%
Nenhuma<00:00:05.700><c> condenação</c><00:00:06.500><c> há.</c>
"""


def _write_extraction_fixture(
    base_dir: Path,
    *,
    video_id: str = "VidTest0001",
    run_id: str = "20261228T130000Z-111122223333",
    title: str = "Pregação de Teste",
    channel: str | None = "Canal Reformado",
    uploader: str | None = "Publicador Reserva",
    vtt_tracks: list[tuple[str, str, str, str]] | None = None,
    tamper_sha256: bool = False,
) -> Path:
    """Cria uma pasta de revisão no mesmo layout de tools/material-extraction."""
    rev_dir = base_dir / f"youtube-{video_id}" / "extractions" / run_id
    rev_dir.mkdir(parents=True, exist_ok=True)

    if vtt_tracks is None:
        default_vtt = (
            "WEBVTT\nLanguage: pt-BR\n\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "A palavra de Deus permanece para sempre.\n"
        )
        vtt_tracks = [("published", "pt-BR", "transcripts/published/0001/content.pt-BR.vtt", default_vtt)]

    files_entries = []
    for track_kind, lang, rel_path, content in vtt_tracks:
        target = rev_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = content.encode("utf-8")
        target.write_bytes(raw)
        digest = "0" * 64 if tamper_sha256 else hashlib.sha256(raw).hexdigest()
        representation = "readable" if rel_path.endswith(".readable.vtt") else "source"
        files_entries.append(
            {
                "id": f"sha256:{digest}",
                "sha256": digest,
                "path": rel_path,
                "kind": "transcript",
                "size_bytes": len(raw),
                "language": lang,
                "source_language": lang,
                "track_kind": track_kind,
                "track_id": f"youtube:{video_id}:{track_kind}:{lang}",
                "representation": representation,
            }
        )

    manifest = {
        "schema_version": 1,
        "material_id": f"youtube:{video_id}",
        "extraction_id": run_id,
        "created_at": f"{run_id[:8]}T13:00:00+00:00",
        "status": "complete",
        "source": {
            "platform": "youtube",
            "id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "title": title,
            "channel": channel,
            "uploader": uploader,
            "language": "pt-BR",
        },
        "files": files_entries,
        "issues": [],
    }
    (rev_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return rev_dir


class IngestionAndChunkingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))

    def test_golden_fixture_end_to_end_parity(self) -> None:
        manifest_path = REPO_ROOT / self.golden["manifest_relpath"]
        revision_dir = manifest_path.parent
        material_dir = revision_dir.parents[1]

        source = LocalExtractionTranscriptSource()
        doc_from_revision = source.load_from_extraction_folder(revision_dir)
        doc_from_material = source.load_from_extraction_folder(material_dir)
        self.assertEqual(doc_from_revision, doc_from_material)

        self.assertEqual(doc_from_revision.video_id, self.golden["video_id"])
        self.assertEqual(doc_from_revision.video_title, self.golden["video_title"])
        self.assertEqual(doc_from_revision.preacher_name, self.golden["preacher_name"])
        self.assertEqual(doc_from_revision.source_hash, self.golden["source_hash"])
        self.assertEqual(doc_from_revision.language, "pt-BR")

        actual_segments = [seg.to_dict() for seg in doc_from_revision.segments]
        self.assertEqual(actual_segments, self.golden["segments"])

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
        options = ChunkingOptions(mode="llm_contextual", index_version="v1")
        drafts = assemble_chunks_from_boundaries(
            doc_from_revision,
            boundaries,
            options,
            created_at="2026-12-28T12:00:00Z",
        )
        self.assertEqual(len(drafts), len(self.golden["chunks"]))

        for draft, expected in zip(drafts, self.golden["chunks"], strict=True):
            self.assertEqual(draft.chunk_id, expected["chunk_id"])
            self.assertEqual(list(draft.segment_ids), expected["segment_ids"])
            self.assertEqual(draft.start_sec, expected["start_sec"])
            self.assertEqual(draft.end_sec, expected["end_sec"])
            self.assertEqual(draft.topic, expected["topic"])
            self.assertEqual(
                [r.to_dict() for r in draft.bible_references],
                expected["bible_references"],
            )
            self.assertEqual(draft.text_original, expected["text_original"])
            self.assertEqual(draft.text_clean, expected["text_clean"])
            self.assertEqual(draft.context_description, expected["context_description"])
            self.assertEqual(draft.text_search, expected["text_search"])
            self.assertEqual(draft.text_embedding, expected["text_embedding"])
            self.assertEqual(draft.source_hash, expected["source_hash"])
            self.assertEqual(draft.index_version, expected["index_version"])
            self.assertEqual(draft.created_at, expected["created_at"])

        reconstructed = reconstruct_segments_without_overlap(doc_from_revision, drafts)
        self.assertEqual(reconstructed, doc_from_revision.segments)

    def test_manifest_uploader_fallback_and_published_track_priority(self) -> None:
        auto_vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "Texto automático que não deve vencer.\n"
        )
        readable_vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "Cópia derivada readable que deve ser ignorada.\n"
        )
        published_vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:05.000\n"
            "Faixa publicada revisada que deve ser escolhida.\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rev_dir = _write_extraction_fixture(
                root,
                channel="   ",
                uploader="Ministério Fiel",
                vtt_tracks=[
                    ("published", "pt-BR", "transcripts/published/0001/content.pt-BR.readable.vtt", readable_vtt),
                    ("automatic", "pt", "transcripts/automatic/0001/content.pt.vtt", auto_vtt),
                    ("published", "pt-BR", "transcripts/published/0001/content.pt-BR.vtt", published_vtt),
                ],
            )
            # Cria também uma revisão posterior incompleta (sem VTT) para validar seleção de revisão.
            _write_extraction_fixture(
                root,
                run_id="20261229T150000Z-999999999999",
                vtt_tracks=[],
            )

            source = LocalExtractionTranscriptSource()
            doc = source.load_from_extraction_folder(rev_dir.parents[1])
            self.assertEqual(doc.preacher_name, "Ministério Fiel")
            self.assertEqual(len(doc.segments), 1)
            self.assertEqual(
                doc.segments[0].text_original,
                "Faixa publicada revisada que deve ser escolhida.",
            )
            self.assertEqual(
                doc.source_hash,
                hashlib.sha256(published_vtt.encode("utf-8")).hexdigest(),
            )

            # Sem channel e sem uploader -> erro explícito (nunca fabricar autor).
            bad_rev = _write_extraction_fixture(
                root,
                video_id="NoPreacher1",
                channel=None,
                uploader="",
            )
            with self.assertRaisesRegex(ValueError, "source.channel|source.uploader"):
                source.load_from_extraction_folder(bad_rev)

    def test_rejects_hash_mismatch_path_traversal_and_symlinks(self) -> None:
        source = LocalExtractionTranscriptSource()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tampered_rev = _write_extraction_fixture(root, video_id="Tampered001", tamper_sha256=True)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                source.load_from_extraction_folder(tampered_rev)

            # Path traversal no manifest.json.
            traversal_rev = _write_extraction_fixture(root, video_id="Traversal01")
            outside_vtt = root / "outside.vtt"
            outside_vtt.write_text(
                "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nExterno.\n",
                encoding="utf-8",
            )
            m_path = traversal_rev / "manifest.json"
            manifest = json.loads(m_path.read_text(encoding="utf-8"))
            manifest["files"][0]["path"] = "../../../outside.vtt"
            manifest["files"][0]["sha256"] = hashlib.sha256(outside_vtt.read_bytes()).hexdigest()
            m_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Caminho inseguro"):
                source.load_from_extraction_folder(traversal_rev)

            # Symlink dentro da árvore de extração apontando para fora.
            symlink_rev = _write_extraction_fixture(root, video_id="Symlink0001")
            vtt_in_rev = symlink_rev / "transcripts/published/0001/content.pt-BR.vtt"
            vtt_in_rev.unlink()
            vtt_in_rev.symlink_to(outside_vtt)
            with self.assertRaisesRegex(ValueError, "Link simbólico"):
                source.load_from_extraction_folder(symlink_rev)

    def test_rolling_youtube_captions_deduplication_and_real_repetitions(self) -> None:
        segments, lang = parse_vtt_to_segments(
            ROLLING_YOUTUBE_VTT.encode("utf-8"),
            video_id="RollVid01",
        )
        self.assertEqual(lang, "pt-BR")
        self.assertEqual(len(segments), 2)
        self.assertEqual(
            segments[0].text_original,
            "Graça e paz, irmãos. Hoje estudaremos Romanos 8.",
        )
        self.assertEqual(segments[0].start_sec, 0.0)
        self.assertEqual(segments[0].end_sec, 4.5)
        self.assertEqual(segments[0].source_cue_indices, (1, 2, 3, 4))
        self.assertEqual(segments[1].text_original, "Nenhuma condenação há.")
        self.assertEqual(segments[1].source_cue_indices, (5,))

        # Repetição real falada pelo pregador com novos timestamps inline não pode ser suprimida.
        repeated_speech_vtt = (
            "WEBVTT\n\n"
            "00:00:00.000 --> 00:00:01.000\n"
            "Santo<00:00:00.300><c> é o Senhor.</c>\n\n"
            "00:00:01.000 --> 00:00:02.000\n"
            "Santo<00:00:01.300><c> é o Senhor.</c>\n"
        )
        rep_segments, _ = parse_vtt_to_segments(
            repeated_speech_vtt.encode("utf-8"),
            video_id="RepVid01",
        )
        self.assertEqual(
            rep_segments[0].text_original,
            "Santo é o Senhor. Santo é o Senhor.",
        )

    def test_preserves_text_original_separately_from_text_clean_and_skips_music_only(self) -> None:
        noisy_vtt = (
            "WEBVTT\n\n"
            "00:00:00.000 --> 00:00:02.000\n"
            "[Música]\n\n"
            "00:00:02.500 --> 00:00:06.500\n"
            ">> [Aplausos] &lt;c&gt; &amp; <i>fé</i>\u200b viva em Cristo!\n"
        )
        segments, _ = parse_vtt_to_segments(
            noisy_vtt.encode("utf-8"),
            video_id="NoiseVid01",
            language="pt-BR",
        )
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].segment_id, "s1")
        self.assertEqual(segments[0].source_cue_indices, (2,))
        self.assertEqual(
            segments[0].text_original,
            ">> [Aplausos] <c> & fé\u200b viva em Cristo!",
        )
        self.assertEqual(
            segments[0].text_clean,
            "<c> & fé viva em Cristo!",
        )
        self.assertNotEqual(segments[0].text_original, segments[0].text_clean)
        self.assertEqual(clean_transcript_text("[Música] ♪ ♫"), "")

        music_only_vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\n[Música]\n\n00:00:03.000 --> 00:00:05.000\n♪ ♫\n"
        with self.assertRaisesRegex(ValueError, "fala transcrita"):
            parse_vtt_to_segments(music_only_vtt.encode("utf-8"), video_id="MusicOnly1")

    def test_unpunctuated_asr_captions_obey_safety_cap(self) -> None:
        # 24 cues contínuos de 2s (48s) sem qualquer ponto final, exclamação ou interrogação.
        cue_blocks = ["WEBVTT\nLanguage: pt-BR\n"]
        for i in range(24):
            start_s = i * 2
            end_s = start_s + 2
            cue_blocks.append(
                f"00:00:{start_s:02d}.000 --> 00:00:{end_s:02d}.000\n"
                f"continuamos falando sobre a perseverança dos santos na caminhada cristã bloco {i + 1}\n"
            )
        raw_vtt = "\n".join(cue_blocks).encode("utf-8")
        segments, _ = parse_vtt_to_segments(raw_vtt, video_id="AsrNoPunct1")

        self.assertGreaterEqual(len(segments), 4)
        for seg in segments:
            self.assertLessEqual(len(seg.text_clean.split()), 60)
            self.assertLessEqual(seg.end_sec - seg.start_sec, 22.0)

        # Verifica reconstrução exata de todas as 24 frases sem perda de nenhuma palavra.
        rejoined = " ".join(seg.text_original for seg in segments)
        for i in range(1, 25):
            self.assertIn(f"bloco {i}", rejoined)

    def test_rejects_invalid_vtt_headers_and_timestamps(self) -> None:
        invalid_cases = [
            b"SRT SEM HEADER\n\n00:00:01.000 --> 00:00:02.000\nTexto.\n",
            b"WEBVTT\n\n00:00:05.000 --> 00:00:05.000\nDuracao zero.\n",
            b"WEBVTT\n\n00:00:05.000 --> 00:00:04.000\nTempo invertido.\n",
            (
                b"WEBVTT\n\n"
                b"00:00:05.000 --> 00:00:07.000\nPrimeiro.\n\n"
                b"00:00:04.900 --> 00:00:06.000\nRegressivo.\n"
            ),
            b"WEBVTT\n\n00:00:01,000 --> 00:00:02,000\nVirgula SRT.\n",
            b"WEBVTT\n\n00:00:61.000 --> 00:01:05.000\nSegundos >= 60.\n",
            b"WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nPalavra <00:00:61.500><c>sintaxe invalida</c>.\n",
            b"WEBVTT\n\nCueSemTempo\nTexto sem seta.\n",
        ]
        for payload in invalid_cases:
            with self.subTest(payload=payload[:45]):
                with self.assertRaises(ValueError):
                    parse_vtt_to_segments(payload, video_id="BadTimeVid")

    def test_youtube_pt_orig_inline_jitter_midline_sentences_carryover_and_asr_tags(self) -> None:
        # Reproduz fielmente o formato real extraído pelo yt-dlp (pt-orig automático do YouTube):
        # 1) Timestamp inline 7 ms após o end_ms truncado pela transição de 10 ms (<01:01:37.517> em ..37.510).
        # 2) Frase encerrada no meio da linha visual de ~40 colunas ("versículo 22. Amém. Gálatas 5:22. Eu")
        #    com abreviações ("Pr. Daniel", "cap. 5") que NÃO podem causar falso corte de frase.
        # 3) Linha congelada no topo (carryover) durante aplauso longo (13s) sem esticar end_sec do segmento anterior.
        # 4) Tags acústicas pt-BR reais do ASR ("[risadas]", "[roncando]") e marcador ">>" interno removidos
        #    apenas de text_clean, preservando text_original 100% literal.
        youtube_pt_orig_vtt = """WEBVTT
Kind: captions
Language: pt

00:00:00.440 --> 00:00:05.470 align:start position:0%
 
Queridos,<00:00:01.040><c> hoje</c><00:00:01.920><c> o</c><00:00:02.400><c> Pr.</c><00:00:03.100><c> Daniel</c><00:00:03.900><c> abriu</c><00:00:04.600><c> Gálatas</c><00:00:05.100><c> cap.</c>

00:00:05.470 --> 00:00:05.480 align:start position:0%
Queridos, hoje o Pr. Daniel abriu Gálatas cap.
 

00:00:05.480 --> 00:00:12.390 align:start position:0%
Queridos, hoje o Pr. Daniel abriu Gálatas cap.
5,<00:00:06.200><c> versículo</c><00:00:09.160><c> 22.</c><00:00:09.880><c> Amém,</c><00:00:10.400><c> [risadas]</c><00:00:10.719><c> irmãos?</c><00:00:12.320><c> Eu</c>

00:00:12.390 --> 00:00:12.400 align:start position:0%
5, versículo 22. Amém, [risadas] irmãos? Eu
 

00:00:12.400 --> 00:00:26.000 align:start position:0%
5, versículo 22. Amém, [risadas] irmãos? Eu
&gt;&gt; tenho<00:00:12.960><c> certeza</c><00:00:13.500><c> que</c><00:00:14.100><c> [roncando]</c><00:00:14.800><c> o</c><00:00:15.200><c> Senhor</c><00:00:16.000><c> falará</c><00:00:17.200><c> conosco</c><00:00:18.500><c> hoje.</c>

00:00:26.000 --> 00:00:26.010 align:start position:0%
&gt;&gt; tenho certeza que [roncando] o Senhor falará conosco hoje.
 

00:00:26.010 --> 00:00:39.000 align:start position:0%
&gt;&gt; tenho certeza que [roncando] o Senhor falará conosco hoje.
Aleluia,<00:00:26.500><c> glória</c><00:00:27.100><c> a</c><00:00:27.500><c> Deus!</c>

01:01:35.400 --> 01:01:37.510 align:start position:0%
Jesus<01:01:35.960><c> diz:</c><01:01:36.520><c> "Eu</c><01:01:37.400><c> vou</c><01:01:37.517><c> [música]</c>

01:01:37.510 --> 01:01:37.520 align:start position:0%
Jesus diz: "Eu vou [música]
 

01:01:37.520 --> 01:01:39.790 align:start position:0%
Jesus diz: "Eu vou [música]
confessar<01:01:38.119><c> o</c><01:01:38.599><c> nome</c><01:01:38.760><c> dele".</c>
"""
        segments, lang = parse_vtt_to_segments(
            youtube_pt_orig_vtt.encode("utf-8"),
            video_id="YtPtOrig01",
            language="pt-orig",
        )
        self.assertEqual(lang, "pt-orig")
        self.assertEqual(len(segments), 4)

        # 1) s1 não corta nas abreviações "Pr." nem "cap." e fecha exatamente no ponto final interno
        #    "versículo 22." usando o timestamp inline real (<00:00:09.880> -> 9.88s).
        self.assertEqual(
            segments[0].text_original,
            "Queridos, hoje o Pr. Daniel abriu Gálatas cap. 5, versículo 22.",
        )
        self.assertEqual(
            segments[0].text_clean,
            "Queridos, hoje o Pr. Daniel abriu Gálatas cap. 5, versículo 22.",
        )
        self.assertEqual(segments[0].start_sec, 0.44)
        self.assertEqual(segments[0].end_sec, 9.88)

        # 2) s2 une as frases seguintes na mesma linha sem arrastar para 39.0s (carryover congelado no cue 7),
        #    preservando "[risadas]", "[roncando]" e ">>" apenas em text_original e limpando todos em text_clean.
        self.assertEqual(
            segments[1].text_original,
            "Amém, [risadas] irmãos? Eu >> tenho certeza que [roncando] o Senhor falará conosco hoje.",
        )
        self.assertEqual(
            segments[1].text_clean,
            "Amém, irmãos? Eu tenho certeza que o Senhor falará conosco hoje.",
        )
        self.assertEqual(segments[1].start_sec, 9.88)
        self.assertEqual(segments[1].end_sec, 26.01)
        self.assertLessEqual(segments[0].end_sec, segments[1].start_sec)

        # 3) s3 inicia em 26.01s sem sobreposição artificial com o carryover congelado de s2.
        self.assertEqual(segments[2].text_original, "Aleluia, glória a Deus!")
        self.assertEqual(segments[2].start_sec, 26.01)
        self.assertEqual(segments[2].end_sec, 39.0)
        self.assertLessEqual(segments[1].end_sec, segments[2].start_sec)

        # 4) O jitter de +7 ms em <01:01:37.517> (cue 01:01:35.400 --> 01:01:37.510) é aceito com clamp seguro.
        self.assertEqual(
            segments[3].text_original,
            'Jesus diz: "Eu vou [música] confessar o nome dele".',
        )
        self.assertEqual(
            segments[3].text_clean,
            'Jesus diz: "Eu vou confessar o nome dele".',
        )
        self.assertEqual(segments[3].start_sec, 3695.4)
        self.assertEqual(segments[3].end_sec, 3699.79)

    def _build_synthetic_document(self, segment_count: int = 18) -> TranscriptDocument:
        segments = []
        for idx in range(1, segment_count + 1):
            start = float((idx - 1) * 6)
            end = start + 5.5
            text = (
                f"No segmento número {idx}, examinamos com atenção a fidelidade da aliança divina "
                f"revelada nas Escrituras Sagradas para edificação constante da igreja local."
            )
            segments.append(
                TranscriptSegment(
                    segment_id=f"s{idx}",
                    video_id="SynthVid001",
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
            video_id="SynthVid001",
            video_title="A Fidelidade da Aliança Divina",
            preacher_name="Igreja Reformada Central",
            language="pt-BR",
            source_hash="a" * 64,
            manifest_path="/tmp/manifest.json",
            vtt_path="/tmp/content.pt-BR.vtt",
            segments=tuple(segments),
        )

    def test_assembler_rejects_gaps_enforces_overlap_and_ceiling_with_zero_loss(self) -> None:
        doc = self._build_synthetic_document(12)
        options = ChunkingOptions(
            mode="llm_contextual",
            index_version="v1",
            target_min_tokens=100,
            target_max_tokens=180,
            overlap_min_tokens=30,
            overlap_max_tokens=60,
            hard_token_ceiling=220,
        )

        # 1) Rejeita lacunas no início, no meio, no fim e sobreposições na entrada do LLM.
        bad_boundary_sets = [
            # Falta s1
            [
                LlmChunkBoundary("s2", "s12", "Tópico", "Contexto válido.", ()),
            ],
            # Buraco em s6
            [
                LlmChunkBoundary("s1", "s5", "Tópico 1", "Contexto 1.", ()),
                LlmChunkBoundary("s7", "s12", "Tópico 2", "Contexto 2.", ()),
            ],
            # Falta s12 no final
            [
                LlmChunkBoundary("s1", "s11", "Tópico 1", "Contexto 1.", ()),
            ],
            # Sobreposição nos núcleos de entrada (s5 repetido)
            [
                LlmChunkBoundary("s1", "s5", "Tópico 1", "Contexto 1.", ()),
                LlmChunkBoundary("s5", "s12", "Tópico 2", "Contexto 2.", ()),
            ],
        ]
        for bad_boundaries in bad_boundary_sets:
            with self.assertRaises(ValueError):
                assemble_chunks_from_boundaries(doc, bad_boundaries, options)

        # 2) Envia um único bloco gigante s1..s12 (> 400 tokens) com hard_token_ceiling=220:
        # deve dividir automaticamente em fim de segmento, injetar overlap 30-60 tokens e preservar 100%.
        oversized_boundary = [
            LlmChunkBoundary(
                segment_start_id="s1",
                segment_end_id="s12",
                topic="Exposição contínua da aliança",
                context_description="Estudo panorâmico sobre a fidelidade da aliança divina.",
                bible_references=(),
            )
        ]
        chunks = assemble_chunks_from_boundaries(
            doc,
            oversized_boundary,
            options,
            created_at="2026-12-28T15:00:00Z",
        )
        self.assertGreaterEqual(len(chunks), 3)

        for idx, chunk in enumerate(chunks):
            emb_tokens = estimate_subword_tokens(chunk.text_embedding)
            self.assertLessEqual(emb_tokens, options.hard_token_ceiling)
            if idx > 0:
                prev_end = int(chunks[idx - 1].segment_ids[-1][1:])
                curr_start = int(chunk.segment_ids[0][1:])
                # Confirma presença de overlap contíguo à esquerda (curr_start <= prev_end)
                self.assertLessEqual(curr_start, prev_end)
                overlap_ids = [
                    sid for sid in chunk.segment_ids if int(sid[1:]) <= prev_end
                ]
                seg_map = {s.segment_id: s for s in doc.segments}
                overlap_text = " ".join(seg_map[sid].text_clean for sid in overlap_ids)
                overlap_toks = estimate_subword_tokens(overlap_text)
                self.assertGreaterEqual(overlap_toks, options.overlap_min_tokens)
                self.assertLessEqual(overlap_toks, options.overlap_max_tokens)

        reconstructed = reconstruct_segments_without_overlap(doc, chunks)
        self.assertEqual(reconstructed, doc.segments)
        self.assertEqual(
            " ".join(s.text_original for s in reconstructed),
            " ".join(s.text_original for s in doc.segments),
        )

        # 3) Segmento isolado maior que hard_token_ceiling deve falhar sem truncamento silencioso.
        impossible_options = ChunkingOptions(
            mode="llm_contextual",
            index_version="v1",
            target_min_tokens=10,
            target_max_tokens=20,
            overlap_min_tokens=0,
            overlap_max_tokens=5,
            hard_token_ceiling=25,
        )
        with self.assertRaisesRegex(ValueError, "hard_token_ceiling"):
            assemble_chunks_from_boundaries(doc, oversized_boundary, impossible_options)

    def test_deterministic_baseline_mode_and_no_silent_fallback(self) -> None:
        doc = self._build_synthetic_document(18)

        class _WhitespaceHfTokenizerStub:
            def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
                self.last_add_special = add_special_tokens
                return [i for i, _ in enumerate(text.split())]

        stub_tok = _WhitespaceHfTokenizerStub()
        hf_counter = make_hf_token_counter(stub_tok)

        service = SermonChunkingService(
            token_counter=hf_counter,
            clock=lambda: "2026-12-28T16:00:00Z",
        )
        baseline_opts = ChunkingOptions(
            mode="deterministic_baseline",
            index_version="v1-baseline",
            target_min_tokens=60,
            target_max_tokens=100,
            overlap_min_tokens=20,
            overlap_max_tokens=35,
            hard_token_ceiling=160,
        )
        drafts = service.build_chunks(doc, baseline_opts)
        self.assertGreaterEqual(len(drafts), 4)

        for draft in drafts:
            self.assertEqual(draft.context_description, "")
            self.assertEqual(draft.bible_references, ())
            self.assertEqual(draft.topic, doc.video_title)
            self.assertEqual(draft.index_version, "v1-baseline")
            self.assertNotIn("|  |", draft.text_search)
            self.assertTrue(
                draft.text_embedding.startswith(f"title: {doc.video_title} | text: No segmento")
            )
            self.assertLessEqual(hf_counter(draft.text_embedding), baseline_opts.hard_token_ceiling)

        reconstructed = reconstruct_segments_without_overlap(doc, drafts)
        self.assertEqual(reconstructed, doc.segments)

        # Sem provedor LLM configurado, modo 'llm_contextual' deve falhar explicitamente sem fallback.
        llm_opts = ChunkingOptions(mode="llm_contextual", index_version="v1")
        with self.assertRaisesRegex(RuntimeError, "sem fallback silencioso"):
            service.build_chunks(doc, llm_opts)


if __name__ == "__main__":
    unittest.main()
