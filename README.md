# PokéLeague

## Running

```bash
docker compose up
```

Then open http://localhost:8501.

## Development

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/streamlit run app.py
```
