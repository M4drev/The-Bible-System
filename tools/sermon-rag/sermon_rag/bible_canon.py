"""Catálogo canônico USFM e validação determinística de passagens bíblicas (cânon e BLIVRE)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .contracts import USFM_BOOK_IDS, BibleMentionType, BibleReference

_ALLOWED_RAW_REF_KEYS = frozenset({
    "book_id",
    "chapter",
    "verse_start",
    "verse_end",
    "label",
    "mention_type",
})


@dataclass(frozen=True)
class CanonBookSpec:
    """Metadados canônicos e contagem máxima de versículos por capítulo (1-indexado)."""

    book_id: str
    title_pt: str
    abbreviation_pt: str
    in_blivre: bool
    chapter_max_verses: tuple[int, ...]

    @property
    def chapter_count(self) -> int:
        return len(self.chapter_max_verses)

    def max_verse(self, chapter: int) -> int | None:
        if isinstance(chapter, bool) or not isinstance(chapter, int):
            return None
        if chapter < 1 or chapter > len(self.chapter_max_verses):
            return None
        return self.chapter_max_verses[chapter - 1]


# Os 66 livros com in_blivre=True espelham exatamente content/packages/blivre/records.jsonl
# (1.189 capítulos e 31.102 versículos na versificação ebible:porbr2018:cf13631e6f9f).
# Os 7 deuterocanônicos (in_blivre=False) cobrem os códigos restantes de canon-profiles.json.
_RAW_CANON_SPECS: dict[str, tuple[str, str, bool, tuple[int, ...]]] = {
    "GEN": ("Gênesis", "Gn", True, (31, 25, 24, 26, 32, 22, 24, 22, 29, 32, 32, 20, 18, 24, 21, 16, 27, 33, 38, 18, 34, 24, 20, 67, 34, 35, 46, 22, 35, 43, 55, 32, 20, 31, 29, 43, 36, 30, 23, 23, 57, 38, 34, 34, 28, 34, 31, 22, 33, 26)),
    "EXO": ("Êxodo", "Ex", True, (22, 25, 22, 31, 23, 30, 25, 32, 35, 29, 10, 51, 22, 31, 27, 36, 16, 27, 25, 26, 36, 31, 33, 18, 40, 37, 21, 43, 46, 38, 18, 35, 23, 35, 35, 38, 29, 31, 43, 38)),
    "LEV": ("Levítico", "Lv", True, (17, 16, 17, 35, 19, 30, 38, 36, 24, 20, 47, 8, 59, 57, 33, 34, 16, 30, 37, 27, 24, 33, 44, 23, 55, 46, 34)),
    "NUM": ("Números", "Nm", True, (54, 34, 51, 49, 31, 27, 89, 26, 23, 36, 35, 16, 33, 45, 41, 50, 13, 32, 22, 29, 35, 41, 30, 25, 18, 65, 23, 31, 40, 16, 54, 42, 56, 29, 34, 13)),
    "DEU": ("Deuteronômio", "Dt", True, (46, 37, 29, 49, 33, 25, 26, 20, 29, 22, 32, 32, 18, 29, 23, 22, 20, 22, 21, 20, 23, 30, 25, 22, 19, 19, 26, 68, 29, 20, 30, 52, 29, 12)),
    "JOS": ("Josué", "Js", True, (18, 24, 17, 24, 15, 27, 26, 35, 27, 43, 23, 24, 33, 15, 63, 10, 18, 28, 51, 9, 45, 34, 16, 33)),
    "JDG": ("Juízes", "Jz", True, (36, 23, 31, 24, 31, 40, 25, 35, 57, 18, 40, 15, 25, 20, 20, 31, 13, 31, 30, 48, 25)),
    "RUT": ("Rute", "Rt", True, (22, 23, 18, 22)),
    "1SA": ("1 Samuel", "1Sm", True, (28, 36, 21, 22, 12, 21, 17, 22, 27, 27, 15, 25, 23, 52, 35, 23, 58, 30, 24, 42, 15, 23, 29, 22, 44, 25, 12, 25, 11, 31, 13)),
    "2SA": ("2 Samuel", "2Sm", True, (27, 32, 39, 12, 25, 23, 29, 18, 13, 19, 27, 31, 39, 33, 37, 23, 29, 33, 43, 26, 22, 51, 39, 25)),
    "1KI": ("1 Reis", "1Rs", True, (53, 46, 28, 34, 18, 38, 51, 66, 28, 29, 43, 33, 34, 31, 34, 34, 24, 46, 21, 43, 29, 53)),
    "2KI": ("2 Reis", "2Rs", True, (18, 25, 27, 44, 27, 33, 20, 29, 37, 36, 21, 21, 25, 29, 38, 20, 41, 37, 37, 21, 26, 20, 37, 20, 30)),
    "1CH": ("1 Crônicas", "1Cr", True, (54, 55, 24, 43, 26, 81, 40, 40, 44, 14, 47, 40, 14, 17, 29, 43, 27, 17, 19, 8, 30, 19, 32, 31, 31, 32, 34, 21, 30)),
    "2CH": ("2 Crônicas", "2Cr", True, (17, 18, 17, 22, 14, 42, 22, 18, 31, 19, 23, 16, 22, 15, 19, 14, 19, 34, 11, 37, 20, 12, 21, 27, 28, 23, 9, 27, 36, 27, 21, 33, 25, 33, 27, 23)),
    "EZR": ("Esdras", "Esd", True, (11, 70, 13, 24, 17, 22, 28, 36, 15, 44)),
    "NEH": ("Neemias", "Ne", True, (11, 20, 32, 23, 19, 19, 73, 18, 38, 39, 36, 47, 31)),
    "TOB": ("Tobias", "Tb", False, (22, 14, 17, 21, 22, 17, 18, 21, 6, 12, 19, 22, 18, 15)),
    "JDT": ("Judite", "Jt", False, (16, 28, 10, 15, 24, 21, 32, 36, 14, 23, 23, 20, 20, 19, 13, 25)),
    "EST": ("Ester", "Est", True, (22, 23, 15, 17, 14, 14, 10, 17, 32, 3)),
    "1MA": ("1 Macabeus", "1Mc", False, (64, 70, 60, 61, 68, 63, 50, 32, 73, 89, 74, 53, 53, 49, 41, 24)),
    "2MA": ("2 Macabeus", "2Mc", False, (36, 32, 40, 50, 27, 31, 42, 36, 29, 38, 38, 45, 26, 46, 39)),
    "JOB": ("Jó", "Jo", True, (22, 13, 26, 21, 27, 30, 21, 22, 35, 22, 20, 25, 28, 22, 35, 22, 16, 21, 29, 29, 34, 30, 17, 25, 6, 14, 23, 28, 25, 31, 40, 22, 33, 37, 16, 33, 24, 41, 30, 24, 34, 17)),
    "PSA": ("Salmos", "Sl", True, (6, 12, 8, 8, 12, 10, 17, 9, 20, 18, 7, 8, 6, 7, 5, 11, 15, 50, 14, 9, 13, 31, 6, 10, 22, 12, 14, 9, 11, 12, 24, 11, 22, 22, 28, 12, 40, 22, 13, 17, 13, 11, 5, 26, 17, 11, 9, 14, 20, 23, 19, 9, 6, 7, 23, 13, 11, 11, 17, 12, 8, 12, 11, 10, 13, 20, 7, 35, 36, 5, 24, 20, 28, 23, 10, 12, 20, 72, 13, 19, 16, 8, 18, 12, 13, 17, 7, 18, 52, 17, 16, 15, 5, 23, 11, 13, 12, 9, 9, 5, 8, 28, 22, 35, 45, 48, 43, 13, 31, 7, 10, 10, 9, 8, 18, 19, 2, 29, 176, 7, 8, 9, 4, 8, 5, 6, 5, 6, 8, 8, 3, 18, 3, 3, 21, 26, 9, 8, 24, 13, 10, 7, 12, 15, 21, 10, 20, 14, 9, 6)),
    "PRO": ("Provérbios", "Prv", True, (33, 22, 35, 27, 23, 35, 27, 36, 18, 32, 31, 28, 25, 35, 33, 33, 28, 24, 29, 30, 31, 29, 35, 34, 28, 28, 27, 28, 27, 33, 31)),
    "ECC": ("Eclesiastes", "Ec", True, (18, 26, 22, 16, 20, 12, 29, 17, 18, 20, 10, 14)),
    "SNG": ("Cantares", "Ct", True, (17, 17, 11, 16, 16, 13, 13, 14)),
    "WIS": ("Sabedoria", "Sb", False, (16, 24, 19, 20, 23, 25, 30, 21, 18, 21, 26, 27, 19, 31, 19, 29, 21, 25, 22)),
    "SIR": ("Eclesiástico", "Eclo", False, (30, 18, 31, 31, 15, 37, 36, 19, 18, 31, 34, 18, 26, 27, 20, 30, 32, 33, 30, 32, 28, 27, 28, 34, 26, 29, 30, 26, 28, 25, 31, 24, 33, 26, 20, 26, 31, 34, 35, 30, 24, 25, 33, 23, 26, 20, 25, 25, 16, 29, 30)),
    "ISA": ("Isaías", "Is", True, (31, 22, 26, 6, 30, 13, 25, 22, 21, 34, 16, 6, 22, 32, 9, 14, 14, 7, 25, 6, 17, 25, 18, 23, 12, 21, 13, 29, 24, 33, 9, 20, 24, 17, 10, 22, 38, 22, 8, 31, 29, 25, 28, 28, 25, 13, 15, 22, 26, 11, 23, 15, 12, 17, 13, 12, 21, 14, 21, 22, 11, 12, 19, 12, 25, 24)),
    "JER": ("Jeremias", "Jr", True, (19, 37, 25, 31, 31, 30, 34, 22, 26, 25, 23, 17, 27, 22, 21, 21, 27, 23, 15, 18, 14, 30, 40, 10, 38, 24, 22, 17, 32, 24, 40, 44, 26, 22, 19, 32, 21, 28, 18, 16, 18, 22, 13, 30, 5, 28, 7, 47, 39, 46, 64, 34)),
    "LAM": ("Lamentações", "Lm", True, (22, 22, 66, 22, 22)),
    "BAR": ("Baruc", "Br", False, (22, 35, 37, 37, 9, 73)),
    "EZK": ("Ezequiel", "Ez", True, (28, 10, 27, 17, 17, 14, 27, 18, 11, 22, 25, 28, 23, 23, 8, 63, 24, 32, 14, 49, 32, 31, 49, 27, 17, 21, 36, 26, 21, 26, 18, 32, 33, 31, 15, 38, 28, 23, 29, 49, 26, 20, 27, 31, 25, 24, 23, 35)),
    "DAN": ("Daniel", "Dn", True, (21, 49, 30, 37, 31, 28, 28, 27, 27, 21, 45, 13)),
    "HOS": ("Oseias", "Os", True, (11, 23, 5, 19, 15, 11, 16, 14, 17, 15, 12, 14, 16, 9)),
    "JOL": ("Joel", "Joel", True, (20, 32, 21)),
    "AMO": ("Amós", "Am", True, (15, 16, 15, 13, 27, 14, 17, 14, 15)),
    "OBA": ("Obadias", "Ob", True, (21,)),
    "JON": ("Jonas", "Jn", True, (17, 10, 10, 11)),
    "MIC": ("Miqueias", "Mq", True, (16, 13, 12, 13, 15, 16, 20)),
    "NAM": ("Naum", "Na", True, (15, 13, 19)),
    "HAB": ("Habacuque", "Hab", True, (17, 20, 19)),
    "ZEP": ("Sofonias", "Sf", True, (18, 15, 20)),
    "HAG": ("Ageu", "Ag", True, (15, 23)),
    "ZEC": ("Zacarias", "Zc", True, (21, 13, 10, 14, 11, 15, 14, 23, 17, 12, 17, 14, 9, 21)),
    "MAL": ("Malaquias", "Ml", True, (14, 17, 18, 6)),
    "MAT": ("Mateus", "Mt", True, (25, 23, 17, 25, 48, 34, 29, 34, 38, 42, 30, 50, 58, 36, 39, 28, 27, 35, 30, 34, 46, 46, 39, 51, 46, 75, 66, 20)),
    "MRK": ("Marcos", "Mc", True, (45, 28, 35, 41, 43, 56, 37, 38, 50, 52, 33, 44, 37, 72, 47, 20)),
    "LUK": ("Lucas", "Lc", True, (80, 52, 38, 44, 39, 49, 50, 56, 62, 42, 54, 59, 35, 35, 32, 31, 37, 43, 48, 47, 38, 71, 56, 53)),
    "JHN": ("João", "Jo", True, (51, 25, 36, 54, 47, 71, 53, 59, 41, 42, 57, 50, 38, 31, 27, 33, 26, 40, 42, 31, 25)),
    "ACT": ("Atos", "At", True, (26, 47, 26, 37, 42, 15, 60, 40, 43, 48, 30, 25, 52, 28, 41, 40, 34, 28, 41, 38, 40, 30, 35, 27, 27, 32, 44, 31)),
    "ROM": ("Romanos", "Rm", True, (32, 29, 31, 25, 21, 23, 25, 39, 33, 21, 36, 21, 14, 23, 33, 27)),
    "1CO": ("1 Coríntios", "1Co", True, (31, 16, 23, 21, 13, 20, 40, 13, 27, 33, 34, 31, 13, 40, 58, 24)),
    "2CO": ("2 Coríntios", "2Co", True, (24, 17, 18, 18, 21, 18, 16, 24, 15, 18, 33, 21, 14)),
    "GAL": ("Gálatas", "Gl", True, (24, 21, 29, 31, 26, 18)),
    "EPH": ("Efésios", "Ef", True, (23, 22, 21, 32, 33, 24)),
    "PHP": ("Filipenses", "Fp", True, (30, 30, 21, 23)),
    "COL": ("Colossenses", "Cl", True, (29, 23, 25, 18)),
    "1TH": ("1 Tessalonicenses", "1Ts", True, (10, 20, 13, 18, 28)),
    "2TH": ("2 Tessalonicenses", "2Ts", True, (12, 17, 18)),
    "1TI": ("1 Timóteo", "1Tm", True, (20, 15, 16, 16, 25, 21)),
    "2TI": ("2 Timóteo", "2Tm", True, (18, 26, 17, 22)),
    "TIT": ("Tito", "Tt", True, (16, 15, 15)),
    "PHM": ("Filemom", "Flm", True, (25,)),
    "HEB": ("Hebreus", "Hb", True, (14, 18, 19, 16, 14, 20, 28, 13, 28, 39, 40, 29, 25)),
    "JAS": ("Tiago", "Tg", True, (27, 26, 18, 17, 20)),
    "1PE": ("1 Pedro", "1Pd", True, (25, 25, 22, 19, 14)),
    "2PE": ("2 Pedro", "2Pd", True, (21, 22, 18)),
    "1JN": ("1 João", "1Jo", True, (10, 29, 24, 21, 21)),
    "2JN": ("2 João", "2Jo", True, (13,)),
    "3JN": ("3 João", "3Jo", True, (14,)),
    "JUD": ("Judas", "Jd", True, (25,)),
    "REV": ("Apocalipse", "Ap", True, (20, 29, 22, 11, 14, 17, 17, 13, 21, 11, 19, 17, 18, 20, 8, 21, 18, 24, 21, 15, 27, 21)),
}

CANON_BOOKS: Mapping[str, CanonBookSpec] = {
    code: CanonBookSpec(
        book_id=code,
        title_pt=spec[0],
        abbreviation_pt=spec[1],
        in_blivre=spec[2],
        chapter_max_verses=spec[3],
    )
    for code in USFM_BOOK_IDS
    if (spec := _RAW_CANON_SPECS[code])
}


def get_canon_book(book_id: str) -> CanonBookSpec | None:
    if not isinstance(book_id, str):
        return None
    return CANON_BOOKS.get(book_id.strip().upper())


def _is_strict_int(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, int)


def is_valid_canon_passage(
    book_id: str,
    chapter: int,
    verse_start: int | None = None,
    verse_end: int | None = None,
    *,
    require_blivre_coverage: bool = False,
) -> bool:
    """Confere se livro USFM, capítulo e intervalo de versículos existem no cânon bíblico."""
    spec = get_canon_book(book_id)
    if spec is None:
        return False
    if require_blivre_coverage and not spec.in_blivre:
        return False
    max_v = spec.max_verse(chapter)
    if max_v is None:
        return False
    if verse_start is None and verse_end is None:
        return True
    if not _is_strict_int(verse_start) or not _is_strict_int(verse_end):
        return False
    assert verse_start is not None and verse_end is not None
    return 1 <= verse_start <= verse_end <= max_v


def format_canonical_bible_label(
    book_id: str,
    chapter: int,
    verse_start: int | None = None,
    verse_end: int | None = None,
) -> str:
    """Gera o rótulo canônico legível em pt-BR (ex.: 'Lucas 15:17-20', 'João 3:16', 'Romanos 8')."""
    spec = get_canon_book(book_id)
    if spec is None:
        raise ValueError(f"Livro USFM desconhecido: {book_id!r}")
    if not is_valid_canon_passage(book_id, chapter, verse_start, verse_end):
        raise ValueError(
            f"Passagem inexistente no cânon: {book_id} {chapter}:{verse_start}-{verse_end}"
        )
    if verse_start is None:
        return f"{spec.title_pt} {chapter}"
    if verse_start == verse_end:
        return f"{spec.title_pt} {chapter}:{verse_start}"
    return f"{spec.title_pt} {chapter}:{verse_start}-{verse_end}"


def normalize_and_filter_bible_references(
    raw_references: Sequence[Mapping[str, Any] | BibleReference],
    *,
    require_blivre_coverage: bool = False,
) -> tuple[tuple[BibleReference, ...], tuple[str, ...]]:
    """Valida, normaliza rótulos, deduplica ('explicit' > 'thematic') e descarta passagens inexistentes."""
    if not isinstance(raw_references, (list, tuple)):
        return (), ("bible_references não é uma sequência.",)

    ordered_keys: list[tuple[str, int, int | None, int | None]] = []
    by_key: dict[tuple[str, int, int | None, int | None], BibleReference] = {}
    discarded: list[str] = []

    for idx, item in enumerate(raw_references):
        if isinstance(item, BibleReference):
            raw_map: Mapping[str, Any] = item.to_dict()
        elif isinstance(item, Mapping):
            unknown_keys = set(item.keys()) - _ALLOWED_RAW_REF_KEYS
            if unknown_keys:
                discarded.append(
                    f"ref[{idx}] descartada por campos inventados: {sorted(unknown_keys)}"
                )
                continue
            raw_map = item
        else:
            discarded.append(f"ref[{idx}] descartada: formato inválido ({type(item).__name__}).")
            continue

        raw_book = raw_map.get("book_id")
        if not isinstance(raw_book, str) or not raw_book.strip():
            discarded.append(f"ref[{idx}] descartada: book_id ausente ou inválido.")
            continue
        book_id = raw_book.strip().upper()
        spec = get_canon_book(book_id)
        if spec is None:
            discarded.append(f"ref[{idx}] descartada: book_id USFM desconhecido ({raw_book!r}).")
            continue
        if require_blivre_coverage and not spec.in_blivre:
            discarded.append(
                f"ref[{idx}] descartada: livro {book_id} sem cobertura textual na edição BLIVRE."
            )
            continue

        chapter = raw_map.get("chapter")
        if not _is_strict_int(chapter):
            discarded.append(f"ref[{idx}] descartada: capítulo inválido ({chapter!r}) em {book_id}.")
            continue
        assert isinstance(chapter, int)
        max_v = spec.max_verse(chapter)
        if max_v is None:
            discarded.append(
                f"ref[{idx}] descartada: capítulo inexistente {book_id} {chapter} (máx. {spec.chapter_count})."
            )
            continue

        mention_raw = raw_map.get("mention_type")
        if mention_raw not in ("explicit", "thematic"):
            discarded.append(
                f"ref[{idx}] descartada: mention_type inválido ({mention_raw!r}) em {book_id} {chapter}."
            )
            continue
        mention_type: BibleMentionType = mention_raw

        v_start = raw_map.get("verse_start")
        v_end = raw_map.get("verse_end")
        if v_start is not None and not _is_strict_int(v_start):
            discarded.append(
                f"ref[{idx}] descartada: verse_start inválido ({v_start!r}) em {book_id} {chapter}."
            )
            continue
        if v_end is not None and not _is_strict_int(v_end):
            discarded.append(
                f"ref[{idx}] descartada: verse_end inválido ({v_end!r}) em {book_id} {chapter}."
            )
            continue

        if v_start is not None and v_end is None:
            v_end = v_start
        elif v_start is None and v_end is not None:
            v_start = v_end

        if v_start is not None and v_end is not None:
            if v_start < 1 or v_end < v_start or v_end > max_v:
                discarded.append(
                    f"ref[{idx}] descartada: versículos inexistentes {book_id} {chapter}:{v_start}-{v_end} (1..{max_v})."
                )
                continue

        canonical_label = format_canonical_bible_label(book_id, chapter, v_start, v_end)
        normalized = BibleReference(
            book_id=book_id,
            chapter=chapter,
            verse_start=v_start,
            verse_end=v_end,
            label=canonical_label,
            mention_type=mention_type,
        )

        key = (book_id, chapter, v_start, v_end)
        existing = by_key.get(key)
        if existing is None:
            ordered_keys.append(key)
            by_key[key] = normalized
        elif existing.mention_type == "thematic" and mention_type == "explicit":
            by_key[key] = normalized

    return tuple(by_key[k] for k in ordered_keys), tuple(discarded)
