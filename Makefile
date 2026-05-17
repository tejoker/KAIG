.PHONY: test validate atlas-smoke atlas-http-smoke atlas-demo atlas-serve frontend-build frontend-dev dev novelty release-check stats demo demo-data hf-data hf-preview hf-upload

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

release-check:
	python scripts/validate.py
	python scripts/validate_arxiv.py
	python scripts/validate_packets.py
	python scripts/validate_claims.py
	python -m pytest tests/ -q
	npm run build --prefix frontend

stats:
	@python -c "import json; d=json.load(open('seed/seed.json')); m=d.get('models',[]); c=[x for x in m if not x.get('alias_of')]; a=[x for x in m if x.get('alias_of')]; cl=sum(len(x.get('claims',[])) for x in m); print(f'models_total: {len(m)}'); print(f'models_claimed: {len(c)}'); print(f'models_aliased: {len(a)}'); print(f'claims: {cl}'); print(f'components: {len(d.get(\"components\",[]))}'); print(f'papers: {len(d.get(\"papers\",[]))}')"

demo-data:
	python scripts/build_demo_data.py

demo:
	@echo "Open http://127.0.0.1:8000/ in your browser (or open demo/index.html directly)."
	@python -m http.server 8000 --directory demo

hf-data:
	.venv/bin/python scripts/build_hf_dataset.py

hf-preview: hf-data
	.venv/bin/python hf/load_kaig.py --local

hf-upload:
	@if [ -z "$$HF_OWNER" ]; then echo "set HF_OWNER, e.g. HF_OWNER=tejoker make hf-upload" >&2; exit 1; fi
	bash hf/upload.sh
