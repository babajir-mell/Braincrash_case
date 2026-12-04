"""BrainCrash bot: нативная кнопка «Играть» + API для выдачи монет и банов.
Установка: pip install aiogram aiohttp aiohttp-cors
Запуск:    BOT_TOKEN=... WEBAPP_URL=https://<ник>.github.io/Braincrash_case/ python bot.py
API должен быть доступен по HTTPS (nginx / Cloudflare Tunnel / хостинг), адрес вписать в CFG.API в index.html.
"""
import asyncio, json, os
from aiohttp import web
import aiohttp_cors
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart

TOKEN = os.environ["BOT_TOKEN"]
URL = os.environ["WEBAPP_URL"]
ADMIN_PASS = os.getenv("ADMIN_PASS", "бабачай_шляпринат")
DB = "db.json"

def load():
    try: return json.load(open(DB, encoding="utf-8"))
    except Exception: return {"next": 100, "tg2id": {}, "grant": {}, "banned": []}

def save(d): json.dump(d, open(DB, "w", encoding="utf-8"), ensure_ascii=False)

db = load()
bot = Bot(TOKEN)
dp = Dispatcher()

@dp.message(CartStart := CommandStart())
async def start(m: types.Message):
    await m.answer("Нажмите «Играть» слева внизу, чтобы открыть BrainCrash.")

async def sync(req):
    tg = req.query.get("tg", "0"); uid = int(req.query.get("id", 0))
    if tg != "0":
        if tg not in db["tg2id"]:
            db["tg2id"][tg] = db["next"]; db["next"] += 1
        uid = db["tg2id"][tg]
    grant = db["grant"].pop(str(uid), 0); save(db)
    return web.json_response({"uid": uid, "grant": grant, "banned": uid in db["banned"]})

async def admin(req):
    j = await req.json()
    if j.get("password") != ADMIN_PASS:
        return web.json_response({"ok": False}, status=403)
    uid, act = int(j["id"]), j["action"]
    if act == "give": db["grant"][str(uid)] = db["grant"].get(str(uid), 0) + int(j.get("amount", 0))
    elif act == "ban" and uid not in db["banned"]: db["banned"].append(uid)
    elif act == "unban" and uid in db["banned"]: db["banned"].remove(uid)
    save(db)
    return web.json_response({"ok": True})

async def main():
    # нативная кнопка меню «Играть»
    await bot.set_chat_menu_button(menu_button=types.MenuButtonWebApp(text="Играть", web_app=types.WebAppInfo(url=URL)))
    app = web.Application()
    app.router.add_get("/sync", sync)
    app.router.add_post("/admin", admin)
    cors = aiohttp_cors.setup(app, defaults={"*": aiohttp_cors.ResourceOptions(allow_headers="*", allow_methods="*")})
    for r in list(app.router.routes()): cors.add(r.resource) if r.resource else None
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080))).start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
