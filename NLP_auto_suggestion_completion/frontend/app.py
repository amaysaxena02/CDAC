from pathlib import Path
import os
import json
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
API = os.getenv("SMARTTYPE_API_URL", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Smart Search Autocomplete", layout="wide")
st.markdown("<style>.stApp {background:#181716;color:#eee} .block-container {max-width:1000px;padding-top:2rem}</style>", unsafe_allow_html=True)
editor, dashboard = st.tabs(["Smart search", "Model performance"])
with editor:
    html = (Path(__file__).parent / "search.html").read_text(encoding="utf-8")
    components.html(html.replace("__API_URL__", json.dumps(API).replace("<", "\\u003c")), height=720, scrolling=False)

with dashboard:
    st.subheader('Measured model performance')
    sources = {'Held-out test (including Hybrid)': 'hybrid_test_metrics.csv',
               'Validation (individual models)': 'model_comparison.csv'}
    available = {label: ROOT/'reports'/name for label,name in sources.items() if (ROOT/'reports'/name).is_file()}
    if not available:
        st.info('Run notebooks 05 and 06 to generate evaluation reports.')
    else:
        selected = st.selectbox('Evaluation split', list(available))
        df = pd.read_csv(available[selected])
        task = st.selectbox('Task', df['task'].unique())
        rows = df[df['task']==task].copy().set_index('model')
        accuracy = rows[['top1_accuracy','top5_accuracy']]*100
        st.markdown('**Accuracy (%)**')
        st.bar_chart(accuracy)
        st.markdown('**Mean reciprocal rank (MRR@5)**')
        st.bar_chart(rows[['mrr_at5']])
        st.markdown('**Inference latency (ms)**')
        latency = [c for c in ['mean_latency_ms','p95_latency_ms'] if c in rows]
        if latency: st.bar_chart(rows[latency])
        st.dataframe(rows, use_container_width=True)
        st.download_button('Download metrics', rows.to_csv(), 'metrics.csv', 'text/csv')
