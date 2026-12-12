PY = python3

.PHONY: all run test samples clean

all:
	$(PY) -m compileall -q src tests

run:
	$(PY) src/main.py

test:
	$(PY) -m unittest discover -s tests -v

samples:
	for f in samples/input/*.json; do $(PY) src/cli.py $$f samples/output/$$(basename $$f) || exit 1; done

clean:
	find . -name __pycache__ -exec rm -rf {} +
