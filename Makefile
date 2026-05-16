.PHONY: test validate atlas-smoke atlas-http-smoke atlas-demo atlas-serve frontend-build frontend-dev dev novelty

test:
	python -m unittest discover -s tests

validate:
	python scripts/validate.py
	python scripts/validate_arxiv.py
	python scripts/validate_packets.py
	python scripts/validate_claims.py

atlas-smoke:
	python scripts/atlas.py core --format json > /tmp/atlas-core.json
	python scripts/atlas.py component rope --format json > /tmp/atlas-rope.json
	python scripts/atlas.py compare --base LLaMA-2 --target LLaMA-3 --format json > /tmp/atlas-compare.json
	python scripts/atlas.py evidence --model LLaMA-3 --component rope --format json > /tmp/atlas-evidence.json
	python scripts/atlas.py sources --packet deepseek-coder-v2 --format json > /tmp/atlas-sources.json
	python scripts/atlas.py curation-prompt --packet deepseek-coder-v2 --format json > /tmp/atlas-curation-prompt.json

atlas-http-smoke:
	python scripts/atlas_http_smoke.py

atlas-demo:
	python scripts/atlas.py demo

atlas-serve:
	python scripts/atlas.py serve --host 127.0.0.1 --port 8765

frontend-build:
	npm run build --prefix frontend

frontend-dev:
	npm run dev --prefix frontend

dev:
	python scripts/dev.py

novelty:
	.venv/bin/python scripts/novelty.py --format markdown > NOVELTY.md
