import asyncio
import random
import os
import uvicorn
import psycopg2
from datetime import datetime, timedelta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

# ====== НАСТРОЙКИ ======
BOT_TOKEN = "8765870958:AAHYzxAjNbnk4sGRIfMAAKIlwIUvRpjmOOM"
CHANNEL_ID = -1004410903830
CHANNEL_URL = "https://t.me/Makdim_shop_bot_kanal"
ADMIN_ID = 5769567291
# =======================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
DATABASE_URL = os.environ.get("DATABASE_URL")

ITEMS = {
    "diamond": {"name": "Алмаз 💎", "price": 100},
    "ice_cream": {"name": "Vice Ice Cream 🍦", "price": 530},
    "rose": {"name": "Роза 🌹", "price": 25},
    "bear": {"name": "Мишка 🧸", "price": 15},
    "rocket": {"name": "Ракета 🚀", "price": 50},
    "snoop_dog": {"name": "Snopp Dog 🐶", "price": 710},
    "hex_pot": {"name": "Hex Pot 🍯", "price": 570},
    "input_key": {"name": "Input Key 🗝️", "price": 700},
    "myth_mask": {"name": "Myth Mask 🎭", "price": 1000},
    "toy_bear": {"name": "Toy Bear 🧸", "price": 3500},
    "swiss_watch": {"name": "Swiss Watch ⌚", "price": 5900},
    "diamond_ring": {"name": "Diamond Ring 💍", "price": 3900},
    "durov_cap": {"name": "Durov's Cap 🧢", "price": 40000},
    "precious_peach": {"name": "Precious Peach 🍑", "price": 25000},
    "kissed_frog": {"name": "Kissed Frog 🐸", "price": 6100},
    "instant_ramen": {"name": "Instant Ramen 🍜", "price": 525},
    "chill_flame": {"name": "Chill Flame 🔥", "price": 545}
}

# --- БАЗА ДАННЫХ ---
def init_db():
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, balance INTEGER)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS inventory (user_id BIGINT, item_id TEXT, quantity INTEGER, PRIMARY KEY (user_id, item_id))''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS cases (user_id BIGINT PRIMARY KEY, last_open TIMESTAMP)''')
    cursor.execute('''ALTER TABLE users ADD COLUMN IF NOT EXISTS last_active TIMESTAMP DEFAULT NOW()''')
    cursor.execute('''ALTER TABLE users ADD COLUMN IF NOT EXISTS total_deposited INTEGER DEFAULT 0''')
    conn.commit()
    cursor.close()
    conn.close()

def update_last_active(user_id):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET last_active = NOW() WHERE user_id = %s', (user_id,))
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
    cursor.close()
    conn.close()
    return False, 0, 0

def remove_item_from_inventory(user_id, item_id):
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
    row = cursor.fetchone()
    if row and row[0] > 0:
        if row[0] == 1:
            cursor.execute('DELETE FROM inventory WHERE user_id = %s AND item_id = %s', (user_id, item_id))
        else:
            cursor.execute('UPDATE inventory SET quantity = quantity - 1 WHERE user_id = %s AND item_id = %s', (user_id, item_id))
        conn.commit()
        cursor.close()
        conn.close()
        return True
    cursor.close()
    conn.close()
    return False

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

class CrashStartRequest(BaseModel):
    user_id: int
    bet: int

class CrashCashoutRequest(BaseModel):
    user_id: int

class RouletteRequest(BaseModel):
    user_id: int
    bet: int
    sector: int

class StepLuckStartRequest(BaseModel):
    user_id: int
    bet: int
    difficulty: str

class StepLuckStepRequest(BaseModel):
    user_id: int

class StepLuckCashoutRequest(BaseModel):
    user_id: int

# ====== СЕКТОРА РУЛЕТКИ ======
SECTORS = (
    [{"mult": 10, "color": "#ef4444", "name": "10x"}] * 1 +
    [{"mult": 5, "color": "#f59e0b", "name": "5x"}] * 5 +
    [{"mult": 3, "color": "#a855f7", "name": "3x"}] * 5 +
    [{"mult": 2, "color": "#3b82f6", "name": "2x"}] * 8 +
    [{"mult": 1, "color": "#10b981", "name": "1x"}] * 10 +
    [{"mult": 0, "color": "#6b7280", "name": "0x"}] * 20
)
SECTOR_WEIGHTS = [1] + [5]*5 + [5]*5 + [8]*8 + [10]*10 + [20]*20

# ====== STEP LUCK КОНФИГ ======
STEP_CONFIGS = {
    "easy":     {"winChance": 0.75, "mults": [1.15, 1.45, 1.90, 2.50, 3.47]},
    "medium":   {"winChance": 0.60, "mults": [1.30, 1.80, 2.60, 3.80, 5.50]},
    "hard":     {"winChance": 0.45, "mults": [1.50, 2.20, 3.30, 5.00, 7.50]},
    "hardcore": {"winChance": 0.30, "mults": [1.80, 3.00, 5.00, 8.00, 12.00]}
}

crash_state = {
    "active": False,
    "crash_point": 0.0,
    "start_time": 0.0,
    "players": {},
    "round_id": 0
}

step_state = {}

@app.get("/api/online")
async def api_online():
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users WHERE last_active > NOW() - INTERVAL '5 minutes'")
    total = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    return {"online": total}

@app.get("/api/balance/{user_id}")
async def api_get_balance(user_id: int):
    update_last_active(user_id)
    return {"balance": get_balance(user_id)}

@app.get("/api/items")
async def api_get_items():
    return {"items": ITEMS}

@app.post("/api/upgrade")
async def api_upgrade(req: UpgradeRequest):
    user_id = req.user_id
    update_last_active(user_id)
    chance = max(1, min(req.chance, 70))
    bet = max(2, min(req.bet, 5000))
    balance = get_balance(user_id)
    if balance < bet:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance}
    balance -= bet
    update_balance(user_id, balance)
    payout = int((bet * (100 / chance)) * 0.9)
    if payout <= bet:
        payout = bet + 1
    if random.random() < (chance / 100.0):
        balance += payout
        update_balance(user_id, balance)
        return {"success": True, "message": f"🎉 УСПЕХ! Вы выиграли {payout} ⭐", "balance": balance, "payout": payout}
    else:
        return {"success": False, "message": f"💥 НЕУДАЧА! Вы потеряли {bet} ⭐", "balance": balance, "payout": 0}

def generate_crash_point():
    r = random.random()
    if r < 0.05:
        return 1.01
    elif r < 0.55:
        return round(random.uniform(1.1, 2.0), 2)
    elif r < 0.85:
        return round(random.uniform(2.0, 4.0), 2)
    elif r < 0.97:
        return round(random.uniform(4.0, 8.0), 2)
    else:
        return round(random.uniform(8.0, 500.0), 2)

@app.post("/api/crash/start")
async def crash_start(req: CrashStartRequest):
    global crash_state
    user_id = req.user_id
    update_last_active(user_id)
    bet = max(2, min(req.bet, 5000))
    balance = get_balance(user_id)
    if balance < bet:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance}

    if crash_state["active"] and user_id in crash_state["players"]:
        crash_state["active"] = False
        crash_state["players"] = {}

    if not crash_state["active"]:
        crash_state["active"] = True
        crash_state["crash_point"] = generate_crash_point()
        crash_state["start_time"] = datetime.now().timestamp()
        crash_state["players"] = {}
        crash_state["round_id"] += 1

    crash_state["players"][user_id] = {"bet": bet, "cashed": False}
    update_balance(user_id, balance - bet)
    return {"success": True, "message": "Ставка принята!", "balance": balance - bet}

@app.post("/api/crash/cashout")
async def crash_cashout(req: CrashCashoutRequest):
    global crash_state
    user_id = req.user_id
    if not crash_state["active"]:
        return {"success": False, "message": "Раунд не активен"}
    if user_id not in crash_state["players"]:
        return {"success": False, "message": "Вы не участвуете в раунде"}
    player = crash_state["players"][user_id]
    if player["cashed"]:
        return {"success": False, "message": "Вы уже забрали"}
    elapsed = datetime.now().timestamp() - crash_state["start_time"]
    multiplier = 1 + elapsed * 0.1
    if multiplier >= crash_state["crash_point"]:
        return {"success": False, "message": "Поздно! Краш!"}
    win = int(player["bet"] * multiplier)
    new_balance = get_balance(user_id) + win
    update_balance(user_id, new_balance)
    player["cashed"] = True
    return {"success": True, "message": f"Забрано {win} ⭐", "balance": new_balance}

@app.get("/api/crash/status")
async def crash_status():
    if not crash_state["active"]:
        return {"active": False}
    elapsed = datetime.now().timestamp() - crash_state["start_time"]
    multiplier = 1 + elapsed * 0.1
    if multiplier >= crash_state["crash_point"]:
        crash_state["active"] = False
        return {"active": False, "crashed": True, "crash_point": crash_state["crash_point"]}
    return {"active": True, "multiplier": round(multiplier, 2), "crash_point": crash_state["crash_point"]}

@app.post("/api/roulette/spin")
async def roulette_spin(req: RouletteRequest):
    user_id = req.user_id
    update_last_active(user_id)
    bet = max(2, min(req.bet, 5000))
    balance = get_balance(user_id)
    if balance < bet:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance}

    balance -= bet
    update_balance(user_id, balance)

    win_index = random.choices(range(len(SECTORS)), weights=SECTOR_WEIGHTS, k=1)[0]
    sector = SECTORS[win_index]

    won = (sector["mult"] > 0) if req.sector == -1 else (win_index == req.sector)

    if won:
        win_amount = bet * sector["mult"]
        balance += win_amount
        update_balance(user_id, balance)
        return {
            "success": True,
            "message": f"🎉 Победа! Сектор {sector['name']} — выигрыш {win_amount} ⭐",
            "balance": balance,
            "win_index": win_index,
            "sector": sector,
            "won": True
        }
    else:
        return {
            "success": False,
            "message": f"💥 Мимо! Выпал сектор {sector['name']}",
            "balance": balance,
            "win_index": win_index,
            "sector": sector,
            "won": False
        }

# ====== STEP LUCK: СТАРТ ======
@app.post("/api/stepluck/start")
async def stepluck_start(req: StepLuckStartRequest):
    user_id = req.user_id
    update_last_active(user_id)
    bet = max(2, min(req.bet, 5000))
    balance = get_balance(user_id)
    if balance < bet:
        return {"success": False, "message": "Недостаточно звезд!", "balance": balance}

    config = STEP_CONFIGS.get(req.difficulty, STEP_CONFIGS["easy"])

    balance -= bet
    update_balance(user_id, balance)

    step_state[user_id] = {
        "bet": bet,
        "step": 0,
        "difficulty": req.difficulty,
        "mults": config["mults"],
        "winChance": config["winChance"],
        "active": True
    }
    return {
        "success": True,
        "balance": balance,
        "step": 0,
        "mults": config["mults"],
        "message": "Ставка принята!"
    }

# ====== STEP LUCK: СДЕЛАТЬ ШАГ ======
@app.post("/api/stepluck/step")
async def stepluck_step(req: StepLuckStepRequest):
    user_id = req.user_id
    update_last_active(user_id)
    st = step_state.get(user_id)
    if not st or not st.get("active"):
        return {"success": False, "message": "Игра не активна"}

    if st["step"] >= len(st["mults"]):
        return {"success": False, "message": "Достигнут максимум шагов"}

    if random.random() < st["winChance"]:
        st["step"] += 1
        mult = st["mults"][st["step"] - 1]
        win_amount = int(st["bet"] * mult)
        if st["step"] >= len(st["mults"]):
            balance = get_balance(user_id) + win_amount
            update_balance(user_id, balance)
            st["active"] = False
            step_state[user_id] = st
            return {
                "success": True,
                "balance": balance,
                "step": st["step"],
                "final_mult": mult,
                "win_amount": win_amount,
                "finished": True,
                "won": True,
                "message": f"🎉 Дошли до конца! Выигрыш {win_amount} ⭐"
            }
        return {
            "success": True,
            "step": st["step"],
            "final_mult": mult,
            "win_amount": win_amount,
            "finished": False,
            "won": True,
            "message": f"Шаг {st['step']} — x{mult}"
        }
    else:
        st["active"] = False
        step_state[user_id] = st
        return {
            "success": True,
            "step": st["step"],
            "final_mult": 0,
            "win_amount": 0,
            "finished": True,
            "won": False,
            "balance": get_balance(user_id),
            "message": "💥 Споткнулись! Вы потеряли ставку"
        }

# ====== STEP LUCK: ЗАБРАТЬ ======
@app.post("/api/stepluck/cashout")
async def stepluck_cashout(req: StepLuckCashoutRequest):
    user_id = req.user_id
    update_last_active(user_id)
    st = step_state.get(user_id)
    if not st or not st.get("active"):
        return {"success": False, "message": "Игра не активна"}

    if st["step"] == 0:
        return {"success": False, "message": "Вы ещё не сделали ни одного шага"}

    mult = st["mults"][st["step"] - 1]
    win_amount = int(st["bet"] * mult)
    balance = get_balance(user_id) + win_amount
    update_balance(user_id, balance)
    st["active"] = False
    step_state[user_id] = st
    return {
        "success": True,
        "balance": balance,
        "step": st["step"],
        "final_mult": mult,
        "win_amount": win_amount,
        "message": f"✅ Забрано {win_amount} ⭐ (x{mult})"
    }

# --- БОТ ---
def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎁 Пополнить"), KeyboardButton(text="💰 Баланс")],
            [KeyboardButton(text="🎒 Инвентарь"), KeyboardButton(text="🛒 Рынок")],
            [KeyboardButton(text="🎁 Кейсы"), KeyboardButton(text="📢 Канал")]
        ],
        resize_keyboard=True
    )

@dp.message(CommandStart())
async def cmd_start(message: Message):
    update_last_active(message.from_user.id)
    await message.answer(f"Привет, {message.from_user.first_name}!\nТвой баланс: {get_balance(message.from_user.id)} ⭐", reply_markup=main_keyboard())

@dp.message(lambda message: message.text == "💰 Баланс")
async def btn_balance(message: Message):
    update_last_active(message.from_user.id)
    await message.answer(f"Ваш баланс: {get_balance(message.from_user.id)} ⭐")

@dp.message(lambda message: message.text == "🎒 Инвентарь")
async def btn_inventory(message: Message):
    user_id = message.from_user.id
    update_last_active(user_id)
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
            sell_price = int(ITEMS[item_id]['price'] * 0.8)
            keyboard_buttons.append([
                InlineKeyboardButton(text=f"💰 Продать {item_name} (+{sell_price}⭐)", callback_data=f"sell_{item_id}"),
                InlineKeyboardButton(text=f"📦 Вывести {item_name}", callback_data=f"withdraw_{item_id}")
            ])
        inline_kb = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")

@dp.message(lambda message: message.text == "🛒 Рынок")
async def btn_market(message: Message):
    update_last_active(message.from_user.id)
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
    if item_id not in ITEMS: return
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
    if item_id not in ITEMS: return
    item = ITEMS[item_id]
    user_id = call.from_user.id
    success, new_balance, sell_price = sell_item(user_id, item_id, item['price'])
    if success:
        await call.message.delete()
        await call.message.answer(f"✅ Вы продали {item['name']} и получили {sell_price} ⭐!\nБаланс: {new_balance} ⭐")
    else:
        await call.message.answer("❌ У вас нет такого предмета!")

@dp.callback_query(lambda call: call.data.startswith('withdraw_'))
async def process_withdraw(call: CallbackQuery):
    await call.answer()
    item_id = call.data.replace('withdraw_', '')
    if item_id not in ITEMS: return
    item_name = ITEMS[item_id]['name']
    user_id = call.from_user.id

    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT COALESCE(total_deposited, 0) FROM users WHERE user_id = %s', (user_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    if not row or row[0] < 10:
        await call.message.answer("❌ Пополните баланс минимум на 10 ⭐, чтобы выводить подарки!")
        return

    if remove_item_from_inventory(user_id, item_id):
        await call.message.answer(f"✅ Заявка на вывод {item_name} создана!\nАдмин свяжется с вами в ближайшее время.")
        try:
            await bot.send_message(ADMIN_ID, f"🔔 **Новая заявка на вывод!**\n\nПользователь: {call.from_user.first_name} (@{call.from_user.username})\nID: {user_id}\nПредмет: {item_name}\n\nОтправьте скрин @{call.from_user.username}")
        except Exception as e:
            print(f"Ошибка отправки админу: {e}")
    else:
        await call.message.answer("❌ У вас нет такого предмета!")

@dp.message(lambda message: message.text == "🎁 Пополнить")
async def btn_topup(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="10 ⭐", callback_data="buy_stars_10"), InlineKeyboardButton(text="50 ⭐", callback_data="buy_stars_50"), InlineKeyboardButton(text="100 ⭐", callback_data="buy_stars_100")]
    ])
    await message.answer("Выберите, сколько звезд вы хотите купить:", reply_markup=keyboard)

@dp.callback_query(lambda call: call.data.startswith('buy_stars_'))
async def process_star_purchase(call: CallbackQuery):
    await call.answer()
    amount = int(call.data.split('_')[2])
    await bot.send_invoice(chat_id=call.message.chat.id, title="Пополнение баланса", description=f"Покупка {amount} звезд", payload=f"topup_{amount}", provider_token="", currency="XTR", prices=[LabeledPrice(label="Звезды", amount=amount)])

@dp.message(lambda message: message.text == "📢 Канал")
async def btn_channel(message: Message):
    await message.answer(f"Подписывайтесь на наш канал: {CHANNEL_URL}")

# ====== КЕЙСЫ (НОВОЕ МЕНЮ) ======
@dp.message(lambda message: message.text == "🎁 Кейсы")
async def btn_cases_menu(message: Message):
    update_last_active(message.from_user.id)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Ежедневный кейс (бесплатно)", callback_data="daily_case")],
        [InlineKeyboardButton(text="🚜 Фарм кейс (1 ⭐)", callback_data="farm_case")]
    ])
    await message.answer(
        "🎁 **Кейсы**\n\nВыберите кейс, который хотите открыть:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

@dp.callback_query(lambda call: call.data == "farm_case")
async def farm_case_handler(call: CallbackQuery):
    await call.answer()
    user_id = call.from_user.id
    update_last_active(user_id)

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Открыть Фарм кейс (1 ⭐)", callback_data="open_farm_case")]
    ])
    await call.message.answer(
        "🚜 **Фарм кейс**\n\n"
        "Стоимость открытия: **1 ⭐**\n\n"
        "Что может выпасть:\n"
        "• 0 ⭐ — 70%\n"
        "• 2 ⭐ — 20%\n"
        "• 3 ⭐ — 10%\n\n"
        "Нажмите кнопку, чтобы открыть!",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

@dp.callback_query(lambda call: call.data == "open_farm_case")
async def open_farm_case(call: CallbackQuery):
    await call.answer()
    user_id = call.from_user.id
    update_last_active(user_id)

    balance = get_balance(user_id)
    if balance < 1:
        await call.message.answer("❌ Недостаточно звезд! Нужно 1 ⭐.")
        return

    # Списываем 1⭐
    balance -= 1
    update_balance(user_id, balance)

    # Анимация
    anim_msg = await call.message.answer("🚜 Открываем Фарм кейс...")
    frames = [
        "🚜 Открываем Фарм кейс...",
        "🔓 Открываем Фарм кейс...",
        "✨ Открываем Фарм кейс...",
        "🎉 Открываем Фарм кейс...",
        "⭐ Открываем Фарм кейс...",
    ]
    last_text = None
    for text in frames:
        if text == last_text:
            continue
        try:
            await anim_msg.edit_text(text)
            last_text = text
        except Exception:
            pass
        await asyncio.sleep(0.4)
    # Шансы: 0 — 70%, 2 — 20%, 3 — 10%
    r = random.random()
    if r < 0.70:
        reward = 0
    elif r < 0.90:
        reward = 2
    else:
        reward = 3

    new_balance = get_balance(user_id) + reward
    update_balance(user_id, new_balance)

    if reward == 0:
        result_text = "😔 Пусто! Выпало **0 ⭐**."
    else:
        result_text = f"🎉 Вы выиграли **{reward} ⭐**!"

    await anim_msg.edit_text(
        f"{result_text}\nБаланс: {new_balance} ⭐",
        parse_mode="Markdown"
    )

@dp.callback_query(lambda call: call.data == "daily_case")
async def daily_case_handler(call: CallbackQuery):
    await call.answer()
    user_id = call.from_user.id
    update_last_active(user_id)

    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT last_open FROM cases WHERE user_id = %s', (user_id,))
    row = cursor.fetchone()
    conn.close()

    now = datetime.now()
    can_open = True
    if row and row[0]:
        last_open = row[0]
        if now - last_open < timedelta(hours=48):
            can_open = False
            time_left = timedelta(hours=48) - (now - last_open)
            total_sec = int(time_left.total_seconds())
            hours, remainder = divmod(total_sec, 3600)
            minutes, _ = divmod(remainder, 60)
            await call.message.answer(f"⏳ Вы уже открывали кейс! Следующий можно открыть через {hours} ч. {minutes} мин.")
            return

    if can_open:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Подписаться на канал", url=CHANNEL_URL)],
            [InlineKeyboardButton(text="🌟 Подписаться на StarsTakingBot", url="http://t.me/StarsTakingBot?start=oau7ymks5")],
            [InlineKeyboardButton(text="✅ Проверить подписку и открыть", callback_data="open_case")]
        ])
        await call.message.answer(
            "📦 **Ежедневный кейс!**\n\n"
            "Кейс бесплатный! Чтобы открыть его, выполните 2 шага:\n"
            "1️⃣ Подпишитесь на наш Telegram-канал\n"
            "2️⃣ Перейдите по ссылке и запустите @StarsTakingBot\n\n"
            "Затем нажмите «Проверить подписку и открыть».",
            reply_markup=keyboard,
            parse_mode="Markdown"
        )

@dp.callback_query(lambda call: call.data == "open_case")
async def process_open_case(call: CallbackQuery):
    await call.answer()
    user_id = call.from_user.id

    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('SELECT last_open FROM cases WHERE user_id = %s', (user_id,))
    row = cursor.fetchone()
    now = datetime.now()

    if row and row[0] and now - row[0] < timedelta(hours=48):
        conn.close()
        await call.message.answer("⏳ Вы уже открывали кейс! Следующий можно открыть через 48 часов.")
        return

    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        if member.status not in ['member', 'administrator', 'creator']:
            conn.close()
            await call.message.answer("❌ Вы не подписаны на наш канал! Подпишитесь и попробуйте снова.")
            return

        # Анимация открытия кейса
        anim_msg = await call.message.answer("🎁 Открываем кейс...")
        frames = ["🎁", "🔓", "✨", "🎉", "⭐", "🌟"]
        for i in range(4):
            await asyncio.sleep(0.4)
            await anim_msg.edit_text(f"{frames[i % len(frames)]} Открываем кейс...", parse_mode="Markdown")

        reward = 1 if random.random() < 0.7 else 2
        new_balance = get_balance(user_id) + reward
        update_balance(user_id, new_balance)
        if row:
            cursor.execute('UPDATE cases SET last_open = %s WHERE user_id = %s', (now, user_id))
        else:
            cursor.execute('INSERT INTO cases (user_id, last_open) VALUES (%s, %s)', (user_id, now))
        conn.commit()
        conn.close()

        await anim_msg.edit_text(
            f"🎉 Вы открыли кейс и получили **{reward} ⭐**!\nБаланс: {new_balance} ⭐",
            parse_mode="Markdown"
        )
    except Exception as e:
        conn.close()
        print(f"Ошибка проверки подписки: {e}")
        await call.message.answer("❌ Ошибка проверки подписки. Убедитесь, что бот добавлен в канал как администратор.")

@dp.pre_checkout_query()
async def process_pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(lambda message: message.successful_payment is not None)
async def payment_received(message: Message):
    amount = message.successful_payment.total_amount
    user_id = message.from_user.id
    new_balance = get_balance(user_id) + amount
    update_balance(user_id, new_balance)
    update_last_active(user_id)
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET total_deposited = COALESCE(total_deposited, 0) + %s WHERE user_id = %s', (amount, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    await message.answer(f"✅ Вы пополнили баланс на {amount} звезд!\nБаланс: {new_balance} ⭐")

@dp.message(Command("addstars"))
async def cmd_addstars(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    user_id = message.from_user.id
    new_balance = get_balance(user_id) + 5000
    update_balance(user_id, new_balance)
    await message.answer(f"🎁 Начислено 5000 звезд!\nТвой баланс: {new_balance} ⭐")

@dp.message(Command("take"))
async def cmd_take(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    args = message.text.split()
    if len(args) < 3:
        await message.answer("❌ Используйте: /take ID сумма")
        return
    try:
        target_id = int(args[1])
        amount = int(args[2])
    except ValueError:
        await message.answer("❌ ID и сумма должны быть числами!")
        return
    current_balance = get_balance(target_id)
    if current_balance < amount:
        await message.answer(f"❌ У пользователя {target_id} только {current_balance} ⭐")
        return
    new_balance = current_balance - amount
    update_balance(target_id, new_balance)
    await message.answer(f"✅ Списано {amount} ⭐ у пользователя {target_id}. Новый баланс: {new_balance} ⭐")

@dp.message(Command("give"))
async def cmd_give(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    args = message.text.split()
    if len(args) < 3:
        await message.answer("❌ Используйте: /give ID сумма")
        return
    try:
        target_id = int(args[1])
        amount = int(args[2])
    except ValueError:
        await message.answer("❌ ID и сумма должны быть числами!")
        return
    current_balance = get_balance(target_id)
    new_balance = current_balance + amount
    update_balance(target_id, new_balance)
    await message.answer(f"✅ Выдано {amount} ⭐ пользователю {target_id}.\nНовый баланс: {new_balance} ⭐")

# --- ЗАПУСК ---
async def main():
    print("Запускаю бота и веб-сервер...")
    await bot.delete_webhook(drop_pending_updates=True)
    config = uvicorn.Config(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), log_level="info")
    server = uvicorn.Server(config)
    await asyncio.gather(dp.start_polling(bot), server.serve())

if __name__ == "__main__":
    asyncio.run(main())
