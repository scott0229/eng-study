// 靜態網頁（public/）由 Workers Assets 直接回應；這裡只處理 /api/*。
//
// GET  /api/version   → {"id": 這次部署的版本號}，網頁用來判斷要不要自動重新整理。
// POST /api/progress  → body {"marks":{"invoice":{"r":1,"w":3}}, "right":n, "wrong":n}
//                       跟 D1 裡的紀錄合併後回傳合併結果。
//
// 這是單人網站（跟 jplt-study 一樣）：整個網站共用一份紀錄（id = "shared"），不需要登入。
// 代價是知道網址的人也能看到、改到這份紀錄。
//
// 合併規則：每個字的記得(r)、不熟(w)各取較大值，總數也取較大值。
// 所以送舊資料上來不會讓紀錄變少，電腦和手機各自練習後也能合在一起。
// c＝從「常忘字」移除時的 w（網頁只看 w − c），也取較大值、不超過 w，所以移除也能同步。
// rightBase／wrongBase＝把「測驗結果」歸零當下的 right／wrong，同樣取較大值、不超過 right／wrong。

const SHARED_ID = "shared";
// 單字：英文字母開頭，可含空白、連字號、撇號、重音字母（ice cream、e-book、o'clock、résumé）
const WORD_KEY = /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' .\-]{0,31}$/;
const MAX_BODY = 1024 * 1024;
const MAX_KEYS = 6000;                                  // NGSL 2809 + TSL 1250 + BSL 新字 1169 = 5228，留餘裕
const MAX_COUNT = 1_000_000;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/version") return json({ id: env.CF_VERSION_METADATA?.id || null });
    if (url.pathname === "/api/progress") return progress(request, env, url);
    if (url.pathname.startsWith("/api/")) return json({ error: "not_found" }, 404);
    return env.ASSETS.fetch(request);
  },
};

async function progress(request, env, url) {
  if (request.method !== "POST") {
    return json({ error: "method_not_allowed" }, 405, { Allow: "POST" });
  }
  // 只收自己網頁送來的請求（擋掉別的網站在瀏覽器裡偷送；擋不了直接用程式送）
  const origin = request.headers.get("Origin");
  if (origin && origin !== url.origin) return json({ error: "forbidden" }, 403);

  const text = await request.text();
  if (text.length > MAX_BODY) return json({ error: "too_large" }, 413);
  let incoming;
  try {
    incoming = clean(JSON.parse(text));
  } catch {
    return json({ error: "bad_json" }, 400);
  }

  const row = await env.DB.prepare("SELECT data FROM progress WHERE id = ?1").bind(SHARED_ID).first();
  const stored = row ? clean(safeParse(row.data)) : empty();
  const { merged, changed } = merge(stored, incoming);

  if (!row || changed) {
    await env.DB.prepare(
      "INSERT INTO progress (id, data, updated_at) VALUES (?1, ?2, ?3) " +
        "ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at"
    )
      .bind(SHARED_ID, JSON.stringify(merged), Date.now())
      .run();
  }
  return json(merged);
}

function empty() {
  return { marks: {}, right: 0, wrong: 0, rightBase: 0, wrongBase: 0 };
}

function count(x) {
  const n = Math.floor(Number(x));
  return Number.isFinite(n) && n > 0 ? Math.min(n, MAX_COUNT) : 0;
}

// 只留下格式正確的欄位，其他一律丟掉
function clean(body) {
  const out = empty();
  if (!body || typeof body !== "object") return out;
  const marks = body.marks && typeof body.marks === "object" ? body.marks : {};
  for (const k of Object.keys(marks).slice(0, MAX_KEYS)) {
    const m = marks[k];
    if (!WORD_KEY.test(k) || !m || typeof m !== "object") continue;
    const r = count(m.r), w = count(m.w), c = Math.min(count(m.c), w);
    if (r || w) out.marks[k] = c ? { r, w, c } : { r, w };
  }
  out.right = count(body.right);
  out.wrong = count(body.wrong);
  out.rightBase = Math.min(count(body.rightBase), out.right);
  out.wrongBase = Math.min(count(body.wrongBase), out.wrong);
  return out;
}

function merge(stored, incoming) {
  const merged = {
    marks: { ...stored.marks },
    right: stored.right, wrong: stored.wrong, rightBase: stored.rightBase, wrongBase: stored.wrongBase,
  };
  let changed = false;
  for (const [k, m] of Object.entries(incoming.marks)) {
    const a = merged.marks[k] || { r: 0, w: 0 };
    const r = Math.max(a.r, m.r), w = Math.max(a.w, m.w);
    const c = Math.min(w, Math.max(a.c || 0, m.c || 0));
    if (r !== a.r || w !== a.w || c !== (a.c || 0)) {
      merged.marks[k] = c ? { r, w, c } : { r, w };
      changed = true;
    }
  }
  if (incoming.right > merged.right) { merged.right = incoming.right; changed = true; }
  if (incoming.wrong > merged.wrong) { merged.wrong = incoming.wrong; changed = true; }
  const rb = Math.min(merged.right, Math.max(merged.rightBase, incoming.rightBase));
  const wb = Math.min(merged.wrong, Math.max(merged.wrongBase, incoming.wrongBase));
  if (rb !== merged.rightBase || wb !== merged.wrongBase) { merged.rightBase = rb; merged.wrongBase = wb; changed = true; }
  return { merged, changed };
}

function safeParse(s) {
  try { return JSON.parse(s); } catch { return null; }
}

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...headers },
  });
}
