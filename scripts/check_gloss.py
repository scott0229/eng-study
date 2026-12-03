"""檢查 data/gloss/NN-*.json 是否完整對應 data/raw/chunk-NN.txt（一個字一筆、順序一樣、欄位齊全）。
用法：python scripts/check_gloss.py NN"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
nn = sys.argv[1]
words = (ROOT / f"data/raw/chunk-{nn}.txt").read_text(encoding="utf-8").split("\n")
words = [w for w in words if w]
files = sorted((ROOT / "data/gloss").glob(f"{nn}-*.json"), key=lambda p: int(p.stem.split("-")[1]))
entries, problems = [], []
for f in files:
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        assert isinstance(data, list)
        entries += data
    except Exception as e:
        problems.append(f"{f.name}: not a valid JSON array ({e})")

CJK = re.compile(r"[\u4e00-\u9fff]")
POS = re.compile(r"^(n|v|adj|adv|prep|conj|pron|art|det|aux|num|int|phr)\.")
for i, e in enumerate(entries):
    w = e.get("w") if isinstance(e, dict) else None
    want = words[i] if i < len(words) else None
    if w != want:
        problems.append(f"entry {i + 1}: headword {w!r}, expected {want!r}")
        continue
    if not re.fullmatch(r"/[^/]+/", e.get("ipa") or ""):
        problems.append(f"{w}: ipa must look like /.../")
    zh = e.get("zh") or ""
    if not CJK.search(zh) or not POS.match(zh):
        problems.append(f"{w}: zh must start with a part of speech like 'n. ' and contain Chinese")
    if not (e.get("ex") or "").strip() or CJK.search(e.get("ex") or ""):
        problems.append(f"{w}: ex must be an English sentence")
    if not CJK.search(e.get("exz") or ""):
        problems.append(f"{w}: exz must be Chinese")
    extra = set(e) - {"w", "ipa", "zh", "ex", "exz"}
    if extra:
        problems.append(f"{w}: unexpected fields {sorted(extra)}")
if len(entries) < len(words):
    problems.append(f"missing {len(words) - len(entries)} entries, starting at {words[len(entries)]!r}")
elif len(entries) > len(words):
    problems.append(f"{len(entries) - len(words)} extra entries at the end")
for p in problems[:60]:
    print(p)
if len(problems) > 60:
    print(f"... and {len(problems) - 60} more")
print("OK" if not problems else f"{len(problems)} problems", f"({len(entries)}/{len(words)} entries)")
