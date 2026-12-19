# Entorno de trabajo del caso Aguas Andinas

Trabajar en `Visualizacion_Datos/04_Aguas_Andinas_alumnos/`, la copia que contiene `E1/` y pertenece al repositorio Git. Hay otra carpeta del caso junto al repositorio: conservarla como material original para evitar trabajar sobre dos copias diferentes.

## Herramientas

| Herramienta | Uso |
|---|---|
| Python 3.12 y `.venv` | Entorno aislado, fijado por `.python-version`. |
| pandas y NumPy | Carga, exploración, limpieza y cálculo de indicadores. |
| Matplotlib y Seaborn | Gráficos estáticos y figuras del informe. |
| Plotly | Gráficos interactivos. |
| JupyterLab e ipykernel | Notebooks y kernel del proyecto. |
| nbconvert | Ejecutar notebooks y exportarlos como HTML. |
| Streamlit | Dashboard de E3. |
| openpyxl y PyArrow | Intercambio de tablas Excel y Parquet. |
| python-docx, pypdf y ReportLab | Lectura de enunciados y preparación de documentos y PDF. |
| Git | Compartir código y documentación entre integrantes. |

Este stack permite trabajar localmente con los CSV entregados. Los originales de `datos/` se conservan sin cambios. Las salidas derivadas van en las carpetas de la entrega correspondiente.

## Instalación en otro computador

Instalar Python **3.12**. Desde la carpeta del caso, en macOS o Linux:

```bash
python3.12 scripts/preparar_entorno.py
source .venv/bin/activate
jupyter lab 00_inicio.ipynb
```

En Windows, desde PowerShell:

```powershell
py -3.12 scripts/preparar_entorno.py
.\.venv\Scripts\python.exe -m jupyterlab 00_inicio.ipynb
```

El preparador crea `.venv`, instala `requirements.lock`, revisa dependencias, registra el kernel **dentro del entorno** y comprueba las fuentes y el notebook. No es necesario instalar paquetes globales ni cambiar el Python del sistema. Requiere internet durante la descarga de paquetes.

Si `python3.12` no está en PATH, se puede pasar la ruta completa al ejecutable. En el Mac usado para preparar este proyecto se encontró en:

```bash
"$HOME/.local/share/uv/python/cpython-3.12.14-macos-aarch64-none/bin/python3.12" scripts/preparar_entorno.py
```

Desde la raíz del repositorio también se puede usar `make preparar PYTHON=/ruta/al/python3.12`.

## Uso diario

Desde la raíz `Visualizacion_Datos/`:

```bash
make notebook
make verificar
make exportar
```

Jupyter debe usar el kernel **Aguas Andinas (Python 3.12)**. El notebook principal se ejecuta con la carpeta del caso como directorio de trabajo; los notebooks individuales se crean en `E1/`, según las convenciones del equipo.

Sin Make, desde la carpeta del caso:

```bash
.venv/bin/python -m jupyterlab 00_inicio.ipynb --ip=127.0.0.1
.venv/bin/python scripts/verificar_entorno.py
.venv/bin/python -m nbconvert --to html 00_inicio.ipynb --output-dir salidas/notebooks
```

En Windows, sustituir `.venv/bin/python` por `.venv\Scripts\python.exe`. La exportación HTML utiliza las salidas guardadas; ejecutar y guardar el notebook antes de exportar. El navegador permite imprimir ese HTML como PDF. El informe del diagnóstico se redacta por separado para respetar su extensión.

Cuando se implemente el dashboard:

```bash
make dashboard APP=E3/dashboard.py
```

O desde la carpeta del caso: `.venv/bin/python -m streamlit run E3/dashboard.py`. La configuración de Streamlit lo sirve en `127.0.0.1` y desactiva el envío de estadísticas de uso.

## Dependencias y reproducibilidad

- `requirements.txt` declara dependencias directas y rangos permitidos.
- `requirements.lock` fija versiones directas y transitivas para Python 3.12, con marcadores de plataforma. Es el archivo que instala el preparador.
- `.python-version` indica la versión menor utilizada.
- `.entorno/versiones-probadas.txt` registra `pip freeze` del computador que ejecuta la verificación; `.entorno/sistema.json` registra Python, sistema y arquitectura. Son archivos locales ignorados por Git; adjuntarlos si se solicitan versiones al entregar.
- `.venv`, cachés y exportaciones HTML no se suben a Git.

Para cambiar dependencias de forma intencional, editar `requirements.txt` y regenerar el lock con [uv](https://docs.astral.sh/uv/):

```bash
uv pip compile requirements.txt --universal --python-version 3.12 --output-file requirements.lock --no-header
python3.12 scripts/preparar_entorno.py
```

El lock resuelve marcadores para otros sistemas, pero la validación inicial se hizo en macOS ARM64. Cada integrante debe ejecutar la verificación en su equipo.

El [registro del kernel con prefijo local](https://ipython.readthedocs.io/en/stable/install/kernel_install.html) evita depender de kernels instalados globalmente.

## Qué comprueba la verificación

Importa las herramientas, ejecuta `pip check`, verifica los ocho hashes contra `metadatos.json`, comprueba las filas de los tres lotes y prueba `comun.parse_exploratorio` sin perder registros ni UTC. Prueba escritura y lectura de Excel y Parquet, figuras PNG/HTML y ejecución del notebook principal desde un kernel nuevo. Las copias de prueba se eliminan; el notebook original no se sobrescribe.

Esto verifica el stack y la carga inicial de `00_inicio.ipynb`. El entregable de la E1 es `E1/E1_diagnostico.ipynb`, que integra T5 según el README actualizado de E1; necesita su propia validación. Los notebooks de trabajo T1–T4 se guardan en `E1/`.

## Problemas habituales

- **Aparece Python 3.9:** usar `.venv/bin/python` o el kernel del proyecto. No instalar dependencias con el `pip` del sistema.
- **No aparece el kernel:** ejecutar nuevamente el preparador y abrir Jupyter con el Python de `.venv`.
- **No encuentra `metadatos.json`:** abrir `00_inicio.ipynb` desde la carpeta del caso o usar `make notebook`.
- **Error macOS `No se encontró el archivo` al abrir el navegador:** actualizar el Makefile y reiniciar con `make notebook`; las rutas de caché y runtime deben ser absolutas. Si el servidor ya arrancó, se puede abrir directamente la URL HTTP con token que aparece en la terminal. Jupyter usa un [archivo temporal de redirección](https://jupyter-server.readthedocs.io/en/stable/other/full-config.html#ServerApp.use_redirect_file) para abrir el navegador.
- **Falla un hash:** revisar el original afectado; no actualizar el hash para ocultar una modificación.
- **Ya existe una `.venv` de otra versión:** renombrarla y ejecutar el preparador con Python 3.12.
- **El dashboard no existe:** primero implementar el archivo de E3 y pasar su ruta con `APP=`.
