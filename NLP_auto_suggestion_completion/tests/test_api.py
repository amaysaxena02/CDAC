from fastapi.testclient import TestClient
from backend.main import app

def test_api():
    # Integration test: requires saved artifacts from notebooks 01–06.
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        for mode in ["Trie", "Bigram", "Trigram", "LSTM", "Hybrid"]:
            r = client.post("/suggest", json={"text":"I am go", "model":mode,"k":3})
            assert r.status_code == 200, r.text
            data = r.json()
            assert data["mode"] == "prefix_completion"
            assert len(data["suggestions"]) <= 3
            assert all(w.startswith("go") for w in data["suggestions"])
        assert client.post("/suggest",json={"text":"I am ","k":6}).status_code == 422
        assert client.post("/suggest",json={"text":"I am "}).json()["mode"] == "next_word"
