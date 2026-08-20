.PHONY: test demo install

install:
	python3 -m pip install -e packages/cli

test:
	PYTHONPATH=packages/cli python3 -m unittest discover -s packages/cli/tests -v

demo:
	PYTHONPATH=packages/cli python3 -m millionready scan examples/fragile_shop --fail-on none
