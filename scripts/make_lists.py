"""把 data/source/ 的官方 CSV 整理成乾淨的 UTF-8 單字清單（依頻率排名）：
data/ngsl.txt、data/tsl.txt、data/bsl.txt、data/nawl.txt，一行一個字。

官方 CSV 是用 Excel 存的：true／false 被轉成 TRUE／FALSE，TSL 檔是 Latin-1 編碼（résumé、café）。
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = {"TRUE": "true", "FALSE": "false"}


def read(name):
    rows = [r for r in csv.reader(open(ROOT / "data/source" / name, encoding="latin-1"))][1:]
    rows = [r for r in rows if r and r[0].strip()]
    for r in rows: r[0] = r[0].lstrip("﻿").lstrip("ï»¿")   # NAWL 的檔案開頭有 BOM
    rows.sort(key=lambda r: int(r[1]))          # 第二欄是頻率排名
    return [FIX.get(r[0].strip(), r[0].strip()) for r in rows]


for src, out in (("NGSL_1.2_stats.csv", "ngsl.txt"), ("TSL_1.2_stats.csv", "tsl.txt"), ("BSL_1.2_stats.csv", "bsl.txt"), ("NAWL_1.2_stats.csv", "nawl.txt")):
    words = read(src)
    assert len(words) == len(set(words)), src
    (ROOT / "data" / out).write_text("\n".join(words) + "\n", encoding="utf-8")
    print(out, len(words))


# ---------- CEFR 分級（A1–B2：CEFR-J Vocabulary Profile 1.5；C1–C2：Octanove Vocabulary Profile 1.0） ----------
# 一個字出現在好幾個等級時，算在最低的那一級。拼法並列的（behavior/behaviour）取第一個，
# 但如果其中一個已經在 NGSL／TSL／BSL／NAWL 裡，就用那一個，免得同一個字出現兩次。
# be 動詞變化（am、are…）、冠詞 an、縮寫（'m、're、's）不收：它們不是獨立要背的字。
SKIP = {"am", "are", "is", "was", "were", "been", "being", "an", "'m", "'re", "'s", "'d", "'ll", "'ve"}
ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]
known = set()
for name in ("ngsl", "tsl", "bsl", "nawl"):
    known |= set((ROOT / "data" / f"{name}.txt").read_text(encoding="utf-8").splitlines())


def norm(h):
    vs = [v.strip() for v in h.split("/") if v.strip()]
    for v in vs:
        if v in known:
            return v
        if v.lower() in known:
            return v.lower()
    return vs[0]


rows = list(csv.DictReader(open(ROOT / "data/source/cefrj-vocabulary-profile-1.5.csv", encoding="utf-8-sig")))
rows += list(csv.DictReader(open(ROOT / "data/source/octanove-vocabulary-profile-c1c2-1.0.csv", encoding="utf-8-sig")))
level = {}
for r in rows:
    lv = r["CEFR"].strip()
    if lv not in ORDER:
        continue
    w = norm(r["headword"])
    if w in SKIP or len(w) > 32:
        continue
    if w not in level or ORDER.index(lv) < ORDER.index(level[w]):
        level[w] = lv
# 手動補的字和等級（2026-12-17 起）：一行「單字|等級」，接在那一級的最後面；原本就在字表裡的照這裡的等級搬過去。
# 目前是 freckle，和 TSL（多益常考字表）裡原本不在 A1–C1 的 387 字（使用者要依難度放進多益 545／550–780／785–940，
# 等級是 AI 照難易度和多益情境估的：A2、B1、B2）
for line in (ROOT / "data/cefr_extra.txt").read_text(encoding="utf-8").splitlines():
    if line.strip():
        w, lv = line.split("|")
        level.pop(w, None)
        level[w] = lv
for lv in ORDER:
    words = [w for w in level if level[w] == lv]       # 照原始檔案的順序
    (ROOT / "data" / f"cefr_{lv.lower()}.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(f"cefr_{lv.lower()}.txt", len(words))
