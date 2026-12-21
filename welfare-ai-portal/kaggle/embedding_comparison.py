# Embedding model comparison for the Welfare AI retrieval step (roadmap phase 8). Runs on Kaggle, NOT on the laptop.
#
# What it does: embeds the 355 chunks of the verified official documents and the 52 gold questions (9 in Telugu) with several
# multilingual embedding models and scores plain dense retrieval with the SAME definitions as backend/app/rag/evaluate.py:
#   Recall@5     share of questions with a chunk in the top 5 from the right document that contains the expected fact
#   Precision@5  average share of the top 5 chunks that come from a relevant document
#   MRR          mean 1/rank of the first evidence-relevant chunk
# No model is trained - this is inference only.
#
# How to run (about 10 minutes on a free GPU):
#   1. kaggle.com -> Datasets -> New Dataset -> upload chunks.json and gold.json (this folder). Name it "welfare-ai-eval".
#   2. New Notebook -> Add data -> your dataset. Settings: Accelerator = GPU T4, Internet = On.
#   3. Paste this file into a cell and run it. Copy the printed table into data/eval/EMBEDDINGS.md.
#
# %%
import json
import subprocess
import sys
import time
from pathlib import Path

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "sentence-transformers>=3.0"], check=False)

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

DATA = next(Path("/kaggle/input").rglob("chunks.json")).parent if Path("/kaggle/input").exists() else Path(".")
chunks = json.loads((DATA / "chunks.json").read_text(encoding="utf-8"))
gold = json.loads((DATA / "gold.json").read_text(encoding="utf-8"))
K = 5
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"{len(chunks)} chunks, {len(gold)} questions, device={device}")

# name, query prefix, passage prefix  (the e5 family needs these prefixes; bge-m3 and MiniLM do not)
MODELS = [
    ("intfloat/multilingual-e5-small", "query: ", "passage: "),  # what the portal uses today (baseline)
    ("intfloat/multilingual-e5-base", "query: ", "passage: "),
    ("intfloat/multilingual-e5-large", "query: ", "passage: "),
    ("BAAI/bge-m3", "", ""),
    ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "", ""),
]


def doc_ok(hit: dict, expect: list[dict]) -> bool:
    return any(e["doc"].lower() in hit["title"].lower() for e in expect)


def evidence_ok(hit: dict, expect: list[dict]) -> bool:
    return any(e["doc"].lower() in hit["title"].lower() and (not e["contains"] or any(s.lower() in hit["text"].lower() for s in e["contains"]))
               for e in expect)


def score(sim: np.ndarray) -> dict:
    ranks, doc_share, by_lang = [], [], {}
    for qi, q in enumerate(gold):
        top = np.argsort(-sim[qi])[:K]
        hits = [chunks[i] for i in top]
        first = next((r for r, h in enumerate(hits, 1) if evidence_ok(h, q["expect"])), None)
        ranks.append(first)
        doc_share.append(sum(doc_ok(h, q["expect"]) for h in hits) / K)
        by_lang.setdefault(q["language"], []).append(first is not None)
    n = len(gold)
    return {"recall": sum(r is not None for r in ranks) / n, "precision": sum(doc_share) / n,
            "mrr": sum(1 / r for r in ranks if r) / n, "te_recall": float(np.mean(by_lang.get("te", [0]))),
            "en_recall": float(np.mean(by_lang.get("en", [0])))}


rows = []
for name, qp, pp in MODELS:
    try:
        t0 = time.time()
        model = SentenceTransformer(name, device=device)
        model.max_seq_length = min(model.max_seq_length or 512, 512)
        # the same text the portal embeds: "title | section" then the passage (backend/app/rag/chunker.py embedding_text)
        texts = [pp + (c["title"] + " | " + c["section"] if c.get("section") else c["title"]) + chr(10) + c["text"] for c in chunks]
        pe = model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
        qe = model.encode([qp + q["query"] for q in gold], batch_size=32, normalize_embeddings=True, show_progress_bar=False)
        s = score(qe @ pe.T)
        s.update(model=name, dim=int(pe.shape[1]), seconds=round(time.time() - t0, 1))
        rows.append(s)
        print(f"{name:62} R@5 {s['recall']:.3f}  P@5 {s['precision']:.3f}  MRR {s['mrr']:.3f}  te {s['te_recall']:.3f}  dim {s['dim']}  {s['seconds']}s")
        del model
        torch.cuda.empty_cache()
    except Exception as exc:  # a model that fails to load must not stop the comparison
        print(f"{name}: FAILED {type(exc).__name__}: {exc}")

# %%
print("\n| Model | Dim | Recall@5 | Precision@5 | MRR | Recall@5 English | Recall@5 Telugu |")
print("|---|---|---|---|---|---|---|")
for r in sorted(rows, key=lambda r: -r["recall"]):
    print(f"| {r['model']} | {r['dim']} | {r['recall']:.3f} | {r['precision']:.3f} | {r['mrr']:.3f} | {r['en_recall']:.3f} | {r['te_recall']:.3f} |")
print("\nNote: dense-only scores. The portal also fuses a keyword search, so its own Recall@5 (0.885) is not directly comparable.")
