"""Local multilingual text vectors and adjustable per-field contributions."""
import hashlib
import json
import platform
import sqlite3
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from huggingface_hub import snapshot_download
from tokenizers import Tokenizer

from reels import STATE

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
WEIGHTS_FILE = ("onnx/model_qint8_arm64.onnx" if platform.machine().lower() in {"arm64", "aarch64"}
                else "onnx/model.onnx")
PREPROCESS = "token-chunks-mean-v1"
AI = "Meta AI summary (About this reel)"
HUMAN = "Human summary"
IDENTITIES = ("Poster username", "Audio used")
DEFAULTS = {AI: 4, HUMAN: 12, "Community note": 1, "Poster username": 0.25,
            "Audio used": 0.25, "Caption": 0, "Hashtags": 1, "Recommended search": 1,
            **{f"Top comment {i}": 0.1 for i in range(1, 11)}}
MODEL_LOCK = threading.Lock()
ort.disable_telemetry_events()


def normalize(vector):
    length = np.linalg.norm(vector)
    return vector / length if length else vector


@lru_cache(maxsize=1)
def encoder():
    options = dict(repo_id=MODEL, revision=REVISION, cache_dir=str(STATE / "models"),
                   allow_patterns=[WEIGHTS_FILE, "tokenizer.json", "sentence_bert_config.json"])
    try:
        path = Path(snapshot_download(**options, local_files_only=True))
        if not all((path / file).exists() for file in options["allow_patterns"]):
            raise FileNotFoundError
    except OSError:
        path = Path(snapshot_download(**options))
    tokenizer = Tokenizer.from_file(str(path / "tokenizer.json"))
    limit = json.loads((path / "sentence_bert_config.json").read_text())["max_seq_length"]
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=limit)
    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 4
    session = ort.InferenceSession(str(path / WEIGHTS_FILE), settings, providers=["CPUExecutionProvider"])
    return tokenizer, session


def encode_missing(texts):
    tokenizer, session = encoder()
    cache = {}
    # Overflow chunks include model-specific special tokens within the sequence limit.
    for text in texts:
        first = tokenizer.encode(text)
        total = np.zeros(384, dtype=np.float64)
        for chunk in [first, *first.overflowing]:
            arrays = {"input_ids": chunk.ids, "attention_mask": chunk.attention_mask,
                      "token_type_ids": chunk.type_ids}
            feeds = {item.name: np.array([arrays[item.name]], dtype=np.int64)
                     for item in session.get_inputs()}
            hidden = session.run(None, feeds)[0][0]
            total += hidden.sum(axis=0)
        cache[text] = normalize(total).astype(np.float32)
    return cache


def text_vectors(reels):
    texts = {row.get(field, "").strip() for row in reels.values()
             for field in DEFAULTS if field not in IDENTITIES} - {""}
    STATE.mkdir(exist_ok=True)
    version = "|".join((MODEL, REVISION, WEIGHTS_FILE, PREPROCESS))
    keys = {t: hashlib.sha256((version + "\0" + t).encode()).hexdigest() for t in texts}
    result = {}
    with MODEL_LOCK, sqlite3.connect(STATE / "vectors.sqlite3") as db:
        db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, value BLOB)")
        for text, key in keys.items():
            row = db.execute("SELECT value FROM vectors WHERE key=?", (key,)).fetchone()
            if row:
                result[text] = np.frombuffer(row[0], dtype=np.float32)
        missing = sorted(texts - result.keys())
        if missing:
            new = encode_missing(missing)
            db.executemany("INSERT OR REPLACE INTO vectors VALUES (?, ?)",
                           [(keys[t], v.tobytes()) for t, v in new.items()])
            result.update(new)
    return result


def identity(field, value):
    value = " ".join(value.casefold().split())
    if field == "Poster username":
        return value.lstrip("@")
    return "" if value in {"original audio", "original sound"} else value


def combine(reels, vectors, weights):
    # A Gram matrix adds the two exact-match blocks without allocating one-hot vectors.
    scale = max(weights.values(), default=0) or 1
    weights = {field: w / scale for field, w in weights.items()}
    ids, topics, identities, active = [], [], [], {}
    for rid, row in reels.items():
        topic = np.zeros(384, dtype=np.float64)
        labels = []
        active[rid] = []
        for field, weight in weights.items():
            text = row.get(field, "").strip()
            if field in IDENTITIES:
                continue
            if text and weight > 0:
                topic += weight * vectors[text]
                active[rid].append(field)
        for field in IDENTITIES:
            label = identity(field, row.get(field, "")) if weights[field] else ""
            labels.append(label)
            if label:
                active[rid].append(field)
        if np.any(topic):
            ids.append(rid)
            topics.append(topic)
            identities.append(labels)
    if not ids:
        return [], np.empty((0, 0)), active
    topics = np.stack(topics)
    gram = topics @ topics.T
    for idx, field in enumerate(IDENTITIES):
        labels = np.array([pair[idx] for pair in identities])
        matches = (labels[:, None] == labels) & (labels != "")
        gram += matches * weights[field] ** 2
    norms = np.sqrt(gram.diagonal())
    distances = np.clip(1 - gram / np.outer(norms, norms), 0, 2)
    np.fill_diagonal(distances, 0)
    return ids, distances, active
