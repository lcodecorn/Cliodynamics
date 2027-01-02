"""Every page of the Streamlit app runs without an exception on the current snapshot (headless, no browser)."""
import pytest
from streamlit.testing.v1 import AppTest

from conftest import ROOT

APP = str(ROOT / "app" / "streamlit_app.py")
CASES = [
    ("overview.py", {}),
    ("country.py", {}),
    ("country.py", {"country": "UKR"}),  # at war with Russia: interstate conflict
    ("country.py", {"country": "SYR"}),  # in civil conflict
    ("country.py", {"country": "CHE"}),  # no conflict since 1946
    ("country.py", {"country": "YUG"}),  # a state that no longer exists
    ("history.py", {}),
    ("track_record.py", {}),
]


def run(page: str, params: dict) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120)
    for key, value in params.items():
        at.query_params[key] = value
    return at.switch_page(f"views/{page}").run()


@pytest.mark.parametrize(("page", "params"), CASES, ids=[f"{p[:-3]}-{q.get('country', '')}" for p, q in CASES])
def test_page_runs(snapshot_dir, page, params):
    at = run(page, params)
    assert not at.exception, [e.value for e in at.exception]


def test_history_map_layers_and_years(snapshot_dir):
    at = run("history.py", {})
    for layer in at.selectbox[0].options[1:]:
        at.selectbox[0].set_value(layer).run()
        assert not at.exception, (layer, [e.value for e in at.exception])
    at.slider[0].set_value(1990).run()
    assert not at.exception
