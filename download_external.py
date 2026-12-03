"""Download the outside datasets into data/external/ (skips files already present).

Usage:  python download_external.py
"""
import time
import urllib.request

from src import config

EXTERNAL = config.ROOT / "data" / "external"
YEARS = range(2001, 2024)
POWER = ("https://power.larc.nasa.gov/api/temporal/monthly/regional?parameters={p}&community=AG"
         "&latitude-min={s}&latitude-max={n}&longitude-min={w}&longitude-max={e}"
         "&start=2000&end=2023&format=CSV")


def targets():
    yield ("gfw/IND_2025.xlsx",
           "https://gfw2-data.s3.amazonaws.com/country-pages/country_stats/download/2025/IND.xlsx")
    yield ("gadm/gadm41_IND_1.json.zip",
           "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_IND_1.json.zip")
    for year in YEARS:
        yield (f"firms/modis_{year}_India.csv",
               f"https://firms.modaps.eosdis.nasa.gov/data/country/modis/{year}/modis_{year}_India.csv")
    # The regional service accepts at most a 10 x 10 degree box and one parameter.
    for p in ("PRECTOTCORR", "T2M"):
        for s, n in ((6, 15.9), (16, 25.9), (26, 35.9), (35.9, 37.9)):
            for w, e in ((68, 77.9), (78, 87.9), (88, 97.9)):
                yield (f"power/{p}_{int(s)}_{w}.csv", POWER.format(p=p, s=s, n=n, w=w, e=e))


def fetch(name, url, attempts=3):
    path = EXTERNAL / name
    if path.exists() and path.stat().st_size > 0:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "research-script"})
            with urllib.request.urlopen(request, timeout=180) as response:
                data = response.read()
            path.write_bytes(data)
            return path
        except Exception as error:  # report and retry
            print(f"  {name}: {error}")
            time.sleep(5 * (attempt + 1))
    return None


if __name__ == "__main__":
    failed = [name for name, url in targets() if fetch(name, url) is None]
    total = sum(p.stat().st_size for p in EXTERNAL.rglob("*") if p.is_file())
    print(f"downloaded: {total / 1e6:.1f} MB; failed: {failed or 'none'}")
