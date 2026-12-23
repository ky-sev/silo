"""Streamlit internal console entry point."""

import streamlit as st

st.set_page_config(page_title="Silo Console", layout="wide")
st.title("Silo Internal Console")
st.write("Internal console for evals, prompt tests, event logs, and DB inspection.")
