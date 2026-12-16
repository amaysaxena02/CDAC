from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from backend.schemas import SuggestRequest, SuggestResponse

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load once per server process, not on each request.
    from src.suggestion_engine import load_engine
    app.state.suggest = load_engine()
    yield

app = FastAPI(title="SmartType API", version="1.0", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ready"}

@app.post("/suggest", response_model=SuggestResponse)
def suggest(payload: SuggestRequest, request: Request):
    return request.app.state.suggest(payload.text, payload.k, payload.model)

# Allow the sandboxed Streamlit HTML component to call the local API.
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware, allow_origins=["null", "http://localhost:8501", "http://127.0.0.1:8501"], allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
