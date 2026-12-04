"""Pinned CPU query encoder and retrieval-mode accounting for the Knowledge Hub."""

from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
from threading import Lock

from .embedding import DIMENSIONS

_ENCODING = Lock()


def check_vector(vector):
    if (len(vector) != DIMENSIONS or any(type(value) not in (int, float) or not math.isfinite(value)
                                        for value in vector)
            or not 0.99 < math.fsum(value * value for value in vector) < 1.01):
        raise ValueError("invalid_normalized_embedding")
    return vector


def snapshot_manifest(directory, expected):
    root = Path(directory).resolve(strict=True)
    manifest_path = root / "knowledge-embedding-manifest.json"
    payload = manifest_path.read_bytes()
    if len(payload) > 65536 or hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("embedding_manifest_mismatch")
    manifest = json.loads(payload)
    files = manifest.get("files", {})
    if (manifest.get("model") != "intfloat/multilingual-e5-large" or not manifest.get("revision")
            or not {"model.safetensors", "tokenizer.json", "modules.json", "config.json"} <= files.keys()):
        raise ValueError("embedding_manifest_incomplete")
    actual = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file() and p != manifest_path}
    if actual.keys() != files.keys():
        raise ValueError("embedding_snapshot_file_mismatch")
    for name, path in actual.items():
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != files[name]:
                raise ValueError("embedding_snapshot_digest_mismatch")
    return root


@lru_cache(maxsize=1)
def load_encoder(directory, expected):
    from sentence_transformers import SentenceTransformer

    root = snapshot_manifest(directory, expected)
    model = SentenceTransformer(str(root), device="cpu", local_files_only=True,
                                trust_remote_code=False, model_kwargs={"use_safetensors": True})
    if model.get_sentence_embedding_dimension() != DIMENSIONS:
        raise ValueError("embedding_snapshot_dimensions")
    return model


def pinned_manifest():
    directory = os.environ.get("LEGAL_BRAIN_KNOWLEDGE_E5_PATH")
    manifest = os.environ.get("LEGAL_BRAIN_KNOWLEDGE_E5_MANIFEST")
    return (directory, manifest) if directory and manifest and len(manifest) == 64 else None


def vector_literal(vector):
    return "[" + ",".join(str(float(value)) for value in check_vector(vector)) + "]"


def encode_query_vector(text, config):
    # The 4 GiB web service can load one model. The worker never uses this path.
    if not _ENCODING.acquire(blocking=False):
        return None
    try:
        model = load_encoder(*config)
        vector = model.encode("query: " + text, normalize_embeddings=True, show_progress_bar=False).tolist()
        return check_vector(vector)
    except (OSError, ValueError, RuntimeError, ImportError):
        return None
    finally:
        _ENCODING.release()


def encode_query(text, config):
    vector = encode_query_vector(text, config)
    return vector_literal(vector) if vector is not None else None
