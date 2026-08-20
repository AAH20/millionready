.PHONY: test demo install

install:
	python3 -m pip install -e packages/cli

test:
	PYTHONPATH=packages/cli python3 -m unittest discover -s packages/cli/tests -v
	PYTHONPATH=packages/cli:packages/changeproof python3 -m unittest discover -s packages/changeproof/tests -v
	PYTHONPATH=packages/invariant-compiler python3 -m unittest discover -s packages/invariant-compiler/tests -v

demo:
	PYTHONPATH=packages/cli python3 -m millionready scan examples/fragile_shop --fail-on none
	PYTHONPATH=packages/cli:packages/changeproof python3 -m millionready_changeproof compare examples/checkout-change/base examples/checkout-change/head --contract examples/checkout-change/changeproof.json --output-dir .changeproof || test $$? -eq 1

.PHONY: invariant-demo
invariant-demo:
	python3 examples/invariant-compiler/generate_traces.py --output-dir .invariant-demo
	PYTHONPATH=packages/invariant-compiler python3 -m millionready_invariant_compiler learn .invariant-demo/healthy.json --correlation business.operation.id --minimum-support 1.0 --output .invariant-demo/constitution.proposed.json
	PYTHONPATH=packages/invariant-compiler python3 -m millionready_invariant_compiler accept .invariant-demo/constitution.proposed.json --all --output .invariant-demo/constitution.accepted.json
	PYTHONPATH=packages/invariant-compiler python3 -m millionready_invariant_compiler verify --constitution .invariant-demo/constitution.accepted.json --traces .invariant-demo/healthy.json --output .invariant-demo/healthy-verification.json
	PYTHONPATH=packages/invariant-compiler python3 -m millionready_invariant_compiler verify --constitution .invariant-demo/constitution.accepted.json --traces .invariant-demo/regressed.json --output .invariant-demo/regressed-verification.json --markdown .invariant-demo/regressed-verification.md || test $$? -eq 1
	PYTHONPATH=packages/invariant-compiler python3 -m millionready_invariant_compiler compile .invariant-demo/constitution.accepted.json --constitution-path constitution.accepted.json --traces-path candidate-traces.json --output .invariant-demo/changeproof.json
	mkdir -p .invariant-demo/base .invariant-demo/head
	cp .invariant-demo/constitution.accepted.json .invariant-demo/base/constitution.accepted.json
	cp .invariant-demo/constitution.accepted.json .invariant-demo/head/constitution.accepted.json
	cp .invariant-demo/healthy.json .invariant-demo/base/candidate-traces.json
	cp .invariant-demo/regressed.json .invariant-demo/head/candidate-traces.json
	PYTHONPATH=$(CURDIR)/packages/cli:$(CURDIR)/packages/changeproof:$(CURDIR)/packages/invariant-compiler python3 -m millionready_changeproof compare .invariant-demo/base .invariant-demo/head --contract .invariant-demo/changeproof.json --output-dir .invariant-demo/changeproof-report || test $$? -eq 1
