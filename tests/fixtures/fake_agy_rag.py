#!/usr/bin/env python3
"""Simulador determinístico e offline do contrato JSON headless do `agy` para testes funcionais Tauri."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time


def _handle_chunking(prompt: str) -> dict[str, object]:
    if "video_id: SlowCancel1" in prompt:
        pid_file = os.environ.get("TBS_FAKE_AGY_PID_FILE", "").strip()
        if pid_file:
            Path(pid_file).write_text(str(os.getpid()), encoding="utf-8")
        time.sleep(30)

    seg_ids = re.findall(r"\[(s[1-9]\d*)\s*\|", prompt)
    if not seg_ids:
        raise RuntimeError("Nenhum segmento alvo [sN | ...] encontrado no prompt de chunking.")

    if len(seg_ids) == 1:
        chunks = [
            {
                "segment_start_id": seg_ids[0],
                "segment_end_id": seg_ids[0],
                "topic": "Cair em si, arrependimento e retorno ao Pai",
                "context_description": (
                    "Exposição sobre Lucas 15:17-20 explicando o instante em que o filho pródigo "
                    "cai em si, reconhece seu pecado e decide retornar à casa do Pai."
                ),
                "boundary_reason": "Bloco único cobrindo todo o trecho.",
                "bible_references": [
                    {
                        "book_id": "LUK",
                        "chapter": 15,
                        "verse_start": 17,
                        "verse_end": 20,
                        "label": "Lucas 15:17-20",
                        "mention_type": "explicit",
                    }
                ],
            }
        ]
    else:
        mid = len(seg_ids) // 2
        first_end = seg_ids[mid - 1]
        second_start = seg_ids[mid]
        last_end = seg_ids[-1]
        chunks = [
            {
                "segment_start_id": seg_ids[0],
                "segment_end_id": first_end,
                "topic": "Partida para a terra distante e miséria espiritual",
                "context_description": (
                    "O pregador contextualiza o início da parábola em Lucas 15:13-16, mostrando "
                    "o afastamento da casa paterna e a fome espiritual resultante."
                ),
                "boundary_reason": "Encerra a descrição da crise na terra distante.",
                "bible_references": [
                    {
                        "book_id": "LUK",
                        "chapter": 15,
                        "verse_start": 13,
                        "verse_end": 16,
                        "label": "Lucas 15:13-16",
                        "mention_type": "explicit",
                    }
                ],
            },
            {
                "segment_start_id": second_start,
                "segment_end_id": last_end,
                "topic": "Cair em si, arrependimento bíblico e volta ao Pai",
                "context_description": (
                    "Exposição de Lucas 15:17-20 destacando que o arrependimento verdadeiro começa "
                    "quando o filho cai em si, abandona as desculpas e levanta-se rumo ao Pai."
                ),
                "boundary_reason": "Conclusão do argumento sobre arrependimento e graça.",
                "bible_references": [
                    {
                        "book_id": "LUK",
                        "chapter": 15,
                        "verse_start": 17,
                        "verse_end": 20,
                        "label": "Lucas 15:17-20",
                        "mention_type": "explicit",
                    }
                ],
            },
        ]

    return {"chunks": chunks}


def _handle_synthesis(prompt: str) -> dict[str, object]:
    q_match = re.search(
        r"<<<QUESTION_START>>>\s*(.*?)\s*<<<QUESTION_END>>>",
        prompt,
        flags=re.DOTALL,
    )
    question = (q_match.group(1) if q_match else "").lower()

    if "salomão" in question or "orçamento" in question or " inexistente" in question:
        return {
            "status": "insufficient_evidence",
            "answer": "Não encontrei informação suficiente no acervo para responder com segurança.",
            "citations": [],
        }

    evidence_blocks = re.findall(
        r"chunk_id:\s*(\S+)\s*\nvideo_id:\s*(\S+).*?<<<TEXT_ORIGINAL_START>>>\s*(.*?)\s*<<<TEXT_ORIGINAL_END>>>",
        prompt,
        flags=re.DOTALL,
    )
    if not evidence_blocks:
        return {
            "status": "insufficient_evidence",
            "answer": "Não encontrei informação suficiente no acervo para responder com segurança.",
            "citations": [],
        }

    chosen_cid, chosen_vid, _ = evidence_blocks[0]
    for cid, vid, text_orig in evidence_blocks:
        if "caiu em si" in text_orig.lower() or "cair em si" in text_orig.lower():
            chosen_cid, chosen_vid = cid, vid
            break

    return {
        "status": "answered",
        "answer": (
            "Conforme exposto na pregação sobre Lucas 15:17-20, cair em si representa o despertar "
            "espiritual em que o pecador reconhece sua condição sem desculpas, confessa sua culpa "
            "e levanta-se para voltar à misericórdia do Pai."
        ),
        "citations": [{"chunk_id": chosen_cid, "video_id": chosen_vid}],
    }


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("-p", dest="prompt", required=True)
    parser.add_argument("--output-format", dest="output_format", default="json")
    parser.add_argument("--json-schema", dest="json_schema", required=True)
    args, _unknown = parser.parse_known_args()

    schema_name = Path(args.json_schema).name
    if schema_name == "chunking_schema.json":
        structured = _handle_chunking(args.prompt)
    elif schema_name == "synthesis_schema.json":
        structured = _handle_synthesis(args.prompt)
    else:
        print(f"Schema desconhecido: {schema_name}", file=sys.stderr)
        return 2

    envelope = {
        "conversation_id": "fake-agy-rag-fedora",
        "status": "SUCCESS",
        "response": "",
        "duration_seconds": 0.08,
        "num_turns": 1,
        "structured_output": structured,
        "usage": {
            "input_tokens": 420,
            "output_tokens": 110,
            "thinking_tokens": 0,
            "cache_read_tokens": 0,
            "total_tokens": 530,
        },
    }
    print(json.dumps(envelope, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
