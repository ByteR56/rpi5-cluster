.PHONY: help sim web agent bench scaling figures test check clean

help:
	@echo "make sim       - веб-дашборд на симуляторе, http://127.0.0.1:8080"
	@echo "make web NODES='10.0.0.1 10.0.0.2' - дашборд на реальных нодах"
	@echo "make agent     - запустить агент метрик локально (:9101)"
	@echo "make bench     - замеры CPU/сети (нужен inventory.env)"
	@echo "make scaling   - масштабирование MPI"
	@echo "make figures   - перерисовать схему и графики"
	@echo "make test      - smoke-тесты"
	@echo "make check     - py_compile + тесты"

sim:
	python monitoring/web.py --sim 4

web:
	python monitoring/web.py --nodes $(NODES)

agent:
	python monitoring/agent.py

bench:
	bash bench/run.sh

scaling:
	bash bench/mpi_scaling.sh

figures:
	python docs/make_figures.py
	python bench/plot.py

test:
	python -m unittest discover -s tests -v

check:
	python -m compileall -q monitoring mpi bench docs tests
	python -m unittest discover -s tests -v

clean:
	rm -rf __pycache__ */__pycache__ bench/results web.log web.err agent.log agent.err
