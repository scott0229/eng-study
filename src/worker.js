// 靜態網頁（public/）由 Workers Assets 直接回應；這裡只處理 /api/*。
//
// GET  /api/version        → {"id": 這次部署的版本號}，網頁用來判斷要不要自動重新整理。
// GET  /api/me             → {"login": 有沒有設定 Google 登入, "user": {id,name,email} 或 null}
// GET  /api/auth/start     → 轉到 Google 的登入畫面
// POST /api/auth/callback  → Google 登入完把 id_token 送回這裡（form_post），建立登入狀態後轉回首頁
// POST /api/auth/logout    → 登出這台裝置
// POST /api/progress       → 要先登入。body {"marks":{…}, "fsrs":{…}, "prefs":{…}, "pull":true}
//                            跟這個帳號在 D1 裡的紀錄合併；pull 是 true 就回傳合併後的整份紀錄，不然只回 {"ok":true}。
//
// 每個 Google 帳號一份紀錄，各自同步（2026-12-07 起；之前整個網站共用 id = "shared" 那一列，不用登入）。
// 沒登入的裝置不同步，紀錄只留在那台裝置的瀏覽器。舊的 "shared" 那一列留著沒刪，但不再讀寫。
//
// 登入用 Google 的 OpenID Connect，整頁跳轉、不開新視窗（手機加到主畫面也能用），只拿 id_token：
//   /api/auth/start 產生 state 和 nonce（放在只給 /api/auth 的 cookie 裡）→ Google 登入 →
//   Google 用 form_post 把 id_token 送到 /api/auth/callback → 這裡用 Google 公開的金鑰驗簽章，
//   核對 aud（我們的用戶端 ID）、iss、exp、nonce，都對才建立登入狀態。
// 只需要「用戶端 ID」（公開的，放在 wrangler.toml 的 GOOGLE_CLIENT_ID）；沒有用到用戶端密鑰，也沒有任何 secret。
//
// D1 還是只有 progress 這張表（id, data, updated_at），用 id 的開頭分種類，不用改資料表：
//   "u:<Google 的 sub>" → {"profile":{email,name}, "marks":{…}, "fsrs":{…}, "prefs":{…}}   每個帳號一列
//   "s:<登入代碼的 SHA-256>" → {"sub","uid","name","email","exp"}                           每台登入的裝置一列
// 登入代碼是亂數，只放在瀏覽器的 HttpOnly cookie（sid）裡；D1 只存它的雜湊，看得到 D1 也冒用不了。
//
// 每個帳號的紀錄：
//   marks：單字 -> {r: 答對次數}。答錯次數（加強複習）和測驗結果（✗／✓）只存在各裝置，不進 D1（使用者 2026-12-03／12-04 指定）。
//   fsrs ：單字 -> [S, D, 上次作答時間（秒）]，起始狀態多一格到期日（見 public/index.html 的 seedFsrs）。
//   prefs：{again: 剛答錯的字隔幾題, retention: 目標記憶保留率, t: 改的時間（毫秒）}
// 合併規則（送舊資料上來不會讓紀錄倒退，兩台裝置各自練習後也能合在一起）：
//   marks：r 取較大值。
//   fsrs ：真的答過的贏過起始狀態；兩邊都答過，上次作答時間比較晚的贏；兩邊都是起始狀態，留 D1 原本的。
//   prefs：改的時間比較晚的贏。

const USER = "u:", SESSION = "s:";
// 單字：英文字母開頭，可含空白、連字號、撇號、重音字母（ice cream、e-book、o'clock、résumé）
const WORD_KEY = /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9' .\-]{0,31}$/;   // 數字也可以（MP3 player）
const MAX_BODY = 1024 * 1024;
const MAX_KEYS = 12000;                                 // NGSL＋TSL＋BSL＋NAWL＋CEFR A1–C2 不重複約 9850 字，留餘裕
const MAX_COUNT = 1_000_000;
const AGAINS = [5, 10, 20, 30], RETENTIONS = [0.85, 0.9, 0.95];
const S_MIN = 0.001, S_MAX = 36500;

const GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth";
const GOOGLE_JWKS = "https://www.googleapis.com/oauth2/v3/certs";
const GOOGLE_ISS = ["https://accounts.google.com", "accounts.google.com"];
const DAY = 86400;
const SESSION_SEC = 400 * DAY;                          // 登入狀態留 400 天（瀏覽器 cookie 的上限）；有在用就會自動延長
const RENEW_AFTER_SEC = 30 * DAY;
const AUTH_SEC = 600;                                   // 按下登入到 Google 送回來，最多 10 分鐘

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const p = url.pathname;
    if (p === "/api/version") return json({ id: env.CF_VERSION_METADATA?.id || null });
    if (p === "/api/me") return me(request, env);
    if (p === "/api/auth/start") return authStart(request, env, url);
    if (p === "/api/auth/callback") return authCallback(request, env);
    if (p === "/api/auth/logout") return authLogout(request, env, url);
    if (p === "/api/progress") return progress(request, env, url);
    if (p.startsWith("/api/")) return json({ error: "not_found" }, 404);
    return env.ASSETS.fetch(request);
  },
};

/* ---------- 登入 ---------- */

async function me(request, env) {
  const s = await session(request, env);
  const headers = {};
  // 有在用就延長：離上次延長超過 30 天，登入狀態和 cookie 都重新算 400 天
  if (s && s.exp - nowSec() < SESSION_SEC - RENEW_AFTER_SEC) {
    s.exp = nowSec() + SESSION_SEC;
    await put(env, s.key, { sub: s.sub, uid: s.uid, name: s.name, email: s.email, exp: s.exp });
    headers["Set-Cookie"] = cookie("sid", s.sid, { maxAge: SESSION_SEC });
  }
  return json({ login: !!env.GOOGLE_CLIENT_ID, user: s ? { id: s.uid, name: s.name, email: s.email } : null }, 200, headers);
}

function authStart(request, env, url) {
  if (!env.GOOGLE_CLIENT_ID) return json({ error: "login_not_configured" }, 503);
  const state = randomId(16), nonce = randomId(16);
  const q = new URLSearchParams({
    client_id: env.GOOGLE_CLIENT_ID,
    redirect_uri: url.origin + "/api/auth/callback",
    response_type: "id_token",
    response_mode: "form_post",
    scope: "openid email profile",
    state,
    nonce,
    prompt: "select_account",                           // 每次都讓人選帳號：同一台電腦兩個人輪流用時才換得了人
  });
  // Google 是從它的網域 POST 回來的（跨站），所以這顆 cookie 要 SameSite=None 才會一起送回來
  return new Response(null, {
    status: 302,
    headers: {
      Location: GOOGLE_AUTH + "?" + q,
      "Set-Cookie": cookie("auth", state + "." + nonce, { maxAge: AUTH_SEC, sameSite: "None", path: "/api/auth" }),
      "Cache-Control": "no-store",
    },
  });
}

async function authCallback(request, env) {
  const fail = (why) => redirect("/?login=" + why, [cookie("auth", "", { maxAge: 0, sameSite: "None", path: "/api/auth" })]);
  if (request.method !== "POST" || !env.GOOGLE_CLIENT_ID) return fail("failed");
  const text = await request.text();
  if (text.length > 16384) return fail("failed");
  const form = new URLSearchParams(text);
  if (form.get("error")) return fail("cancelled");      // 在 Google 那邊按了取消
  const [state, nonce] = (cookies(request).auth || "").split(".");
  if (!state || !nonce || form.get("state") !== state) return fail("failed");
  let claims = null;
  try { claims = await verifyIdToken(form.get("id_token"), env.GOOGLE_CLIENT_ID, nonce); } catch { claims = null; }
  if (!claims) return fail("failed");

  const profile = { email: str(claims.email, 254), name: str(claims.name, 80) || str(claims.email, 254).split("@")[0] };
  const key = USER + claims.sub;
  const row = await get(env, key);
  const user = row ? cleanUser(row) : emptyUser();
  if (!row || JSON.stringify(row.profile) !== JSON.stringify(profile)) await put(env, key, { profile, ...user });

  const sid = randomId(32);
  await put(env, SESSION + (await sha256hex(sid)), {
    sub: claims.sub, uid: await uidOf(claims.sub), name: profile.name, email: profile.email, exp: nowSec() + SESSION_SEC,
  });
  return redirect("/", [
    cookie("sid", sid, { maxAge: SESSION_SEC }),
    cookie("auth", "", { maxAge: 0, sameSite: "None", path: "/api/auth" }),
  ]);
}

async function authLogout(request, env, url) {
  if (request.method !== "POST") return json({ error: "method_not_allowed" }, 405, { Allow: "POST" });
  if (!sameOrigin(request, url)) return json({ error: "forbidden" }, 403);
  const sid = cookies(request).sid;
  if (sid) await env.DB.prepare("DELETE FROM progress WHERE id = ?1").bind(SESSION + (await sha256hex(sid))).run();
  return json({ ok: true }, 200, { "Set-Cookie": cookie("sid", "", { maxAge: 0 }) });
}

// 這個請求是誰送的：cookie 裡的登入代碼 → D1 裡那一列。沒登入、過期或格式不對都回 null
async function session(request, env) {
  const sid = cookies(request).sid;
  if (!sid || !/^[A-Za-z0-9_-]{20,100}$/.test(sid)) return null;
  const key = SESSION + (await sha256hex(sid));
  const s = await get(env, key);
  if (!s || typeof s.sub !== "string" || !(s.exp > nowSec())) return null;
  return { key, sid, sub: s.sub, uid: str(s.uid, 64), name: str(s.name, 80), email: str(s.email, 254), exp: s.exp };
}

// Google 的 id_token（JWT）：驗簽章，再核對是不是發給我們的、有沒有過期、是不是這次登入要的那一張
let jwks = { keys: null, exp: 0 };
async function googleKeys(force) {
  const now = Date.now();
  if (!force && jwks.keys && now < jwks.exp) return jwks.keys;
  const res = await fetch(GOOGLE_JWKS);
  if (!res.ok) throw new Error("jwks " + res.status);
  const body = await res.json();
  const m = /max-age=(\d+)/.exec(res.headers.get("Cache-Control") || "");
  jwks = { keys: Array.isArray(body.keys) ? body.keys : [], exp: now + Math.min(m ? Number(m[1]) : 3600, DAY) * 1000 };
  return jwks.keys;
}

async function verifyIdToken(token, clientId, nonce) {
  const parts = String(token || "").split(".");
  if (parts.length !== 3) return null;
  let header, claims;
  try {
    header = JSON.parse(new TextDecoder().decode(b64url(parts[0])));
    claims = JSON.parse(new TextDecoder().decode(b64url(parts[1])));
  } catch { return null; }
  if (!header || header.alg !== "RS256" || typeof header.kid !== "string" || !claims) return null;
  let jwk = (await googleKeys(false)).find((k) => k.kid === header.kid);
  if (!jwk) jwk = (await googleKeys(true)).find((k) => k.kid === header.kid);   // Google 換金鑰了：重抓一次
  if (!jwk || jwk.kty !== "RSA") return null;
  const key = await crypto.subtle.importKey(
    "jwk", { kty: "RSA", n: jwk.n, e: jwk.e, alg: "RS256", ext: true },
    { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]
  );
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64url(parts[2]), new TextEncoder().encode(parts[0] + "." + parts[1]));
  if (!ok) return null;
  const now = nowSec();
  if (!GOOGLE_ISS.includes(claims.iss) || claims.aud !== clientId) return null;
  if (!(claims.exp > now - 60) || !(claims.iat < now + 300)) return null;       // 容許一點時鐘誤差
  if (!nonce || claims.nonce !== nonce) return null;
  if (typeof claims.sub !== "string" || !/^[A-Za-z0-9_-]{1,255}$/.test(claims.sub)) return null;
  return claims;
}

/* ---------- 紀錄 ---------- */

async function progress(request, env, url) {
  if (request.method !== "POST") return json({ error: "method_not_allowed" }, 405, { Allow: "POST" });
  // 只收自己網頁送來的請求（擋掉別的網站在瀏覽器裡偷送）
  if (!sameOrigin(request, url)) return json({ error: "forbidden" }, 403);
  const s = await session(request, env);
  if (!s) return json({ error: "signed_out" }, 401);

  const text = await request.text();
  if (text.length > MAX_BODY) return json({ error: "too_large" }, 413);
  let body;
  try { body = JSON.parse(text); } catch { return json({ error: "bad_json" }, 400); }
  const incoming = cleanUser(body);

  const key = USER + s.sub;
  const row = await get(env, key);
  const stored = row ? cleanUser(row) : emptyUser();
  const { merged, changed } = merge(stored, incoming);
  if (!row || changed) await put(env, key, { profile: (row && row.profile) || { email: s.email, name: s.name }, ...merged });
  return json(body && body.pull ? merged : { ok: true });
}

function emptyUser() {
  return { marks: {}, fsrs: {}, prefs: null };
}

function count(x) {
  const n = Math.floor(Number(x));
  return Number.isFinite(n) && n > 0 ? Math.min(n, MAX_COUNT) : 0;
}

// FSRS 的一格：[S, D, 上次作答時間（秒）] 或多一格到期日（起始狀態）。格式或範圍不對就回 null
function cleanFsrs(x) {
  if (!Array.isArray(x) || (x.length !== 3 && x.length !== 4)) return null;
  if (!x.every((v) => typeof v === "number" && Number.isFinite(v))) return null;
  const [s, d, t, due] = x;
  if (!(s >= S_MIN && s <= S_MAX) || !(d >= 1 && d <= 10)) return null;
  if (!Number.isInteger(t) || t < 0 || t > nowSec() + 2 * DAY) return null;
  if (x.length === 4 && (!Number.isInteger(due) || due < 0 || due > 1_000_000)) return null;
  return x.length === 4 ? [s, d, t, due] : [s, d, t];
}

// 只留下格式正確的欄位，其他一律丟掉
function cleanUser(body) {
  const out = emptyUser();
  if (!body || typeof body !== "object") return out;
  const marks = body.marks && typeof body.marks === "object" ? body.marks : {};
  for (const k of Object.keys(marks).slice(0, MAX_KEYS)) {
    const m = marks[k];
    if (!WORD_KEY.test(k) || !m || typeof m !== "object") continue;
    const r = count(m.r);
    if (r) out.marks[k] = { r };
  }
  const fsrs = body.fsrs && typeof body.fsrs === "object" ? body.fsrs : {};
  for (const k of Object.keys(fsrs).slice(0, MAX_KEYS)) {
    if (!WORD_KEY.test(k)) continue;
    const x = cleanFsrs(fsrs[k]);
    if (x) out.fsrs[k] = x;
  }
  const p = body.prefs;
  if (p && typeof p === "object" && AGAINS.includes(p.again) && RETENTIONS.includes(p.retention)) {
    const t = Math.floor(Number(p.t));
    out.prefs = { again: p.again, retention: p.retention, t: Number.isFinite(t) && t > 0 ? Math.min(t, Date.now() + 2 * DAY * 1000) : 0 };
  }
  return out;
}

// a 是 D1 裡的、b 是送上來的：回傳要留哪一個（規則見最上面）
function pickFsrs(a, b) {
  if (!a) return b;
  const aSeed = a.length > 3, bSeed = b.length > 3;
  if (aSeed !== bSeed) return aSeed ? b : a;
  if (aSeed) return a;
  return b[2] > a[2] ? b : a;
}

function merge(stored, incoming) {
  const merged = { marks: { ...stored.marks }, fsrs: { ...stored.fsrs }, prefs: stored.prefs };
  let changed = false;
  for (const [k, m] of Object.entries(incoming.marks)) {
    const a = merged.marks[k] || { r: 0 };
    const r = Math.max(a.r, m.r);
    if (r !== a.r) { merged.marks[k] = { r }; changed = true; }
  }
  for (const [k, x] of Object.entries(incoming.fsrs)) {
    const keep = pickFsrs(merged.fsrs[k], x);
    if (keep !== merged.fsrs[k]) { merged.fsrs[k] = keep; changed = true; }
  }
  if (incoming.prefs && (!merged.prefs || incoming.prefs.t > merged.prefs.t)) { merged.prefs = incoming.prefs; changed = true; }
  return { merged, changed };
}

/* ---------- 小工具 ---------- */

async function get(env, id) {
  const row = await env.DB.prepare("SELECT data FROM progress WHERE id = ?1").bind(id).first();
  if (!row) return null;
  try { return JSON.parse(row.data); } catch { return null; }
}

async function put(env, id, data) {
  await env.DB.prepare(
    "INSERT INTO progress (id, data, updated_at) VALUES (?1, ?2, ?3) " +
      "ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at"
  )
    .bind(id, JSON.stringify(data), Date.now())
    .run();
}

function nowSec() { return Math.floor(Date.now() / 1000); }
function str(x, max) { return typeof x === "string" ? x.slice(0, max) : ""; }

// 有 Origin 就要是自己的網域（瀏覽器的 POST 一定會帶）
function sameOrigin(request, url) {
  const origin = request.headers.get("Origin");
  return !origin || origin === url.origin;
}

function cookies(request) {
  const out = {};
  for (const part of (request.headers.get("Cookie") || "").split(";")) {
    const i = part.indexOf("=");
    if (i > 0) out[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
  return out;
}

function cookie(name, value, { maxAge, sameSite = "Lax", path = "/" }) {
  return `${name}=${value}; Path=${path}; Max-Age=${maxAge}; HttpOnly; Secure; SameSite=${sameSite}`;
}

function redirect(location, setCookies = []) {
  const headers = new Headers({ Location: location, "Cache-Control": "no-store" });
  for (const c of setCookies) headers.append("Set-Cookie", c);
  return new Response(null, { status: 303, headers });
}

function b64url(s) {
  const bin = atob(String(s).replace(/-/g, "+").replace(/_/g, "/"));
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function randomId(bytes) {
  const a = crypto.getRandomValues(new Uint8Array(bytes));
  let s = "";
  for (const b of a) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

async function sha256hex(s) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// 給網頁分辨「這台裝置上的紀錄是誰的」用的代號：從 sub 算出來，不直接把 sub 給網頁
async function uidOf(sub) {
  return (await sha256hex("eng-study:" + sub)).slice(0, 16);
}

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...headers },
  });
}
