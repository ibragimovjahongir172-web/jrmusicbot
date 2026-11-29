# 🎧 JK Music Bot

Telegram musiqa boti: ijrochi yoki qo'shiq nomini yozasiz — natijalar ro'yxati chiqadi,
tanlaganingiz **MP3** bo'lib keladi, tugma orqali **MP4** klipni ham olasiz.

## O'rnatish
1. Telegramda **@BotFather** orqali bot yarating va tokenni oling.
2. **ffmpeg** o'rnating (Windows: https://ffmpeg.org, Linux: `sudo apt install ffmpeg`).
3. Loyiha papkasida:
   ```
   pip install -r requirements.txt
   copy .env.example .env      (Linux: cp .env.example .env)
   ```
   `.env` ichiga `BOT_TOKEN` ni yozing.
4. Ishga tushiring: `python bot.py`

Docker bilan: `docker build -t jk-bot . && docker run -d --env-file .env jk-bot`

## Qanday ishlaydi
- Qidiruv va qo'shiqlar ro'yxati: Deezer ochiq API (API kalit kerak emas).
- Audio/video fayl: yt-dlp + ffmpeg.
- Bir marta yuklangan qo'shiq `cache.db` da saqlanadi — keyingi safar darhol yuboriladi.

## Eslatma
- Telegram bot fayl limiti ~50 MB (MP4 klip 480p gacha olinadi).
- Server (VPS) IP si YouTube tomonidan bloklansa, brauzerdan `cookies.txt` eksport qilib, `.env` da `YT_COOKIES` ga yo'lini yozing.
- Mualliflik huquqi bilan himoyalangan musiqani yuklash va tarqatish uchun javobgarlik o'zingizda.
