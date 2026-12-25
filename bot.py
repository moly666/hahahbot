import os, asyncio, logging, re, html
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, InlineQuery, InlineQueryResultArticle, InputTextMessageContent, LinkPreviewOptions, CallbackQuery
from database import init_db, get_offer, accept_offer

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "").lstrip("@")
logging.basicConfig(level=logging.INFO)

bot = Bot(TOKEN)
dp = Dispatcher()

@dp.message(Command("teamexe"))
async def open_app(message: Message):
    if not WEBAPP_URL.startswith("https://"):
        await message.answer("Mini App ещё не настроен: укажи HTTPS WEBAPP_URL в .env.")
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🚀 Открыть GiftOffers", web_app=WebAppInfo(url=WEBAPP_URL))
    ]])
    await message.answer(
        "🛡 GiftOffers — сервис оформления офферов\n\n"
        "Создавайте предложения на Telegram-подарки, "
        "делитесь ими через Inline Mode и отслеживайте статусы.\n\n"
        "Кнопка «Передать» открывает Telegram для отправки подарка автору оффера.",
        reply_markup=kb
    )

@dp.inline_query()
async def inline_share(query: InlineQuery):
    code = query.query.strip().upper()
    if not re.fullmatch(r"GO-[A-F0-9]{12}", code):
        await query.answer([], cache_time=1, is_personal=True)
        return
    offer = get_offer(code)
    if not offer:
        await query.answer([], cache_time=1, is_personal=True)
        return
    owner_username = (offer.get("owner_username") or "").strip().lstrip("@")
    if owner_username and re.fullmatch(r"[A-Za-z0-9_]{5,32}", owner_username):
        transfer_button = InlineKeyboardButton(
            text="🎁 Передать",
            url=f"tg://send_gift?to=@{owner_username}"
        )
        transfer_note = f"Подарок можно отправить автору: @{owner_username}."
    else:
        transfer_button = InlineKeyboardButton(
            text="Передача недоступна",
            callback_data=f"no_username:{code}"
        )
        transfer_note = "У автора оффера нет username Telegram, поэтому ссылка на отправку подарка недоступна."
    nft_title = html.escape(str(offer["nft_title"]))
    nft_url_raw = str(offer["nft_url"]).strip()
    if not re.match(r"^https?://", nft_url_raw, re.IGNORECASE):
        nft_url_raw = "https://" + nft_url_raw
    nft_url = html.escape(nft_url_raw, quote=True)
    expires_text = str(offer.get("expires_at", ""))
    try:
        from datetime import datetime
        expires_dt = datetime.fromisoformat(expires_text)
        expires_text = expires_dt.strftime("%d.%m.%Y в %H:%M UTC")
    except (TypeError, ValueError):
        expires_text = "указан в оффере"

    body = (f"🎁 <b>ПРЕДЛОЖЕНИЕ НА ПОДАРОК</b>\n\n"
            f"<b>{nft_title}</b>\n"
            f"{html.escape(nft_url_raw)}\n\n"
            f"💎 Предложение: <b>{offer['amount']} {html.escape(str(offer['currency']))}</b>\n"
            f"👤 Автор: @{html.escape(owner_username or 'пользователь')}\n"
            f"⏳ Действует до: {html.escape(expires_text)}\n"
            f"Код: <code>{code}</code>")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 ПОКАЗАТЬ ПОДАРОК", url=nft_url_raw)],
        [InlineKeyboardButton(text="✕ Отклонить", callback_data=f"decline:{code}"),
         InlineKeyboardButton(text="✓ Принять", callback_data=f"accept:{code}")]
    ])
    result = InlineQueryResultArticle(
        id=code, title=f"{offer['amount']} {offer['currency']} · {offer['nft_title']}",
        description="Предложение на Telegram-подарок",
        input_message_content=InputTextMessageContent(
            message_text=body, parse_mode="HTML",
            link_preview_options=LinkPreviewOptions(
                url=nft_url_raw, is_disabled=False,
                prefer_large_media=True, show_above_text=True
            )
        ),
        reply_markup=kb
    )
    await query.answer([result], cache_time=1, is_personal=True)

@dp.callback_query(F.data.startswith("no_username:"))
async def no_username(call: CallbackQuery):
    await call.answer(
        "У автора оффера не указан username Telegram. Попросите его установить username и создать новый оффер.",
        show_alert=True
    )

@dp.callback_query(F.data.startswith("accept:"))
async def accept(call: CallbackQuery):
    code = call.data.split(":", 1)[1]
    ok, message = accept_offer(code, call.from_user.id)
    if not ok:
        await call.answer(message, show_alert=True)
        return
    offer = get_offer(code)
    owner_username = (offer.get("owner_username") or "").strip().lstrip("@") if offer else ""
    rows = []
    if offer:
        nft_url = str(offer["nft_url"]).strip()
        if not re.match(r"^https?://", nft_url, re.IGNORECASE):
            nft_url = "https://" + nft_url
        rows.append([InlineKeyboardButton(text="🎁 ПОКАЗАТЬ ПОДАРОК", url=nft_url)])
    if owner_username and re.fullmatch(r"[A-Za-z0-9_]{5,32}", owner_username):
        rows.append([InlineKeyboardButton(text="🎁 Передать", url=f"tg://send_gift?to=@{owner_username}")])
    if call.message:
        await call.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await call.answer("Предложение принято. Передача подарка и расчёт выполняются отдельно в Telegram.", show_alert=True)

@dp.callback_query(F.data.startswith("decline:"))
async def decline(call: CallbackQuery):
    await call.answer("Предложение отклонено.", show_alert=True)

async def main():
    if not TOKEN:
        raise RuntimeError("Укажи BOT_TOKEN в .env")
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
