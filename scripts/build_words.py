"""把 data/ngsl.txt、data/tsl.txt、data/bsl.txt、data/nawl.txt（官方清單，依頻率排名）和 data/gloss/*.json（中文、音標、例句）
合成網頁用的 public/words.json。

public/words.json 格式：
  {"lists": {"ngsl": [...], "tsl": [...], "bsl": [...], "nawl": [...], ..., "xtsl": [...]}}，每個字是 [單字, 音標, 中文, 例句, 例句中文]，照頻率排名排序。

用法：python scripts/build_words.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")

gloss = {}
for f in sorted((ROOT / "data/gloss").glob("*.json")):
    for e in json.loads(f.read_text(encoding="utf-8")):
        gloss[e["w"]] = [e["w"], e["ipa"], e["zh"], e["ex"], e["exz"]]

out, missing = {}, []
for name in ("ngsl", "tsl", "bsl", "nawl", "a1", "a2", "b1", "b2", "c1", "c2", "xphr", "xcmp"):
    src = "data/toeic_phrases.txt" if name == "xphr" else "data/toeic_compounds.txt" if name == "xcmp" else f"data/cefr_{name}.txt" if name[0] in "abc" and len(name) == 2 else f"data/{name}.txt"
    words = [w for w in (ROOT / src).read_text(encoding="utf-8").splitlines() if w]
    out[name] = [gloss[w] for w in words if w in gloss]
    if name in ("xphr", "xcmp"):   # 片語、組合字的難度星等（1～5，AI 估的，沒有官方等級）：放在第六格
        sf = "data/toeic_phrase_stars.txt" if name == "xphr" else "data/toeic_compound_stars.txt"
        stars = dict(l.rsplit("|", 1) for l in (ROOT / sf).read_text(encoding="utf-8").splitlines() if l)
        out[name] = [e + [int(stars[e[0]])] for e in out[name]]
    missing += [w for w in words if w not in gloss]
    print(name, len(out[name]), "/", len(words))

# 多益常考（2026-12-17 使用者要的）：TSL（多益常考字表）裡、不在多益分數段（CEFR A1–C1）的字，照 TSL 的排名
cefr = {e[0] for k in ("a1", "a2", "b1", "b2", "c1") for e in out[k]}
out["xtsl"] = [e for e in out["tsl"] if e[0] not in cefr]
print("xtsl", len(out["xtsl"]))

if missing:
    print("沒有中文解釋的字：", ", ".join(missing[:30]), "..." if len(missing) > 30 else "")
(ROOT / "public/words.json").write_text(
    json.dumps({"lists": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
print("public/words.json", (ROOT / "public/words.json").stat().st_size // 1024, "KB")
