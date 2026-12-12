import asyncio
import random
import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery

# ВАЖНО: Вставьте сюда ваш токен от BotFather!
BOT_TOKEN = "8765870958:AAHYzxAjNbnk4sGRIfMAAKIlwIUvRpjmOOM"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
user_balances = {}

# --- ИНИЦИАЛИЗАЦИЯ ВЕБ-СЕРВЕРА ---
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"],
    allow_headers=["*"],
)

class UpgradeRequest(BaseModel):
    user_id: int

# --- API ЭНДПОИНТ ДЛЯ АПГРЕЙДА ---
@app.post("/api/upgrade")
async def api_upgrade(req: UpgradeRequest):
    user_id = req.user_id
    cost = 10
    win_chance = 0.7 # <--- ВОТ ЗДЕСЬ ЗАДАЕТСЯ ШАНС (0.7 = 70%)
    
    balance = user_balances.get(user_id, 0)
    if balance < cost:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance, "chance": int(win_chance * 100)}
    
    # Списываем 10 звезд за попытку
    user_balances[user_id] -= cost
    
    if random.random() < win_chance:
        # Если успех - начисляем 20 звезд
        user_balances[user_id] += 20
        new_balance = user_balances[user_id]
        return {"success": True, "message": "🎉 УСПЕХ! Вы выиграли 20 ⭐", "balance": new_balance, "chance": int(win_chance * 100)}
    else:
        # Если неудача
        new_balance = user_balances[user_id]
        return {"success": False, "message": "💥 НЕУДАЧА! Вы потеряли 10 ⭐", "balance": new_balance, "chance": int(win_chance * 100)}


# --- КОМАНДЫ БОТА ---
@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(f"Привет, {message.from_user.first_name}!\nТвой баланс: {user_balances.get(message.from_user.id, 0)} ⭐")

@dp.message(Command("balance"))
async def cmd_balance(message: Message):
    await message.answer(f"Ваш баланс: {user_balances.get(message.from_user.id, 0)} ⭐")

@dp.message(Command("addstars"))
async def cmd_addstars(message: Message):
    user_id = message.from_user.id
    user_balances[user_id] = user_balances.get(user_id, 0) + 100
    await message.answer(f"🎁 Начислено 100 звезд!\nТвой баланс: {user_balances[user_id]} ⭐")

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
    user_balances[user_id] = user_balances.get(user_id, 0) + amount
    await message.answer(f"✅ Вы пополнили баланс на {amount} звезд!\nБаланс: {user_balances[user_id]} ⭐")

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
