CASO := 04_Aguas_Andinas_alumnos
PYTHON ?= $(if $(wildcard $(CASO)/.venv/bin/python),$(CASO)/.venv/bin/python,python3.12)
PY := .venv/bin/python
APP ?= E3/dashboard.py
CASO_ABS := $(abspath $(CASO))
CACHE_ENV := MPLCONFIGDIR="$(CASO_ABS)/.cache/matplotlib" IPYTHONDIR="$(CASO_ABS)/.ipython" JUPYTER_CONFIG_DIR="$(CASO_ABS)/.jupyter" JUPYTER_DATA_DIR="$(CASO_ABS)/.jupyter/data" JUPYTER_RUNTIME_DIR="$(CASO_ABS)/.jupyter/runtime"

.PHONY: preparar verificar notebook dashboard exportar

preparar:
	$(PYTHON) $(CASO)/scripts/preparar_entorno.py

verificar:
	cd $(CASO) && $(CACHE_ENV) $(PY) scripts/verificar_entorno.py

notebook:
	cd $(CASO) && $(CACHE_ENV) $(PY) -m jupyterlab 00_inicio.ipynb --ip=127.0.0.1

dashboard:
	cd $(CASO) && test -f "$(APP)" || { echo "Indica un dashboard existente: make dashboard APP=E3/dashboard.py"; exit 1; }
	cd $(CASO) && $(CACHE_ENV) $(PY) -m streamlit run "$(APP)"

exportar:
	cd $(CASO) && $(CACHE_ENV) $(PY) -m nbconvert --to html 00_inicio.ipynb --output-dir salidas/notebooks
