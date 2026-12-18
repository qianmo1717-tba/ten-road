"""Build E3 with an isolated copy of the frozen 4.0 extractor. No E1/E2 writes."""
from pathlib import Path
from zipfile import ZipFile
import subprocess, sys, hashlib, shutil

HERE = Path(__file__).resolve().parent
OUT = Path("work/s41")
RECS = list(range(61, 73))


def main():
    src = (HERE.parent / "extract.py").read_bytes()
    assert hashlib.sha256(src).hexdigest() == "5daf1d84c74279b24b61b54c3ac36e9b8eb106e8c75285279e15b349defe9030"
    dst = OUT / "data"
    dst.mkdir(parents=True, exist_ok=True)
    with ZipFile("dataset/exid/raw/exiD-dataset-v2.0.zip") as z:
        for r in RECS:
            for k in ("recordingMeta", "tracksMeta", "tracks"):
                name = f"{r:02}_{k}.csv"
                with z.open("exiD-dataset-v2.0/data/" + name) as f, (dst / name).open("wb") as w:
                    shutil.copyfileobj(f, w)
    # Change paths, split and map only. Never combine opposite carriageways.
    script = src.decode().replace("dataset/exid/extracted/data", "work/s41/data")
    script = script.replace('Path("work/s4")', 'Path("work/s41")')
    script = script.replace("site in ((3,6) if split==\"E1\" else (2,5))", 'site == 4 and split=="E3"')
    script = script.replace('FIELDS=', '''SPLIT={"E3":list(range(61,73))}
LANES={4:({1583,1485,1489,1598},
          {1467,1566,1571,1581,1483,1488,1492,1497},
          {1466,1567,1570,1580,1482,1487,1491,1496})}
FIELDS=''')
    path = OUT / "extract_e3.py"
    path.write_text(script, encoding="utf-8")
    subprocess.run([sys.executable, str(path), "E3"], check=True)


if __name__ == "__main__":
    main()
