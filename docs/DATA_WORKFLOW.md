# Data Workflow

`seed/seed.json` remains the release artifact and source of truth today. As the dataset grows, prefer moving toward generated seed output from smaller reviewed files.

Recommended migration path:

1. Keep `seed/seed.json` stable for current queries and tests.
2. Add smaller source files under a future `data/` directory, grouped by review boundary:
   - `data/papers/*.json`
   - `data/components/*.json`
   - `data/models/*.json`
3. Add a build script that merges those files into `seed/seed.json` with deterministic sorting and formatting.
4. Keep `python scripts/validate.py` as the gate for both generated output and hand-edited emergency fixes.
5. Review PRs against the smaller source files; treat generated `seed/seed.json` diffs as verification artifacts.

Until that migration is complete, all manual edits should still go directly through `seed/seed.json` and pass:

```bash
python scripts/validate.py
python scripts/validate_arxiv.py
python -m unittest discover -s tests
```
