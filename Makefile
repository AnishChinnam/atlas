PYTHON ?= .venv/bin/python
.PHONY: build test serve replay
build:
	cd web && npm ci && NEXT_TELEMETRY_DISABLED=1 npm run build
	$(PYTHON) scripts/build_demo.py

test:
	$(PYTHON) -m unittest discover -s tests
	cd web && npm run check

serve:
	$(PYTHON) workspace.py

replay:
	scripts/build_workspace.sh

.PHONY: local
local:
	docker build -t atlas-local .
	docker run -d --rm --init --name atlas-local -p 127.0.0.1:8770:8770 -v atlas-local-state:/app/.state atlas-local
