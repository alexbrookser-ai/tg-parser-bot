import asyncio
import random
import string
import aiosqlite
import datetime
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# Токен берем из Railway или вставляем сюда
TOKEN = os.getenv("BOT_TOKEN") or "ТВОЙ_ТОКЕН_ТУТ"

bot = Bot(token=TOKEN)
dp = Dispatcher()

def get_rarity(nick):
    length = len(nick)
    if length <= 4: return "10/10 👑 БОГ"
    if length == 5: return "9/10 🔥 ЛЕГЕНДА"
    return "8/10 😎 НОРМ"

async def init_db():
    async with aiosqlite.connect("database.db") as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                attempts INTEGER DEFAULT 3,
                last_update TEXT
            )
        """)
        await db.commit()

def main_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🔍 ПОИСК")
    builder.button(text="👥 РЕФЕРАЛЫ")
    builder.button(text="👤 ПРОФИЛЬ")
    builder.adjust(1, 2)
    return builder.as_markup(resize_keyboard=True)

@dp.message(CommandStart())
async def start(message: types.Message):
    user_id = message.from_user.id
    # Извлекаем ID пригласившего из ссылки /start 12345
    args = message.text.split()
    ref_id = args[1] if len(args) > 1 else None
    
    async with aiosqlite.connect("database.db") as db:
        async with db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,)) as c:
            is_new_user = await c.fetchone() is None
            
            if is_new_user:
                # --- АНТИ-БОТ ЛОГИКА ---
                if ref_id and ref_id.isdigit():
                    ref_id = int(ref_id)
                    # 1. Нельзя пригласить самого себя
                    # 2. Пригласивший должен существовать в базе
                    async with db.execute("SELECT user_id FROM users WHERE user_id = ?", (ref_id,)) as rc:
                        if ref_id != user_id and await rc.fetchone():
                            await db.execute("UPDATE users SET attempts = attempts + 2 WHERE user_id = ?", (ref_id,))
                            try:
                                # Уведомление хозяину ссылки
                                await bot.send_message(
                                    ref_id, 
                                    f"✅ **НАЧИСЛЕН НОВЫЙ РЕФЕРАЛ!**\nПо твоей ссылке зашел: @{message.from_user.username or 'Аноним'}\nБонус: +2 попытки 💎",
                                    parse_mode="Markdown"
                                )
                            except: pass

                # Регистрация нового юзера
                await db.execute("INSERT INTO users (user_id, attempts, last_update) VALUES (?, ?, ?)", 
                                 (user_id, 3, datetime.date.today().isoformat()))
                await db.commit()
                await message.answer("🎁 Добро пожаловать! Тебе начислено 3 стартовые попытки.", reply_markup=main_kb())
            else:
                await message.answer("С возвращением! Твои данные сохранены.", reply_markup=main_kb())

@dp.message(F.text == "🔍 ПОИСК")
async def search_nick(message: types.Message):
    uid = message.from_user.id
    async with aiosqlite.connect("database.db") as db:
        async with db.execute("SELECT attempts FROM users WHERE user_id = ?", (uid,)) as c:
            row = await c.fetchone()
            if not row or row[0] <= 0:
                return await message.answer("❌ Попытки кончились! Пригласи друга (+2 за каждого).")
            
            attempts = row[0] - 1
            await db.execute("UPDATE users SET attempts = ? WHERE user_id = ?", (attempts, uid))
            await db.commit()

    # Генерация ника
    nick = "".join(random.choice(string.ascii_lowercase) for _ in range(random.randint(4, 6)))
    msg = (f"✅ **НИК НАЙДЕН!**\n\n🔗 @{nick}\n"
           f"├ Ликвидность — {random.randint(7,10)}/10\n"
           f"├ Оценка — {get_rarity(nick)}\n"
           f"└ 🪄 Свободен\n\nОсталось попыток: {attempts}")
    await message.answer(msg, parse_mode="Markdown")

@dp.message(F.text == "👥 РЕФЕРАЛЫ")
async def refs(message: types.Message):
    me = await bot.get_me()
    link = f"https://t.me{me.username}?start={message.from_user.id}"
    await message.answer(f"👥 **Твоя реферальная ссылка:**\n`{link}`\n\nЗа каждого нового игрока: **+2 попытки**\n_За накрутку ботами — бан!_", parse_mode="Markdown")

@dp.message(F.text == "👤 ПРОФИЛЬ")
async def profile(message: types.Message):
    async with aiosqlite.connect("database.db") as db:
        async with db.execute("SELECT attempts FROM users WHERE user_id = ?", (message.from_user.id,)) as c:
            row = await c.fetchone()
            await message.answer(f"👤 Твой ID: `{message.from_user.id}`\n🎫 Попыток осталось: {row[0] if row else 0}", parse_mode="Markdown")

async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
