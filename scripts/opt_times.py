"""P1 照片描述、P2 應答問題：每個選項在錄音裡從第幾秒唸到第幾秒（答案旁邊的發音鈕只唸那一個選項，2026-12-16 使用者要的）。

錄音的段落固定是「題號」、「說明（P1）／問句（P2）」，接著每個選項各兩段：先唸代號 A／B／C（短），再唸那一句。
用 ffmpeg 的 silencedetect 照靜音切段，段數剛好是 2＋2×選項數、代號段都短、句子段都長才採用，
對不上的題目印出來、不寫（網頁上那題的發音鈕改用內建語音唸）。
結果寫進 public/cloze.json 每題的 ot：[[開始秒, 結束秒], ...]，跟 opts 一一對應，從代號開始唸到那一句結束。
P2 另外寫 qt：[開始秒, 結束秒]＝問句那一段（作答後問句前面的發音鈕用，2026-12-16 使用者要的）。

    python scripts/opt_times.py          # 只算還沒有 ot 的題目
    python scripts/opt_times.py --all    # 全部重算

新增 P1／P2 的題目時要跑一次（需要 ffmpeg）。
"""
import argparse, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLOZE = ROOT / "public/cloze.json"


def segments(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "silencedetect=noise=-35dB:d=0.5", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    total = int(h) * 3600 + int(m) * 60 + float(s)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    edges = [0.0]
    for i, a in enumerate(starts):
        edges.append(a)
        edges.append(ends[i] if i < len(ends) else None)
    if edges[-1] is None:
        edges.pop()
    else:
        edges.append(total)
    segs = [(edges[i], edges[i + 1]) for i in range(0, len(edges) - 1, 2)]
    return [x for x in segs if x[1] - x[0] > 0.12], total     # 檔尾的雜音不算一段


def opt_times(item):
    n = len(item["opts"])
    segs, total = segments(ROOT / "public/audio" / item["part"] / (item["id"] + ".mp3"))
    if len(segs) != 2 + 2 * n:
        return None
    tail = segs[2:]
    if not all(tail[2 * i][1] - tail[2 * i][0] < 0.75 and tail[2 * i + 1][1] - tail[2 * i + 1][0] > 0.6 for i in range(n)):
        return None
    ot = [[round(max(0, tail[2 * i][0] - 0.1), 2), round(min(total, tail[2 * i + 1][1] + 0.15), 2)] for i in range(n)]
    q = segs[1]
    qt = [round(max(0, q[0] - 0.1), 2), round(min(tail[0][0] - 0.05, q[1] + 0.15), 2)]
    return ot, qt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    text = CLOZE.read_text(encoding="utf-8")
    data = json.loads(text)
    done = bad = 0
    for it in data["items"]:
        if it.get("part") not in ("p1", "p2") or ("ot" in it and not args.all):
            continue
        got = opt_times(it)
        if not got:
            print(f"{it['id']}（{it['no']}）切不出 {len(it['opts'])} 個選項，略過")
            bad += 1
            continue
        ot, qt = got
        line = '"ot": [' + ", ".join(f"[{a}, {b}]" for a, b in ot) + "]"
        if it["part"] == "p2":
            line += ',\n' + "{ind}" + f'"qt": [{qt[0]}, {qt[1]}]'
        # 只改這一題：在 "id" 那行之後第一個 "a": 那行後面插入（或取代舊的 ot），不重排整個檔案
        m = re.search(r'\n(\s*)"id": "' + re.escape(it["id"]) + r'",', text)
        a = re.compile(r'\n(\s*)"a": \d+,').search(text, m.end())
        line = line.replace("{ind}", a.group(1))
        old = re.compile(r'(\n\s*"(?:ot|qt)": \[.*\],)+').match(text, a.end())
        if old:
            text = text[:a.end()] + "\n" + a.group(1) + line + "," + text[old.end():]
        else:
            text = text[:a.end()] + "\n" + a.group(1) + line + "," + text[a.end():]
        done += 1
    json.loads(text)                                           # 確定還是合法的 JSON
    CLOZE.write_text(text, encoding="utf-8")
    print(f"寫入 {done} 題，略過 {bad} 題")


if __name__ == "__main__":
    main()
