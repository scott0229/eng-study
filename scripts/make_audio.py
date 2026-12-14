"""用 Google Cloud Text-to-Speech 產生每個單字和例句的發音 MP3（做法跟 jplt-study 一樣）。

讀 public/words.json（scripts/build_words.py 產生的），所以改了單字或例句、重新 build 之後再跑一次就好。

    python scripts/make_audio.py                     # 只產生還沒有的
    python scripts/make_audio.py --only invoice budget   # 只做這幾個字（試聽用）
    python scripts/make_audio.py --force             # 全部重做
    python scripts/make_audio.py --force --words-only   # 只重做單字（改單字語速時）
    python scripts/make_audio.py --p1                # 只做歷屆考題 P1 照片描述的敘述（public/audio/p1/<題號>.mp3）

檔案位置：
    public/audio/w/<碼位>.mp3   單字
    public/audio/s/<碼位>.mp3   這個字的例句
    public/audio/z/<碼位>.mp3   這個字的中文意思（--zh-only 只做這個；聲音 cmn-TW-Wavenet-A）
<碼位>＝單字每個字元的 Unicode 碼位（16 進位）用 - 連起來，例如 ice cream → 69-63-65-20-63-72-65-61-6d。
大小寫不同的字（I）不會在 Windows 上撞名。網頁的 audioName() 用同樣的算法。

金鑰在 .dev.vars（不進 git）的 GOOGLE_TTS_KEY=...，只放在 request header，不會印出來或寫到別的地方。
"""
import argparse
import base64
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORDS = ROOT / "public" / "words.json"
OUT = ROOT / "public" / "audio"
VARS = ROOT / ".dev.vars"
TMP = ROOT / "data" / "raw" / "audio-tmp"     # data/raw/ 不進 git
API = "https://texttospeech.googleapis.com/v1/text:synthesize"
sys.stdout.reconfigure(encoding="utf-8")


def audio_name(word):
    return "-".join(format(ord(c), "x") for c in word) + ".mp3"


def read_key():
    if not VARS.exists():
        sys.exit(f"找不到 {VARS}。請在裡面加一行 GOOGLE_TTS_KEY=你的金鑰")
    for line in VARS.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "GOOGLE_TTS_KEY" and v.strip():
            return v.strip().strip('"').strip("'")
    sys.exit(f"{VARS} 裡沒有 GOOGLE_TTS_KEY")


def synthesize(key, text, voice, rate):
    body = json.dumps({
        "input": {"ssml": text} if text.startswith("<speak>") else {"text": text},
        "voice": {"languageCode": "-".join(voice.split("-")[:2]), "name": voice},   # en-US-Neural2-F → en-US；cmn-TW-Wavenet-A → cmn-TW
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": rate},
    }).encode("utf-8")
    for attempt in range(6):
        req = urllib.request.Request(API, data=body, method="POST", headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Goog-Api-Key": key,
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return base64.b64decode(json.load(res)["audioContent"])
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(2 ** attempt)          # 太快或伺服器忙：等一下再試
                continue
            detail = e.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"Google TTS 回應 {e.code}：{detail}")
        except urllib.error.URLError:
            if attempt < 5:
                time.sleep(2 ** attempt)
                continue
            raise


_HYPH = None


def spell_parts(token):
    """一個詞的拼法分段（使用者 2026-12-14 指定「太長可以分段唸」）：7 個字母以上照音節分（measurement → mea / sure / ment），
    單獨一個字母的音節併到前一段（elaborate → elabo / rate 之外的 o 不單獨唸）；短的字、有數字的不分。要 pip install pyphen"""
    global _HYPH
    if len(token) < 7 or not token.isalpha() or not token.isascii():
        return [token]
    if _HYPH is None:
        f = ROOT / "scripts" / "spell_syl.json"   # 先算好的音節（這樣錄音的電腦不用裝 pyphen）；沒有這個檔才用 pyphen
        if f.exists():
            _HYPH = json.loads(f.read_text(encoding="utf-8"))
        else:
            import pyphen
            d = pyphen.Pyphen(lang="en_US")
            _HYPH = type("H", (dict,), {"__missing__": lambda self, k: d.inserted(k)})()
    out = []
    for part in _HYPH.get(token.lower(), token.lower()).split("-") if isinstance(_HYPH, dict) and type(_HYPH) is dict else _HYPH[token.lower()].split("-"):
        if out and (len(part) < 2 or len(out[-1]) < 2):
            out[-1] += part
        else:
            out.append(part)
    return out


def spell_ssml(word):
    """把單字的拼法整段唸出來的 SSML（複習播放的「唸單詞的字母」）：一段一個 say-as characters，
    長的字照音節分段、段跟段之間短停；片語的空白、連字號停久一點；重音符號拿掉（é → e），句點、撇號不唸。
    沒有可以唸的字母回空字串"""
    import unicodedata
    plain = "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c))
    tokens = ["".join(c for c in part if c.isalnum()) for part in re.split(r"[\s\-]+", plain)]
    tokens = [t for t in tokens if t]
    if not tokens:
        return ""
    say = lambda t: '<break time="200ms"/>'.join(f'<say-as interpret-as="characters">{p}</say-as>' for p in spell_parts(t))
    return "<speak>" + '<break time="350ms"/>'.join(say(t) for t in tokens) + "</speak>"


def zh_say(zh):
    """中文意思要唸的字（複習的播放用，2026-12-13）：詞性（adj.、v.）和括號裡的補充不唸，「；」當停頓。
    不同詞性裡一樣的意思只唸一次（使用者 2026-12-13 指定）：「n. 挑戰 v. 挑戰；質疑」→「挑戰。質疑」。
    例：「adj. 向上的；上升的 adv. 向上地」→「向上的，上升的。向上地」。跟網頁 zhSay() 同一套規則。"""
    t = re.sub(r"[（(][^（）()]*[）)]", " ", zh or "")
    seen, out = set(), []
    for g in re.split(r"(?:^|\s)[A-Za-z]+\.(?=\s|$)", t):
        items = []
        for i in re.split(r"[；;]", g):
            i = re.sub(r"[。，]{2,}", "。", re.sub(r"^[。，]+|[。，]+$", "", re.sub(r"\s+", "", re.sub(r"…+", "，", i))))
            if i and i not in seen:
                seen.add(i)
                items.append(i)
        if items:
            out.append("，".join(items))
    return "。".join(out)


def zh_say_old(zh):
    """2026-12-13 第一次錄音時的規則（沒有去掉重複的意思）：只給 --zh-redo-dups 比對哪些字要重錄。"""
    t = re.sub(r"[（(][^（）()]*[）)]", " ", zh or "")
    t = re.sub(r"(^|\s)[A-Za-z]+\.(?=\s|$)", "。", t)
    t = re.sub(r"…+", "，", t)
    t = re.sub(r"[；;]", "，", t)
    t = re.sub(r"\s+", "", t)
    t = re.sub(r"^[。，]+|[。，]+$", "", t)
    return re.sub(r"[。，]{2,}", "。", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="en-US-Neural2-F")
    ap.add_argument("--word-rate", type=float, default=1.0)    # 單字正常語速（原本 0.9 聽起來太慢）
    ap.add_argument("--ex-rate", type=float, default=1.0)      # 例句用正常語速，接近多益聽力
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", nargs="*", help="只做這幾個字（單字和例句都做）")
    # 中文意思（複習的播放：英文唸完再唸中文，使用者 2026-12-13 要的）：放在 audio/z/，檔名規則一樣
    ap.add_argument("--zh-only", action="store_true", help="只做中文意思（public/audio/z/）")
    ap.add_argument("--zh-voice", default="cmn-TW-Wavenet-A")
    ap.add_argument("--zh-rate", type=float, default=1.0)
    ap.add_argument("--zh-redo-dups", action="store_true", help="只重錄去掉重複意思後唸法有變的中文（配 --zh-only）")
    ap.add_argument("--letters", action="store_true", help="只做 26 個字母（public/audio/l/，複習播放的「唸字母」用）")
    ap.add_argument("--spell", action="store_true", help="只做每個單字的拼法（public/audio/sp/，整段唸，比一個一個字母接起來自然）")
    ap.add_argument("--spell-rate", type=float, default=1.0)
    ap.add_argument("--p1", action="store_true", help="只做歷屆考題 P1 照片描述的四個敘述（public/audio/p1/<題號>.mp3，讀 public/cloze.json）")
    ap.add_argument("--words-only", action="store_true", help="只做單字，不做例句（例如只改單字語速時配 --force）")
    # 帳號是 Workers Paid（一個網站最多 100,000 個檔案），所以預設全部都錄。
    # 檔案數要省的時候可以用 --no-ex-if-only c1,c2：只出現在這些字表的字不錄例句（網頁會退回瀏覽器語音）
    ap.add_argument("--no-ex-if-only", default="", help="只在這些字表的字不錄例句，逗號分隔；預設空字串＝全部都錄")
    args = ap.parse_args()

    key = read_key()
    lists = json.loads(WORDS.read_text(encoding="utf-8"))["lists"]
    entries, member = {}, {}
    for name in lists:
        for e in lists[name]:
            entries.setdefault(e[0], e)          # 重複的字只做一次
            member.setdefault(e[0], set()).add(name)
    skip_ex = {x for x in args.no_ex_if_only.split(",") if x}
    if args.only:
        missing = [w for w in args.only if w not in entries]
        if missing:
            sys.exit(f"words.json 裡沒有：{', '.join(missing)}")
        entries = {w: entries[w] for w in args.only}

    ex2_path = ROOT / "public/ex2.json"
    ex2 = {} if args.words_only or not ex2_path.exists() else json.loads(ex2_path.read_text(encoding="utf-8"))
    jobs = []
    if args.letters:
        # 字母 a–z：一個字母一個檔（檔名規則一樣，a → 61.mp3），用 SSML 指定唸字母的名字（不然 a 會唸成「ㄜ」）
        entries = {}
        for ch in "abcdefghijklmnopqrstuvwxyz":
            jobs.append((OUT / "l" / audio_name(ch), f'<speak><say-as interpret-as="characters">{ch.upper()}</say-as></speak>', args.word_rate))
        (OUT / "l").mkdir(parents=True, exist_ok=True)
    if args.p1:
        # P1 照片描述：一題一個檔，照考試唸 (A)～(D) 四個敘述，中間停一下
        from xml.sax.saxutils import escape
        cloze = json.loads((ROOT / "public/cloze.json").read_text(encoding="utf-8"))
        for q in cloze["items"]:
            if q.get("part") != "p1":
                continue
            body = '<break time="1500ms"/>'.join(f'{"ABCD"[i]}. <break time="400ms"/>{escape(o)}' for i, o in enumerate(q["opts"]))
            jobs.append((OUT / "p1" / f'{q["id"]}.mp3', f"<speak>{body}</speak>", args.ex_rate))
        (OUT / "p1").mkdir(parents=True, exist_ok=True)
        entries = {}
    if args.spell:
        for w in entries:
            sp = spell_ssml(w)
            if sp:
                jobs.append((OUT / "sp" / audio_name(w), sp, args.spell_rate))
        (OUT / "sp").mkdir(parents=True, exist_ok=True)
        entries = {}
    for w, e in entries.items():
        z = zh_say(e[2])
        if args.zh_redo_dups and z == zh_say_old(e[2]):
            z = ""
        if z and not args.words_only:
            jobs.append((OUT / "z" / audio_name(w), z, args.zh_rate, args.zh_voice))
        if args.zh_only:
            continue
        jobs.append((OUT / "w" / audio_name(w), w, args.word_rate))
        if args.words_only:
            continue
        if skip_ex and member.get(w, set()) <= skip_ex:
            continue                             # 只在 C1／C2 的字：不錄例句
        jobs.append((OUT / "s" / audio_name(w), e[3], args.ex_rate))
        # 第二、第三句例句（public/ex2.json，scripts/build_ex2.py 產生）：放在 audio/s2/、audio/s3/，檔名規則一樣
        for i, x in enumerate(ex2.get(w, [])[:2]):
            jobs.append((OUT / f"s{i + 2}" / audio_name(w), x[0], args.ex_rate))
    (OUT / "w").mkdir(parents=True, exist_ok=True)
    (OUT / "s").mkdir(parents=True, exist_ok=True)
    (OUT / "s2").mkdir(parents=True, exist_ok=True)
    (OUT / "s3").mkdir(parents=True, exist_ok=True)
    (OUT / "z").mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs if args.force or args.zh_redo_dups or not j[0].exists()]
    print(f"{len(jobs)} 段，要產生 {len(todo)}（聲音 {args.voice}）", flush=True)

    def run(job):
        path, text, rate = job[:3]
        data = synthesize(key, text, job[3] if len(job) > 3 else args.voice, rate)
        # 先寫到 public/ 外面再搬進去：中斷不會留下壞檔，wrangler dev 也不會看到一閃而過的暫存檔而當掉
        tmp = TMP / (path.parent.name + "-" + path.name)
        tmp.write_bytes(data)
        tmp.replace(path)
        return path

    done = failed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, j) for j in todo]
        for f in as_completed(futures):
            try:
                f.result()
                done += 1
            except Exception as e:                # 一個失敗不影響其他的；重跑會補做
                failed += 1
                print("失敗：", e, flush=True)
            if (done + failed) % 500 == 0:
                print(f"  {done + failed}/{len(todo)}", flush=True)
    print(f"完成 {done}，失敗 {failed}", flush=True)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
