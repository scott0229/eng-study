"""把 data/ex2/*.txt（每個字的第二、第三句例句）合成網頁用的 public/ex2.json。

每個字原本在 data/gloss/*.json 有一句例句；這裡再補兩句，網頁出題時三句隨機挑一句（使用者 2026-12-10 指定）。
還沒補的字就只有原本那一句。

data/ex2/*.txt 一行一個字，用 | 分開：
  單字|第二句|第二句的中文|第三句|第三句的中文

public/ex2.json 格式：{單字: [[英文, 中文], [英文, 中文]]}

檢查（有問題的印出來、不放進去）：欄位數、單字在不在字表裡、例句裡有沒有這個字（可以是變化形）、跟原本的例句是不是一樣。

用法：python scripts/build_ex2.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")

base = {}
for f in sorted((ROOT / "data/gloss").glob("*.json")):
    for e in json.loads(f.read_text(encoding="utf-8")):
        base[e["w"]] = e["ex"]

IRREG = {}
for line in (ROOT / "data/ex2_irregular.txt").read_text(encoding="utf-8").splitlines() if (ROOT / "data/ex2_irregular.txt").exists() else []:
    if line and not line.startswith("#"):
        k, v = line.split(":", 1)
        IRREG[k.strip()] = v.split()


def has_word(w, s):
    """例句裡有沒有這個字：原形、常見的字尾變化（-s -ed -ing -er -est、y→i、去 e、重複字尾子音）、片語的每個字照順序出現。"""
    s = s.lower().replace("’", "'")
    w = w.lower()
    if w in s:
        return True
    for form in IRREG.get(w, []):
        if re.search(r"\b" + re.escape(form.lower()) + r"\b", s):
            return True
    parts = [p for p in re.split(r"[\s-]+", w) if p not in ("sb.", "sth.", "sb", "sth", "one's", "oneself", "...")]
    pos = 0
    for p in parts:
        stems = {p}
        if len(p) > 3:
            if p.endswith("e"):
                stems.add(p[:-1])
            if p.endswith("y"):
                stems.add(p[:-1] + "i")
            if p.endswith("is"):
                stems.add(p[:-2] + "es")
            if p.endswith("um") or p.endswith("on"):
                stems.add(p[:-2] + "a")
            if p.endswith("us"):
                stems.add(p[:-2] + "i")
            if p.endswith("f"):
                stems.add(p[:-1] + "ves")
            if p.endswith("fe"):
                stems.add(p[:-2] + "ves")
        found = -1
        for st in stems:
            m = re.search(r"\b" + re.escape(st), s[pos:])
            if m:
                found = pos + m.end() if found == -1 else min(found, pos + m.end())
        for form in IRREG.get(p, []):
            m = re.search(r"\b" + re.escape(form.lower()) + r"\b", s[pos:])
            if m:
                found = pos + m.end() if found == -1 else min(found, pos + m.end())
        if found == -1:
            return False
        pos = found
    return bool(parts)


out, bad = {}, []
for f in sorted((ROOT / "data/ex2").glob("*.txt")):
    for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        p = [x.strip() for x in line.split("|")]
        where = f"{f.name}:{n}"
        if len(p) != 5 or not all(p):
            bad.append(f"{where} 欄位數不對：{line[:60]}")
            continue
        w = p[0]
        if w not in base:
            bad.append(f"{where} 字表裡沒有：{w}")
            continue
        if w in out:
            bad.append(f"{where} 重複：{w}")
            continue
        errs = [s for s in (p[1], p[3]) if not has_word(w, s)]
        if errs:
            bad.append(f"{where} 例句裡找不到「{w}」：{errs[0]}")
            continue
        if p[1] == base[w] or p[3] == base[w] or p[1] == p[3]:
            bad.append(f"{where} 例句重複：{w}")
            continue
        out[w] = [[p[1], p[2]], [p[3], p[4]]]

for b in bad:
    print("✗", b)
(ROOT / "public/ex2.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"public/ex2.json：{len(out)} / {len(base)} 個字有三句例句，{len(bad)} 行有問題，{(ROOT / 'public/ex2.json').stat().st_size // 1024} KB")
sys.exit(1 if bad else 0)
