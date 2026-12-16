import os
import re
import nltk
import streamlit as st
import streamlit.components.v1 as components
from nltk.corpus import brown

from Main import AutoCompleteEngine

COMPONENT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "components", "autocomplete_bar")
_autocomplete_bar = components.declare_component("autocomplete_bar", path=COMPONENT_DIR)


def autocomplete_bar(
    model_data: dict,
    user_history: dict[str, int],
    top_k: int = 6,
    placeholder: str = "Type to search... (Press Tab to autocomplete)",
    external_value: str | None = None,
    external_seq: int = 0,
    key: str = "google_autocomplete",
):
    return _autocomplete_bar(
        model_data=model_data,
        user_history=user_history,
        top_k=top_k,
        placeholder=placeholder,
        external_value=external_value,
        external_seq=external_seq,
        key=key,
        default=None,
    )


def _export_model_data(engine: AutoCompleteEngine) -> dict:
    phrases: list[list] = []

    def collect(node, current: str):
        if node.is_end:
            if " " not in current or node.freq >= 2:
                phrases.append([current, node.freq])
        for ch, child in node.children.items():
            collect(child, current + ch)

    collect(engine.trie.root, "")
    phrases.sort(key=lambda item: item[0])

    bigrams = {
        word: [[nxt, round(prob * 100, 4)] for nxt, prob in engine.lm.predict_next(word, limit=10)]
        for word in engine.lm.bigram_counts
    }

    return {
        "phrases": phrases,
        "bigrams": bigrams,
        "blocklist": sorted(engine.blocklist),
    }


@st.cache_resource(show_spinner="Loading Brown corpus and building Trie & Bigram models...")
def load_engine_and_data() -> tuple[AutoCompleteEngine, dict]:
    nltk.download("brown", quiet=True)
    corpus = [
        re.sub(r"[^a-z0-9\s]", "", " ".join(sent).lower()).strip()
        for sent in brown.sents()[:20000]
    ]
    corpus = [line for line in corpus if line]

    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "autocomplete_history.db")
    engine = AutoCompleteEngine(db_path=db_path)
    engine.fit(corpus)
    model_data = _export_model_data(engine)
    return engine, model_data


def main():
    st.set_page_config(
        page_title="NLP Search Autocomplete",
        page_icon="🔍",
        layout="centered",
    )

    engine, model_data = load_engine_and_data()

    if "last_seq" not in st.session_state:
        st.session_state.last_seq = 0
    if "external_seq" not in st.session_state:
        st.session_state.external_seq = 0
    if "external_value" not in st.session_state:
        st.session_state.external_value = ""
    if "last_submitted" not in st.session_state:
        st.session_state.last_submitted = None

    with st.sidebar:
        st.header("Settings")
        user_id = st.text_input("User Profile ID", value="default", help="Personalization history is stored per user ID.")
        top_k = st.slider("Max Suggestions", min_value=3, max_value=10, value=6)

        st.divider()
        st.subheader("Learned Preferences")
        history_rows = engine.get_user_history(user_id, limit=10)
        if history_rows:
            for phrase, count in history_rows:
                st.caption(f"• **{phrase}** ({count}×)")
            if st.button("Clear User History", use_container_width=True):
                engine.clear_user_history(user_id)
                st.session_state.last_submitted = None
                st.rerun()
        else:
            st.caption("No selections recorded yet. Submit a suggestion to personalize rankings.")

    st.markdown(
        """
        <div style="text-align: center; padding: 1.5rem 0 0.75rem 0;">
            <h1 style="margin-bottom: 0.25rem; font-size: 2.2rem;">Smart Search Autocomplete</h1>
            <p style="color: #70757a; font-size: 0.95rem; margin: 0;">
                Type a partial word for <b>Trie</b> prefix completion &bull; Add a space for <b>Bigram</b> next-word prediction &bull; Press <code>Tab</code> or <code>→</code> to complete
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    user_history = dict(engine.get_user_history(user_id, limit=200))

    result = autocomplete_bar(
        model_data=model_data,
        user_history=user_history,
        top_k=top_k,
        external_value=st.session_state.external_value,
        external_seq=st.session_state.external_seq,
        key="google_search_bar",
    )

    if result and isinstance(result, dict) and result.get("seq", 0) != st.session_state.last_seq:
        st.session_state.last_seq = result["seq"]
        action = result.get("action")
        selected = result.get("selected")

        if action == "submit" and selected:
            engine.record_selection(user_id, selected)
            st.session_state.last_submitted = selected
            st.rerun()
        elif action == "clear":
            st.session_state.last_submitted = None

    st.caption("Try an example:")
    examples = ["good", "good ", "the ", "unit", "in the "]
    cols = st.columns(len(examples))
    for col, ex in zip(cols, examples):
        if col.button(f"`{ex}`" if ex.endswith(" ") else ex, key=f"ex_{ex}", use_container_width=True):
            st.session_state.external_value = ex
            st.session_state.external_seq += 1
            st.rerun()

    if st.session_state.last_submitted:
        st.success(f"Searched: **{st.session_state.last_submitted}**")


if __name__ == "__main__":
    main()
