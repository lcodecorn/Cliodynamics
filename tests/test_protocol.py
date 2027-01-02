"""The pre-registered files have not changed since they were registered.

Each file below is identified by the SHA-256 fingerprint logged in MLflow before its analysis ran, and published in
its pre-registration or execution record. A change to any of them, even of a single character, fails this test.

Line endings: the fingerprints of the Markdown and CSV files were computed on Windows copies with CRLF line
endings; Git stores every file with LF (see .gitattributes). The test therefore accepts the recorded fingerprint of
the file's content with either line ending. The content, character for character, is what was registered.
"""
import hashlib
from pathlib import Path

import pytest

FROZEN = {
    # Pre-registration of the primary target (notebook 09): docs/preregistration_peace2_execution.md
    "docs/preregistration_peace2.md": "cd2e45e55c89fae1d5166283f13990fdba2771a757d7d1969f05dfa94ead6f4f",
    "src/cliodynamics/targets.py": "57b8c919f420d66dae48adad753cab5a8a28f246d598ead95ee71c2ce70c6934",
    "reports/onset_review.csv": "900a1b966518e46bdf705963b44a31ea8ced821a73d28f638d265650869131bd",
    "reports/forecast_2026_peace2.csv": "cf533252ff836a57b7f6718e8a9034e7f526b842121794c87b6c5ac46220fb64",
    # Pre-registration of the test before 1990 (notebook 11): docs/preregistration_pre1990.md, section 9
    "docs/preregistration_pre1990.md": "638439e789e076713cab3cf3dfb08668929ccc1df4342acc6d2d6751edafa909",
    "reports/onset_review_pre1990.csv": "d7f2458212e16641acc05637dcecb415e969c7c7d4c5cd4a4968027a7b60d1be",
    "src/cliodynamics/targets_1946.py": "5b84a687308dfee219ea072848328e2f35df3c74cb5b90232dc5a2337b3f209e",
    "src/cliodynamics/modeling.py": "8fa15412474fe7474866f8c3399c5d23f992645d296e048665574756e10ae2d9",
}
# Where each fingerprint is published (at least its first 16 characters)
PUBLISHED_IN = {
    "docs/preregistration_peace2.md": "docs/preregistration_peace2_execution.md",
    "src/cliodynamics/targets.py": "docs/preregistration_peace2_execution.md",
    "reports/onset_review.csv": "docs/preregistration_peace2_execution.md",
    "reports/forecast_2026_peace2.csv": "docs/preregistration_peace2_execution.md",
    "docs/preregistration_pre1990.md": "docs/preregistration_pre1990_execution.md",
    "reports/onset_review_pre1990.csv": "docs/preregistration_pre1990.md",
    "src/cliodynamics/targets_1946.py": "docs/preregistration_pre1990.md",
    "src/cliodynamics/modeling.py": "docs/preregistration_pre1990.md",
}


def fingerprints(path: Path) -> set[str]:
    """SHA-256 of the file's content with LF and with CRLF line endings."""
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    return {hashlib.sha256(lf).hexdigest(), hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest()}


@pytest.mark.parametrize("file", FROZEN)
def test_frozen_file_unchanged(root, file):
    assert FROZEN[file] in fingerprints(root / file), (
        f"{file} differs from its pre-registered version. Pre-registered files must never be edited: "
        "write changes in a new file, or in the execution record, instead."
    )


@pytest.mark.parametrize("file", FROZEN)
def test_fingerprint_matches_the_published_record(root, file):
    record = (root / PUBLISHED_IN[file]).read_text(encoding="utf-8")
    assert FROZEN[file][:16] in record, f"the fingerprint of {file} is not the one published in {PUBLISHED_IN[file]}"
