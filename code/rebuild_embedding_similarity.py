"""Rebuild Appendix C.2 speech-to-peer and speech-to-agenda embedding cosines."""
import argparse
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
import torch
from huggingface_hub import snapshot_download
from huggingface_hub.errors import LocalEntryNotFoundError
from sentence_transformers import SentenceTransformer


ROOT = Path(__file__).resolve().parents[1]
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = ["*.json", "vocab.txt", "model.safetensors", "1_Pooling/config.json"]
BLOCK_SIZE = 128


def load_model(directory):
    if directory is None:
        try:
            directory = snapshot_download(MODEL, revision=REVISION, allow_patterns=FILES, local_files_only=True)
        except LocalEntryNotFoundError:
            directory = snapshot_download(MODEL, revision=REVISION, allow_patterns=FILES)
    with (Path(directory) / "model.safetensors").open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db":
        raise ValueError("The model weights differ from the study revision")
    model = SentenceTransformer(str(directory), device="cpu", local_files_only=True)
    model.max_seq_length = 320
    return model


def encode_speeches(texts, model):
    chunks, owners, weights = [], [], []
    for i, text in enumerate(texts):
        words = text.split()
        for start in range(0, len(words), 200):
            part = words[start:start + 200]
            chunks.append(" ".join(part))
            owners.append(i)
            weights.append(len(part))
    encoded = model.encode(chunks, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    vectors = np.zeros((len(texts), encoded.shape[1]), dtype=np.float32)
    np.add.at(vectors, owners, encoded * np.asarray(weights)[:, None])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def speech_vectors(sample, model, cache):
    vectors = []
    for start in range(0, len(sample), BLOCK_SIZE):
        block = sample.iloc[start:start + BLOCK_SIZE]
        # Bind a checkpoint to the exact texts, their order, the model and the encoding recipe.
        digest = hashlib.sha256(f"{REVISION}:words200:tokens320:normalized:v1".encode())
        for row in block.itertuples():
            digest.update(row.speech_id.encode() + b"\0" + hashlib.sha256(row.speech.encode()).digest())
        path = cache / (digest.hexdigest() + ".npy") if cache is not None else None
        if path is not None and path.exists():
            matrix = np.load(path, allow_pickle=False)
        else:
            matrix = encode_speeches(block.speech, model)
            if path is not None:
                with NamedTemporaryFile(dir=cache, delete=False) as tmp:
                    np.save(tmp, matrix)
                Path(tmp.name).replace(path)
        if matrix.shape != (len(block), 384) or not np.isfinite(matrix).all():
            raise ValueError(f"Invalid speech vectors for block starting at {start}")
        vectors.append(matrix)
        if start % (10 * BLOCK_SIZE) == 0:
            print(f"Speech vectors: {min(start + BLOCK_SIZE, len(sample)):,}/{len(sample):,}", flush=True)
    return np.vstack(vectors)


def run(data, output, model_dir, records, cache, check):
    cols = ["speech_id", "record_id", "embed", "meeting_has_gov", "topic"]
    if check:
        cols.extend(["sim_meeting_emb", "sim_topic_emb"])
    metadata = pd.read_csv(data / "appendix/speeches.csv.gz", usecols=cols, low_memory=False)
    sample = metadata.loc[metadata.embed.eq(1)].copy()
    if records:
        unknown = set(records) - set(sample.record_id)
        if unknown:
            raise ValueError(f"Record(s) outside the embedding sample: {sorted(unknown)}")
        sample = sample[sample.record_id.isin(records)]
    raw = pd.read_csv(data / "text/interventions.csv.gz", usecols=["speech_id", "speech"],
                      dtype=str, keep_default_na=False)
    sample = sample.merge(raw[raw.speech_id.isin(sample.speech_id)], on="speech_id",
                          how="left", validate="one_to_one").sort_values("speech_id")
    if sample.speech.isna().any():
        raise ValueError("Missing original speech text")
    del raw
    model = load_model(model_dir)
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    vectors = speech_vectors(sample, model, cache)
    codes, distinct = pd.factorize(sample.record_id)
    sums = np.zeros((len(distinct), vectors.shape[1]))
    np.add.at(sums, codes, vectors)
    other = sums[codes] - vectors
    norm = np.linalg.norm(other, axis=1)
    multiple = np.bincount(codes)[codes] > 1
    has_senior = sample.meeting_has_gov.eq(1).to_numpy()
    peer = np.divide((vectors * other).sum(axis=1), norm, out=np.full(len(sample), np.nan),
                     where=multiple & has_senior & (norm > 0))
    titles = sample.drop_duplicates("record_id").set_index("record_id").loc[distinct, "topic"].fillna("")
    topic_vectors = model.encode(titles.tolist(), batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    agenda = np.einsum("ij,ij->i", vectors, topic_vectors[codes])
    if check:
        np.testing.assert_allclose(peer, sample.sim_meeting_emb, rtol=0, atol=2e-5, equal_nan=True)
        np.testing.assert_allclose(agenda, sample.sim_topic_emb, rtol=0, atol=2e-5, equal_nan=True)
    result = sample[["speech_id", "record_id"]].assign(sim_meeting_emb=peer, sim_topic_emb=agenda)
    output.mkdir(parents=True, exist_ok=True)
    name = "speech_embeddings_selected.csv.gz" if records else "speech_embeddings.csv.gz"
    result.to_csv(output / name, index=False)
    print(f"Wrote {name} for {len(result):,} speeches in {len(distinct):,} records", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "text_results")
    parser.add_argument("--model-directory", type=Path, help="Local copy of the pinned model for offline use")
    parser.add_argument("--record", action="append", help="Rebuild all eligible speeches in this sitting; repeatable")
    parser.add_argument("--cache", type=Path, help="Optional directory for resumable speech-vector checkpoints")
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--no-check", action="store_true", help="Compute without reading the released cosine columns")
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    run(args.data, args.output, args.model_directory, args.record, args.cache, not args.no_check)
