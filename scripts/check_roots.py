#!/usr/bin/env python3
"""檢查 data/roots/*.txt 的字根拆解：每行「單字|片段:意思|片段:意思…」。
片段可以寫成「拼在單字裡的樣子=原本的字」，例如 reserv=reserve（網頁顯示 reserve）。
原則（使用者 2026-12-09 定的，為了幫助記憶）：拆到認識的英文字就停；字根真的好用、意思加得起來才拆到字根；加不起來的不拆。
規則：單字要在對應的清單裡、不能重複、片段接起來要等於單字、至少兩段、每段都有意思。
另外列出「同一個片段有好幾種解釋」給人看（不算錯，但要確認是不是故意的）。"""
import sys, glob, os, collections
root = os.path.join(os.path.dirname(__file__), "..", "data")
bad = 0
for path in sorted(glob.glob(os.path.join(root, "roots", "*.txt"))):
    name = os.path.basename(path)[:-4]
    # cefr.txt 對應 cefr_a1…cefr_c2 六份清單合起來；其他檔名對應同名清單
    lists = sorted(glob.glob(os.path.join(root, "cefr_*.txt"))) if name == "cefr" else [os.path.join(root, name + ".txt")]
    words = {l.strip() for q in lists for l in open(q, encoding="utf-8") if l.strip()}
    seen, mean = set(), collections.defaultdict(lambda: collections.defaultdict(list))
    n = 0
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if not line: continue
        n += 1
        f = line.split("|"); w, parts = f[0], [p.split(":", 1) for p in f[1:]]
        err = []
        if w not in words: err.append("不在清單裡")
        if w in seen: err.append("重複")
        seen.add(w)
        if len(parts) < 2: err.append("少於兩段")
        if any(len(p) != 2 or not p[0] or not p[1] for p in parts): err.append("片段或意思是空的")
        elif "".join(p[0].split("=")[0] for p in parts) != w: err.append("接起來是 " + "".join(p[0].split("=")[0] for p in parts))
        else:
            for i, p in enumerate(parts):
                pos = "首" if i == 0 else "尾" if i == len(parts) - 1 else "中"
                mean[p[0].split("=")[-1]][p[1]].append(w)
        if err: bad += 1; print(f"{name}:{ln} {w}: {'、'.join(err)}")
    print(f"{name}: {n} 個有拆解 / 清單 {len(words)} 個")
    if "-v" in sys.argv:
        for seg, ms in sorted(mean.items()):
            if len(ms) > 1: print("  ", seg, {m: ws[:3] for m, ws in ms.items()})
sys.exit(1 if bad else 0)
