// Cricket Shorts control Worker (Cloudflare free plan).
// Telegram bot brain + GitHub Actions trigger + watchdog + trend scout + auto cleanup.
// Secrets: TG_TOKEN, GH_TOKEN, ADMIN_KEY   Vars: CHAT_ID, REPO   KV: STATE

const GH = "https://api.github.com";
const FEATURED = /(india|ind\b)/i;   // only India men's matches matter (user rule 2026-11-16)

// ---- content rule (user, 2026-11-16): ONLY India senior MEN's team match moments that can go big.
// Mirror of pipeline/filter.py; keep both in sync.
const WOMEN_RX = new RegExp("\\bwomen'?s?\\b|mahila|महिला|\\bwoman\\b|\\bladies\\b|\\bgirls?\\b|\\bwpl\\b|\\bw(omen)?\\s?t20\\b|" +
  "\\b(ind|aus|eng|sa|rsa|nz|pak|sl|ban|wi|zim|ire|afg|sco|ned|uae|tha|nep|usa)\\s?-?\\s?w\\b|" +
  "\\b(mandhana|harmanpreet|shafali|jemimah|deepti|richa ghosh|renuka|vastrakar|radha yadav|shreyanka|titas|arundhati|amanjot|" +
  "pratika|kranti goud|sree charani|charani|yastika|harleen|uma chetry|sneh rana|rajeshwari|mithali|jhulan|kashvee|minnu mani|" +
  "saika|shabnam|tejal|dayalan|hemalatha|sajana|asha sobhana|meghna|nallapureddy|bhavana|vaishnavi|g trisha|gongadi)\\b", "i");
const NOT_SENIOR = /\bu-?\s?19\b|under[- ]?19|\bu-?\s?23\b|\bindia a\b|\bind a\b|\bemerging\b|\branji\b|duleep|vijay hazare|mushtaq ali|\bsmat\b|\birani\b|deodhar|cooch behar|domestic|\bipl\b|premier league|\blegends?\b|masters league|\bblind\b|\bdeaf\b|divyang|wheelchair|disabilit|\bveterans?\b|\bschool\b|\bcounty\b|\bclub\b|\bacademy\b|\bnca\b|\bstate\b|\bzone\b|\blions\b|\bbbl\b|\bpsl\b|\bcpl\b|\bsa20\b|\bilt20\b|the hundred|\bmlc\b|\blpl\b|\bkkr\b|\bcsk\b|\brcb\b|\bmi\b|\bsrh\b|\bdc\b|\bpbks\b|\brr\b|\bgt\b|\blsg\b/i;
const INDIA_RX = /\b(ind|india)\s*(vs?|v)\.?\s|\s(vs?|v)\.?\s*(ind|india)\b|\bmen in blue\b/i;   // India must be one of the two teams
const STAR_RX = /\b(virat kohli|kohli|rohit sharma|rohit|shubman gill|gill|jasprit bumrah|bumrah|rishabh pant|pant|hardik pandya|hardik|ravindra jadeja|jadeja|suryakumar|surya|kl rahul|rahul|shreyas iyer|iyer|yashasvi jaiswal|jaiswal|abhishek sharma|tilak varma|tilak|sanju samson|samson|mohammed siraj|siraj|mohammed shami|shami|kuldeep yadav|kuldeep|axar patel|axar|arshdeep|varun chakravarthy|varun|rinku|washington sundar|nitish kumar reddy|nitish reddy|ashwin|dhoni|sachin|yuvraj|arshdeep singh|harshit rana|prasidh krishna|prasidh|dhruv jurel|jurel|ishan kishan|kishan|ruturaj gaikwad|ruturaj|shivam dube|dube|yash thakur|naman dhir|anshul kamboj|gurnoor brar|auqib nabi|avesh khan|mukesh kumar|ravi bishnoi|bishnoi|sai sudharsan|padikkal|karun nair|sarfaraz|akash deep|shardul thakur|shardul|harshit|nitish kumar|riyan parag|jitesh sharma|vaibhav arora|mayank yadav)\b/i;
const BIG_RX = /century|hundred|\bton\b|fifty|half[- ]century|five[- ]?(for|fer|wicket)|fifer|\b5\/\d|hat[- ]?trick|match[- ]winning|last over|final over|super over|last ball|\bfinal\b|world cup|record|sixes|\bsix\b|catch|stunner|blinder|bowled|yorker|wickets?\b|thriller|\bwins?\b|\bwon\b|\b\d{2,3}\*?\b/i;
const MATCH_HL = /\bvs?\.?\b.*highlights|highlights.*\bvs?\.?\b/i;
const NOT_MOMENT = /press conference|presser|interview|podcast|preview|reaction|training|nets|practice|full match|trailer|promo|vlog|behind the scenes|\bbts\b|quiz|speech|tribute|dressing room|fans|felicitat|presenting|presentation|cap no|\bcap\b|award ceremony|photoshoot|arrival|departure|travel/i;
const fixT = (t) => String(t || "").replace(/\\u0026|&amp;/g, "&");
const indiaMen = (t) => { t = fixT(t); return !!t && !WOMEN_RX.test(t) && !NOT_SENIOR.test(t) && (INDIA_RX.test(t) || STAR_RX.test(t)); };
const famous = (t) => indiaMen(t) && !NOT_MOMENT.test(t) && (STAR_RX.test(t) || BIG_RX.test(t) || MATCH_HL.test(t));
// evergreen bar is higher: a star AND a big moment word (a genuinely famous India men moment)
const classic = (t) => famous(t) && STAR_RX.test(t) && /century|hundred|\bton\b|five[- ]?(for|fer|wicket)|fifer|hat[- ]?trick|match[- ]winning|last over|last ball|super over|\bfinal\b|world cup|record|\b1\d\d\*?\b|sixes/i.test(t);

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const p = url.pathname;
    try {
      if (p === `/tg/${await hook(env)}` && req.method === "POST") {
        if (req.headers.get("x-telegram-bot-api-secret-token") !== (await hook(env))) return new Response("no", { status: 403 });
        const upd = await req.json();
        ctx.waitUntil(onUpdate(upd, env));
        return new Response("ok");
      }
      if (p.startsWith("/f/")) return serveFile(p, url, env);
      if (p === "/privacy") return new Response(PRIVACY_HTML, { headers: { "content-type": "text/html; charset=utf-8" } });
      if (p === "/terms") return new Response(TERMS_HTML, { headers: { "content-type": "text/html; charset=utf-8" } });
      if (p === "/" || p === "/home") return new Response(HOME_HTML, { headers: { "content-type": "text/html; charset=utf-8" } });
      if (p === "/setup") {
        if (url.searchParams.get("k") !== env.ADMIN_KEY) return new Response("no", { status: 403 });
        return json(await setup(env, url.origin));
      }
      if (p.startsWith("/api/")) {
        if (req.headers.get("x-admin-key") !== env.ADMIN_KEY) return new Response("no", { status: 403 });
        return api(req, env, p.slice(5), ctx);
      }
      if (p === "/") return new Response("Cricket Shorts bot is running 🏏", { headers: { "content-type": "text/plain; charset=utf-8" } });
      return new Response("not found", { status: 404 });
    } catch (e) {
      return new Response("err " + e.message, { status: 500 });
    }
  },
  async scheduled(ev, env, ctx) {
    const d = new Date(ev.scheduledTime);
    const m = d.getUTCMinutes(), h = d.getUTCHours(), dow = d.getUTCDay();
    ctx.waitUntil((async () => {
      await safe(() => watchdog(env));
      if (m % 30 === 0) await safe(() => liveScout(env));
      if (m % 30 === 15 || (m % 30 === 0 && (await isIndiaDay(env)))) await safe(() => sourceScout(env));
      if (h === 3 && m === 30) await safe(() => health(env));
      if (h === 3 && m === 0) await safe(() => learn(env));                 // 08:30 IST: views/likes -> ranking + slot bias
      if ((h === 4 || h === 9) && m === 30) await safe(() => evergreen(env));
      if (m === 45 && h % 6 === 1) await safe(() => claimWatch(env));       // every 6h: copyright claim / block check   // 10:00 & 15:00 IST: no fresh match? use classics             // 09:00 IST daily check
      await safe(() => postSlot(env, d));
      if (m === 0) await safe(() => cleanup(env));
      if (m === 0 && h % 3 === 0) await safe(() => trendScout(env));
      if (dow === 1 && h === 4 && m === 30) await safe(() => weekly(env));   // Mon 10:00 IST
    })());
  },
};

const safe = async (f) => { try { await f(); } catch (e) { console.log("cron err", e.message); } };
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json" } });
async function hook(env) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("tg:" + env.ADMIN_KEY));
  return [...new Uint8Array(b)].slice(0, 12).map((x) => x.toString(16).padStart(2, "0")).join("");
}
const rid = () => [...crypto.getRandomValues(new Uint8Array(6))].map((x) => x.toString(16).padStart(2, "0")).join("");

// ---------------------------------------------------------------- Telegram helpers
async function tg(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/${method}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  return r.json();
}
const say = (env, text, extra = {}) => tg(env, "sendMessage", { chat_id: env.CHAT_ID, text, disable_web_page_preview: true, ...extra });

async function setup(env, origin) {
  const h = await hook(env);
  const a = await tg(env, "setWebhook", { url: `${origin}/tg/${h}`, secret_token: h, allowed_updates: ["message", "callback_query"], drop_pending_updates: true });
  const b = await tg(env, "setMyCommands", { commands: [
    { command: "status", description: "Kya chal raha hai" },
    { command: "trend", description: "Abhi trending cricket" },
    { command: "queue", description: "Ready videos (approve baaki)" },
    { command: "templates", description: "Saare styles" },
    { command: "alerts", description: "Match alerts on/off" },
    { command: "clean", description: "Storage abhi saaf karo" },
    { command: "help", description: "Kaise use kare" },
  ] });
  return { webhook: a, commands: b };
}

// ---------------------------------------------------------------- GitHub helpers
async function gh(env, path, opt = {}) {
  const r = await fetch(GH + path, {
    ...opt,
    headers: { authorization: `Bearer ${env.GH_TOKEN}`, "user-agent": "cricket-shorts-worker", accept: "application/vnd.github+json", ...(opt.headers || {}) },
  });
  if (r.status === 204) return {};
  const t = await r.text();
  try { return JSON.parse(t); } catch { return { status: r.status, text: t }; }
}
const dispatch = (env, wf, inputs) =>
  gh(env, `/repos/${env.REPO}/actions/workflows/${wf}/dispatches`, { method: "POST", body: JSON.stringify({ ref: "main", inputs }) });

async function getJob(env, id) { return (await env.STATE.get("job:" + id, "json")) || null; }
async function putJob(env, j) { await env.STATE.put("job:" + j.id, JSON.stringify(j)); }

async function startRender(env, job) {
  job.id = job.id || "j" + new Date().toISOString().slice(5, 16).replace(/[-T:]/g, "") + rid().slice(0, 3);
  job.max = job.max || 3;
  await putJob(env, { id: job.id, status: "queued", job, at: Date.now() });
  const r = await dispatch(env, "render.yml", { job: JSON.stringify(job) });
  return { id: job.id, r };
}

// ---------------------------------------------------------------- Telegram brain
const HELP = `🏏 *Cricket Shorts Bot*

• YouTube/Insta/X link bhejo → main best moments dhundh ke 3 shorts bana dunga
• Ya video seedha bhejo (2GB tak)
• Link ke saath details: \`link | Suryakumar Yadav | IND v NZ 2nd T20I\`
• Har video pe: ✅ Upload · 🔁 Naya style · ❌ Hatao

/status /trend /queue /templates /alerts /clean
/autopilot on|off · /autoupload on|off · /channels · /schedule · /blocked`;

async function onUpdate(u, env) {
  if (u.callback_query) return onButton(u.callback_query, env);
  const msg = u.message;
  if (!msg || String(msg.chat.id) !== String(env.CHAT_ID)) return;   // only the owner
  const text = (msg.text || msg.caption || "").trim();
  const file = msg.video || (msg.document && /video/.test(msg.document.mime_type || "") ? msg.document : null);
  if (file) {
    if (file.file_size > 2000 * 1024 * 1024) return say(env, "⚠️ Video 2GB se badi hai. Thoda chhota (720p) bhejo.");
    const big = file.file_size > 19 * 1024 * 1024;   // Bot API getFile stops at 20MB; bigger files go via MTProto in Actions
    const [player, match] = text.split("|").map((s) => s && s.trim());
    const { id } = await startRender(env, { source: big ? `tgbig:${msg.chat.id}:${msg.message_id}` : "tg:" + file.file_id, player, match });
    return say(env, `🎬 Mil gaya! Render shuru (${id}). Ready hote hi preview bhejunga.`);
  }
  const link = text.match(/https?:\/\/\S+/);
  if (link) {
    const rest = text.replace(link[0], "").split("|").map((s) => s.trim()).filter(Boolean);
    const tpl = (text.match(/style=(\w+)/) || [])[1];
    const { id, r } = await startRender(env, { source: link[0], player: rest[0], match: rest[1], template: tpl || "auto" });
    return say(env, r && r.message ? `❌ GitHub ne mana kiya: ${r.message}` : `🎬 Link mil gaya! Render shuru (${id}), 5-10 min.`);
  }
  const cmd = text.split(/\s+/)[0].toLowerCase().replace(/@.*/, "");
  if (cmd === "/start" || cmd === "/help") return say(env, HELP, { parse_mode: "Markdown" });
  if (cmd === "/status") return say(env, await statusText(env));
  if (cmd === "/trend") return say(env, await trendText(env));
  if (cmd === "/queue") return queue(env);
  if (cmd === "/templates") return say(env, "🎨 Styles (auto chunta hai moment ke hisaab se):\npro_v2 · wait_for_it · velocity · stump_freeze · rate_this · stat_reveal · last_over · meme_cut · cinematic · then_now\n\nKhud chunna ho: link ke saath style=velocity");
  if (cmd === "/alerts") {
    const on = !/off/i.test(text);
    await env.STATE.put("cfg:alerts", on ? "on" : "off");
    return say(env, on ? "🔔 Match alerts ON" : "🔕 Match alerts OFF");
  }
  if (cmd === "/autopilot") {
    const on = !/off/i.test(text);
    await env.STATE.put("cfg:autopilot", on ? "on" : "off");
    return say(env, on ? "⚡ Autopilot ON: official highlights khud uthake, edit karke upload karunga." : "⏸ Autopilot OFF: sirf tumhare bheje link/video banenge.");
  }
  if (cmd === "/autoupload") {
    const on = !/off/i.test(text);
    await env.STATE.put("cfg:autoupload", on ? "on" : "off");
    return say(env, on ? "📤 Auto-upload ON" : "✋ Auto-upload OFF: autopilot videos sirf preview tak.");
  }
  if (cmd === "/schedule") {
    const q = (await env.STATE.get("upq", "json")) || [];
    const ist = new Date(Date.now() + 5.5 * 3600e3), india = await isIndiaDay(env);
    const fmt = (k) => TIMETABLE[k].slice().sort((x, y) => x[1] - y[1]).map((x) => x[0]).join(", ");
    return say(env, `🗓 Upload time table (IST, India viewers ke peak time)\nMon-Thu: ${fmt("weekday")}\nFri: ${fmt("fri")}\nSat-Sun: ${fmt("weekend")}\n(pehle wale time sabse best; normal din top ${UP_DAILY}, India match ke din sab ${UP_DAILY_INDIA})\n\nAaj: ${slotsFor(ist, india ? UP_DAILY_INDIA : UP_DAILY).join(", ")}${india ? " 🇮🇳 India match day" : ""}\nQueue me: ${q.length}`);
  }
  if (cmd === "/channels") return say(env, "📺 Autopilot in channels pe nazar rakhta hai:\n" + SOURCES.map((c) => "• " + c.name).join("\n") + `\n\nRoz max ${AUTO_DAILY} highlights, har ek se ${AUTO_MAX} shorts.`);
  if (cmd === "/blocked") {
    if (/clear/i.test(text)) { await env.STATE.put("blocked_sources", "[]"); await env.STATE.put("blocked_owners", "[]"); return say(env, "✅ Blocked list saaf."); }
    const b = (await env.STATE.get("blocked_sources", "json")) || [], o = (await env.STATE.get("blocked_owners", "json")) || [];
    if (!b.length && !o.length) return say(env, "✅ Abhi tak koi copyright claim nahi. Koi source blocked nahi.");
    const ist = (t) => new Date(t + 5.5 * 3600e3).toISOString().slice(5, 16).replace("T", " ");
    return say(env, "🚫 Blocked sources (claim ke baad autopilot inhe use nahi karega)\n" +
      b.slice(-15).reverse().map((x) => `• ${ist(x.at)} · ${x.owner || "source"} · ${(x.title || "").slice(0, 60)}\n  ${x.reason}${x.url && !/token=/.test(x.url) ? " · " + x.url : ""}`).join("\n") +
      (o.length ? `\n\nPoore channel band: ${o.join(", ")}` : "") + "\n\nSab hatane ke liye: /blocked clear", { disable_web_page_preview: true });
  }
  if (cmd === "/clean") { const n = await cleanup(env, true); return say(env, `🧹 Safai ho gayi: ${n} purane items delete.`); }
  if (text) return say(env, "Link ya video bhejo, ya /help 🙂");
}

async function onButton(q, env) {
  if (String(q.from.id) !== String(env.CHAT_ID)) return;
  const [act, jid, n] = (q.data || "").split("|");
  const job = await getJob(env, jid);
  const ans = (t) => tg(env, "answerCallbackQuery", { callback_query_id: q.id, text: t });
  if (!job || !job.items) return ans("Ye video ab storage me nahi hai");
  const item = job.items[+n];
  const mark = (t) => tg(env, "editMessageReplyMarkup", { chat_id: env.CHAT_ID, message_id: q.message.message_id,
    reply_markup: { inline_keyboard: [[{ text: t, callback_data: "noop" }]] } });
  if (act === "up") {
    const r = await dispatch(env, "publish.yml", { job_id: jid, index: String(n) });
    await mark("⏳ Upload ho raha hai...");
    return ans(r && r.message ? "GitHub error: " + r.message : "Upload shuru 🚀");
  }
  if (act === "re") {
    const base = job.job || {};
    await startRender(env, { ...base, id: undefined, moments: [item.moment], template: "auto", avoid: item.template, max: 1 });
    await mark("🔁 Naya style ban raha hai...");
    return ans("Naya style aa raha hai");
  }
  if (act === "rj") {
    await deleteAsset(env, job.tag, item.file);
    item.rejected = true; await putJob(env, job);
    await tg(env, "deleteMessage", { chat_id: env.CHAT_ID, message_id: q.message.message_id });
    return ans("Hata diya 🗑");
  }
  return ans("");
}

async function statusText(env) {
  const runs = await gh(env, `/repos/${env.REPO}/actions/runs?per_page=5`);
  const rel = await gh(env, `/repos/${env.REPO}/releases?per_page=100`);
  const live = (runs.workflow_runs || []).filter((r) => r.status !== "completed").length;
  const last = (runs.workflow_runs || [])[0];
  const outs = (Array.isArray(rel) ? rel : []).filter((r) => r.tag_name.startsWith("out-"));
  const mb = outs.reduce((s, r) => s + r.assets.reduce((a, x) => a + x.size, 0), 0) / 1048576;
  return `📊 Status
• Chal rahe render/upload: ${live}
• Storage me: ${outs.length} batch, ${mb.toFixed(0)} MB (24h baad auto delete)
• Last run: ${last ? `${last.name} → ${last.conclusion || last.status}` : "koi nahi"}
• Upload queue: ${((await env.STATE.get("upq", "json")) || []).length} (agla slot /schedule)
• Autopilot: ${(await env.STATE.get("cfg:autopilot")) === "off" ? "OFF" : "ON"} · aaj ${(await env.STATE.get("auto:" + new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 10))) || 0}/${AUTO_DAILY} · auto-upload ${(await env.STATE.get("cfg:autoupload")) === "off" ? "OFF" : "ON"}`;
}

async function queue(env) {
  const list = await env.STATE.list({ prefix: "job:" });
  let c = 0;
  for (const k of list.keys) {
    const j = await env.STATE.get(k.name, "json");
    if (!j || !j.items) continue;
    j.items.forEach((it, i) => { if (!it.rejected && !(j.uploaded || {})[i]) c++; });
  }
  return say(env, c ? `📥 ${c} video approve ke liye pending. Upar preview me ✅ dabao.` : "✅ Queue khali hai.");
}

// ---------------------------------------------------------------- API for GitHub Actions
async function api(req, env, path, ctx) {
  if (path.startsWith("tg/")) {   // stream multipart straight to Telegram, adding chat_id
    const method = path.slice(3);
    const ct = req.headers.get("content-type") || "";
    let body = req.body;
    if (ct.includes("multipart")) {
      const f = await req.formData(); f.set("chat_id", env.CHAT_ID); body = f;
      const r = await fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/${method}`, { method: "POST", body });
      return new Response(r.body, { status: r.status });
    }
    const o = ct.includes("json") ? await req.json() : {};
    return json(await tg(env, method, { chat_id: env.CHAT_ID, ...o }));
  }
  if (path.startsWith("tgfile/")) {
    const f = await tg(env, "getFile", { file_id: decodeURIComponent(path.slice(7)) });
    if (!f.ok) return json(f, 404);
    const r = await fetch(`https://api.telegram.org/file/bot${env.TG_TOKEN}/${f.result.file_path}`);
    return new Response(r.body, { status: r.status });
  }
  if (path === "history") {
    if (req.method === "POST") { await env.STATE.put("history", JSON.stringify((await req.json()).templates || [])); return json({ ok: 1 }); }
    return json({ templates: (await env.STATE.get("history", "json")) || [] });
  }
  if (path === "tgmt") {   // MTProto creds for Actions to fetch >20MB files sent to the bot
    if (!env.TG_API_ID || !env.TG_API_HASH) return json({ error: "not set" }, 404);
    return json({ api_id: env.TG_API_ID, api_hash: env.TG_API_HASH, bot_token: env.TG_TOKEN });
  }
  if (path === "ytaccess") {
    if (!env.YT_REFRESH_TOKEN) return json({ error: "not connected" }, 404);
    const r = await fetch("https://oauth2.googleapis.com/token", { method: "POST",
      body: new URLSearchParams({ client_id: env.YT_CLIENT_ID, client_secret: env.YT_CLIENT_SECRET,
        refresh_token: env.YT_REFRESH_TOKEN, grant_type: "refresh_token" }) });
    const t = await r.json();
    return t.access_token ? json({ access_token: t.access_token, expires_in: t.expires_in }) : json({ error: t.error || "token" }, 502);
  }
  if (path === "ytcheck") {   // which channel the token uploads to (no secrets returned)
    if (!env.YT_REFRESH_TOKEN) return json({ connected: false });
    const t = await (await fetch("https://oauth2.googleapis.com/token", { method: "POST",
      body: new URLSearchParams({ client_id: env.YT_CLIENT_ID, client_secret: env.YT_CLIENT_SECRET,
        refresh_token: env.YT_REFRESH_TOKEN, grant_type: "refresh_token" }) })).json();
    if (!t.access_token) return json({ connected: false, error: t.error });
    const c = await (await fetch("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true",
      { headers: { authorization: "Bearer " + t.access_token } })).json();
    const it = (c.items || [])[0];
    return json({ connected: !!it, title: it && it.snippet.title, handle: it && it.snippet.customUrl });
  }
  if (path === "selftest") {
    const u = await gh(env, "/user"); const b = await tg(env, "getMe", {});
    const kv = await env.STATE.get("history");
    return json({ github: u.login || u.message, telegram: b.ok ? b.result.username : b.description, kv: kv !== undefined });
  }
  if (path === "requeue" && req.method === "POST") {
    const r = await req.json();
    const q = (await env.STATE.get("upq", "json")) || [];
    q.push({ job: r.job, index: r.index, at: Date.now(), q: 99, platforms: r.platforms, carry: true });   // carried items go first tomorrow
    await env.STATE.put("upq", JSON.stringify(q));
    for (const p of String(r.platforms).split(",")) await env.STATE.put(`limit:${p}:${istDay()}`, "1", { expirationTtl: 2 * 86400 });
    return json({ ok: 1 });
  }
  if (path === "export") {
    const out = {}; let cursor;
    do {
      const l = await env.STATE.list({ cursor }); cursor = l.list_complete ? null : l.cursor;
      for (const k of l.keys) out[k.name] = await env.STATE.get(k.name);
    } while (cursor);
    return json({ at: Date.now(), kv: out });
  }
  if (path === "import" && req.method === "POST") {
    const d = await req.json(); let n = 0;
    for (const [k, v] of Object.entries(d.kv || {})) if (v !== null && !(await env.STATE.get(k))) { await env.STATE.put(k, v); n++; }
    return json({ restored: n });
  }
  if (path === "blocked" && req.method === "POST") return json(await markBlocked(env, await req.json()));
  if (path === "blocked") return json({ sources: (await env.STATE.get("blocked_sources", "json")) || [], owners: (await env.STATE.get("blocked_owners", "json")) || [] });
  if (path === "claimwatch") return json(await claimWatch(env));
  if (path === "evergreenrun") { await evergreen(env, true); return json({ ok: true }); }
  if (path === "bccitest") return json((await bcciList()).map((v) => ({ id: v.id, title: v.title, secs: v.secs, h: Math.round(v.hours), ok: bcciOk(v) })));
  if (path === "evergreentest") {
    const qy = new URL(req.url).searchParams.get("q") || EVERGREEN_Q[0];
    const html = await (await fetch("https://www.youtube.com/results?sp=EgIQAQ%253D%253D&search_query=" + encodeURIComponent(qy), {
      headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "accept-language": "en-US,en;q=0.9" } })).text();
    return json(parseSearch(html).map((v) => ({ ...v, ok: OFFICIAL.test((v.owner || "").trim()) && v.secs >= 180 && v.secs <= 2400 && HL.test(v.title) && !NOT_HL.test(v.title) && classic(v.title) })));
  }
  if (path === "scouttest") {
    const ch = new URL(req.url).searchParams.get("h") || "SonySportsNetwork";
    const html = await (await fetch(`https://www.youtube.com/@${ch}/videos`, { headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "accept-language": "en-US,en;q=0.9" } })).text();
    return json(parseVideos(html).map((v) => ({ ...v, hl: HL.test(v.title) && !NOT_HL.test(v.title) })));
  }
  if (path === "perf") return json((await env.STATE.get("perf", "json")) || { bias: {} });
  if (path === "learn") return json(await learn(env));
  if (path === "posted") {   // duplicate guard: player|event|type keys posted in the last 7 days
    const l = ((await env.STATE.get("posted", "json")) || []).filter((x) => Date.now() - x.at < 7 * 86400e3);
    if (req.method === "POST") {
      for (const k of (await req.json()).keys || []) if (k && !l.some((x) => x.k === k)) l.push({ k, at: Date.now() });
      await env.STATE.put("posted", JSON.stringify(l.slice(-300))); return json({ ok: 1 });
    }
    return json({ keys: l.map((x) => x.k) });
  }
  if (path === "purge") return json(await purge(env));
  if (path === "filtertest") return json({ t: url_q(req), indiaMen: indiaMen(url_q(req)), famous: famous(url_q(req)), classic: classic(url_q(req)) });
  if (path === "trends") return json((await env.STATE.get("trends", "json")) || { terms: [] });
  if (path.startsWith("job/")) return json(await getJob(env, path.slice(4)));
  if (path === "job" && req.method === "POST") {
    const u = await req.json();
    const j = (await getJob(env, u.id)) || { id: u.id, at: Date.now() };
    if (u.status) j.status = u.status;
    if (u.job) j.job = u.job;
    if (u.tag) {
      j.tag = u.tag; j.items = u.items; j.renderedAt = Date.now(); j.pub = j.pub || rid();
      if (j.job && j.job.auto) {   // autopilot: queue for the next posting slot
        const q = (await env.STATE.get("upq", "json")) || [];
        (u.items || []).forEach((it, n) => q.push({ job: j.id, index: n, at: Date.now(), q: it.q || 0, india: !!j.job.india, type: it.type, live: !!j.job.live && n === 0 }));
        await env.STATE.put("upq", JSON.stringify(q));
      }
    }
    if (u.uploaded !== undefined) {
      j.uploaded = j.uploaded || {}; j.uploaded[u.uploaded] = { at: Date.now(), links: u.links };
      const vid = (String((u.links || {}).yt || "").match(/shorts\/([\w-]{11})/) || [])[1];
      if (vid) {   // remember the source of every YouTube upload for the 6-hourly claim check (jobs expire after 24h)
        const jb = j.job || {}, w = (await env.STATE.get("ytwatch", "json")) || [];
        w.push({ vid, src_id: jb.src_id || jb.source || "", url: jb.src_page || jb.source || "", owner: jb.src_owner || "",
          title: jb.title_hint || ((j.items || [])[u.uploaded] || {}).title || "", at: Date.now(),
          type: ((j.items || [])[u.uploaded] || {}).type || "", player: ((j.items || [])[u.uploaded] || {}).player || "",
          slot: new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(11, 13) + ":00" });
        await env.STATE.put("ytwatch", JSON.stringify(w.filter((x) => Date.now() - x.at < 14 * 86400e3).slice(-150)));
      }
    }
    await putJob(env, j);
    return json(j);
  }
  return json({ err: "unknown" }, 404);
}

// public, unguessable link to a rendered file (Meta APIs need a URL)
async function serveFile(p, url, env) {
  const [, , jid, file] = p.split("/");
  const job = await getJob(env, jid);
  if (!job || !job.pub || url.searchParams.get("k") !== job.pub) return new Response("no", { status: 403 });
  const rel = await gh(env, `/repos/${env.REPO}/releases/tags/${job.tag}`);
  const a = (rel.assets || []).find((x) => x.name === decodeURIComponent(file));
  if (!a) return new Response("gone", { status: 404 });
  const r = await fetch(a.url, { headers: { authorization: `Bearer ${env.GH_TOKEN}`, accept: "application/octet-stream", "user-agent": "cricket-shorts-worker" } });
  return new Response(r.body, { status: r.status, headers: { "content-type": file.endsWith(".jpg") ? "image/jpeg" : "video/mp4" } });
}

async function deleteAsset(env, tag, name) {
  const rel = await gh(env, `/repos/${env.REPO}/releases/tags/${tag}`);
  for (const a of rel.assets || []) if (a.name.startsWith(name.replace(/\.mp4$/, ""))) await gh(env, `/repos/${env.REPO}/releases/assets/${a.id}`, { method: "DELETE" });
}

// ---------------------------------------------------------------- cron jobs
async function watchdog(env) {
  const runs = await gh(env, `/repos/${env.REPO}/actions/runs?per_page=15`);
  for (const r of runs.workflow_runs || []) {
    const age = (Date.now() - Date.parse(r.created_at)) / 60000;
    if (age > 180) continue;
    if (r.status === "in_progress" && age > 75) {
      await gh(env, `/repos/${env.REPO}/actions/runs/${r.id}/cancel`, { method: "POST" });
      continue;
    }
    if (r.conclusion === "failure" || r.conclusion === "timed_out" || r.conclusion === "cancelled") {
      const k = `wd:${r.id}:${r.run_attempt}`;
      if (await env.STATE.get(k)) continue;
      if (r.run_attempt < 2) {
        await gh(env, `/repos/${env.REPO}/actions/runs/${r.id}/rerun-failed-jobs`, { method: "POST" });
        await env.STATE.put(k, "retried", { expirationTtl: 86400 });
      } else {
        await env.STATE.put(k, "alerted", { expirationTtl: 86400 });
        console.log("run failed twice", r.html_url);   // silent: daily health() decides if the user must know
      }
    }
  }
}

async function liveScout(env) {
  const x = await (await fetch("https://static.cricinfo.com/rss/livescores.xml", { headers: { "user-agent": "Mozilla/5.0" } })).text();
  const titles = [...x.matchAll(/<item>[\s\S]*?<title>([^<]+)<\/title>/g)].map((m) => m[1].trim());
  const feat = titles.filter((t) => FEATURED.test(t) && !WOMEN_RX.test(t) && !NOT_SENIOR.test(t));
  const prev = (await env.STATE.get("live", "json")) || [];
  const key = JSON.stringify(feat);
  if (feat.some((t) => indiaMen(t))) await env.STATE.put("livenow", "1", { expirationTtl: 75 * 60 });
  if (key === JSON.stringify(prev)) return;
  await env.STATE.put("live", key);
  // a featured match disappearing from the live feed = it just ended -> best time to post (30-90 min window)
  // LIVE mode: an India men's match is on -> scout official in-match clips every 15 min and fast-lane them
  if (feat.some((t) => indiaMen(t))) await env.STATE.put("indiaday:" + istDay(), "1", { expirationTtl: 2 * 86400 });
  const ended = prev.filter((t) => !feat.includes(t));
  if (ended.some((t) => indiaMen(t))) await env.STATE.put("hot", String(Date.now()), { expirationTtl: 3 * 3600 });
  // India men's match just ended: no message, the autopilot looks for the official highlights itself
  // (sourceScout runs now and every 15 min on India days via the indiaday flag).
  if (ended.some((t) => indiaMen(t))) await sourceScout(env);
}

async function trendScout(env) {
  const x = await (await fetch("https://trends.google.com/trending/rss?geo=IN", { headers: { "user-agent": "Mozilla/5.0" } })).text();
  const items = [...x.matchAll(/<item>([\s\S]*?)<\/item>/g)].map((m) => m[1]);
  const terms = [];
  for (const it of items) {
    const t = (it.match(/<title>([^<]+)<\/title>/) || [])[1] || "";
    if (/cricket|vs|ipl|t20|odi|test|kohli|rohit|gill|bumrah|surya|pant|hardik|jadeja|dhoni|bcci|icc/i.test(it)) terms.push(t);
  }
  const live = (await env.STATE.get("live", "json")) || [];
  const teamTerms = live.map((t) => t.replace(/[\d\/*()-]+/g, " ").replace(/\s+/g, " ").trim()).slice(0, 3);
  const all = [...new Set([...terms, ...teamTerms])].slice(0, 12);
  const old = await env.STATE.get("trends");
  const nu = JSON.stringify({ terms: all, at: Date.now() });
  if (!old || JSON.parse(old).terms.join() !== all.join()) await env.STATE.put("trends", nu);
}

async function trendText(env) {
  const t = (await env.STATE.get("trends", "json")) || { terms: [] };
  const live = (await env.STATE.get("live", "json")) || [];
  return `📈 Trending (India)\n${t.terms.length ? t.terms.map((x) => "• " + x).join("\n") : "• abhi kuch khaas nahi"}\n\n🏏 Live/recent\n${live.length ? live.slice(0, 5).map((x) => "• " + x).join("\n") : "• koi bada match nahi"}`;
}

// delete uploaded videos after 24h, untouched renders after 72h, old Action runs after 7 days
async function cleanup(env, force = false) {
  let n = 0;
  const waiting = new Set(((await env.STATE.get("upq", "json")) || []).map((x) => x.job));   // never delete what is still due to post
  const list = await env.STATE.list({ prefix: "job:" });
  for (const k of list.keys) {
    const j = await env.STATE.get(k.name, "json");
    if (!j) continue;
    const age = (Date.now() - (j.renderedAt || j.at || 0)) / 3600000;
    const up = Object.values(j.uploaded || {});
    const allDone = j.items && j.items.every((it, i) => it.rejected || (j.uploaded || {})[i]);
    const lastUp = up.length ? Math.max(...up.map((u) => u.at)) : 0;
    const expired = (allDone && (Date.now() - lastUp) / 3600000 >= (force ? 0 : 24)) || age >= 72 || (!j.items && age >= 6);
    if (!expired || (waiting.has(j.id) && age < 96 && !force)) continue;
    if (j.tag) {
      const rel = await gh(env, `/repos/${env.REPO}/releases/tags/${j.tag}`);
      if (rel.id) { await gh(env, `/repos/${env.REPO}/releases/${rel.id}`, { method: "DELETE" }); n++; }
      await gh(env, `/repos/${env.REPO}/git/refs/tags/${j.tag}`, { method: "DELETE" });
    }
    // keep a tiny record for the weekly digest, drop the rest
    const stat = (await env.STATE.get("stats", "json")) || { made: 0, uploaded: 0, tpl: {} };
    stat.made += (j.items || []).length; stat.uploaded += up.length;
    (j.items || []).forEach((it) => (stat.tpl[it.template] = (stat.tpl[it.template] || 0) + 1));
    await env.STATE.put("stats", JSON.stringify(stat));
    await env.STATE.delete(k.name);
  }
  const runs = await gh(env, `/repos/${env.REPO}/actions/runs?per_page=50`);
  for (const r of runs.workflow_runs || []) {
    if (r.status === "completed" && Date.now() - Date.parse(r.created_at) > 7 * 86400000) {
      await gh(env, `/repos/${env.REPO}/actions/runs/${r.id}`, { method: "DELETE" }); n++;
    }
  }
  return n;
}

async function weekly(env) {
  const s = (await env.STATE.get("stats", "json")) || { made: 0, uploaded: 0, tpl: {} };
  // platform-change watch: YouTube API revision history (Shorts features land here first)
  let note = "";
  try {
    const page = await (await fetch("https://developers.google.com/youtube/v3/revision_history")).text();
    const head = (page.match(/<h2[^>]*>([^<]{6,60})<\/h2>/) || [])[1] || "";
    const prev = await env.STATE.get("watch:ytapi");
    if (head && prev && head !== prev) note = `\n🆕 YouTube API update: ${head} (Hark ko bolo, naye feature add kar dega)`;
    if (head) await env.STATE.put("watch:ytapi", head);
  } catch {}
  const top = Object.entries(s.tpl).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k, v]) => `${k} ${v}`).join(", ");
  if (!s.made && !note) return;
  if (false) await say(env, `🗓 Weekly report\n• Videos bane: ${s.made}\n• Upload hue: ${s.uploaded}\n• Top styles: ${top || "-"}${note}\n\n${await trendText(env)}`);
  await env.STATE.put("stats", JSON.stringify({ made: 0, uploaded: 0, tpl: {} }));
}

// ---------------------------------------------------------------- autopilot: official highlight scout
// Reads each channel's public /videos page (YouTube RSS feeds now return 404), picks fresh highlight
// uploads, de-dupes language copies, and starts renders on its own (daily cap keeps GitHub minutes free).
const SOURCES = [
  { name: "Sony Sports Network", handle: "SonySportsNetwork" },
  { name: "Sony LIV", handle: "SonyLIV" },
  { name: "Star Sports India", handle: "StarSportsIndia" },
  { name: "JioHotstar", handle: "JioHotstar" },
  { name: "Windies Cricket", handle: "windiescricket" },
  { name: "cricket.com.au", handle: "cricketcomau" },
];
const AUTO_DAILY = 3, AUTO_DAILY_INDIA = 6, AUTO_MAX = 2;
const LIVE_GAP = 35 * 60e3;   // live fast lane: at most one upload every 35 min
const UP_DAILY = 4, UP_DAILY_INDIA = 6;     // YouTube API quota allows ~6 uploads/day
const INDIA = /\b(india|ind)\b/i;
const istDay = () => new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 10);
const isIndiaDay = async (env) => !!(await env.STATE.get("indiaday:" + istDay()));
const HL = /highlight|sixes|\bsix\b|wicket|catch|century|hundred|\b\d{2,3}\*?\b|run.?out|stumping|yorker|hat.?trick|super over|last over|final over|blitz|smash|carnage|thriller|knock|\bfinal\b|fours|boundar|on the charge|destructive|stunning|brilliant|masterclass|fifty|half.?century|five.?fer|blinder|screamer|fifer|partnership|\b\d\/\d{1,2}\b|record/i;
const NOT_HL = /episode|serial|full episode|press conference|presser|interview|podcast|preview|reaction|training|nets|full match|live|replay|trailer|promo|vlog|behind the scenes|bts|quiz|football|kabaddi|tennis|hockey|wwe|f1\b|barcelona|madrid|liga|nba/i;
const LANG_W = "\\b(hindi|english|kannada|tamil|telugu|bengali|marathi|malayalam)\\b";
const LANG = new RegExp(LANG_W, "i"), LANG_G = new RegExp(LANG_W, "gi");

function parseVideos(html) {
  const out = [];
  for (const c of html.split('{"richItemRenderer":').slice(1, 16)) {
    const g = (re) => (c.match(re) || [])[1];
    const id = g(/"contentId":"([\w-]{11})"/);
    const title = g(/"lockupMetadataViewModel":\{"title":\{"content":"((?:[^"\\]|\\.)*)"/);
    const len = g(/"thumbnailBadgeViewModel":\{"text":"([\d:]+)"/);
    const ago = g(/"content":"([^"]*ago)"/);
    if (!id || !title) continue;
    const secs = (len || "0").split(":").reduce((a, b) => a * 60 + +b, 0);
    const n = parseInt(ago || "999"), unit = ((ago || "").match(/[a-z]+/i) || [""])[0].toLowerCase();
    const hours = /^(s|sec|m|min)/.test(unit) && !/^mo/.test(unit) ? 0 : /^h/.test(unit) ? n : 999;
    out.push({ id, title: JSON.parse('"' + title + '"'), secs, hours });
  }
  return out;
}

// BCCI.tv: official India videos (Mux HLS, downloadable from any server, 1080p). Primary source since
// YouTube blocks downloads from cloud servers ("confirm you're not a bot").
const BCCI_PAGES = ["https://www.bcci.tv/latest-videos"];
const TALK = /(^|\W)(i|we|our|my|us)(\W|$)|speech|tribute|welcomes|touchdown|energy|ft\.|fans|dressing room|leading the way|mindset|ahead of/i;
function parseBcci(html) {
  const s = html.replace(/\\"/g, '"').replace(/\\u0026/g, "&");
  const out = [], seenSlug = new Set();
  let i = 0;
  while ((i = s.indexOf('","playbackUrl":"https://stream.mux.com/', i + 1)) > 0) {
    const t0 = s.lastIndexOf('"title":"', i), sl = s.lastIndexOf('","slug":"', i);
    if (t0 < 0 || sl < t0 || i - t0 > 600) continue;
    const title = s.slice(t0 + 9, sl), slug = s.slice(sl + 10, i);
    const u0 = i + 17, url = s.slice(u0, s.indexOf('"', u0));
    const tail = s.slice(u0, u0 + 3000);
    const pub = (tail.match(/"publishedDate":"([^"]+)"/) || [])[1], dur = (tail.match(/"duration":"([\d:]+)"/) || [])[1];
    if (!dur || seenSlug.has(slug)) continue;
    seenSlug.add(slug);
    out.push({ id: "bcci:" + slug, title, url, secs: dur.split(":").reduce((a, b) => a * 60 + +b, 0),
      hours: pub ? (Date.now() - Date.parse(pub)) / 3600e3 : 999 });
  }
  return out;
}
const bcciOk = (v) => v.secs >= 20 && v.secs <= 20 * 60 && HL.test(v.title) && !NOT_HL.test(v.title) && !TALK.test(v.title) && famous(v.title);
async function bcciList() {
  const all = [];
  for (const u of BCCI_PAGES) {
    try { all.push(...parseBcci(await (await fetch(u, { headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)" } })).text())); }
    catch (e) { console.log("bcci", e.message); }
  }
  return all;
}
const YT_DOWNLOAD = false;   // GitHub runners get YouTube's bot wall; flip on if that changes

async function sourceScout(env) {
  if ((await env.STATE.get("cfg:autopilot")) === "off") return;
  const seen = new Set((await env.STATE.get("seen", "json")) || []);
  const first = seen.size === 0;
  const fresh = [];
  for (const v of await bcciList()) {
    if (seen.has(v.id)) continue;
    seen.add(v.id);
    if (v.hours > 30 || !bcciOk(v)) continue;
    fresh.push({ ...v, ch: "BCCI", key: v.title.replace(/\W+/g, " ").trim().toLowerCase() });
  }
  const per = 3, start = +((await env.STATE.get("scoutidx")) || 0) % SOURCES.length;   // 3 channels per run keeps CPU tiny
  await env.STATE.put("scoutidx", String(start + per));
  const batch = !YT_DOWNLOAD ? [] : first ? SOURCES : Array.from({ length: per }, (_, i) => SOURCES[(start + i) % SOURCES.length]);
  for (const ch of batch) {
    try {
      const html = await (await fetch(`https://www.youtube.com/@${ch.handle}/videos`, {
        headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "accept-language": "en-US,en;q=0.9" } })).text();
      for (const v of parseVideos(html)) {
        if (seen.has(v.id)) continue;
        seen.add(v.id);
        if (first) continue;                                     // first run only learns what already exists
        if (v.hours > 12 || v.secs < 60 || v.secs > 35 * 60) continue;
        if (!HL.test(v.title) || NOT_HL.test(v.title) || !famous(v.title)) continue;
        fresh.push({ ...v, ch: ch.name, key: v.title.replace(LANG_G, "").replace(/\W+/g, " ").trim().toLowerCase() });
      }
    } catch (e) { console.log("scout", ch.handle, e.message); }
  }
  await env.STATE.put("seen", JSON.stringify([...seen].slice(-600)));
  if (!fresh.length && !((await env.STATE.get("pending", "json")) || []).length) return;
  // one version per highlight: English first (best captions for moment finding), then Hindi
  const rank = (t) => (/english/i.test(t) ? 0 : /hindi/i.test(t) ? 1 : LANG.test(t) ? 3 : 2);
  fresh.sort((a, b) => (INDIA.test(b.title) ? 1 : 0) - (INDIA.test(a.title) ? 1 : 0));
  const done = new Set((await env.STATE.get("seenkeys", "json")) || []);
  const pick = [];
  for (const v of fresh.sort((a, b) => (INDIA.test(b.title) ? 1 : 0) - (INDIA.test(a.title) ? 1 : 0) || rank(a.title) - rank(b.title) || b.secs - a.secs)) {
    if (done.has(v.key)) continue;
    done.add(v.key); pick.push(v);
  }
  await env.STATE.put("seenkeys", JSON.stringify([...done].slice(-300)));
  const day = istDay(), cap = (await isIndiaDay(env)) ? AUTO_DAILY_INDIA : AUTO_DAILY;
  let used = +((await env.STATE.get("auto:" + day)) || 0);
  const pending = ((await env.STATE.get("pending", "json")) || []).filter((x) => Date.now() - x.found < 36 * 3600e3);
  const todo = [...pending, ...pick.map((v) => ({ ...v, found: Date.now() }))];
  const left = [];
  const blk = await blockedSets(env);
  for (const v of todo) {
    if (!famous(v.title)) continue;                     // India senior men + real big moment only
    if (blk.ids.has(v.id) || blk.owners.has(String(v.ch).toLowerCase())) continue;   // copyright claim earlier: never reuse
    if (used >= cap) { left.push(v); continue; }      // today's limit reached: keep it for tomorrow
    const parts = v.title.split(/[|,:]/).map((x) => x.trim()).filter((x) => !LANG.test(x) && !/^(match )?highlights?$/i.test(x));
    const src = v.url || `https://www.youtube.com/watch?v=${v.id}`;
    const live = !!(await env.STATE.get("livenow")) && v.secs <= 300 && v.hours <= 3;   // in-match clip -> fast lane
    const { id } = await startRender(env, { source: src, match: v.url ? parts[0] : (parts[1] || parts[0]),
      title_hint: v.title, template: "auto", auto: true, live, max: v.secs < 240 ? 1 : AUTO_MAX, india: v.ch === "BCCI" || INDIA.test(v.title),
      src_id: v.id, src_owner: v.ch, src_page: v.url ? "https://www.bcci.tv/latest-videos" : src });
    used++; await markUsed(env, v.id);
  }
  await env.STATE.put("auto:" + day, String(used), { expirationTtl: 3 * 86400 });
  await env.STATE.put("pending", JSON.stringify(left.slice(0, 10)));
}

// ---------------------------------------------------------------- posting time table
// 6 slots/day = YouTube API quota (≈1,600 units per upload of 10,000/day). Peak India windows: lunch + evening.
// India viewing peaks (IST). Shorts/Reels: weekday nights 7-11 PM prime, lunch 12-2 PM, morning commute;
// Friday peaks earlier (4-7 PM); weekends start late morning. Each slot has a priority: on normal days only the
// best N slots are used (N = daily cap), on India-match days all of them.
const TIMETABLE = {
  weekday: [["20:30", 1], ["12:30", 2], ["19:00", 3], ["21:45", 4], ["08:00", 5], ["16:30", 6]],
  fri:     [["20:00", 1], ["17:00", 2], ["12:30", 3], ["21:30", 4], ["08:00", 5], ["15:00", 6]],
  weekend: [["20:00", 1], ["12:00", 2], ["18:30", 3], ["21:30", 4], ["10:30", 5], ["15:30", 6]],
};
const dayKind = (ist) => { const w = ist.getUTCDay(); return w === 5 ? "fri" : (w === 0 || w === 6) ? "weekend" : "weekday"; };
// learned slot bias (perf.slot = avg-views multiplier per hour, needs >= 3 uploads): a strong hour moves up
// to 2 places, a weak one down; base priorities stay the backbone so nothing swings wildly.
const slotsFor = (ist, n, perf) => {
  const sb = ((perf || {}).bias || {}).slot || {};
  const adj = (t, pr) => pr - Math.max(-2, Math.min(2, ((sb[t.slice(0, 2) + ":00"] || 1) - 1) * 4));
  return TIMETABLE[dayKind(ist)].map(([t, pr]) => [t, adj(t, pr)]).sort((a, b) => a[1] - b[1]).slice(0, n).map((x) => x[0]).sort();
};
async function postSlot(env, d) {
  if ((await env.STATE.get("cfg:autoupload")) === "off") return;
  const ist = new Date(d.getTime() + 5.5 * 3600e3);
  const now = ist.getUTCHours() * 60 + ist.getUTCMinutes();
  const capToday = (await isIndiaDay(env)) ? UP_DAILY_INDIA : UP_DAILY;
  const perf = (await env.STATE.get("perf", "json")) || {};
  const inSlot = slotsFor(ist, capToday, perf).some((t) => { const [h, mm] = t.split(":").map(Number); const x = h * 60 + mm; return now >= x && now < x + 15; });
  const hot = +((await env.STATE.get("hot")) || 0);
  const hotNow = hot && Date.now() - hot < 90 * 60e3;                // India match just ended: post within 30-90 min
  const lastUp = (await env.STATE.get("lastup", "json")) || {};
  const liveQ = ((await env.STATE.get("upq", "json")) || []).filter((x) => x.live && Date.now() - x.at < 6 * 3600e3);
  const liveNow = liveQ.length > 0 && Date.now() - (lastUp.at || 0) >= LIVE_GAP;   // fast lane ignores the time table
  if (!inSlot && !hotNow && !liveNow) return;
  let q = ((await env.STATE.get("upq", "json")) || []).filter((x) => x.carry ? Date.now() - x.at < 72 * 3600e3 : Date.now() - x.at < 60 * 3600e3);
  const limited = async (p) => !!(await env.STATE.get(`limit:${p}:${istDay()}`));
  if (await limited("yt")) q = q.filter((x) => !(x.platforms === "yt"));      // YouTube limit hit today: carry YT-only items to tomorrow
  const allQ = (await env.STATE.get("upq", "json")) || [];
  const india = await isIndiaDay(env), cap = india ? UP_DAILY_INDIA : UP_DAILY;
  const done = +((await env.STATE.get("up:" + istDay())) || 0);
  const last = (await env.STATE.get("lastup", "json")) || {};
  const keepLater = allQ.filter((x) => !q.includes(x) && (x.carry ? Date.now() - x.at < 72 * 3600e3 : Date.now() - x.at < 60 * 3600e3) && !q.some((y) => y.job === x.job && y.index === x.index));
  if (!q.length || done >= cap) return env.STATE.put("upq", JSON.stringify([...q, ...keepLater]));
  if (hotNow && !inSlot && !liveNow && (!q.some((x) => x.india) || Date.now() - (last.at || 0) < 40 * 60e3)) return;
  // best first: quality + India boost + freshness, never the same match twice in a row
  const score = (x) => (liveNow && !inSlot ? (x.live ? 50 : -50) : 0) + (x.live ? 3 : 0) + (x.q || 0) + (x.india ? 2 : 0) - (Date.now() - x.at) / 3600e3 / 12 - (x.job === last.job ? 3 : 0)
                     - (x.type && x.type === last.type ? 0.5 : 0);
  q.sort((a, b) => score(b) - score(a));
  const next = q.shift();
  if (liveNow && !inSlot && !hotNow && !next.live) return env.STATE.put("upq", JSON.stringify([next, ...q, ...keepLater]));
  await env.STATE.put("upq", JSON.stringify([...q, ...keepLater]));
  const job = await getJob(env, next.job);
  if (!job || !job.items || !job.items[next.index] || job.items[next.index].rejected) return;
  await env.STATE.put("up:" + istDay(), String(done + 1), { expirationTtl: 3 * 86400 });
  await env.STATE.put("lastup", JSON.stringify({ job: next.job, type: next.type, at: Date.now() }));
  const plats = (next.platforms || "yt,ig,fb").split(",");
  const today = []; for (const p of plats) if (!(await limited(p))) today.push(p);
  if (!today.length) return;
  await dispatch(env, "publish.yml", { job_id: next.job, index: String(next.index), platforms: today.join(",") });
}

// daily health check: tell the owner only when something needs attention
async function health(env) {
  const issues = [];
  const u = await gh(env, "/user");
  if (!u.login) issues.push("GitHub token kaam nahi kar raha (" + (u.message || "error") + ")");
  const b = await tg(env, "getMe", {});
  if (!b.ok) issues.push("Telegram bot token problem");
  const runs = await gh(env, `/repos/${env.REPO}/actions/runs?per_page=30`);
  const ok = (runs.workflow_runs || []).filter((r) => r.conclusion === "success");
  const lastOk = ok.length ? Date.parse(ok[0].created_at) : 0;
  if ((await env.STATE.get("cfg:autopilot")) !== "off" && runs.workflow_runs && runs.workflow_runs.length && Date.now() - lastOk > 3 * 86400e3)
    issues.push("3 din se koi render/upload successful nahi hua");
  if (env.YT_REFRESH_TOKEN) {
    const t = await (await fetch("https://oauth2.googleapis.com/token", { method: "POST",
      body: new URLSearchParams({ client_id: env.YT_CLIENT_ID, client_secret: env.YT_CLIENT_SECRET,
        refresh_token: env.YT_REFRESH_TOKEN, grant_type: "refresh_token" }) })).json().catch(() => ({}));
    if (!t.access_token) issues.push("YouTube connection toot gaya (" + (t.error || "token") + "), dobara connect karna padega");
  }
  try { if (!(await bcciList()).length) issues.push("BCCI video source se list nahi aa rahi"); }
  catch (e) { issues.push("BCCI video source down"); }
  const bk = await gh(env, `/repos/${env.REPO}/commits?sha=state-backup&per_page=1`);
  const bkAt = Array.isArray(bk) && bk[0] ? Date.parse(bk[0].commit.committer.date) : 0;
  if (Date.now() - bkAt > 2 * 86400e3) issues.push("State backup 2 din se purana hai");
  await env.STATE.put("health", JSON.stringify({ at: Date.now(), issues }));
  const userMust = issues.filter((x) => /YouTube connection/.test(x));   // only what the owner has to act on
  if (userMust.length) await say(env, "⚠️ " + userMust.join("\n⚠️ "));
}

// ---------------------------------------------------------------- evergreen: daily upload even with no match
const OFFICIAL = /^(asian cricket council|sony liv|sony sports network|icc|star sports|jiohotstar|ipl|indian premier league|bcci|cricket\.com\.au|willow by cricbuzz|windies cricket|england & wales cricket board|england cricket|proteas cricket|blackcaps|pakistan cricket|sri lanka cricket)$/i;
const EVERGREEN_Q = ["virat kohli century india highlights", "rohit sharma sixes india highlights",
  "india men last over win highlights", "jasprit bumrah five wickets india highlights", "india world cup final win highlights",
  "shubman gill century india highlights", "suryakumar yadav india t20i century highlights", "hardik pandya last over india highlights",
  "india vs pakistan virat kohli highlights", "india vs australia rohit sharma century highlights"];

async function markUsed(env, id) {
  const u = (await env.STATE.get("used", "json")) || [];
  if (!u.includes(id)) { u.push(id); await env.STATE.put("used", JSON.stringify(u.slice(-1500))); }
}

function parseSearch(html) {
  const out = [];
  for (const c of html.split('"videoRenderer":{').slice(1, 25)) {
    const g = (re) => (c.match(re) || [])[1];
    const id = g(/^"videoId":"([\w-]{11})"/), len = g(/"lengthText":\{"accessibility":\{"accessibilityData":\{"label":"[^"]*"\}\},"simpleText":"([\d:]+)"/);
    const owner = g(/"ownerText":\{"runs":\[\{"text":"([^"]*)"/), title = g(/"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"/);
    if (!id || !title || !len) continue;
    out.push({ id, owner: owner ? JSON.parse('"' + owner + '"') : "", title: JSON.parse('"' + title + '"'), secs: len.split(":").reduce((a, b) => a * 60 + +b, 0) });
  }
  return out;
}

async function evergreen(env, force = false) {
  if ((await env.STATE.get("cfg:autopilot")) === "off") return;
  const day = istDay();
  const q = (await env.STATE.get("upq", "json")) || [];
  const have = q.length + +((await env.STATE.get("up:" + day)) || 0);
  const rendering = +((await env.STATE.get("auto:" + day)) || 0);
  // no filler (user rule 2026-11-16): a classic only when today has nothing at all, max 1 a day, and only a
  // genuinely famous India men moment (star + big moment). Fewer shorts on quiet days is fine.
  if (!force && (have > 0 || rendering > 0 || (await env.STATE.get("ev:" + day)))) return;
  const used = new Set((await env.STATE.get("used", "json")) || []);
  const blk = await blockedSets(env);
  const old = (blk.owners.has("bcci") ? [] : await bcciList()).filter((v) => !used.has(v.id) && !blk.ids.has(v.id) && bcciOk(v) && classic(v.title))
    .sort((a, b) => (/match highlights/i.test(b.title) ? 1 : 0) - (/match highlights/i.test(a.title) ? 1 : 0) || a.hours - b.hours)[0];
  if (old) {
    const parts = old.title.split(/[|,:]/).map((x) => x.trim());
    const { id } = await startRender(env, { source: old.url, match: parts[0], title_hint: old.title, template: "auto", auto: true,
      evergreen: old.hours > 48, max: old.secs < 240 ? 1 : 2, india: true, src_id: old.id, src_owner: "BCCI", src_page: "https://www.bcci.tv/latest-videos" });
    await markUsed(env, old.id); await env.STATE.put("ev:" + day, "1", { expirationTtl: 2 * 86400 });
    await env.STATE.put("auto:" + day, String(rendering + 1), { expirationTtl: 3 * 86400 });
    return;
  }
  if (!YT_DOWNLOAD) return;
  const start = +((await env.STATE.get("evq")) || 0);
  for (let i = 0; i < 3; i++) {                                      // try up to 3 searches
    const query = EVERGREEN_Q[(start + i) % EVERGREEN_Q.length];
    await env.STATE.put("evq", String(start + i + 1));
    const html = await (await fetch("https://www.youtube.com/results?sp=EgIQAQ%253D%253D&search_query=" + encodeURIComponent(query), {
      headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "accept-language": "en-US,en;q=0.9" } })).text();
    const c = parseSearch(html).find((v) => OFFICIAL.test((v.owner || "").trim()) && !used.has(v.id) && !blk.ids.has(v.id)
                                        && !blk.owners.has((v.owner || "").trim().toLowerCase()) && v.secs >= 180 && v.secs <= 40 * 60
                                        && HL.test(v.title) && !NOT_HL.test(v.title) && classic(v.title));
    if (!c) continue;
    const parts = c.title.split("|").map((x) => x.trim()).filter((x) => !LANG.test(x) && !/^(match )?highlights?$/i.test(x));
    const { id } = await startRender(env, { source: `https://www.youtube.com/watch?v=${c.id}`, match: parts[1] || parts[0],
      title_hint: c.title, template: "auto", auto: true, evergreen: true, max: 2, india: INDIA.test(c.title),
      src_id: c.id, src_owner: c.owner, src_page: `https://www.youtube.com/watch?v=${c.id}` });
    await markUsed(env, c.id); await env.STATE.put("ev:" + day, "1", { expirationTtl: 2 * 86400 });
    await env.STATE.put("auto:" + day, String(rendering + 1), { expirationTtl: 3 * 86400 });
    return;
  }
}

// ---------------------------------------------------------------- copyright claim / strike guard
// A claim (Content ID rejection or region block) on one of our uploads blocks that source video for good;
// 2 claims from the same owner inside 30 days block the whole owner channel for autopilot + evergreen.
async function blockedSets(env) {
  const b = (await env.STATE.get("blocked_sources", "json")) || [], o = (await env.STATE.get("blocked_owners", "json")) || [];
  return { ids: new Set(b.map((x) => x.src_id).filter(Boolean)), owners: new Set(o.map((x) => x.toLowerCase())) };
}
function claimVerdict(it) {
  if (!it) return null;
  const st = it.status || {}, rr = (it.contentDetails || {}).regionRestriction || {};
  if (st.uploadStatus === "rejected" && /^(claim|copyright|trademark|legal)$/i.test(st.rejectionReason || "")) return `rejected (${st.rejectionReason})`;
  if ((rr.blocked || []).length) return "blocked in " + (rr.blocked.includes("IN") ? "India" : rr.blocked.length + " countries");
  if (rr.allowed && !rr.allowed.includes("IN")) return "blocked in India";
  return null;
}
async function markBlocked(env, b) {
  const list = (await env.STATE.get("blocked_sources", "json")) || [];
  if (b.vid && list.some((x) => x.vid === b.vid)) return { dup: true };
  const owner = String(b.owner || "").trim();
  list.push({ vid: b.vid || "", src_id: b.src_id || b.url || "", url: b.url || "", owner, title: String(b.title || "").slice(0, 120),
    reason: b.reason || "claim", at: Date.now() });
  await env.STATE.put("blocked_sources", JSON.stringify(list.slice(-200)));
  let ownerOff = false;
  if (owner && list.filter((x) => x.owner.toLowerCase() === owner.toLowerCase() && Date.now() - x.at < 30 * 86400e3).length >= 2) {
    const o = (await env.STATE.get("blocked_owners", "json")) || [];
    if (!o.some((x) => x.toLowerCase() === owner.toLowerCase())) { o.push(owner); await env.STATE.put("blocked_owners", JSON.stringify(o)); ownerOff = true; }
  }
  // drop anything from the same source that is still waiting in the upload queue
  const q = (await env.STATE.get("upq", "json")) || [], keep = [];
  for (const x of q) {
    const jb = ((await getJob(env, x.job)) || {}).job || {};
    const same = (b.src_id && jb.src_id === b.src_id) || (ownerOff && String(jb.src_owner || "").toLowerCase() === owner.toLowerCase());
    if (!same) keep.push(x);
  }
  if (keep.length !== q.length) await env.STATE.put("upq", JSON.stringify(keep));
  if (false) await say(env, `⚠️ Copyright claim aaya: ${b.vid ? "youtube.com/shorts/" + b.vid : ""} (${b.reason || "claim"})\nSource: ${owner || "unknown"}. Ye source ab autopilot/evergreen me use nahi hoga${ownerOff ? `; ${owner} ke 2 claim ho gaye, poora channel band` : ""}${keep.length !== q.length ? `, queue se ${q.length - keep.length} video hataye` : ""}. /blocked`, { disable_web_page_preview: true });
  return { ok: true, ownerOff, dropped: q.length - keep.length };
}
const url_q = (req) => new URL(req.url).searchParams.get("t") || "";

// ---------------------------------------------------------------- learning loop (free: 1 quota unit per call)
// Daily: views/likes of our uploads (24h+ old, last 14 days) -> average per moment type / player / posting hour,
// relative to the channel average. Stored as multipliers (0.8-1.25, needs >= 3 uploads) in KV "perf";
// run_job.py multiplies moment scores by them and postSlot nudges the time table.
async function learn(env) {
  if (!env.YT_REFRESH_TOKEN) return { skip: "yt not connected" };
  const w = ((await env.STATE.get("ytwatch", "json")) || []).filter((x) => Date.now() - x.at > 24 * 3600e3 && Date.now() - x.at < 14 * 86400e3);
  if (!w.length) return { skip: "no data yet" };
  const t = await (await fetch("https://oauth2.googleapis.com/token", { method: "POST",
    body: new URLSearchParams({ client_id: env.YT_CLIENT_ID, client_secret: env.YT_CLIENT_SECRET,
      refresh_token: env.YT_REFRESH_TOKEN, grant_type: "refresh_token" }) })).json().catch(() => ({}));
  if (!t.access_token) return { skip: "token" };
  const ids = [...new Set(w.map((x) => x.vid))].slice(-50);
  const r = await (await fetch(`https://www.googleapis.com/youtube/v3/videos?part=statistics&id=${ids.join(",")}`,
    { headers: { authorization: "Bearer " + t.access_token } })).json();
  const st = {}; for (const it of r.items || []) st[it.id] = it.statistics || {};
  // score = log views + 2x like rate, so one viral outlier cannot dominate
  const rows = w.filter((x) => st[x.vid]).map((x) => {
    const v = +st[x.vid].viewCount || 0, l = +st[x.vid].likeCount || 0;
    return { ...x, s: Math.log10(1 + v) + 2 * (v ? l / v : 0), views: v };
  });
  if (!rows.length) return { skip: "no stats" };
  const avg = rows.reduce((a, b) => a + b.s, 0) / rows.length;
  const group = (key) => {
    const g = {};
    for (const x of rows) { const k = x[key]; if (!k) continue; (g[k] = g[k] || []).push(x.s); }
    const out = {};
    for (const [k, a] of Object.entries(g)) if (a.length >= 3 && avg > 0)
      out[k] = +Math.max(0.8, Math.min(1.25, (a.reduce((p, q) => p + q, 0) / a.length) / avg)).toFixed(3);
    return out;
  };
  const perf = { at: Date.now(), n: rows.length, avgViews: Math.round(rows.reduce((a, b) => a + b.views, 0) / rows.length),
    bias: { type: group("type"), player: group("player"), slot: group("slot") } };
  await env.STATE.put("perf", JSON.stringify(perf));
  return perf;
}

// drop queued / pending items that break the content rule (India senior men only)
async function purge(env) {
  const q = (await env.STATE.get("upq", "json")) || [], keep = [], dropped = [];
  for (const x of q) {
    const j = await getJob(env, x.job), t = ((j || {}).job || {}).title_hint || "";
    if (j && j.job && j.job.auto && !indiaMen(t)) dropped.push(t || x.job); else keep.push(x);
  }
  await env.STATE.put("upq", JSON.stringify(keep));
  const p = (await env.STATE.get("pending", "json")) || [];
  const pk = p.filter((v) => famous(v.title)); dropped.push(...p.filter((v) => !famous(v.title)).map((v) => v.title));
  await env.STATE.put("pending", JSON.stringify(pk));
  return { upq: keep.length, pending: pk.length, dropped };
}

async function claimWatch(env) {
  if (!env.YT_REFRESH_TOKEN) return { skip: "yt not connected" };
  const w = ((await env.STATE.get("ytwatch", "json")) || []).filter((x) => Date.now() - x.at < 14 * 86400e3);
  if (!w.length) return { checked: 0 };
  const t = await (await fetch("https://oauth2.googleapis.com/token", { method: "POST",
    body: new URLSearchParams({ client_id: env.YT_CLIENT_ID, client_secret: env.YT_CLIENT_SECRET,
      refresh_token: env.YT_REFRESH_TOKEN, grant_type: "refresh_token" }) })).json().catch(() => ({}));
  if (!t.access_token) return { skip: "token" };
  const ids = [...new Set(w.map((x) => x.vid))].slice(-50);   // one videos.list call = 1 quota unit
  const r = await (await fetch(`https://www.googleapis.com/youtube/v3/videos?part=status,contentDetails&id=${ids.join(",")}`,
    { headers: { authorization: "Bearer " + t.access_token } })).json();
  const found = [];
  for (const it of r.items || []) {
    const v = claimVerdict(it);
    if (!v) continue;
    const src = w.find((x) => x.vid === it.id) || {};
    const res = await markBlocked(env, { ...src, vid: it.id, reason: v });
    if (!res.dup) found.push(it.id);
  }
  return { checked: ids.length, claims: found };
}

const PRIVACY_HTML = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cricket Kaand Uploader - Privacy Policy</title><style>body{font-family:system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 18px;line-height:1.6;color:#222}h1{font-size:1.6em}</style></head><body>
<h1>Cricket Kaand Uploader - Privacy Policy &amp; Terms</h1>
<p>Last updated: 15 November 2026</p>
<p>Cricket Kaand Uploader is a private tool used only by the owner of the YouTube channel <a href="https://www.youtube.com/@CricKaand">Cricket Kaand (@CricKaand)</a> to upload short videos to that channel. It is not offered to the public and no other person can sign in to it.</p>
<h2>What it uses</h2>
<p>It uses YouTube API Services (scopes youtube.upload and youtube.readonly) only to upload videos and thumbnails to the owner's own channel and to read that channel's basic details. By using this tool you agree to the <a href="https://www.youtube.com/t/terms">YouTube Terms of Service</a>. Google's handling of data is described in the <a href="https://policies.google.com/privacy">Google Privacy Policy</a>.</p>
<h2>What data is collected</h2>
<p>No personal data of any viewer or other YouTube user is collected, stored, sold or shared. The only stored credential is the channel owner's own authorization token, kept encrypted and used only to upload to their channel. Uploaded video files are deleted from the tool's storage within 24 hours.</p>
<h2>Data deletion</h2><p>Authorization tokens are deleted within 7 days of revocation or on request through the channel page. API data is not cached beyond 30 days.</p>
<h2>Revoking access</h2>
<p>The owner can revoke access at any time at <a href="https://myaccount.google.com/permissions">Google security settings</a>, after which the tool can no longer upload.</p>
<h2>Contact</h2><p>Through the channel page: <a href="https://www.youtube.com/@CricKaand">youtube.com/@CricKaand</a></p>
</body></html>`;

const PAGE_CSS = `body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 18px;line-height:1.6;color:#222}h1{font-size:1.7em}a{color:#c00}.yt{display:inline-flex;align-items:center;gap:8px;background:#ff0000;color:#fff;padding:8px 14px;border-radius:8px;text-decoration:none;font-weight:600}.yt svg{width:22px;height:22px}footer{margin-top:40px;border-top:1px solid #ddd;padding-top:14px;font-size:.95em}`;
const YT_ICON = `<svg viewBox="0 0 24 24"><path fill="#fff" d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.6 12 3.6 12 3.6s-7.5 0-9.4.5A3 3 0 0 0 .5 6.2 31 31 0 0 0 0 12a31 31 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.5 9.4.5 9.4.5s7.5 0 9.4-.5a3 3 0 0 0 2.1-2.1A31 31 0 0 0 24 12a31 31 0 0 0-.5-5.8z"/><path fill="#ff0000" d="M9.6 15.6 15.8 12 9.6 8.4z"/></svg>`;
const HOME_HTML = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cricket Kaand Uploader</title><style>${PAGE_CSS}</style></head><body>
<h1>Cricket Kaand Uploader</h1>
<p>A private, single-user tool that publishes short vertical cricket highlight edits to the YouTube channel <b>Cricket Kaand</b>, using YouTube API Services. Only the channel owner uses it.</p>
<p><a class="yt" href="https://www.youtube.com/@CricKaand">${YT_ICON} Cricket Kaand on YouTube</a></p>
<h2>How it works</h2><ol><li>The owner authorizes the tool once with Google sign-in (OAuth 2.0, scopes youtube.upload and youtube.readonly).</li><li>The tool prepares a short vertical video with title, description and thumbnail.</li><li>It uploads the video to the owner's channel with videos.insert and sets the thumbnail with thumbnails.set.</li><li>The owner gets a status message with the video link.</li></ol>
<footer><a href="/privacy">Privacy Policy</a> &middot; <a href="/terms">Terms of Service</a> &middot; <a href="https://www.youtube.com/t/terms">YouTube Terms of Service</a> &middot; <a href="https://policies.google.com/privacy">Google Privacy Policy</a></footer>
</body></html>`;
const TERMS_HTML = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cricket Kaand Uploader - Terms of Service</title><style>${PAGE_CSS}</style></head><body>
<h1>Cricket Kaand Uploader - Terms of Service</h1><p>Last updated: 15 November 2026</p>
<p>Cricket Kaand Uploader ("the tool") is a private tool operated by the owner of the YouTube channel <a href="https://www.youtube.com/@CricKaand">Cricket Kaand</a> for uploading videos to that channel only. It is not offered to the public.</p>
<h2>YouTube Terms</h2><p>The tool uses YouTube API Services. By using the tool, users agree to be bound by the <a href="https://www.youtube.com/t/terms">YouTube Terms of Service</a>. See also the <a href="https://policies.google.com/privacy">Google Privacy Policy</a> and our <a href="/privacy">Privacy Policy</a>.</p>
<h2>Permitted use</h2><p>The tool may be used only to upload original edited videos and thumbnails to the authorizing user's own channel, in line with YouTube Community Guidelines and copyright rules.</p>
<h2>Access and revocation</h2><p>Access can be revoked at any time at <a href="https://myaccount.google.com/permissions">Google security settings</a>. On revocation the stored authorization token stops working and is deleted.</p>
<h2>No warranty</h2><p>The tool is provided as is, without warranty of any kind.</p>
<h2>Contact</h2><p><a href="https://www.youtube.com/@CricKaand">youtube.com/@CricKaand</a></p>
<footer><a href="/">Home</a> &middot; <a href="/privacy">Privacy Policy</a></footer></body></html>`;
