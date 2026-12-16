import re
import sqlite3
import threading
from collections import Counter, defaultdict
import msvcrt
import re
import nltk
from nltk.corpus import brown

def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


class Trie:
    def __init__(self):
        self.children = {}
        self.is_end = False
        self.freq = 0


class PrefixTrie:
    def __init__(self):
        self.root = Trie()

    def insert(self, phrase: str, freq: int = 1):
        phrase = normalize_text(phrase)
        if not phrase:
            return
        node = self.root
        for ch in phrase:
            if ch not in node.children:
                node.children[ch] = Trie()
            node = node.children[ch]
        node.is_end = True
        node.freq += freq

    def search_prefix(self, prefix: str, limit: int = 10):
        prefix = normalize_text(prefix)
        node = self.root
        for ch in prefix:
            if ch not in node.children:
                return []
            node = node.children[ch]

        results = []
        self._dfs(node, prefix, results)
        results.sort(key=lambda item: item[1], reverse=True)
        return results[:limit]

    def _dfs(self, node: Trie, current: str, results: list):
        if node.is_end:
            results.append((current, node.freq))
        for ch, child in node.children.items():
            self._dfs(child, current + ch, results)


class BigramLanguageModel:
    def __init__(self):
        self.bigram_counts = defaultdict(Counter)
        self.unigram_counts = Counter()
        self.vocab = set()

    def train(self, sentences: list[str]):
        for sentence in sentences:
            tokens = ["<s>"] + normalize_text(sentence).split() + ["</s>"]
            for i in range(len(tokens) - 1):
                w1, w2 = tokens[i], tokens[i + 1]
                self.bigram_counts[w1][w2] += 1
                self.unigram_counts[w1] += 1
                self.vocab.update((w1, w2))

    def predict_next(self, prev_word: str, limit: int = 10):
        words = normalize_text(prev_word).split()
        prev_word = words[-1] if words else ""
        candidates = [
            (word, (count + 1) /
             (self.unigram_counts[prev_word] + len(self.vocab)))
            for word, count in self.bigram_counts[prev_word].items()
            if word not in ("<s>", "</s>")
        ]
        candidates.sort(key=lambda item: item[1], reverse=True)
        return candidates[:limit]

class AutoCompleteEngine:
    def __init__(self, db_path: str = ":memory:", blocklist: list[str] | None = None):
        self.trie = PrefixTrie()
        self.lm = BigramLanguageModel()
        self.blocklist = set(blocklist or ["badword", "offensive"])
        self._db_lock = threading.Lock()
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        with self._db_lock:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS user_history "
                "(user_id TEXT, suggestion TEXT, count INTEGER, PRIMARY KEY (user_id, suggestion))"
            )
            self.conn.commit()

    def fit(self, corpus: list[str]):
        self.lm.train(corpus)
        for line in corpus:
            words = line.split()
            for i in range(len(words)):
                self.trie.insert(words[i], freq=1)
                if i < len(words) - 1:
                    self.trie.insert(f"{words[i]} {words[i+1]}", freq=1)

    def _get_user(self, user_id: str, suggestion: str) -> float:
        with self._db_lock:
            row = self.conn.execute(
                "SELECT count FROM user_history WHERE user_id = ? AND suggestion = ?",
                (str(user_id), str(suggestion)),
            ).fetchone()
        return float(row[0]) if row else 0.0

    def suggest(self, text: str, user_id: str = "default", top_k: int = 4) -> list[str]:
        has_trailing_space = text.endswith(" ")
        text = normalize_text(text)
        if not text:
            return []

        if has_trailing_space:
            words = text.split()
            if not words:
                return []
            last_word = words[-1]
            raw_candidates = [
                (normalize_text(" ".join(words) + " " + word), prob * 100)
                for word, prob in self.lm.predict_next(last_word)
            ]
        else:
            raw_candidates = self.trie.search_prefix(text, limit=100)
            if not raw_candidates:
                words = text.split()
                if len(words) > 1:
                    prefix_head = " ".join(words[:-1])
                    raw_candidates = [
                        (f"{prefix_head} {cand}", score)
                        for cand, score in self.trie.search_prefix(words[-1], limit=100)
                    ]

        ranked = []
        for candidate, base_score in raw_candidates:
            candidate_words = set(candidate.lower().split())
            if candidate_words.intersection(self.blocklist):
                continue
            final_score = base_score + self._get_user(user_id, candidate) * 5.0
            ranked.append((candidate, final_score))

        ranked.sort(key=lambda item: item[1], reverse=True)
        return [candidate for candidate, _ in ranked[:top_k]]

    def record_selection(self, user_id: str, chosen_suggestion: str):
        chosen_suggestion = normalize_text(chosen_suggestion)
        if not chosen_suggestion:
            return
        self.trie.insert(chosen_suggestion, freq=1)
        with self._db_lock:
            self.conn.execute(
                "INSERT INTO user_history (user_id, suggestion, count) VALUES (?, ?, 1) "
                "ON CONFLICT(user_id, suggestion) DO UPDATE SET count = count + 1",
                (str(user_id), chosen_suggestion),
            )
            self.conn.commit()

    def get_user_history(self, user_id: str, limit: int = 8) -> list[tuple[str, int]]:
        with self._db_lock:
            rows = self.conn.execute(
                "SELECT suggestion, count FROM user_history WHERE user_id = ? "
                "ORDER BY count DESC, suggestion ASC LIMIT ?",
                (str(user_id), limit),
            ).fetchall()
        return [(row[0], int(row[1])) for row in rows]

    def clear_user_history(self, user_id: str):
        with self._db_lock:
            self.conn.execute("DELETE FROM user_history WHERE user_id = ?", (str(user_id),))
            self.conn.commit()

    def close(self):
        with self._db_lock:
            self.conn.close()


def run_windows_live_demo(engine: AutoCompleteEngine):
    buffer = ""
    print("\n--- LIVE DEMO READY ---")
    print("Type a partial word (e.g. 'good') for TRIE, or add a SPACE ('good ') for BIGRAM.")
    print("ENTER = accept #1 & learn | BACKSPACE = delete | ESC = quit\n")

    while True:
        ch = msvcrt.getwch()
        if ch == "\x1b":  # ESC
            print("\nExiting demo.")
            break
        elif ch == "\r":  # Enter
            top = engine.suggest(buffer, user_id="u1", top_k=1)
            if top:
                engine.record_selection("u1", top[0])
                print(f"\n[Accepted & Learned]: '{top[0]}'\n")
            buffer = ""
            continue
        elif ch == "\b":  # Backspace
            buffer = buffer[:-1]
        elif ch in ("\x00", "\xe0"):  # Ignore arrow keys
            msvcrt.getwch()
            continue
        else:
            buffer += ch

        mode = "BIGRAM (Next-Word)" if buffer.endswith(" ") else "TRIE (Prefix)"
        suggestions = engine.suggest(buffer, user_id="u1", top_k=4)
        print(f"[{mode}] '{buffer}'  -->  {suggestions}")

if __name__ == "__main__":
    print("Loading NLTK Brown corpus & training models...")
    nltk.download("brown", quiet=True)
    corpus = [
        re.sub(r"[^a-z0-9\s]", "", " ".join(sent).lower()).strip()
        for sent in brown.sents()[:20000]
    ]
    corpus = [line for line in corpus if line]

    engine = AutoCompleteEngine()
    engine.fit(corpus)

    run_windows_live_demo(engine)