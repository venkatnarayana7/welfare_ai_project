# Embedding model comparison (roadmap phase 8)

**Status: run on Kaggle (results below).** Nothing is trained or compared on the laptop (project rule). The laptop only ran one sanity check
of the scoring script with the model already in use.

## How to run (about 10 minutes, free GPU)

1. `cd backend && python -m app.rag.export_kaggle` writes `kaggle/chunks.json` (355 chunks of the 18 verified documents) and `kaggle/gold.json` (52 questions, 9 Telugu). Already done once; re-run after the documents change.
2. Kaggle -> New Dataset -> upload those two files as "welfare-ai-eval". New Notebook -> add the dataset, GPU T4, Internet on.
3. Import `kaggle/welfare-ai-embedding-comparison.ipynb` (same code as `embedding_comparison.py`), add the dataset, Run All. It prints a table; paste the table below.

The script uses the same text that the portal embeds (`title | section` + passage), the e5 `query:` / `passage:` prefixes where the model needs them,
and the same Recall@5 / Precision@5 / MRR definitions as `backend/app/rag/evaluate.py`.

## Models compared

| Model | Why |
|---|---|
| `intfloat/multilingual-e5-small` | in use today (384-d, fast on CPU) |
| `intfloat/multilingual-e5-base` | next size up, same family |
| `intfloat/multilingual-e5-large` | largest of the family |
| `BAAI/bge-m3` | strong multilingual retriever, 1024-d |
| `paraphrase-multilingual-MiniLM-L12-v2` | small paraphrase model, a deliberately weaker reference |

## Baseline measured locally (dense search only, no keyword fusion)

| Model | Dim | Recall@5 | Precision@5 | MRR | Recall@5 English | Recall@5 Telugu |
|---|---|---|---|---|---|---|
| intfloat/multilingual-e5-small | 384 | 0.865 | 0.815 | 0.645 | 0.860 | 0.889 |

The portal's own hybrid search (dense + keyword) scores Recall@5 0.885 / Precision@5 0.796 (`RESULTS.md`).

## Kaggle results (run on Kaggle, GPU, 22 Nov 2026; 355 chunks, 52 questions, 43 English + 9 Telugu)

| Model | Dim | Recall@5 | Precision@5 | MRR | Recall@5 English | Recall@5 Telugu |
|---|---|---|---|---|---|---|
| intfloat/multilingual-e5-large | 1024 | 0.923 | 0.881 | 0.763 | 0.907 | 1.000 |
| BAAI/bge-m3 | 1024 | 0.923 | 0.831 | 0.780 | 0.907 | 1.000 |
| intfloat/multilingual-e5-small (in use) | 384 | 0.865 | 0.815 | 0.645 | 0.860 | 0.889 |
| intfloat/multilingual-e5-base | 768 | 0.865 | 0.842 | 0.678 | 0.837 | 1.000 |
| sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 384 | 0.692 | 0.619 | 0.505 | 0.767 | 0.333 |

Dense-only scores; the portal also fuses a keyword search, so its own Recall@5 (0.885) is not directly comparable. The e5-small row matches the
baseline measured locally, so the Kaggle run and the portal's scoring agree.

### What the numbers say

- **e5-large and bge-m3 are best at 0.923**, 3 questions better than e5-small (0.865). e5-large also has the best Precision@5 (0.881 vs 0.815);
  bge-m3 has the best MRR (0.780 vs 0.645), meaning it ranks the right passage higher.
- **e5-base gives no recall gain over e5-small** (both 0.865), so it is not worth the extra size.
- **MiniLM is clearly worse**, especially in Telugu (0.333), as expected for a deliberately weak reference.
- Telugu: three models reach 9/9, e5-small 8/9. That is one question, too small to rank models on.
- The gain of the two large models is about 3 questions out of 52. That is at the edge of the noise of a set this size (see below), so it is a
  hint, not proof.

### Decision

**Keep `multilingual-e5-small` for the current deployment.** Reasons: the portal's hybrid search already reaches 0.885 with it, it runs on a
plain CPU server in about a fifth of the memory of the 1024-d models, and switching requires a database migration and re-calibrating the
similarity thresholds. **If the server has the memory (roughly 2-3 GB extra) and a retrieval gain matters more than speed, `multilingual-e5-large` is the
upgrade to try**, because it improves recall, precision and Telugu together; bge-m3 is the alternative if ranking order (MRR) matters most.
Before switching, measure the hybrid search with the new model (`python -m app.rag.cli eval`) and the answers (`python -m app.llm.cli eval`);
the dense-only table above does not prove the hybrid result will improve by the same amount.

## How to read the result and what to change

- Switching the model changes the vector size (`EMBEDDING_DIM`, a database migration) and **the similarity thresholds** in `app/config.py`
  (`retrieval_min_similarity_en/te`), which were calibrated for e5-small. Re-run `python -m app.rag.cli eval` and `python -m app.llm.cli eval` after any switch.
- Only switch if the gain in Recall@5 is clearly larger than the noise of a 52-question set (about 3-4 points) and the larger model still fits the server's memory.
