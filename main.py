import asyncio
import random
import os
import uvicorn
import psycopg2
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

# ВАЖНО: Вставьте сюда ваш токен от BotFather!
BOT_TOKEN = "8765870958:AAHYzxAjNbnk4sGRIfMAAKIlwIUvRpjmOOM"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DATABASE_URL = os.environ.get("DATABASE_URL")

# --- СПИСОК ПРЕДМЕТОВ ---
ITEMS = {
    "diamond": {"name": "Алмаз 💎", "price": 100},
    "ice_cream": {"name": "Vice Ice Cream 🍦", "price": 500},
    "rose": {"name": "Роза 🌹", "price": 25},
    "bear": {"name": "Мишка 🧸", "price": 15}, 
    "rocket": {"name": "Ракета 🚀", "price": 50},
    "snoop_dog": {"name": "Snopp Dog 🐶", "price": 700},
    "hex_pot": {"name": "Hex Pot 🍯", "price": 500},
    "input_key": {"name": "Input Key 🗝️", "price": 670},
    "myth_mask": {"name": "Myth Mask 🎭", "price": 950},
    "toy_bear": {"name": "Toy Bear 🧸", "price": 3500}, 
    "swiss_watch": {"name": "Swiss Watch ⌚", "price": 6100},
    "diamond_ring": {"name": "Diamond Ring 💍", "price": 4100}
}

# --- РАБОТА С БАЗОЙ ДАННЫХ ---
def init_db():
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance INTEGER)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS inventory (user_id BIGINT, item_id TEXT, quantity INTEGER, PRIMARY KEY (user_id, item_id))''')
    conn.commit()
    cursor.close()
    conn.close()

def get_balance(user_id):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT balance FROM users WHERE user_id = %s', (user_id,))
    row = cursor.fetchone()
    if row:
        balance = row[0]
    else:
        cursor.execute('INSERT INTO users (user_id, balance) VALUES (%s, %s)', (user_id, 0))
        conn.commit()
        balance = 0
    cursor.close()
    conn.close()
    return balance

def update_balance(user_id, new_balance):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET balance = %s WHERE user_id = %s', (new_balance, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def add_item_to_inventory(user_id, item_id):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
    row = cursor.fetchone()
    if row:
        cursor.execute('UPDATE inventory SET quantity = quantity + 1 WHERE user_id = %s AND item_id = %s', (user_id, item_id))
    else:
        cursor.execute('INSERT INTO inventory (user_id, item_id, quantity) VALUES (%s, %s, 1)', (user_id, item_id))
    conn.commit()
    cursor.close()
    conn.close()

def buy_item(user_id, item_id, price):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT balance FROM users WHERE user_id = %s', (user_id,))
    row = cursor.fetchone()
    balance = row[0] if row else 0
    
    if balance >= price:
        new_balance = balance - price
        cursor.execute('UPDATE users SET balance = %s WHERE user_id = %s', (new_balance, user_id))
        conn.commit()
        cursor.close()
        conn.close()
        add_item_to_inventory(user_id, item_id)
        return True, new_balance
    else:
        cursor.close()
        conn.close()
        return False, balance

def sell_item(user_id, item_id, price):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
    row = cursor.fetchone()
    
    if row and row[0] > 0:
        if row[0] == 1:
            cursor.execute('DELETE FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
        else:
            cursor.execute('UPDATE inventory SET quantity = quantity - 1 WHERE user_id = %s AND item_id = %s', (user_id, item_id))
            
        sell_price = int(price * 0.8)
        new_balance = get_balance(user_id) + sell_price
        cursor.execute('UPDATE users SET balance = %s WHERE user_id = %s', (new_balance, user_id))
        conn.commit()
        cursor.close()
        conn.close()
        return True, new_balance, sell_price
    else:
        cursor.close()
        conn.close()
        return False, 0, 0

init_db()

# --- ВЕБ-СЕРВЕР ---
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class UpgradeRequest(BaseModel):
    user_id: int
    chance: int
    bet: int
    item_id: str
    mode: str

@app.get("/api/balance/{user_id}")
async def api_get_balance(user_id: int):
    return {"balance": get_balance(user_id)}

@app.get("/api/items")
async def api_get_items():
    return {"items": ITEMS}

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
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎁 Пополнить"), KeyboardButton(text="💰 Баланс")],
            [KeyboardButton(text="🎒 Инвентарь"), KeyboardButton(text="🛒 Рынок")],
            [KeyboardButton(text="📢 Канал")]
        ],
        resize_keyboard=True
    )
    await message.answer(f"Привет, {message.from_user.first_name}!\nТвой баланс: {get_balance(message.from_user.id)} ⭐", reply_markup=keyboard)

@dp.message(lambda message: message.text == "💰 Баланс")
async def btn_balance(message: Message):
    await message.answer(f"Ваш баланс: {get_balance(message.from_user.id)} ⭐")

@dp.message(lambda message: message.text == "🎒 Инвентарь")
async def btn_inventory(message: Message):
    user_id = message.from_user.id
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT item_id, quantity FROM inventory WHERE user_id = %s', (user_id,))
    items = cursor.fetchall()
    cursor.close()
    conn.close()
    
    valid_items = [(item_id, qty) for item_id, qty in items if item_id in ITEMS]
    
    if not valid_items:
        await message.answer("Ваш инвентарь пуст. Скорее купите что-нибудь на рынке!")
    else:
        text = "🎒 **Ваш инвентарь:**\n\n"
        keyboard_buttons = []
        
        for item_id, qty in valid_items:
            item_name = ITEMS[item_id]['name']
            text += f"• {item_name} — {qty} шт.\n"
            
            # Кнопка продажи (за звезды)
            sell_price = int(ITEMS[item_id]['price'] * 0.8)
            # Кнопка вывода (в реальный Telegram)
            keyboard_buttons.append([
                InlineKeyboardButton(text=f"💰 Продать {item_name} (+{sell_price}⭐)", callback_data=f"sell_{item_id}"),
                InlineKeyboardButton(text=f"📦 Вывести {item_name}", callback_data=f"withdraw_{item_id}")
            ])
        
        inline_kb = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")

@dp.message(lambda message: message.text == "🛒 Рынок")
async def btn_market(message: Message):
    text = "🛒 **Добро пожаловать на рынок!**\n\nВыберите подарок, чтобы купить его за звезды.\n\n"
    keyboard_buttons = []
    for item_id, info in ITEMS.items():
        text += f"• {info['name']} — {info['price']} ⭐\n"
        keyboard_buttons.append([InlineKeyboardButton(text=f"Купить {info['name']} за {info['price']}⭐", callback_data=f"buy_{item_id}")])
    
    inline_kb = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")

@dp.callback_query(lambda call: call.data.startswith('buy_') and not call.data.startswith('buy_stars_'))
async def process_buy(call: CallbackQuery):
    await call.answer()
    item_id = call.data.replace('buy_', '')
    if item_id not in ITEMS:
        return
    item = ITEMS[item_id]
    user_id = call.from_user.id
    success, new_balance = buy_item(user_id, item_id, item['price'])
    if success:
        await call.message.answer(f"✅ Вы успешно купили {item['name']} за {item['price']} ⭐!\nБаланс: {new_balance} ⭐")
    else:
        await call.message.answer(f"❌ Недостаточно звезд! Вам нужно {item['price']} ⭐.")

@dp.callback_query(lambda call: call.data.startswith('sell_'))
async def process_sell(call: CallbackQuery):
    await call.answer()
    item_id = call.data.replace('sell_', '')
    if item_id not in ITEMS:
        return
    item = ITEMS[item_id]
    user_id = call.from_user.id
    success, new_balance, sell_price = sell_item(user_id, item_id, item['price'])
    if success:
        await call.message.delete()
        await call.message.answer(f"✅ Вы продали {item['name']} и получили {sell_price} ⭐!\nБаланс: {new_balance} ⭐")
    else:
        await call.message.answer(f"❌ У вас нет такого предмета!")

@dp.message(lambda message: message.text == "🎁 Пополнить")
async def btn_topup(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="10 ⭐", callback_data="buy_stars_10"),
            InlineKeyboardButton(text="50 ⭐", callback_data="buy_stars_50"),
            InlineKeyboardButton(text="100 ⭐", callback_data="buy_stars_100")
        ]
    ])
    await message.answer("Выберите, сколько звезд вы хотите купить:", reply_markup=keyboard)

@dp.message(lambda message: message.text == "📢 Канал")
async def btn_channel(message: Message):
    await message.answer("Подписывайтесь на наш канал: https://t.me/Makdim_shop_bot_kanal")

# --- ВСТАВЬТЕ ЭТОТ КОД СЮДА ---
@dp.callback_query(lambda call: call.data.startswith('buy_stars_'))
async def process_star_purchase(call: CallbackQuery):
    await call.answer()
    amount = int(call.data.split('_')[2])
    
    await bot.send_invoice(
        chat_id=call.message.chat.id, 
        title="Пополнение баланса", 
        description=f"Покупка {amount} звезд",
        payload=f"topup_{amount}", 
        provider_token="", 
        currency="XTR",
        prices=[LabeledPrice(label="Звезды", amount=amount)]
    )
# -------------------------------

@dp.message(Command("addstars"))
async def cmd_addstars(message: Message):
    ADMIN_ID = 5769567291 
    if message.from_user.id != ADMIN_ID:
        return
    user_id = message.from_user.id
    new_balance = get_balance(user_id) + 5000 
    update_balance(user_id, new_balance)
    await message.answer(f"🎁 Начислено 5000 звезд!\nТвой баланс: {new_balance} ⭐")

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

# ВАШ ID (чтобы бот знал, кому отправлять заявки на вывод)
ADMIN_ID = 5769567291 

@dp.callback_query(lambda call: call.data.startswith('withdraw_'))
async def process_withdraw(call: CallbackQuery):
    await call.answer()
    item_id = call.data.replace('withdraw_', '')
    
    if item_id not in ITEMS:
        return
        
    item_name = ITEMS[item_id]['name']
    user_id = call.from_user.id
    
    # Проверяем, есть ли предмет
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
    row = cursor.fetchone()
    
    if row and row[0] > 0:
        # Списываем предмет из базы
        if row[0] == 1:
            cursor.execute('DELETE FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
        else:
            cursor.execute('UPDATE inventory SET quantity = quantity - 1 WHERE user_id = %s AND item_id = %s', (user_id, item_id))
        conn.commit()
        cursor.close()
        conn.close()
        
        # Отвечаем игроку
        await call.message.answer(f"✅ Заявка на вывод {item_name} создана!\nАдмин свяжется с вами в ближайшее время для передачи подарка.")
        
        # Отправляем уведомление вам (админу)
        try:
            await bot.send_message(
                ADMIN_ID, 
                f"🔔 **Новая заявка на вывод!**\n\nПользователь: {call.from_user.first_name} (@{call.from_user.username})\nID: {user_id}\nПредмет: {item_name}\n\nОтправьте скрин @{call.from_user.username}"
            )
        except Exception as e:
            print(f"Ошибка при отправке сообщения админу: {e}")
            
    else:
        cursor.close()
        conn.close()
        await call.message.answer("❌ У вас нет такого предмета!")

# --- ЗАПУСК ---
async def main():
    print("Запускаю бота и веб-сервер...")
    await bot.delete_webhook(drop_pending_updates=True)
    config = uvicorn.Config(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), log_level="info")
    server = uvicorn.Server(config)
    await asyncio.gather(dp.start_polling(bot), server.serve())

if __name__ == "__main__":
    asyncio.run(main())
