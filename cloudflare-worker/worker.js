// Cloudflare Worker (free plan):
//  MANUAL mode: Telegram me command bhejo, reel on-demand ban jaati hai (koi auto schedule nahi)
//
// Telegram commands:
//   /all                 -> teeno reels
//   /physics  /chem  /bio -> sirf ek subject
//   /bio genetics        -> us chapter ka question (chapter ka koi bhi word)
//   /help
//
// Secrets (wrangler secret put NAME):  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, GITHUB_TOKEN
// Vars (wrangler.toml): GITHUB_REPO = "username/neet-reel-bot", GITHUB_WORKFLOW, GITHUB_REF
// Optional secret: WEBHOOK_SECRET (same value as secret_token in setWebhook)

const HELP =
  "🎓 NEET Reel Bot\n\n" +
  "/all – physics + chemistry + biology reels\n" +
  "/physics, /chem, /bio – ek subject\n" +
  "/bio genetics – chapter word ke saath\n\n" +
  "Reels sirf tumhare command par banti hain.";

async function tg(env, text) {
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
  });
}

async function dispatch(env, customText) {
  const repo = env.GITHUB_REPO;
  const wf = env.GITHUB_WORKFLOW || "daily_reels.yml";
  const r = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${wf}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "neet-reel-worker",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: env.GITHUB_REF || "main", inputs: { custom_text: customText.slice(0, 120) } }),
  });
  return r;
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("NEET reel worker is running", { status: 200 });
    if (env.WEBHOOK_SECRET && request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
      return new Response("Forbidden", { status: 403 });
    }
    let update;
    try { update = await request.json(); } catch { return new Response("bad json", { status: 400 }); }

    const msg = update.message || update.channel_post;
    const chatId = msg?.chat?.id ? String(msg.chat.id) : "";
    const text = (msg?.text || "").trim();
    if (!text || chatId !== String(env.TELEGRAM_CHAT_ID)) return new Response("ignored", { status: 200 });

    if (/^\/(start|help)/i.test(text)) { await tg(env, HELP); return new Response("ok"); }

    const r = await dispatch(env, text);
    if (r.ok) await tg(env, "🎬 Reel(s) ban rahi hain... 4-8 minute me yahin aa jayengi.");
    else await tg(env, `⚠️ GitHub error ${r.status}: ${(await r.text()).slice(0, 300)}`);
    return new Response("ok");
  },
};
