import os, hmac, hashlib, json
from urllib.parse import parse_qsl
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl, Field
from dotenv import load_dotenv
from database import init_db, create_offer, list_offers
from datetime import datetime, timedelta, timezone
import secrets, re

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "")
app = FastAPI(title="GiftOffers Mini App")
app.mount("/static", StaticFiles(directory="static"), name="static")
init_db()

def verify_init_data(init_data: str):
    if not TOKEN:
        raise HTTPException(503, "BOT_TOKEN не настроен")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise HTTPException(401, "Нет Telegram initData")
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise HTTPException(401, "Недействительная Telegram-сессия")
    try:
        user = json.loads(pairs["user"])
    except Exception:
        raise HTTPException(401, "Не удалось прочитать пользователя")
    return user

class OfferIn(BaseModel):
    init_data: str
    nft_url: HttpUrl
    nft_title: str = Field(min_length=2, max_length=80)
    amount: int = Field(ge=1, le=1000000)
    currency: str
    hours: int = Field(ge=1, le=168)

@app.get("/")
def index():
    return FileResponse("static/index.html")

@app.post("/api/offers")
def new_offer(body: OfferIn):
    user = verify_init_data(body.init_data)
    username = (user.get("username") or "").strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
        raise HTTPException(400, "Установите username Telegram в настройках профиля, чтобы получатель мог открыть отправку подарка.")
    if body.currency not in ("Stars", "TON"):
        raise HTTPException(400, "Недопустимая валюта")
    code = "GO-" + secrets.token_hex(6).upper()
    expires = (datetime.now(timezone.utc) + timedelta(hours=body.hours)).isoformat()
    create_offer({
        "code": code, "owner_id": int(user["id"]),
        "owner_username": username,
        "nft_url": str(body.nft_url), "nft_title": body.nft_title,
        "amount": body.amount, "currency": body.currency,
        "expires_at": expires
    })
    return {"code": code, "status": "open"}

@app.get("/api/offers")
def my_offers(init_data: str):
    user = verify_init_data(init_data)
    rows = list_offers(int(user["id"]))
    return [{"code": r["code"], "title": r["nft_title"], "amount": r["amount"],
             "currency": r["currency"], "status": r["status"], "expires_at": r["expires_at"]}
            for r in rows]
