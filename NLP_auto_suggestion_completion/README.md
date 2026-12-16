# NLP Auto Suggestion and Completion

A word suggestion and autocomplete demo built with several NLP models. The
project provides a FastAPI backend and a Streamlit frontend. It can complete a
partially typed word or suggest the next word, and includes a dashboard for
comparing saved model evaluation results.

## Preview

![Smart Search autocomplete interface](assets/smart-search-preview.png)

## Features

- Prefix completion and next-word suggestions.
- Trie, Bigram, Trigram, LSTM, and Hybrid model options.
- FastAPI endpoints for health checks and suggestions.
- Streamlit interface with a search page and model-performance dashboard.
- Jupyter notebooks covering data preparation, model training, and evaluation.

## Requirements

- Python installed and available as `python` in your terminal.
- The project dependencies from `requirements.txt`.
- The saved model and vocabulary artifacts in `models/` and `data/processed/`.
  These are used by the backend when it starts.

## Setup (Windows PowerShell)

Open a terminal in the project root (the folder containing `requirements.txt`)
and create a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell does not allow activation scripts, use a Command Prompt terminal
and activate the environment with:

```bat
.venv\Scripts\activate.bat
```

## Run the application

Run the backend and frontend in **two separate terminals**. In both terminals,
change to the project root and activate `.venv` first.

### Terminal 1: start the backend

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Wait until Uvicorn reports that the application has started. The API is then
available at `http://127.0.0.1:8000`.

### Terminal 2: start the frontend

Keep the backend running, open a **new terminal**, activate `.venv`, and run:

```powershell
streamlit run .\frontend\app.py
```

Streamlit prints the local URL for the interface (usually
`http://localhost:8501`). Open it in a browser. The frontend uses
`http://127.0.0.1:8000` as its default API URL.

To use a different backend URL, set `SMARTTYPE_API_URL` before starting
Streamlit:

```powershell
$env:SMARTTYPE_API_URL = "http://127.0.0.1:8000"
streamlit run .\frontend\app.py
```

Stop either service with `Ctrl+C` in its terminal.

## API

- `GET /health` — returns the backend readiness status.
- `POST /suggest` — generates suggestions.
- `GET /docs` — interactive Swagger API documentation.

Example request body for `POST /suggest`:

```json
{
  "text": "I am go",
  "k": 3,
  "model": "Hybrid"
}
```

`model` can be `Trie`, `Bigram`, `Trigram`, `LSTM`, or `Hybrid`. `k` must be
between 1 and 5. The response includes the suggestions, whether the request
was treated as `prefix_completion` or `next_word`, the selected model, and
inference latency.

## Project structure

```text
backend/       FastAPI app, request/response schemas
frontend/      Streamlit app and embedded search interface
src/           Suggestion engine and model inference logic
models/        Saved Trie, n-gram, and LSTM model artifacts and configuration
data/          Source corpora, processed data, vocabulary, and dataset splits
notebooks/     Data preparation, model development, and evaluation workflow
reports/       Saved evaluation metrics and experiment results
tests/         Backend API integration tests
requirements.txt
```

The backend loads the saved models and vocabulary during startup. If these
artifacts are missing, run the notebooks in order:

1. `01_data_preparation.ipynb`
2. `02_trie_implementation.ipynb`
3. `03_ngram_model.ipynb`
4. `04_lstm_training.ipynb`
5. `05_model_evaluation.ipynb`
6. `06_hybrid_engine.ipynb`

The notebooks may take significantly longer to run than the app, especially
the LSTM training notebook.

## Run tests

With the virtual environment activated from the project root:

```powershell
python -m pytest
```

The API integration test starts the backend and loads the saved model
artifacts, so those artifacts must be available.

## Troubleshooting

- **The frontend cannot reach the API:** Start the backend first and check
  that `http://127.0.0.1:8000/health` is reachable. If using another API
  address, set `SMARTTYPE_API_URL` before launching Streamlit.
- **The backend cannot find a model or vocabulary file:** Run the notebooks
  that generate the missing artifact and start the backend again.
- **A command is not found:** Activate the project's `.venv` in that terminal
  and confirm that dependency installation completed.