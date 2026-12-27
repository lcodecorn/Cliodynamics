"""Global Conflict Risk Explorer: entry point and navigation.

Run from the project root:
    uv run streamlit run app/streamlit_app.py
Reads Snowflake when it is configured, otherwise the snapshot in app/data/ (see data_source.py).
The pages are in app/views/; shared data loading, names and chart styling in app/common.py.
"""
import importlib

import streamlit as st

import common
import data_source

# Streamlit reruns the page files with new code after a deploy, but keeps imported modules in memory, so a page
# could call a function that the old common.py lacks. Reloading here (data_source first, as common imports from
# it) makes every rerun use the current files. Cached data survives: st.cache_data keys on the function's code.
importlib.reload(data_source)
importlib.reload(common)

st.set_page_config(page_title="Conflict Risk Explorer", page_icon=":material/public:", layout="wide")

st.html("""
<style>
  [data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 4.6rem; }
  .kicker { text-transform: uppercase; letter-spacing: .09em; font-size: .78rem; font-weight: 600; opacity: .62;
            margin-bottom: -.4rem; }
  .lede { font-size: 1.12rem; line-height: 1.6; opacity: .86; max-width: 46rem; }
  .finding-number { font-size: 2rem; font-weight: 700; line-height: 1.1; }
</style>
""")

pages = [
    st.Page("views/overview.py", title="2026 outlook", icon=":material/radar:", default=True),
    st.Page("views/country.py", title="Countries", icon=":material/travel_explore:", url_path="country"),
    st.Page("views/history.py", title="History", icon=":material/history:", url_path="history"),
    st.Page("views/track_record.py", title="Track record", icon=":material/fact_check:", url_path="track-record"),
]
st.navigation(pages, position="top").run()
common.footer()
