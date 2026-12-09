#!/usr/bin/env python3
"""把 data/roots/*.txt 的字根拆解合成 public/roots.json，給網頁答題後顯示在音標下面。

來源每行「單字|片段:意思|片段:意思…」，片段可以寫成「拼在單字裡的樣子=原本的字」（reserv=reserve），
網頁顯示等號右邊那個。輸出 {"單字": [["片段", "意思"], ...]}，不分清單：同一個字在哪個清單都顯示。
先跑 python scripts/check_roots.py 檢查。用法：python scripts/build_roots.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
out = {}
for f in sorted((ROOT / "data/roots").glob("*.txt")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        w, *parts = line.split("|")
        out[w] = [[p.split(":", 1)[0].split("=")[-1], p.split(":", 1)[1]] for p in parts]
dst = ROOT / "public/roots.json"
dst.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("public/roots.json", len(out), "個字", dst.stat().st_size // 1024, "KB")
