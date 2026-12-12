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

# Теперь сервер принимает еще и ставку (bet)
class UpgradeRequest(BaseModel):
    user_id: int
    chance: int
    bet: int 

# --- API ЭНДПОИНТ ДЛЯ АПГРЕЙДА ---
@app.post("/api/upgrade")
async def api_upgrade(req: UpgradeRequest):
    user_id = req.user_id
    
    # Ограничиваем шанс от 1% до 70%, а ставку от 1 до 5000
    chance = max(1, min(req.chance, 70)) 
    bet = max(1, min(req.bet, 5000))
    
    balance = user_balances.get(user_id, 0)
    if balance < bet:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance}
    
    # Списываем ставку
    user_balances[user_id] -= bet
    
    # РАСЧЕТ ВЫИГРЫША: Чем ниже шанс, тем выше награда
    payout = int((bet * (100 / chance)) * 0.9)
    if payout <= bet: 
        payout = bet + 1 

    # Крутим рандом
    if random.random() < (chance / 100.0):
        # Успех
        user_balances[user_id] += payout
        new_balance = user_balances[user_id]
        return {"success": True, "message": f"🎉 УСПЕХ! Вы выиграли {payout} ⭐", "balance": new_balance, "payout": payout}
    else:
        # Неудача
        new_balance = user_balances[user_id]
        return {"success": False, "message": f"💥 НЕУДАЧА! Вы потеряли {bet} ⭐", "balance": new_balance, "payout": 0}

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
    user_balances[user_id] = user_balances.get(user_id, 0) + 5000 # Дадим 5000 для тестов!
    await message.answer(f"🎁 Начислено 5000 звезд!\nТвой баланс: {user_balances[user_id]} ⭐")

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
