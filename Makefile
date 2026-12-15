.PHONY: build test demo grafico serve assets check clean

build:
	python3 -m compileall -q src bin/ara511

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara511 demo

grafico:
	./bin/ara511 grafico assets/grafico.svg

serve:
	./bin/ara511 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara511 demo > /dev/null
	./bin/ara511 analisar exemplo/carteira.json --referencia 2026-12-15 --janela 60 > /dev/null
	./bin/ara511 grafico /tmp/grafico-511.svg
	diff assets/grafico.svg /tmp/grafico-511.svg

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
