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
