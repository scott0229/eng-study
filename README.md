# eng-study

英文單字字卡網站，目標多益 900。練習範圍是 CEFR 分級字表 A1–C2，多益、托福、雅思照官方的分數和 CEFR 對照分成分數段。NGSL、TSL、BSL、NAWL 已經不在畫面上出現，資料還留著，用來顯示以前加強複習裡的字。資料來源：NGSL（一般英文最常用的 2809 字）、TSL（多益常考、NGSL 沒有的 1250 字）、BSL（商業文章常用、NGSL 沒有的 1744 字，其中 575 字也在 TSL）、NAWL（學術文章常用的 957 字，給托福、雅思用），以及 CEFR 分級字表 A1–C2（A1–B2 用 CEFR-J Wordlist 1.5，C1–C2 用 Octanove Vocabulary Profile 1.0）。全部合起來 9849 個不重複的字。TSL 和 BSL 重複的字熟練度共用。

網址：https://eng.scottlee.app

（https://eng-study.scott-sh-lee.workers.dev 也能用，但熟練度以外的設定是分開存的，請固定用正式網址。）

## 功能
- **考試與單字集**：第一排選考試（多益的第二排是聽讀總分的分數段 545｜550–780｜785–940｜945 以上（545＝545 分以下），照 ETS 官方的對照分別是 A1–A2、B1、B2、C1，多益沒有 C2 所以不收 C2 的字（[ETS](https://www.es.ets.org/pdfs/toeic/toeic-mapping-cefr-reference.pdf)）；托福的第二排是 2026 年 1 月起的 1–6 分制分數段 2.5｜3–3.5｜4–4.5｜5–5.5｜6 以上（2.5＝2.5 分以下），照 ETS 官方的對照分別是 A1–A2、B1、B2、C1、C2（[ETS](https://www.ets.org/toefl/institutions/ibt/score-scale-update.html)）；雅思的第二排是分數段 4.0–5.0｜5.5–6.5｜7.0–8.0｜8.5 以上，照 IELTS 官方的對照分別是 A1–B1、B2、C1、C2（[IELTS](https://ielts.org/organisations/ielts-for-organisations/compare-ielts/ielts-and-the-cefr)，A1、A2 的基本字也算在 4.0–5.0）；CEFR＝A1–C2，第二排換成六個等級），第二排的單字集可以多選，練習範圍是選了的單字集合起來、重複的字只算一次。第一排考試按鈕上不顯示字數。選的考試和單字集記在本機，重新整理後保留。每個考試各自記著第二排上次選了哪些：換到別的考試再換回來，第二排會回到上次的選擇（點目前這個考試的按鈕則是全選）。「加強複習」按鈕在下面加強複習清單標題列的最右邊（「刪除全部」右邊），點一下只練清單裡的字，再點一次回到單字集；每個考試各自一份。
- **自動收起**：開始用字卡（點卡片、作答、換題、愛心、X）之後，第二排的分數段和齒輪打開的設定都會收起來；點第一排目前的考試就再打開（不會重設選了哪些分數段）。

- **英→中**：看英文單字、音標和英文例句，從四個中文意思選一個。換到新字時就唸出單字。選完畫面不變，只在選項上標 ✓／✗。
- **中→英**：看中文意思和挖空的英文例句，從四個英文單字選一個。作答前點卡片或例句不會唸（會洩漏答案）。
- **聽音**：先唸單字（不顯示），從四個中文意思選一個。選完卡片上的喇叭換成單字和音標。
- **閱讀測驗**（程式裡叫 cloze，舊名克漏字）：上方分成句子填空（Part 5）、段落填空（Part 6）、閱讀理解（Part 7）三個按鈕，段落填空和閱讀理解還沒做，先按不下去。句子填空現在有 300 題（s001–s100、q101–q300）；題目照使用者的 test 分組，每個 test 30 題；卡片左上角、愛心左邊的編號是「test-題號」（1-1 到 10-30），寫在 `public/cloze.json` 每一題的 `no` 欄位，加強複習清單和最下面的「題目表」也用同一個編號；題目表照編號列出全部題目，點一下跳到那一題；每一題右邊顯示 ✗ 答錯、✓ 答對的總次數（還沒答過的是 ✗ 0 ✓ 0），標題列的「重新統計」可以把這些次數全部歸零（加強複習清單會保留，上方的測驗結果不動）；沒有題目時卡片顯示「句子填空還沒有題目」。題號（id）不要重複使用，因為各裝置的瀏覽器會留著每個題號的作答紀錄：舊的 s101–s108、c001–c008 在 2026-12-06 清空時已經作廢。所以第 1–100 題是 s001–s100，第 101 題起改用 q 開頭（q101、q102……），數字跟卡片上的編號一樣；Claude 寫的題目從 c009 開始。q111 跟 s081 是同一題（使用者貼的第四批 121 題跟第三批的 121 題一樣，為了讓編號不位移先保留）。句子填空是多益 Part 5 風格的句子填空，四選一，題目在 `public/cloze.json`：s／q 開頭是使用者提供的題目（答案、翻譯、考點、解析是 Claude 寫的），c 開頭是 Claude 寫的原創題（不收錄題本或考古題，因為有版權）。選完後空格填入答案，選項下面顯示考點和解析；整句翻譯要按卡片右上角的「中」才顯示（作答前也可以按）；答對也不會自動換題，看完解析按 > 再到下一題。作答紀錄只存在本機。卡片左上角一樣有愛心；選錯或按愛心的題目會進閱讀測驗自己的加強複習，閱讀測驗模式上方的「加強複習」可以只練這些題。下面的加強複習清單會列出這些題目，點一下跳到那一題。
- 四種模式都是答對自動下一題，答錯按字卡右邊的 >（還沒作答時按 > 是跳過，不計分）。字卡左邊的 < 可以一直回到前面出過的題目（最多 200 題），答過的看當時的 ✓／✗，按 > 跳過的直接標出正確答案，不能重答；重新整理、自動更新、關掉再打開都還在（存在這台裝置），換字表、模式或加強複習時清空。點卡片一律是聽發音（作答後也是，不會換題），點例句唸整句；鍵盤 1–4 選答案，或用 ↑／↓ 移動選項、Enter 或 → 作答（作答後 Enter／→＝下一題），空白鍵聽發音（作答前後都是，不會換題），←／→ 上一題／下一題，Esc＝按愛心。
- **已熟**：答對次數比還沒消掉的答錯次數多就算熟，之後不再出現；整個字表都熟了才全部拿出來複習。
- **複習頻率**：設定（齒輪）裡的下拉選單選 10／20／30。答錯的字隔這麼多題再出一次；那次答對，再隔兩倍的題數出一次；再答對就回到一般的輪流。中間答錯就從頭算。只記在這次練習裡，重新整理就重來；選的題數存在本機。
- **加強複習**：選錯的字會記在這裡，可以只練這些字。清單一行一個字，有音標、中文和難度星星（在 ✗／✓ 左邊）。點一列聽發音。要移除個別的字，在清單上長按那一列（會先確認），或在字卡上再點一次愛心；閱讀測驗的清單也一樣可以長按刪除。清單裡最近加進來的排最上面。標題右邊的「刪除全部」可以一次清掉（會先確認）。
- **難度星星**：字卡左上角、愛心右邊用星星標出這個字的 CEFR 等級：A1 一顆、A2 兩顆、B1 三顆、B2 四顆、C1／C2 五顆，實心，跟愛心同色。不在 CEFR 字表裡的字不顯示。
- **愛心**：字卡左上角的愛心，空心＝不在加強複習，點一下變實心就加進去，再點一下移除。還沒作答就按愛心，會直接公佈答案（標出正確選項），算一次答錯。只存在本機。
- **測驗結果和正確率**：選項下面的「✗ / ✓ 共 N 題、正確率」四個模式（英→中、中→英、聽音、閱讀測驗）各自一份，各算各的，只顯示目前這個模式的。點它會打開一個小面板，最上面是這個模式總共答了幾題（跟外面的 ✗＋✓ 一樣），下面是細項（數字不到 90% 紅色，90% 以上綠色）：單字模式照目前的考試列出各分數段答了幾題和正確率，每一段都包含比它低的段（名稱跟第二排的按鈕一樣，例如多益 550–780分＝545分以下＋550–780分的字）；閱讀測驗一列一個 test，不累計。「重新統計」只把目前這個模式的 ✗／✓／正確率和細項歸零，其他三個模式不動。只存在本機。
- **X（不用考）**：單字表每個字最右邊、字卡右上角各有一個淡淡的 X，兩個是同一件事。點一下變紅＝這個字不用考，英→中、中→英、聽音和加強複習都不會再出；再點一次取消。只存在各裝置的瀏覽器。

## 架構

- `public/index.html`：整個字卡網頁（單一檔案）。由 Cloudflare Workers Assets 直接提供。
- `public/words.json`：網頁用的單字資料，由 `scripts/build_words.py` 產生，不要手改。
- `src/worker.js`：`POST /api/progress` 把熟練度存進 D1；`GET /api/version` 給網頁判斷要不要自動更新。
- `migrations/`：D1 資料表。

## 發音

網頁播 `public/audio/` 的音檔（Google Cloud Text-to-Speech `en-US-Neural2-F`），所以 iPhone、Android、電腦聽到的都一樣，iPhone 開靜音也聽得到。找不到音檔時才退回瀏覽器內建的英文語音。

- `public/audio/w/`：單字（正常語速 1.0）。播放時會跳過音檔開頭的空白，並預先載好下一張的發音，換字時馬上出聲。
- `public/audio/s/`：每個字的例句（正常語速）。帳號是 Workers Paid，一個網站最多 100,000 個檔案（免費方案是 20,000）；目前約 19,700 個。
- 檔名是單字每個字元的 Unicode 碼位，例如 ice cream → `69-63-65-20-63-72-65-61-6d.mp3`。

新增或修改單字、例句後，重新產生缺的音檔：

```
python scripts/build_words.py
python scripts/make_audio.py          # 只產生還沒有的；改了例句要加 --only 那個字 --force
```

需要 `.dev.vars` 裡有一行 `GOOGLE_TTS_KEY=...`（跟 jplt-study 同一把，只能用 Cloud Text-to-Speech API）。`.dev.vars` 不進 git。

## 單字資料

- `data/source/`：官方 CSV（NGSL 1.2、TSL 1.2、BSL 1.2、NAWL 1.2 的 stats 版，從 https://www.newgeneralservicelist.com 下載）。
- `data/source/cefrj-vocabulary-profile-1.5.csv`、`data/source/octanove-vocabulary-profile-c1c2-1.0.csv`：CEFR 分級字表（來自 GitHub openlanguageprofiles/olp-en-cefrj）。`make_lists.py` 會產生 `data/cefr_a1.txt`…`cefr_c2.txt`：一個字出現在好幾級時算最低那一級；拼法並列的（behavior/behaviour）取第一個；be 動詞變化和縮寫不收。
- `data/ngsl.txt`、`data/tsl.txt`、`data/bsl.txt`、`data/nawl.txt`：`scripts/make_lists.py` 整理出的乾淨清單（照頻率排名，修正 Excel 把 true／false 變成 TRUE／FALSE、TSL 的 Latin-1 編碼）。
- `data/gloss/*.json`：每個字的音標、中文、例句、例句中文（另外整理）。
- 修改後重新產生網頁用的資料：

```
python scripts/build_words.py
```

## 授權

單字表 NGSL 1.2 與 NAWL 1.2（Browne, C., Culligan, B., & Phillips, J.）、TSL 1.2 與 BSL 1.2（Browne, C., & Culligan, B.），
來源 https://www.newgeneralservicelist.com ，依 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 授權。
`data/` 和 `public/words.json` 是由這四份清單衍生，同樣以 CC BY-SA 4.0 釋出。

CEFR 分級：The CEFR-J Wordlist Version 1.5, compiled by Yukio Tono, Tokyo University of Foreign Studies（研究與商業用途免費，需註明出處；著作權屬東京外國語大學投野研究室）；Octanove Vocabulary Profile C1/C2 1.0 by Octanove Labs（CC BY-SA 4.0）。兩者取自 https://github.com/openlanguageprofiles/olp-en-cefrj 。

## 紀錄

- **答對次數**（決定「已熟」）自動存進 D1 的一份共用紀錄（`progress` 表、id = `shared`），電腦和手機打開就同步，不用登入。
- **答錯次數**（加強複習）和**測驗結果**（各模式的 ✗／✓ 次數、正確率和細項）只存在各裝置的瀏覽器，不進 D1，每台裝置各自一份。
- 合併規則：每個字的答對次數兩邊取較大值，所以同步不會讓紀錄變少。連不上時照常練習，下次連上自動合併。
- 這是單人網站：知道網址的人也能看到、改到這份紀錄。
- 考試、單字集、模式、發音、例句這些設定只存在各裝置的瀏覽器。

## 開發與部署

push 到 `main` 就會自動部署（Cloudflare Workers Builds，執行 `npx wrangler deploy`）。
建置紀錄在 Cloudflare 後台：Workers 和 Pages → eng-study → 部署。

```
npm install
npm run db:migrate:local   # 第一次：建立本機測試資料表
npm run dev                # http://127.0.0.1:8787
npm run deploy             # 不經過 GitHub，直接從本機部署
npm run db:migrate         # 新增 migration 後套用到正式資料庫（自動部署不會跑這個）
```

沒有任何 secret。`wrangler.toml` 裡的 D1 database_id 不是秘密。
