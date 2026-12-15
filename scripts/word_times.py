"""P3／P4 聽力原文每個字在錄音裡從第幾秒開始唸（播放時把唸過的字標色，2026-12-15 使用者要的）。

用 sherpa-onnx 的 zipformer 英文模型（sherpa-onnx-zipformer-en-2023-06-26，從 sherpa-onnx 的 GitHub
releases 下載解壓）把每段錄音轉成文字、拿到每個字的時間，再用 difflib 跟原文逐字對齊；
對不上的字（數字、專有名詞、辨識錯的）照前後對得上的字平均分配時間。結果寫進
public/cloze.json 的 passages[...].wt：原文去掉說話者代號（M:／W:）後，用空白切開的每個字各一個秒數。

    pip install sherpa-onnx numpy   # 另外要有 ffmpeg
    python scripts/word_times.py --model <模型資料夾>            # 全部重算
    python scripts/word_times.py --model <模型資料夾> --only p4-l32   # 只算某幾段

新增 P3／P4 的題目時要跑一次（只會算還沒有 wt 的段落，除非加 --all）。
"""
import argparse, difflib, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLOZE = ROOT / "public/cloze.json"


def words_of(script):
    out = []
    for line in script.split("\n"):
        m = re.match(r"^([MW]\d?):\s*(.*)$", line)
        out += (m.group(2) if m else line).split()
    return out


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def load(path):
    import numpy as np
    b = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                       capture_output=True, check=True).stdout
    return np.frombuffer(b, dtype=np.int16).astype(np.float32) / 32768


def recognize(rec, path):
    st = rec.create_stream()
    st.accept_waveform(16000, load(path))
    rec.decode_stream(st)
    aw = []                                   # [字, 開始秒數]
    for t, ts in zip(st.result.tokens, st.result.timestamps):
        if t.startswith((" ", "▁")) or not aw:
            aw.append([t.strip(" ▁"), ts])
        else:
            aw[-1][0] += t
    return aw


def align(words, aw):
    sw, an = [norm(w) for w in words], [norm(w) for w, _ in aw]
    t = [None] * len(sw)
    for a, b, n in difflib.SequenceMatcher(None, sw, an, autojunk=False).get_matching_blocks():
        for i in range(n):
            t[a + i] = aw[b + i][1]
    hit = [i for i, x in enumerate(t) if x is not None]
    if not hit:
        raise SystemExit("完全對不上，錄音和原文可能不是同一段")
    for i in range(len(t)):
        if t[i] is None:
            p = max((j for j in hit if j < i), default=None)
            n = min((j for j in hit if j > i), default=None)
            if p is None:
                t[i] = t[n] - 0.3 * (n - i)
            elif n is None:
                t[i] = t[p] + 0.3 * (i - p)
            else:
                t[i] = t[p] + (t[n] - t[p]) * (i - p) / (n - p)
    for i in range(1, len(t)):
        t[i] = max(t[i], t[i - 1])
    return [round(max(0.0, x), 2) for x in t], len(hit) / len(sw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="sherpa-onnx-zipformer-en-2023-06-26 解壓後的資料夾")
    ap.add_argument("--only", nargs="*", help="只算這幾段（passages 的 key）")
    ap.add_argument("--all", action="store_true", help="已經有 wt 的也重算")
    args = ap.parse_args()
    import sherpa_onnx
    m = Path(args.model)
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(m / "encoder-epoch-99-avg-1.int8.onnx"), decoder=str(m / "decoder-epoch-99-avg-1.onnx"),
        joiner=str(m / "joiner-epoch-99-avg-1.int8.onnx"), tokens=str(m / "tokens.txt"), num_threads=4)
    data = json.loads(CLOZE.read_text(encoding="utf-8"))
    for k, v in data["passages"].items():
        if "script" not in v or (args.only and k not in args.only) or ("wt" in v and not args.all and not args.only):
            continue
        v["wt"], rate = align(words_of(v["script"]), recognize(rec, ROOT / "public/audio" / (v["audio"] + ".mp3")))
        print(f"{k}: {len(v['wt'])} 字，對上 {rate:.0%}")
    s = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    s = re.sub(r'"wt": \[\s*([^\]]*?)\s*\]', lambda m: '"wt": [' + re.sub(r"\s+", " ", m.group(1)) + "]", s)
    CLOZE.write_text(s, encoding="utf-8")


if __name__ == "__main__":
    main()
