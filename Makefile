.PHONY: test demo install

install:
	python3 -m pip install -e packages/cli

test:
	PYTHONPATH=packages/cli python3 -m unittest discover -s packages/cli/tests -v
	PYTHONPATH=packages/cli:packages/changeproof python3 -m unittest discover -s packages/changeproof/tests -v

demo:
	PYTHONPATH=packages/cli python3 -m millionready scan examples/fragile_shop --fail-on none
	PYTHONPATH=packages/cli:packages/changeproof python3 -m millionready_changeproof compare examples/checkout-change/base examples/checkout-change/head --contract examples/checkout-change/changeproof.json --output-dir .changeproof || test $$? -eq 1
