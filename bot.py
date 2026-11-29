import asyncio
import html
import logging
import os
import tempfile
import uuid
from collections import OrderedDict

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction, ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiohttp import web
import config
from services import cache, deezer, downloader
from services.deezer import Track

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jk-music-bot")

router = Router()
SEM = asyncio.Semaphore(config.MAX_PARALLEL)

SEARCHES: "OrderedDict[str, tuple[str, list[Track]]]" = OrderedDict()
TRACKS: "OrderedDict[int, Track]" = OrderedDict()


def _remember(store: OrderedDict, key, value, limit: int) -> None:
    store[key] = value
    store.move_to_end(key)
    while len(store) > limit:
        store.popitem(last=False)


def fmt_dur(sec: int) -> str:
    return f"{sec // 60}:{sec % 60:02d}"


def results_kb(token: str, tracks: list[Track], page: int) -> InlineKeyboardMarkup:
    size = config.PAGE_SIZE
    pages = max(1, (len(tracks) + size - 1) // size)
    kb = InlineKeyboardBuilder()
    for t in tracks[page * size : (page + 1) * size]:
        kb.button(
            text=f"🎵 {t.artist} – {t.title} · {fmt_dur(t.duration)}"[:62],
            callback_data=f"a:{t.id}",
        )
    kb.adjust(1)
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"p:{token}:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"{page + 1}/{pages}", callback_data="noop"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"p:{token}:{page + 1}"))
    kb.row(*nav)
    return kb.as_markup()


def results_text(title: str, total: int) -> str:
    return f"<b>{html.escape(title)}</b>\nTopildi: <b>{total}</b> ta. Yuklash uchun qo'shiqni tanlang 👇"


@router.message(CommandStart())
async def cmd_start(m: Message):
    await m.answer(
        "🎧 <b>JK Music Bot</b>ga xush kelibsiz!\n\n"
        "• Ijrochi nomini yozing (masalan: <code>Macan</code>) — barcha qo'shiqlari chiqadi\n"
        "• Yoki qo'shiq nomini yozing (<code>Macan Asphalt 8</code>)\n"
        "• Qo'shiq <b>MP3</b> shaklida yuboriladi, tagidagi tugma orqali <b>MP4</b> klipni ham olasiz.\n\n"
        "Qidirishni boshlang 👇"
    )


@router.message(Command("help"))
async def cmd_help(m: Message):
    await m.answer("Shunchaki ijrochi yoki qo'shiq nomini yozing. Muammo bo'lsa, qayta urinib ko'ring.")


@router.message(F.text & ~F.text.startswith("/"))
async def on_query(m: Message):
    query = m.text.strip()[:100]
    await m.bot.send_chat_action(m.chat.id, ChatAction.TYPING)
    title, tracks = await deezer.search(query)
    if not tracks:
        await m.answer("😕 Hech narsa topilmadi. Boshqacha yozib ko'ring.")
        return
    token = uuid.uuid4().hex[:8]
    _remember(SEARCHES, token, (title, tracks), 300)
    for t in tracks:
        _remember(TRACKS, t.id, t, 5000)
    await m.answer(results_text(title, len(tracks)), reply_markup=results_kb(token, tracks, 0))


@router.callback_query(F.data.startswith("p:"))
async def on_page(c: CallbackQuery):
    _, token, page = c.data.split(":")
    data = SEARCHES.get(token)
    if not data:
        await c.answer("Qidiruv eskirgan, qaytadan yozing.", show_alert=True)
        return
    title, tracks = data
    await c.message.edit_reply_markup(reply_markup=results_kb(token, tracks, int(page)))
    await c.answer()


@router.callback_query(F.data == "noop")
async def on_noop(c: CallbackQuery):
    await c.answer()


async def _get_track(track_id: int) -> Track | None:
    t = TRACKS.get(track_id)
    if t:
        return t
    t = await deezer.get_track(track_id)
    if t:
        _remember(TRACKS, t.id, t, 5000)
    return t


@router.callback_query(F.data.startswith(("a:", "v:")))
async def on_download(c: CallbackQuery):
    kind_code, tid = c.data.split(":")
    kind = "audio" if kind_code == "a" else "video"
    track = await _get_track(int(tid))
    if not track:
        await c.answer("Qo'shiq topilmadi.", show_alert=True)
        return
    await c.answer("⏳ Tayyorlanmoqda...")
    await deliver(c.message, track, kind)


def video_kb(track_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🎬 MP4 klip", callback_data=f"v:{track_id}")]]
    )


async def deliver(msg: Message, track: Track, kind: str):
    bot: Bot = msg.bot
    me = await bot.me()
    caption = f"🎧 @{me.username}"
    markup = video_kb(track.id) if kind == "audio" else None

    cached = cache.get(track.id, kind)
    if cached:
        try:
            if kind == "audio":
                await msg.answer_audio(cached, caption=caption, reply_markup=markup)
            else:
                await msg.answer_video(cached, caption=f"🎬 {track.artist} – {track.title}\n{caption}")
            return
        except Exception:
            log.warning("cached file_id ishlamadi, qayta yuklanadi")

    status = await msg.answer(f"⏳ <b>{html.escape(track.artist)} – {html.escape(track.title)}</b> yuklanmoqda...")
    action = ChatAction.UPLOAD_VOICE if kind == "audio" else ChatAction.UPLOAD_VIDEO
    try:
        async with SEM:
            with tempfile.TemporaryDirectory() as tmp:
                fn = downloader.download_audio if kind == "audio" else downloader.download_video
                await bot.send_chat_action(msg.chat.id, action)
                path = await asyncio.to_thread(fn, track, tmp)
                if os.path.getsize(path) > config.MAX_FILE_MB * 1024 * 1024:
                    await status.edit_text("⚠️ Fayl Telegram limitidan (50 MB) katta.")
                    return
                await bot.send_chat_action(msg.chat.id, action)
                if kind == "audio":
                    thumb = None
                    if track.cover:
                        try:
                            async with deezer.session().get(track.cover) as r:
                                thumb = BufferedInputFile(await r.read(), "cover.jpg")
                        except Exception:
                            pass
                    sent = await msg.answer_audio(
                        FSInputFile(path),
                        title=track.title,
                        performer=track.artist,
                        duration=track.duration or None,
                        thumbnail=thumb,
                        caption=caption,
                        reply_markup=markup,
                    )
                    cache.put(track.id, kind, sent.audio.file_id)
                else:
                    sent = await msg.answer_video(
                        FSInputFile(path),
                        caption=f"🎬 {track.artist} – {track.title}\n{caption}",
                        supports_streaming=True,
                    )
                    cache.put(track.id, kind, sent.video.file_id)
        await status.delete()
    except Exception as e:
        log.exception("yuklashda xato: %s", e)
        await status.edit_text("❌ Yuklab bo'lmadi. Birozdan so'ng qayta urinib ko'ring yoki boshqa qo'shiqni tanlang.")



async def start_web():
    async def health(request):
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "10000"))).start()




async def main():
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN .env faylida ko'rsatilmagan!")
    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    await start_web()
    dp.include_router(router)
    try:
        await dp.start_polling(bot)
    finally:
        await deezer.close()


if __name__ == "__main__":
    asyncio.run(main())
