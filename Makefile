IMAGE := yubi-bond-engine

.PHONY: run test local
run:            ## build container, run tests + end-to-end pipeline (<3 min)
	docker build -t $(IMAGE) .
	docker run --rm $(IMAGE)
test:
	PYTHONPATH=src python -m pytest -q
local:          ## same without Docker
	PYTHONPATH=src python -m pytest -q && PYTHONPATH=src python -m bondengine run
