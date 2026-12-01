"""Opt-in local E5 encoding for a separately supplied fixture model snapshot."""

import hashlib
import math
from pathlib import Path

from .provider import ProviderError

E5_PROFILE = "e5-large-v1"
DIMENSIONS = 1024


def local_e5_encoder(directory: Path, expected_weights_digest: str):
    snapshot = directory.resolve(strict=True)
    weights = snapshot / "model.safetensors"
    if not weights.is_file() or len(expected_weights_digest) != 64:
        raise ValueError("A pinned local multilingual E5 safetensors snapshot is required")
    with weights.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_weights_digest:
            raise ValueError("The local weights digest does not match the supplied E5 pin")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(str(snapshot), device="cpu", local_files_only=True,
                                trust_remote_code=False, model_kwargs={"use_safetensors":True})
    if model.get_sentence_embedding_dimension() != DIMENSIONS:
        raise ValueError("The snapshot does not match the E5 query vector dimensions")

    def encode(texts):
        return model.encode(["passage: "+text for text in texts],batch_size=8,
                            normalize_embeddings=True,show_progress_bar=False).tolist()
    return encode


def prepared_chunks(pages, make_passages, encoder=None):
    chunks = [(page, part) for page in pages for part in make_passages(page)]
    if not encoder:
        return [(page,part,None) for page,part in chunks]
    if len(chunks) > 96:
        raise ProviderError("embedding_fixture_limit")
    try:
        output = encoder([part.text for _,part in chunks])
        if len(output) != len(chunks):
            raise ValueError("embedding_count")
        vectors = []
        for vector in output:
            if len(vector) != DIMENSIONS or not all(math.isfinite(value) for value in vector):
                raise ValueError("embedding_shape")
            if not 0.99 < math.fsum(value*value for value in vector) < 1.01:
                raise ValueError("embedding_normalization")
            vectors.append("["+",".join(str(value) for value in vector)+"]")
    except (TypeError,ValueError, RuntimeError) as exc:
        raise ProviderError("embedding_rejected") from exc
    return [(page,part,vector) for (page,part),vector in zip(chunks,vectors,strict=True)]
