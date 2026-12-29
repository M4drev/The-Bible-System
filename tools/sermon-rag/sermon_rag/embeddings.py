"""Provedor local de embeddings 768D em CPU (EmbeddingGemma 300M / E5) sem truncamento silencioso."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
import threading
from typing import Any, Protocol, Sequence

from .agy_client import RagOperationCancelled
from .chunking import TokenCounter
from .contracts import (
    BASELINE_EMBEDDING_MODEL,
    DEFAULT_EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
)

DEFAULT_CPU_BATCH_SIZE = 8
MAX_SAFE_CPU_BATCH_SIZE = 64

_GEMMA_DOC_PREFIX_RE = re.compile(
    r"^title:\s*(?P<title>.*?)\s*\|\s*text:\s*(?P<body>.*)$",
    re.DOTALL,
)


class EmbeddingError(RuntimeError):
    """Erro operacional do provedor local de embeddings."""


class EmbeddingModelLoadError(EmbeddingError):
    """Falha de carregamento, cache local, autenticação ou aceite de licença do modelo."""


class EmbeddingTokenLimitError(ValueError):
    """Entrada excede a janela física de tokens do modelo (truncamento silencioso proibido)."""


@dataclass(frozen=True)
class EmbeddingModelProfile:
    model_id: str
    dimension: int
    max_tokens: int
    query_prefix: str
    default_document_prefix: str
    prompt_style: str  # "embeddinggemma" | "e5" | "prefix"
    gated: bool = False
    license_url: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise ValueError("model_id deve ser texto não vazio.")
        if isinstance(self.dimension, bool) or self.dimension != EMBEDDING_DIMENSION:
            raise ValueError(
                f"Perfil de embedding incompatível: exige {EMBEDDING_DIMENSION}D, obtido {self.dimension}D."
            )
        if isinstance(self.max_tokens, bool) or not isinstance(self.max_tokens, int) or self.max_tokens < 8:
            raise ValueError("max_tokens deve ser inteiro >= 8.")
        if not isinstance(self.query_prefix, str) or not self.query_prefix:
            raise ValueError("query_prefix deve ser texto não vazio.")
        if not isinstance(self.default_document_prefix, str) or not self.default_document_prefix:
            raise ValueError("default_document_prefix deve ser texto não vazio.")
        if self.prompt_style not in ("embeddinggemma", "e5", "prefix"):
            raise ValueError("prompt_style deve ser 'embeddinggemma', 'e5' ou 'prefix'.")


EMBEDDINGGEMMA_PROFILE = EmbeddingModelProfile(
    model_id=DEFAULT_EMBEDDING_MODEL,
    dimension=EMBEDDING_DIMENSION,
    max_tokens=2048,
    query_prefix="task: search result | query: ",
    default_document_prefix="title: none | text: ",
    prompt_style="embeddinggemma",
    gated=True,
    license_url="https://huggingface.co/google/embeddinggemma-300m",
)

MULTILINGUAL_E5_BASE_PROFILE = EmbeddingModelProfile(
    model_id=BASELINE_EMBEDDING_MODEL,
    dimension=EMBEDDING_DIMENSION,
    max_tokens=512,
    query_prefix="query: ",
    default_document_prefix="passage: ",
    prompt_style="e5",
    gated=False,
    license_url="https://huggingface.co/intfloat/multilingual-e5-base",
)

BUILTIN_EMBEDDING_PROFILES: dict[str, EmbeddingModelProfile] = {
    EMBEDDINGGEMMA_PROFILE.model_id: EMBEDDINGGEMMA_PROFILE,
    MULTILINGUAL_E5_BASE_PROFILE.model_id: MULTILINGUAL_E5_BASE_PROFILE,
}


def resolve_embedding_model_profile(
    model_or_profile: str | EmbeddingModelProfile = DEFAULT_EMBEDDING_MODEL,
) -> EmbeddingModelProfile:
    if isinstance(model_or_profile, EmbeddingModelProfile):
        return model_or_profile
    if not isinstance(model_or_profile, str) or not model_or_profile.strip():
        raise ValueError("Identificador do modelo de embedding deve ser texto não vazio.")
    key = model_or_profile.strip()
    profile = BUILTIN_EMBEDDING_PROFILES.get(key)
    if profile is None:
        supported = ", ".join(sorted(BUILTIN_EMBEDDING_PROFILES))
        raise ValueError(
            f"Modelo de embedding '{key}' não possui perfil registrado. "
            f"Suportados nativamente: {supported} (ou forneça EmbeddingModelProfile explícito 768D)."
        )
    return profile


def format_document_prompt(text: str, profile: EmbeddingModelProfile) -> str:
    """Aplica o prefixo oficial de documento do modelo sem duplicar formatação prévia."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Texto de documento para embedding deve ser texto não vazio.")
    stripped = text.strip()

    if profile.prompt_style == "embeddinggemma":
        match = _GEMMA_DOC_PREFIX_RE.match(stripped)
        if match:
            title = match.group("title").strip()
            body = match.group("body").strip()
            if not body:
                raise ValueError("Corpo 'text:' vazio em documento formatado para EmbeddingGemma.")
            return f"title: {title or 'none'} | text: {body}"
        return f"{profile.default_document_prefix}{stripped}"

    if profile.prompt_style == "e5":
        prefix_bare = profile.default_document_prefix.rstrip()
        if stripped.startswith(prefix_bare):
            payload = stripped[len(prefix_bare) :].strip()
            if not payload:
                raise ValueError("Corpo vazio após prefixo 'passage:' no documento.")
            return f"{profile.default_document_prefix}{payload}"
        gemma_match = _GEMMA_DOC_PREFIX_RE.match(stripped)
        if gemma_match:
            title = gemma_match.group("title").strip()
            body = gemma_match.group("body").strip()
            if not body:
                raise ValueError("Corpo vazio ao converter documento para formato E5.")
            if title and title.lower() != "none":
                return f"{profile.default_document_prefix}{title} | {body}"
            return f"{profile.default_document_prefix}{body}"
        return f"{profile.default_document_prefix}{stripped}"

    prefix_bare = profile.default_document_prefix.rstrip()
    if stripped.startswith(prefix_bare):
        payload = stripped[len(prefix_bare) :].strip()
        if not payload:
            raise ValueError("Corpo vazio após prefixo de documento.")
        return f"{profile.default_document_prefix}{payload}"
    return f"{profile.default_document_prefix}{stripped}"


def format_query_prompt(query: str, profile: EmbeddingModelProfile) -> str:
    """Aplica o prefixo assimétrico oficial de busca do modelo sem duplicá-lo."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Consulta para embedding deve ser texto não vazio.")
    stripped = query.strip()
    prefix_bare = profile.query_prefix.rstrip()
    if stripped.startswith(prefix_bare):
        payload = stripped[len(prefix_bare) :].strip()
        if not payload:
            raise ValueError("Consulta vazia após o prefixo de busca.")
        return f"{profile.query_prefix}{payload}"
    return f"{profile.query_prefix}{stripped}"


class TokenizerLike(Protocol):
    def encode(
        self,
        text: str,
        add_special_tokens: bool = True,
        truncation: bool = False,
    ) -> Sequence[int]: ...


class SentenceEncoderBackend(Protocol):
    @property
    def tokenizer(self) -> Any: ...

    @property
    def max_seq_length(self) -> int: ...

    def encode_batches(
        self,
        texts: Sequence[str],
        *,
        batch_size: int,
    ) -> Any: ...


class _SentenceTransformerCpuBackend:
    """Backend real PyTorch/CPU encapsulado com carregamento sob demanda e inference_mode."""

    def __init__(
        self,
        profile: EmbeddingModelProfile,
        *,
        local_files_only: bool = False,
        cpu_threads: int | None = None,
    ) -> None:
        self._profile = profile
        self._local_files_only = local_files_only
        self._cpu_threads = cpu_threads
        self._model: Any = None

    def _ensure_loaded(self) -> Any:
        if self._model is not None:
            return self._model

        try:
            import torch
            from sentence_transformers import SentenceTransformer

            if self._cpu_threads is not None:
                torch.set_num_threads(self._cpu_threads)

            model = SentenceTransformer(
                self._profile.model_id,
                device="cpu",
                local_files_only=self._local_files_only,
            )
            model.eval()
            # Ajusta max_seq_length ao perfil caso o modelo permita até max_tokens.
            model_limit = getattr(model, "max_seq_length", None)
            if isinstance(model_limit, int) and model_limit > self._profile.max_tokens:
                model.max_seq_length = self._profile.max_tokens
            self._model = model
            return model
        except Exception as exc:  # noqa: BLE001
            raise _translate_model_load_exception(exc, self._profile, self._local_files_only) from exc

    @property
    def tokenizer(self) -> Any:
        model = self._ensure_loaded()
        tok = getattr(model, "tokenizer", None)
        if tok is None:
            raise EmbeddingModelLoadError(
                f"Modelo '{self._profile.model_id}' não expôs tokenizador compatível."
            )
        return tok

    @property
    def max_seq_length(self) -> int:
        model = self._ensure_loaded()
        raw_limit = getattr(model, "max_seq_length", self._profile.max_tokens)
        if isinstance(raw_limit, int) and raw_limit > 0:
            return min(raw_limit, self._profile.max_tokens)
        return self._profile.max_tokens

    def encode_batches(
        self,
        texts: Sequence[str],
        *,
        batch_size: int,
    ) -> Any:
        import numpy as np
        import torch

        model = self._ensure_loaded()
        with torch.inference_mode():
            encoded = model.encode(
                list(texts),
                batch_size=batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
        return np.asarray(encoded, dtype=np.float32)


def _translate_model_load_exception(
    exc: BaseException,
    profile: EmbeddingModelProfile,
    local_files_only: bool,
) -> EmbeddingModelLoadError:
    cls_name = type(exc).__name__
    msg = str(exc)
    lowered = msg.lower()

    is_auth_or_gated = (
        cls_name in ("GatedRepoError", "RepositoryNotFoundError")
        or "401" in lowered
        or "403" in lowered
        or "gated repo" in lowered
        or "cannot access gated repo" in lowered
        or "authenticated" in lowered
    )
    if is_auth_or_gated:
        license_hint = (
            f" Aceite a licença em {profile.license_url} e autentique localmente com "
            "`tools/sermon-rag/.venv/bin/hf auth login` (sem fallback silencioso para outro modelo)."
            if profile.license_url
            else ""
        )
        return EmbeddingModelLoadError(
            f"Acesso negado ou não autenticado ao carregar o modelo '{profile.model_id}'.{license_hint} "
            f"Detalhe original ({cls_name}): {msg}"
        )

    if local_files_only or cls_name == "LocalEntryNotFoundError" or "local_files_only" in lowered:
        return EmbeddingModelLoadError(
            f"Pesos do modelo '{profile.model_id}' não encontrados no cache local do Hugging Face "
            f"(local_files_only={local_files_only}). Baixe o modelo previamente com rede e token válidos. "
            f"Detalhe original ({cls_name}): {msg}"
        )

    return EmbeddingModelLoadError(
        f"Falha ao carregar o modelo local de embeddings '{profile.model_id}' em CPU ({cls_name}): {msg}"
    )


def _count_tokens_untruncated(
    tokenizer: Any,
    text: str,
    *,
    add_special_tokens: bool = True,
) -> int:
    if not text:
        return 0
    try:
        token_ids = tokenizer.encode(
            text,
            add_special_tokens=add_special_tokens,
            truncation=False,
        )
    except TypeError:
        token_ids = tokenizer.encode(text, add_special_tokens=add_special_tokens)
    return len(token_ids)


def _validate_and_convert_vector_matrix(
    raw_matrix: Any,
    *,
    expected_rows: int,
    expected_dim: int = EMBEDDING_DIMENSION,
) -> tuple[tuple[float, ...], ...]:
    import numpy as np

    arr = np.asarray(raw_matrix, dtype=np.float32)
    if arr.ndim != 2 or arr.shape != (expected_rows, expected_dim):
        raise EmbeddingError(
            f"Matriz de embeddings inválida: esperado shape ({expected_rows}, {expected_dim}), obtido {arr.shape}."
        )
    if not bool(np.isfinite(arr).all()):
        raise EmbeddingError(
            "Vetor de embedding contém valores não finitos (NaN ou Inf)."
        )

    norms = np.linalg.norm(arr, axis=1)
    for row_idx, norm in enumerate(norms.tolist()):
        if not math.isfinite(norm) or norm <= 0.0:
            raise EmbeddingError(f"Vetor nulo/degenerado retornado no item {row_idx}.")
        if abs(norm - 1.0) > 1e-2:
            raise EmbeddingError(
                f"Vetor do item {row_idx} não está normalizado em L2 (norma={norm:.6f}, esperado ~1.0)."
            )

    return tuple(tuple(float(v) for v in row) for row in arr.tolist())


class SentenceTransformerEmbeddingProvider:
    """Provedor local 768D em CPU com prefixos oficiais, lotes pequenos e zero truncamento silencioso."""

    def __init__(
        self,
        model_or_profile: str | EmbeddingModelProfile = DEFAULT_EMBEDDING_MODEL,
        *,
        batch_size: int = DEFAULT_CPU_BATCH_SIZE,
        local_files_only: bool = False,
        cpu_threads: int | None = None,
        backend: SentenceEncoderBackend | None = None,
    ) -> None:
        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size < 1
            or batch_size > MAX_SAFE_CPU_BATCH_SIZE
        ):
            raise ValueError(
                f"batch_size deve ser inteiro entre 1 e {MAX_SAFE_CPU_BATCH_SIZE} para preservar RAM em CPU."
            )
        if cpu_threads is not None and (
            isinstance(cpu_threads, bool) or not isinstance(cpu_threads, int) or cpu_threads < 1
        ):
            raise ValueError("cpu_threads deve ser inteiro >= 1 quando informado.")

        self._profile = resolve_embedding_model_profile(model_or_profile)
        self._batch_size = batch_size
        self._backend: SentenceEncoderBackend = (
            backend
            if backend is not None
            else _SentenceTransformerCpuBackend(
                self._profile,
                local_files_only=local_files_only,
                cpu_threads=cpu_threads,
            )
        )

    @property
    def profile(self) -> EmbeddingModelProfile:
        return self._profile

    @property
    def model_id(self) -> str:
        return self._profile.model_id

    @property
    def dimension(self) -> int:
        return self._profile.dimension

    @property
    def max_tokens(self) -> int:
        return self._profile.max_tokens

    @property
    def batch_size(self) -> int:
        return self._batch_size

    def _effective_token_limit(self) -> int:
        backend_limit = self._backend.max_seq_length
        if isinstance(backend_limit, int) and backend_limit > 0:
            return min(self._profile.max_tokens, backend_limit)
        return self._profile.max_tokens

    def count_tokens(self, text: str, *, add_special_tokens: bool = True) -> int:
        if not isinstance(text, str):
            raise ValueError("text deve ser string.")
        if not text:
            return 0
        return _count_tokens_untruncated(
            self._backend.tokenizer,
            text,
            add_special_tokens=add_special_tokens,
        )

    def make_token_counter(self, *, add_special_tokens: bool = True) -> TokenCounter:
        """Retorna um TokenCounter exato compatível com SermonChunkingService."""

        def _counter(text: str) -> int:
            return self.count_tokens(text, add_special_tokens=add_special_tokens)

        return _counter

    def _assert_within_token_window(
        self,
        formatted_texts: Sequence[str],
        *,
        kind: str,
    ) -> None:
        tokenizer = self._backend.tokenizer
        limit = self._effective_token_limit()
        for idx, item in enumerate(formatted_texts):
            tok_count = _count_tokens_untruncated(
                tokenizer,
                item,
                add_special_tokens=True,
            )
            if tok_count > limit:
                raise EmbeddingTokenLimitError(
                    f"Truncamento silencioso bloqueado ({kind} #{idx}): {tok_count} tokens "
                    f"excedem o limite máximo de {limit} tokens do modelo '{self._profile.model_id}'."
                )

    def embed_documents(
        self,
        texts: Sequence[str],
        *,
        cancel_event: threading.Event | None = None,
    ) -> tuple[tuple[float, ...], ...]:
        if not isinstance(texts, (list, tuple)):
            raise ValueError("texts deve ser sequência de strings.")
        if not texts:
            return ()
        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Geração de embeddings cancelada.")

        formatted = [format_document_prompt(text, self._profile) for text in texts]
        self._assert_within_token_window(formatted, kind="document")

        all_vectors: list[tuple[float, ...]] = []
        for start in range(0, len(formatted), self._batch_size):
            if cancel_event is not None and cancel_event.is_set():
                raise RagOperationCancelled("Geração de embeddings cancelada.")
            batch = formatted[start : start + self._batch_size]
            raw_batch = self._backend.encode_batches(batch, batch_size=self._batch_size)
            validated = _validate_and_convert_vector_matrix(
                raw_batch,
                expected_rows=len(batch),
                expected_dim=self._profile.dimension,
            )
            all_vectors.extend(validated)

        if cancel_event is not None and cancel_event.is_set():
            raise RagOperationCancelled("Geração de embeddings cancelada.")
        return tuple(all_vectors)

    def embed_query(self, query: str) -> tuple[float, ...]:
        formatted = format_query_prompt(query, self._profile)
        self._assert_within_token_window((formatted,), kind="query")
        raw = self._backend.encode_batches((formatted,), batch_size=1)
        validated = _validate_and_convert_vector_matrix(
            raw,
            expected_rows=1,
            expected_dim=self._profile.dimension,
        )
        return validated[0]
