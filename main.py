import asyncio
import random
import os
import uvicorn
import sqlite3
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery, ReplyKeyboardMarkup, KeyboardButton

# ВАЖНО: Вставьте сюда ваш токен от BotFather!
BOT_TOKEN = "8765870958:AAHYzxAjNbnk4sGRIfMAAKIlwIUvRpjmOOM"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- РАБОТА С БАЗОЙ ДАННЫХ ---
def init_db():
    conn = sqlite3.connect('game.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, balance INTEGER)''')
    conn.commit()
    conn.close()

def get_balance(user_id):
    conn = sqlite3.connect('game.db')
    cursor = conn.cursor()
    cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return row[0]
    else:
        conn = sqlite3.connect('game.db')
        cursor = conn.cursor()
        cursor.execute('INSERT INTO users (user_id, balance) VALUES (?, ?)', (user_id, 0))
        conn.commit()
        conn.close()
        return 0

def update_balance(user_id, new_balance):
    conn = sqlite3.connect('game.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET balance = ? WHERE user_id = ?', (new_balance, user_id))
    conn.commit()
    conn.close()

init_db()

# --- ИНИЦИАЛИЗАЦИЯ ВЕБ-СЕРВЕРА ---
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

class UpgradeRequest(BaseModel):
    user_id: int
    chance: int
    bet: int 

@app.get("/api/balance/{user_id}")
async def api_get_balance(user_id: int):
    return {"balance": get_balance(user_id)}

@app.post("/api/upgrade")
async def api_upgrade(req: UpgradeRequest):
    user_id = req.user_id
    chance = max(1, min(req.chance, 70)) 
    bet = max(1, min(req.bet, 5000))
    
    balance = get_balance(user_id)
    if balance < bet:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance}
    
    balance -= bet
    update_balance(user_id, balance)
    
    payout = int((bet * (100 / chance)) * 0.9)
    if payout <= bet: payout = bet + 1 

    if random.random() < (chance / 100.0):
        balance += payout
        update_balance(user_id, balance)
        return {"success": True, "message": f"🎉 УСПЕХ! Вы выиграли {payout} ⭐", "balance": balance, "payout": payout}
    else:
        return {"success": False, "message": f"💥 НЕУДАЧА! Вы потеряли {bet} ⭐", "balance": balance, "payout": 0}

# --- КОМАНДЫ БОТА ---
@dp.message(CommandStart())
async def cmd_start(message: Message):
    # Создаем клавиатуру
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🎁 Пополнить"), 
                KeyboardButton(text="💰 Баланс")
            ],
            [
                KeyboardButton(text="📢 Канал")
            ]
        ],
        resize_keyboard=True
    )
    
    # Отправляем сообщение ВМЕСТЕ с клавиатурой
    await message.answer(
        f"Привет, {message.from_user.first_name}!\nТвой баланс: {get_balance(message.from_user.id)} ⭐",
        reply_markup=keyboard
    )

# Обработчики кнопок
@dp.message(lambda message: message.text == "💰 Баланс")
async def btn_balance(message: Message):
    await message.answer(f"Ваш баланс: {get_balance(message.from_user.id)} ⭐")

@dp.message(lambda message: message.text == "🎁 Пополнить")
async def btn_topup(message: Message):
    await bot.send_invoice(
        chat_id=message.chat.id, title="Пополнение", description="Покупка 50 звезд",
        payload="topup_50", provider_token="", currency="XTR",
        prices=[LabeledPrice(label="Звезды", amount=50)]
    )

@dp.message(lambda message: message.text == "📢 Канал")
async def btn_channel(message: Message):
    await message.answer("Подписывайтесь на наш канал: https://t.me/Makdim_shop_bot_kanal")

@dp.message(Command("balance"))
async def cmd_balance(message: Message):
    await message.answer(f"Ваш баланс: {get_balance(message.from_user.id)} ⭐")

@dp.message(Command("addstars"))
async def cmd_addstars(message: Message):
    user_id = message.from_user.id
    new_balance = get_balance(user_id) + 5000
    update_balance(user_id, new_balance)
    await message.answer(f"🎁 Начислено 5000 звезд!\nТвой баланс: {new_balance} ⭐")

@dp.message(Command("topup"))
async def cmd_topup(message: Message):
    await bot.send_invoice(
        chat_id=message.chat.id, title="Пополнение", description="Покупка 50 звезд",
        payload="topup_50", provider_token="", currency="XTR",
        prices=[LabeledPrice(label="Звезды", amount=50)]
    )

@dp.pre_checkout_query()
async def process_pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(lambda message: message.successful_payment is not None)
async def payment_received(message: Message):
    amount = message.successful_payment.total_amount
    user_id = message.from_user.id
    new_balance = get_balance(user_id) + amount
    update_balance(user_id, new_balance)
    await message.answer(f"✅ Вы пополнили баланс на {amount} звезд!\nБаланс: {new_balance} ⭐")

# --- ЗАПУСК ---
async def main():
    print("Запускаю бота и веб-сервер...")
    await bot.delete_webhook(drop_pending_updates=True)
    
    config = uvicorn.Config(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), log_level="info")
    server = uvicorn.Server(config)
    
    await asyncio.gather(
        dp.start_polling(bot),
        server.serve()
    )

if __name__ == "__main__":
    asyncio.run(main())
