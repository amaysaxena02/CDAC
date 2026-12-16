from typing import Literal
from pydantic import BaseModel, Field

class SuggestRequest(BaseModel):
    text: str = Field(default="", max_length=4000)
    k: int = Field(default=5, ge=1, le=5)
    model: Literal["Trie", "Bigram", "Trigram", "LSTM", "Hybrid"] = "Hybrid"

class SuggestResponse(BaseModel):
    suggestions: list[str]
    mode: Literal["prefix_completion", "next_word"]
    model: str
    latency_ms: float
