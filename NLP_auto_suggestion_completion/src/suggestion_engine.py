"""Inference-only engine, using Notebook 06 artifacts. Load only trusted local pickles."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import json, pickle, re, time
import numpy as np
from tensorflow import keras

SPECIAL = {"<pad>", "<unk>", "<bos>", "<eos>", "<num>"}

def load_engine(root=None):
    ROOT = Path(root) if root else Path(__file__).resolve().parents[1]
    MODELS = ROOT / "models"
    with (MODELS / "trie.pkl").open("rb") as f: trie = pickle.load(f)
    with (MODELS / "ngram_model.pkl").open("rb") as f: ng = pickle.load(f)
    config = json.loads((MODELS / "lstm_config.json").read_text(encoding="utf-8"))
    vocab = json.loads((ROOT / config["vocabulary_path"]).read_text(encoding="utf-8"))
    model = keras.models.load_model(MODELS / "lstm_model.keras", compile=False)
    CONTEXT = config["context_length"]
    assert model.input_shape[-1] == CONTEXT and model.output_shape[-1] == len(vocab)
    words = np.array([w for w, i in sorted(vocab.items(), key=lambda x:x[1])])
    allowed = np.array([w not in SPECIAL for w in words])

    hybrid_config = json.loads((MODELS / "hybrid_config.json").read_text(encoding="utf-8"))
    K = hybrid_config["max_suggestions"]
    selected = hybrid_config["weights"]
    def trie_predict(context, prefix):
        node = trie["root"]
        for ch in prefix:
            node = node["children"].get(ch)
            if node is None: return []
        return [w for w, _ in node["top"][:K]]

    @lru_cache(maxsize=4096)
    def unigram_candidates(prefix):
        return tuple(sorted(((w,c) for w,c in ng["unigrams"].items() if w not in SPECIAL and w.startswith(prefix)), key=lambda x:(-x[1],x[0]))[:50])

    @lru_cache(maxsize=8192)
    def ngram_predict(context, prefix, order):
        h = (["<bos>"]*2 + list(context))[-2:]
        levels = []
        if order == 3: levels.append(ng["trigrams"].get(tuple(h), {}))
        levels.append(ng["bigrams"].get(h[-1], {}))
        result = []
        for candidates in [sorted(((w,c) for w,c in counts.items() if w not in SPECIAL and w.startswith(prefix)), key=lambda x:(-x[1],x[0])) for counts in levels] + [unigram_candidates(prefix)]:
            for w, _ in candidates:
                if w not in result: result.append(w)
                if len(result) == K: return tuple(result)
        return tuple(result)

    def encode(context):
        ids = ([vocab["<bos>"]] + [vocab.get(w,vocab["<unk>"]) for w in context])[-CONTEXT:]
        return [vocab["<pad>"]]*(CONTEXT-len(ids))+ids

    @lru_cache(maxsize=4096)
    def eligible(prefix):
        return np.flatnonzero(allowed & np.char.startswith(words.astype(str), prefix))

    def rank_logits(logits, prefix):
        ids = eligible(prefix)
        order = np.lexsort((ids, -logits[ids]))[:K]
        return words[ids[order]].tolist()

    def lstm_predict(context, prefix):
        logits = model(np.asarray([encode(context)], dtype=np.int32), training=False).numpy()[0]
        return rank_logits(logits, prefix)

    predictors = {"Trie":trie_predict, "Bigram":lambda c,p:ngram_predict(c[-2:],p,2), "Trigram":lambda c,p:ngram_predict(c[-2:],p,3), "LSTM":lstm_predict}

    NAMES = list(predictors)
    RRF_CONSTANT = hybrid_config["rrf_constant"]

    def fuse(lists, weights, k=5):
        scores = defaultdict(float)
        for name, candidates in lists.items():
            for rank, word in enumerate(dict.fromkeys(candidates), 1):
                if word not in SPECIAL and weights[name] > 0:
                    scores[word] += weights[name] / (RRF_CONSTANT + rank)
        return sorted(scores, key=lambda w: (-scores[w], w))[:k]

    def parse_input(text):
        text = text.lower().replace('’', "'")
        segment = re.split(r'[.!?;:\n]', text)[-1]
        tokens = re.findall(r"[a-z]+(?:'[a-z]+)*|\d+(?:[.,]\d+)*", segment)
        prefix = ''
        if tokens and re.search(r"[a-z]$", segment):
            prefix = tokens.pop()
        context = tuple('<num>' if t[0].isdigit() else t for t in tokens)
        return context[-CONTEXT:], prefix


    def suggest(text, k=5, mode="Hybrid"):
        start = time.perf_counter_ns()
        context, prefix = parse_input(text)
        task = 'prefix_completion' if prefix else 'next_word'
        weights = selected[task] if mode == 'Hybrid' else {n: int(n == mode) for n in predictors}
        lists = {name: fn(context,prefix) for name,fn in predictors.items() if weights[name]>0}
        return {'suggestions': fuse(lists,weights,min(k,K)), 'mode':task, 'model':mode, 'latency_ms':(time.perf_counter_ns()-start)/1e6}
    return suggest
