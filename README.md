# NEET Daily Reels Bot 🎓  (100% free stack)

Jab tum chaho tab **3 reels** (Physics, Chemistry, Biology) banakar **Telegram** par aati hain (manual mode, auto schedule nahi). Har reel:
**Hook (3 sec) → NCERT MCQ → 4 options (voice) → 5 sec countdown → sahi jawab + concept → "100% NCERT based, app download karo"**.
Mascot: *Neeti the topper owl* (voice ke saath muh hilata hai). Sab assets code se ek baar bane hain (`assets/`), roz wahi use hote hain.

| Kaam | Free service |
|---|---|
| Video banana (ffmpeg + Python) | **GitHub Actions** |
| Telegram se command dekar reel banwana | **Cloudflare Workers** |
| Reel milti hai / commands bhejte ho | **Telegram Bot** |
| Voice (Hindi hook + English question) | **edge-tts** (Microsoft, free, no key) |
| Reel log (optional) | **Firebase Firestore** |

## Questions
`data/` me 12,679 reel-layak NCERT MCQs: physics 3,189 · chemistry 3,922 · biology 5,568.
Har din har subject ka alag chapter chunta hai, aur `history.json` se **question repeat nahi hota**.
(Raw quiz zip me physics folders me chemistry chapters mix the – wo filter kar diye.)

## Setup (15 min)
1. **GitHub**: naya repo `neet-reel-bot` banao (public = unlimited free minutes) aur ye poora folder push karo.
2. **Telegram**: @BotFather → `/newbot` → token lo. Bot ko apne channel/group me add karo (admin) ya khud ko `/start` bhejo. `TELEGRAM_CHAT_ID` @userinfobot / @RawDataBot se nikalo (channel ho to `-100...`).
3. **GitHub Secrets** (Repo → Settings → Secrets → Actions):
   - `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
   - `APP_NAME` = tumhare app ka naam, `PLAY_STORE_URL` = Play Store link
   - (optional) `FIREBASE_SERVICE_ACCOUNT` = service-account JSON (Firebase → Project settings → Service accounts)
4. **App screenshots**: 3-5 screenshots `assets/app/` me daal do (CTA me phone ke andar dikhenge).
5. **Test**: Repo → Actions → *NEET Daily Reels* → Run workflow (custom_text me `/bio` likho to sirf biology).
6. **Cloudflare Worker** (Telegram se command dene ke liye, optional):
   ```bash
   cd cloudflare-worker
   # wrangler.toml me GITHUB_REPO badlo
   npx wrangler login
   npx wrangler secret put TELEGRAM_BOT_TOKEN
   npx wrangler secret put TELEGRAM_CHAT_ID
   npx wrangler secret put GITHUB_TOKEN      # fine-grained PAT: repo -> Actions: Read & write
   npx wrangler secret put WEBHOOK_SECRET    # koi bhi random string
   npx wrangler deploy
   curl "https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://<worker>.workers.dev&secret_token=<WEBHOOK_SECRET>"
   ```
   (Ye step optional hai. Bina Cloudflare ke bhi GitHub Actions ke *Run workflow* button se chala sakte ho.)

## Telegram commands
`/all` · `/physics` · `/chem` · `/bio` · `/bio genetics` (chapter word) · `/help`

## Local test
```bash
pip install -r requirements.txt && sudo apt install ffmpeg
python main.py --offline --subjects physics     # bina internet/voice ke test (awaaz nakli hum)
python main.py --subjects biology --no-send     # asli voice, Telegram par nahi bhejta
```

## Kuch badalna ho
- Hooks / voice lines / CTA text: `content.py`
- Look (colors, layout, animation): `render.py`; assets dobara: `python tools/make_assets.py`
- Naye questions: `python tools/build_data.py <quiz_data> <bio11> <bio12>`
- Voice: env `TTS_VOICE_HI`, `TTS_VOICE_EN` (jaise `hi-IN-MadhurNeural`)

## Dhyan do
- Reel ~35-40 sec, 1080x1920, ~5-6 MB; ek reel ka render ~2-4 min (GitHub runner par).
- Instagram/YouTube par auto-post nahi hota – Telegram se download karke daalo (caption already taiyaar hai, answer spoiler me).
