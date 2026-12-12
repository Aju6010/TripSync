"""CPU-only catalogue relevance using a pinned MiniLM sentence encoder."""

from __future__ import annotations

import hashlib
import logging
import os
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from threading import Lock

MODEL_NAME = "all-MiniLM-L6-v2"
MODEL_REPOSITORY = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODEL_FILES = {
    "tokenizer.json": (466247, "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    # The publisher's ARM64 and AVX512 exports at this revision are byte-identical.
    "onnx/model_qint8_arm64.onnx": (23026053, "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474"),
}
LOG = logging.getLogger("tripsync.place_model")
_load_lock = Lock()


def model_directory() -> Path:
    return Path(os.getenv("PLACE_MODEL_DIR") or Path(__file__).resolve().parents[1] / "data" / "place-model")


def verified_artifact(path: Path, size: int, digest: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == digest


class PlaceEncoder:
    def __init__(self, directory: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for remote_path, (size, digest) in MODEL_FILES.items():
            if not verified_artifact(directory / Path(remote_path).name, size, digest):
                raise ValueError("Place model artifact failed its checksum.")

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self._runtime = ort.InferenceSession(
            str(directory / "model_qint8_arm64.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self._tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_length=256)
        self._tokenizer.enable_padding()
        self._lock = Lock()
        self._catalogue_vectors: OrderedDict = OrderedDict()

    def _encode(self, texts: list[str]):
        import numpy as np

        tokens = self._tokenizer.encode_batch(texts)
        masks = np.asarray([item.attention_mask for item in tokens], dtype=np.int64)
        result, = self._runtime.run(["last_hidden_state"], {
            "input_ids": np.asarray([item.ids for item in tokens], dtype=np.int64),
            "attention_mask": masks,
            "token_type_ids": np.asarray([item.type_ids for item in tokens], dtype=np.int64),
        })
        weights = masks[:, :, None]
        means = (result * weights).sum(axis=1) / weights.sum(axis=1).clip(min=1)
        vectors = means / np.linalg.norm(means, axis=1, keepdims=True).clip(min=1e-12)
        return vectors.astype(np.float32)

    def relevance(self, query: str, documents: list[str]) -> list[float]:
        import numpy as np

        # Serialize inference on a replica and cache catalogue vectors only, not prompts.
        with self._lock:
            missing = [text for text in dict.fromkeys(documents) if text not in self._catalogue_vectors]
            query_vector = self._encode([query])[0]
            for offset in range(0, len(missing), 16):
                batch = missing[offset:offset + 16]
                self._catalogue_vectors.update(zip(batch, self._encode(batch), strict=True))
            matrix = np.stack([self._catalogue_vectors[text] for text in documents])
            for text in documents:
                self._catalogue_vectors.move_to_end(text)
            while len(self._catalogue_vectors) > 256:
                self._catalogue_vectors.popitem(last=False)
            return np.clip(matrix @ query_vector, 0, 1).tolist()


@lru_cache(maxsize=1)
def _load_encoder(directory: Path) -> PlaceEncoder | None:
    try:
        return PlaceEncoder(directory)
    except Exception as exc:
        LOG.warning("Local place model unavailable; using catalogue rules (%s).", type(exc).__name__)
        return None


def place_relevance(query: str, documents: list[str]) -> list[float] | None:
    if not query.strip() or not documents or os.getenv("PLACE_MODEL_ENABLED", "true").lower() != "true":
        return None
    directory = model_directory()
    if not all((directory / Path(name).name).is_file() for name in MODEL_FILES):
        return None
    with _load_lock:
        model = _load_encoder(directory)
    if model is None:
        return None
    try:
        return model.relevance(query[:1800], documents)
    except Exception as exc:
        LOG.warning("Local place model inference failed; using catalogue rules (%s).", type(exc).__name__)
        return None
