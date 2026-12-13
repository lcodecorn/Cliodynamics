"""Download archived UCDP releases for the real-time backtest (notebook 08).

Two kinds of files, saved unchanged in data/raw/ucdp_vintages/ (not committed):

- UCDP/PRIO Armed Conflict Dataset (ACD), yearly releases 18.1 to 25.1. Release YY.1 covers events
  up to December 20YY-1 and was published in the first half of 20YY. 26.1 is already in data/raw/ucdp/.
- UCDP Candidate Events Dataset, monthly releases YY.0.1 to YY.0.12: preliminary event data, one
  file per month of 20YY, each published about a month later. VIEWS uses this data as its real-time
  input. Their union is what a forecaster had in January 20YY+1. Months that the UCDP site does not
  serve (404) are skipped and reported; Candidate data starts in 2018.
- The cumulative Candidate files YY.01-YY.12, where the site serves them, are kept only to check
  that the union of the monthly files is complete.

The URLs follow the naming used on https://ucdp.uu.se/downloads/ (older ACD releases use other
file names). Files already downloaded are skipped.
"""
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "ucdp_vintages"
BASE = "https://ucdp.uu.se/downloads"
HEADERS = {"User-Agent": "research-client"}

ACD = {  # release -> URL (older releases use other file names)
    "18.1": f"{BASE}/ucdpprio/ucdp-prio-acd-181.csv.zip",
    "19.1": f"{BASE}/ucdpprio/ucdp-prio-acd-191.csv",
    **{f"{v // 10}.1": f"{BASE}/ucdpprio/ucdp-prio-acd-{v}-csv.zip" for v in (201, 211, 221, 231, 241, 251)},
}
CANDIDATE_YEARS = range(18, 26)  # 2018 to 2025


def acd_path(release: str) -> Path:
    url = ACD[release]
    return OUT / f"acd_{release.replace('.', '')}{'.zip' if url.endswith('.zip') else '.csv'}"


def candidate_path(yy: int, month: int) -> Path:
    return OUT / f"candidate_{yy}_0_{month}.csv"


def candidate_cumulative_path(yy: int) -> Path:
    return OUT / f"candidate_{yy}_01_{yy}_12.csv"


def download(url: str, path: Path, optional: bool = False) -> None:
    if path.exists():
        print(f"exists   {path.name}")
        return
    r = requests.get(url, headers=HEADERS, timeout=600)
    if optional and r.status_code == 404:
        print(f"missing  {url}")
        return
    r.raise_for_status()
    path.write_bytes(r.content)
    print(f"saved    {path.name} ({len(r.content) / 1e6:.1f} MB) from {url}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for release, url in ACD.items():
        download(url, acd_path(release))
    for yy in CANDIDATE_YEARS:
        for month in range(1, 13):
            download(f"{BASE}/candidateged/GEDEvent_v{yy}_0_{month}.csv", candidate_path(yy, month), optional=True)
        download(f"{BASE}/candidateged/GEDEvent_v{yy}_01_{yy}_12.csv", candidate_cumulative_path(yy), optional=True)


if __name__ == "__main__":
    main()
