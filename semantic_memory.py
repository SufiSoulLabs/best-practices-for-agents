"""Opt-in local suggestions. Only download() contacts the model host."""
from functools import lru_cache
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent / ".token-local" / "model"
BASE = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/"
FILES = {
    "tokenizer.json": ("tokenizer.json", "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"),
    "model.onnx": ("onnx/model_quantized.onnx", "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"),
}


def model_ready():
    return all((ROOT / name).is_file() and
               hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
               for name, (_, digest) in FILES.items())


def download():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, (remote, digest) in FILES.items():
        path = ROOT / name
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"unexpected existing file {path}")
            continue
        with urlopen(BASE + remote, timeout=90) as response:
            data = response.read(32 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"checksum mismatch: {name}")
        with path.open("xb") as f:
            f.write(data)
    print("Verified embedding files.")


@lru_cache(maxsize=1)
def runtime():
    if not model_ready():
        raise RuntimeError("Model missing or changed. See SETUP.md.")
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer
    ort.disable_telemetry_events()
    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(ROOT / "model.onnx"), opts,
                                   providers=["CPUExecutionProvider"])

    def embed(text):
        ids = tokenizer.encode(text).ids
        if len(ids) > 256:
            raise ValueError("Shorten notes or use keyword lookup. Semantic input exceeds 256 pieces.")
        data = np.array([ids], dtype=np.int64)
        feed = dict(input_ids=data, attention_mask=np.ones_like(data), token_type_ids=np.zeros_like(data))
        hidden = session.run(None, {i.name: feed[i.name] for i in session.get_inputs()})[0]
        vector = hidden[0].mean(axis=0)
        return vector / max(float(np.linalg.norm(vector)), 1e-12)
    return embed


def suggest(notes, query):
    if not notes:
        return None
    embed = runtime()
    q = embed(query)
    scores = sorted((float(q @ embed(f"{k}. {v['fact']} Keywords: {v.get('aliases', '')}")), k)
                    for k, v in notes.items())
    best, key = scores[-1]
    runner_up = scores[-2][0] if len(scores) > 1 else 0
    if best >= 0.45 and best - runner_up >= 0.16:
        return key
    return None
