PYTHON ?= python3
PY ?= .venv/bin/python
.PHONY: setup demo test smoke ubsan sanitize ablation
setup:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -r requirements.txt

demo:
	$(PY) -m experiments.feedback
	$(PY) -m safebingen generate examples/udp.binspec -o build/demo

test:
	$(PY) -m unittest discover -v
	$(PY) -m experiments.smoke

smoke:
	$(PY) -m experiments.smoke --generated

ubsan:
	$(PY) -m experiments.smoke --ubsan --generated

sanitize:
	$(PY) -m experiments.smoke --sanitize --generated

ablation:
	$(PY) -m experiments.ablation
