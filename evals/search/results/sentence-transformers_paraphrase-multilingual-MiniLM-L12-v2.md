# Search evaluation — sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

2026-12-17 · 42 queries · top 10 · catalog seeded with scripts/seed_catalog.py

## Overall

| Mode | Hit@1 | Recall@5 | Recall@10 | MRR | ms/query |
|---|---|---|---|---|---|
| hybrid | 0.48 | 0.80 | 0.92 | 0.61 | 13 |
| semantic | 0.48 | 0.77 | 0.92 | 0.61 | 11 |
| keyword | 0.14 | 0.24 | 0.24 | 0.18 | 2 |

## By kind of query

| Mode | Kind | Hit@1 | Recall@5 | Recall@10 | MRR |
|---|---|---|---|---|---|
| hybrid | description | 0.41 | 0.66 | 0.89 | 0.55 |
| semantic | description | 0.41 | 0.66 | 0.89 | 0.55 |
| keyword | description | 0.00 | 0.00 | 0.00 | 0.00 |
| hybrid | name | 0.70 | 1.00 | 1.00 | 0.80 |
| semantic | name | 0.70 | 0.90 | 1.00 | 0.79 |
| keyword | name | 0.60 | 1.00 | 1.00 | 0.77 |
| hybrid | spanish | 0.40 | 0.90 | 0.90 | 0.55 |
| semantic | spanish | 0.40 | 0.90 | 0.90 | 0.55 |
| keyword | spanish | 0.00 | 0.00 | 0.00 | 0.00 |

## Hybrid misses (expected title not in the top 10)

- [description] "cowboy outlaw gang in the dying wild west" → got The Good, the Bad and the Ugly, Dutton Ranch, The Wolf Among Us
- [description] "open world adventure where a hero wakes up to save hyrule" → got Journey, Shadow of the Colossus, Horizon Zero Dawn
- [spanish] "niños de un pueblo enfrentan monstruos de otra dimensión" → got Wolf Children, Other Mommy, DARLING in the FRANXX
