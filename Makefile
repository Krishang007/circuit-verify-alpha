.PHONY: verify bench
verify:
	circuit-verify run
bench:
	python -m pytest -q
