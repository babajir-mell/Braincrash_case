import asyncio
import sqlite3
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import FSInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiohttp import web

# Берем токен из настроек Render (Environment Variables)
TOKEN = os.getenv("BOT_TOKEN") 
ADMIN_PASSWORD = "бабачай_шляпринат"

# --- БАЗА ДАННЫХ ---
conn = sqlite3.connect("game.db")
cursor = conn.cursor()
cursor.execute("""CREATE TABLE IF NOT EXISTS players (
    tg_id INTEGER PRIMARY KEY,
    game_id INTEGER UNIQUE,
    username TEXT,
    coins INTEGER DEFAULT 0,
    is_banned INTEGER DEFAULT 0
)""")
conn.commit()

class AdminStates(StatesGroup):
    waiting_for_password = State()

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- ФУНКЦИИ БАЗЫ ---
def register_player(tg_id, username):
    cursor.execute("SELECT * FROM players WHERE tg_id = ?", (tg_id,))
    user = cursor.fetchone()
    if not user:
        cursor.execute("SELECT MAX(game_id) FROM players")
        max_id = cursor.fetchone()[0]
        new_game_id = 100 if max_id is None else max_id + 1
        cursor.execute("INSERT INTO players (tg_id, game_id, username) VALUES (?, ?, ?)", (tg_id, new_game_id, username))
        conn.commit()
        return new_game_id
    return user[1]

# --- ОБЫЧНЫЕ КОМАНДЫ ---
@dp.message(Command("start"))
async def start(message: types.Message):
    game_id = register_player(message.from_user.id, message.from_user.username or "Без юзернейма")
    
    text = (
        f"Привет! 👋 Добро пожаловать в BrainCrash! 🍊\n"
        f"Твой игровой ID: {game_id}\n\n"
        f"Твои брейноты уже заждались апгрейда. Жми кнопки, открывай кейсы и качай свои статы!\n"
        f"Погнали! 🚀"
    )
    
    # Отправляем фото с подписью (БЕЗ КНОПКИ)
    try:
        photo = FSInputFile("photo.png")
        await message.answer_photo(photo=photo, caption=text)
    except Exception as e:
        # Если фото нет, отправим просто текст
        await message.answer(text)

@dp.message(Command("profile"))
async def profile(message: types.Message):
    cursor.execute("SELECT game_id, username, coins, is_banned FROM players WHERE tg_id = ?", (message.from_user.id,))
    user = cursor.fetchone()
    if user:
        game_id, username, coins, is_banned = user
        status = "🔴 Забанен" if is_banned else "🟢 Активен"
        text = (
            f"👤 **Твой профиль**\n\n"
            f"🆔 ID: {game_id}\n"
            f"🏷 Юзернейм: @{username}\n"
            f"💰 Монеты: {coins}\n"
            f"⚡ Статус: {status}"
        )
        await message.answer(text, parse_mode="Markdown")
    else:
        await message.answer("Сначала напиши /start!")

# --- АДМИНКА В БОТЕ ---
@dp.message(Command("admin"))
async def admin_login(message: types.Message, state: FSMContext):
    await message.answer("🔐 Введите пароль для входа в админ-панель:")
    await state.set_state(AdminStates.waiting_for_password)

@dp.message(AdminStates.waiting_for_password)
async def check_password(message: types.Message, state: FSMContext):
    if message.text == ADMIN_PASSWORD:
        await message.answer("✅ Пароль верный. Вы в админ-панели!\nТеперь используйте сайт для выдачи монет.")
        await state.clear()
    else:
        await message.answer("❌ Неверный пароль.")
        await state.clear()

# --- API ДЛЯ СВЯЗИ С САЙТОМ (ADMIN) ---
async def handle_give(request):
    try:
        data = await request.json()
        target_id = int(data.get('target_id'))
        amount = int(data.get('amount'))
        
        cursor.execute("UPDATE players SET coins = coins + ? WHERE game_id = ?", (amount, target_id))
        conn.commit()
        return web.json_response({"status": "ok"})
    except Exception as e:
        return web.json_response({"status": "error", "error": str(e)}, status=400)

async def handle_ban(request):
    try:
        data = await request.json()
        target_id = int(data.get('target_id'))
        
        cursor.execute("UPDATE players SET is_banned = 1 WHERE game_id = ?", (target_id,))
        conn.commit()
        return web.json_response({"status": "ok"})
    except Exception as e:
        return web.json_response({"status": "error", "error": str(e)}, status=400)

# --- ЗАПУСК ---
async def main():
    print("Бот запущен! Ждем команды...")
    
    # Запускаем веб-сервер для сайта
    app = web.Application()
    app.router.add_post('/admin_give', handle_give)
    app.router.add_post('/admin_ban', handle_ban)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 8080)
    await site.start()
    
    # Запускаем бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
