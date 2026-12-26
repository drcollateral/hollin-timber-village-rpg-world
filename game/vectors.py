"""Local semantic memory: a small sentence model run with onnxruntime, searched with sqlite-vec."""
import hashlib
import io
import re
import tarfile
import urllib.request

import numpy as np

from . import config

URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
WANT = ("model.onnx", "tokenizer.json")


class Embedder:
    def __init__(self):
        self._s = None

    def ready(self):
        return all((config.MODEL_DIR / f).exists() for f in WANT)

    def download(self):
        if self.ready():
            return
        with urllib.request.urlopen(URL, timeout=120) as r:
            blob = r.read()
        if hashlib.sha256(blob).hexdigest() != SHA256:
            raise RuntimeError("The memory model download is corrupt. Run it again.")
        config.MODEL_DIR.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
            for m in t.getmembers():
                name = m.name.rsplit("/", 1)[-1]
                if m.isfile() and name in WANT:
                    (config.MODEL_DIR / name).write_bytes(t.extractfile(m).read())

    def _load(self):
        import onnxruntime as ort
        from tokenizers import Padding, Tokenizer, Truncation
        self.download()
        spec = Tokenizer.from_file(str(config.MODEL_DIR / "tokenizer.json"))
        spec.truncation = Truncation(max_length=256)
        spec.padding = Padding()  # to the longest text in each batch
        self._t = spec.compile()  # tokenizers 1.x: edits to the spec stop counting from here
        self._s = ort.InferenceSession(str(config.MODEL_DIR / "model.onnx"), providers=["CPUExecutionProvider"])

    def __call__(self, texts):
        if self._s is None:
            self._load()
        out = []
        for i in range(0, len(texts), 32):
            enc = self._t.encode_batch(list(texts[i:i + 32]))
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            h = self._s.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
            m = mask[..., None].astype(np.float32)
            v = (h * m).sum(1) / np.clip(m.sum(1), 1e-9, None)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.concatenate(out).astype(np.float32) if out else np.zeros((0, 384), np.float32)


embed = Embedder()


def index(world, texts):
    """Make sure each text can be searched for."""
    keys = {world.val("SELECT textkey(?)", t): t for t in texts if t}
    new = [(k, t) for k, t in keys.items() if not world.val("SELECT 1 FROM idx.vectors WHERE k=?", k)]
    if new:
        for (k, _), v in zip(new, embed([t for _, t in new])):
            world.x("INSERT OR IGNORE INTO idx.vectors VALUES(?,?)", k, v.tobytes())


def remember(world, npc_id, text, kind, minute=None):
    world.x("INSERT INTO memories(npc_id,minute,kind,text) VALUES(?,?,?,?)", npc_id, world.minute if minute is None else minute, kind, text)
    index(world, [text])


def _nearest(world, sql, args, q, k):
    """Rows of `sql` (which must select a `source` column, the text that was indexed) ordered by cosine distance to q."""
    index(world, [r["source"] for r in world.all(f"SELECT DISTINCT source FROM ({sql}) WHERE textkey(source) NOT IN (SELECT k FROM idx.vectors)", *args)])
    joined = f"SELECT s.*, v.embedding FROM ({sql}) s JOIN idx.vectors v ON v.k=textkey(s.source)"
    if world.has_vec:
        return world.all(f"SELECT text, minute, kind, vec_distance_cosine(embedding, ?) AS dist FROM ({joined}) ORDER BY dist LIMIT {int(k)}", q.tobytes(), *args)
    rows = world.all(joined, *args)
    for r in rows:
        r["dist"] = 1 - float(np.dot(np.frombuffer(r["embedding"], np.float32), q))
    return sorted(rows, key=lambda r: r["dist"])[:k]


_stop = set("the a an and or but of to in on at is it its was were be been i you he she they we my your his her their our me him them this that what who how why when with for from not no do did does have has had as so if about".split())


def words(s):
    return {w for w in re.findall(r"[a-z']{3,}", s.lower())} - _stop


def recall(world, npc_id, query, before_line, k=6):
    """Hybrid recall over one villager's own memories, plus things they heard too long ago to be in their open transcript."""
    if not query.strip():
        return []
    q, qw = embed([query])[0], words(query)
    rows = _nearest(world, "SELECT text, minute, kind, text AS source FROM memories WHERE npc_id=?", (npc_id,), q, 24)
    if before_line:
        rows += _nearest(world, "SELECT l.speaker||': '||COALESCE(w.version,l.text) AS text, l.minute, 'scene' AS kind, l.text AS source "
                         "FROM lines l JOIN witness w ON w.line_id=l.id WHERE w.npc_id=? AND l.id<? AND l.kind IN ('speech','voice','act')", (npc_id, before_line), q, 24)
    for r in rows:
        r["score"] = (1 - r["dist"]) + .12 * min(3, len(qw & words(r["text"])))
    rows = [r for r in sorted(rows, key=lambda r: -r["score"]) if r["score"] > .22]
    return rows[:k]
