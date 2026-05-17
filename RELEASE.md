# KAIG Release Process

Internal checklist for cutting a tagged release. Do not run destructive
commands without reading the section first.

## 1. Bump version

Edit `CITATION.cff`:

- Update `version:` to the new semver string (e.g. `0.9.1`, `1.0.0`).
- Update `date-released:` to the planned tag date in `YYYY-MM-DD` form.

The repository ships no other version constant; `CITATION.cff` is the
single source of truth for release metadata.

## 2. Draft release notes

Create `RELEASE_NOTES_v<N>.md` at the repo root using
`RELEASE_NOTES_v0.9.0.md` as a template. One section per major change is
the rule, in this order:

1. Headline (one line, `vN.N.N — short framing`).
2. Highlights (3–7 bullets, prose).
3. Dataset snapshot (counts table derived from `seed/seed.json` —
   regenerate via `make stats`).
4. Schema additions (only if `schema/*.json` changed since last tag).
5. Known limitations / next steps (be honest; do not omit gaps).
6. Reproduction (3 short shell commands).
7. Citation pointer to `CITATION.cff`.

Target length: 60–100 lines. No emojis. No claims that the dataset is
"complete", "AAA", or "production-ready" unless every validator and test
actually backs the wording.

## 3. Pre-tag verification

Run the full check locally before tagging:

```bash
make release-check
```

This runs validators, the test suite, and the frontend build. Any
non-zero exit blocks the release. Re-run after each fix; do not skip.

Spot-check the generated artifacts:

```bash
.venv/bin/python scripts/atlas.py core --format json | head
.venv/bin/python scripts/query.py recurrence
```

## 4. Tag the release

Tag and message format. **Do not run these blindly** — read the message
draft first.

```bash
git tag -a v0.9.0 -m "KAIG v0.9.0 — quote-anchored provenance, 116 models"
git push origin v0.9.0
```

Annotated tags only (`-a`); lightweight tags are not accepted.

## 5. Optional: mint a Zenodo DOI

If the GitHub repository has the GitHub-Zenodo integration enabled
(Zenodo dashboard, "GitHub" tab, repo toggle on), Zenodo automatically
mints a DOI on every published GitHub release. Workflow: push the tag,
draft a GitHub Release pointing at the tag, attach
`RELEASE_NOTES_v<N>.md` as the body, publish. The DOI appears in Zenodo
within a few minutes; paste it back into `CITATION.cff` under a new
`doi:` field for the next bump.

## 6. Post-tag follow-ups

- Add a `doi:` line to `CITATION.cff` once Zenodo returns one.
- Open a new `## YYYY-MM-DD —` section at the top of `CHANGELOG.md` for
  the next development cycle so unreleased work has a destination.
