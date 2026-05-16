import asyncio
import logging
import random
import string
from datetime import datetime, time
import pytz

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ChatMemberUpdated
)
from aiogram.filters.chat_member_updated import ChatMemberUpdatedFilter, JOIN_TRANSITION
from aiogram.fsm.storage.memory import MemoryStorage

import db

# ──────────────────────────────────────────────
TOKEN = "8443646592:AAFvIkVmLouofx998TXNXNjAHfMSmZpk3kU"
ADMIN_ID = 8547898258
# ──────────────────────────────────────────────

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN, parse_mode="HTML")
dp = Dispatcher(storage=MemoryStorage())
router = Router()
dp.include_router(router)

BONUS_AMOUNT = 2500
BONUS_HOUR = 0  # 00:00

# ══════════════════════════════════════════════
# KEYBOARDS
# ══════════════════════════════════════════════

def main_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="🎁 Бонус")],
            [KeyboardButton(text="📋 Список команд"), KeyboardButton(text="💎 Донат")],
            [KeyboardButton(text="🔑 Промокоды"), KeyboardButton(text="🏆 /top")],
        ],
        resize_keyboard=True
    )

def joker_kb(game_id: int, revealed: list, rows=3, cols=3):
    buttons = []
    idx = 0
    for r in range(rows):
        row = []
        for c in range(cols):
            if idx in revealed:
                row.append(InlineKeyboardButton(text="🃏", callback_data=f"joker_skip_{game_id}"))
            else:
                row.append(InlineKeyboardButton(text="🔴", callback_data=f"joker_{game_id}_{idx}"))
            idx += 1
    buttons.append(row if len(row) > 0 else [])
    # flatten
    flat = []
    idx = 0
    for r in range(rows):
        row = []
        for c in range(cols):
            if idx in revealed:
                row.append(InlineKeyboardButton(text="🃏", callback_data=f"joker_skip"))
            else:
                row.append(InlineKeyboardButton(text="🔴", callback_data=f"joker_{game_id}_{idx}"))
            idx += 1
        flat.append(row)
    flat.append([InlineKeyboardButton(text="💸 Забрать выигрыш", callback_data=f"joker_cashout_{game_id}")])
    return InlineKeyboardMarkup(inline_keyboard=flat)

def mines_kb(game_id: int, revealed: list, bombs: list, rows=5, cols=5, finished=False):
    flat = []
    idx = 0
    for r in range(rows):
        row = []
        for c in range(cols):
            if finished:
                if idx in bombs:
                    row.append(InlineKeyboardButton(text="💣", callback_data="mines_done"))
                elif idx in revealed:
                    row.append(InlineKeyboardButton(text="✅", callback_data="mines_done"))
                else:
                    row.append(InlineKeyboardButton(text="⬛", callback_data="mines_done"))
            else:
                if idx in revealed:
                    row.append(InlineKeyboardButton(text="✅", callback_data="mines_done"))
                else:
                    row.append(InlineKeyboardButton(text="❓", callback_data=f"mines_{game_id}_{idx}"))
            idx += 1
        flat.append(row)
    if not finished:
        flat.append([InlineKeyboardButton(text="💸 Забрать выигрыш", callback_data=f"mines_cashout_{game_id}")])
    else:
        flat.append([InlineKeyboardButton(text="❌", callback_data="mines_done")])
    return InlineKeyboardMarkup(inline_keyboard=flat)

# ══════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════

def format_balance(n): return f"{n:,}".replace(",", " ")

async def get_or_create_user(user):
    u = db.get_user(user.id)
    if not u:
        db.create_user(user.id, user.full_name, user.username or "")
        u = db.get_user(user.id)
    return u

# ══════════════════════════════════════════════
# /start
# ══════════════════════════════════════════════

@router.message(CommandStart())
async def cmd_start(msg: Message):
    await get_or_create_user(msg.from_user)
    text = (
        "👋 <b>Добро пожаловать!</b>\n\n"
        "<b>GRAM</b> — развлекательный бот для вашего чата:\n\n"
        "⚔️ Дуэли между участниками\n"
        "💣 Минное поле\n"
        "🃏 Джокер\n"
        "🏆 Турнирная таблица\n"
        "💰 Переводы монет\n\n"
        "Запуская бота, вы соглашаетесь с условиями использования."
    )
    await msg.answer(text, reply_markup=main_menu_kb())

# ══════════════════════════════════════════════
# ПРОФИЛЬ
# ══════════════════════════════════════════════

@router.message(F.text.in_(["👤 Профиль", "/профиль"]))
async def cmd_profile(msg: Message):
    u = await get_or_create_user(msg.from_user)
    text = (
        f"👤 <b>Профиль</b>\n\n"
        f"🆔 ID: <code>{u['user_id']}</code>\n"
        f"📛 Имя: {u['name']}\n"
        f"💰 Баланс: <b>{format_balance(u['balance'])} GRAM</b>\n"
        f"🏆 Побед в дуэлях: {u['duel_wins']}\n"
        f"💀 Поражений: {u['duel_losses']}\n"
    )
    await msg.answer(text)

# ══════════════════════════════════════════════
# БАЛАНС
# ══════════════════════════════════════════════

@router.message(F.text.lower().in_(["б", "баланс", "/баланс"]))
async def cmd_balance(msg: Message):
    u = await get_or_create_user(msg.from_user)
    await msg.answer(f"💰 Баланс: <b>{format_balance(u['balance'])} GRAM</b>")

# ══════════════════════════════════════════════
# БОНУС
# ══════════════════════════════════════════════

@router.message(F.text.in_(["🎁 Бонус", "бонус", "/бонус"]))
async def cmd_bonus(msg: Message):
    u = await get_or_create_user(msg.from_user)
    now = datetime.now(pytz.utc)
    last = u['last_bonus']
    
    can_claim = False
    if last is None:
        can_claim = True
    else:
        last_dt = datetime.fromisoformat(last).replace(tzinfo=pytz.utc) if isinstance(last, str) else last
        diff = (now - last_dt).total_seconds()
        if diff >= 86400:
            can_claim = True
    
    if can_claim:
        db.add_balance(u['user_id'], BONUS_AMOUNT)
        db.set_last_bonus(u['user_id'], now.isoformat())
        await msg.answer(
            f"🎁 <b>Ежедневный бонус получен!</b>\n"
            f"💰 +{format_balance(BONUS_AMOUNT)} GRAM\n"
            f"Следующий бонус через 24 часа."
        )
    else:
        last_dt = datetime.fromisoformat(last).replace(tzinfo=pytz.utc)
        remaining = 86400 - (now - last_dt).total_seconds()
        h = int(remaining // 3600)
        m = int((remaining % 3600) // 60)
        await msg.answer(
            f"⏳ Бонус уже получен!\n"
            f"Следующий через: <b>{h}ч {m}м</b>"
        )

# ══════════════════════════════════════════════
# ПРОМОКОДЫ
# ══════════════════════════════════════════════

@router.message(F.text.in_(["🔑 Промокоды", "промокод", "/промокод"]))
async def cmd_promo_info(msg: Message):
    await msg.answer(
        "🔑 <b>Промокоды</b>\n\n"
        "Введи промокод командой:\n"
        "<code>промо КОД</code>\n\n"
        "Промокоды дают от 100,000 до 1,000,000 GRAM!"
    )

@router.message(F.text.lower().startswith("промо "))
async def cmd_use_promo(msg: Message):
    u = await get_or_create_user(msg.from_user)
    code = msg.text.split(" ", 1)[1].strip().upper()
    
    promo = db.get_promo(code)
    if not promo:
        await msg.answer("❌ Промокод не найден или уже использован.")
        return
    
    if db.promo_used_by(code, u['user_id']):
        await msg.answer("❌ Вы уже использовали этот промокод.")
        return
    
    if promo['uses_left'] <= 0:
        await msg.answer("❌ Промокод закончился.")
        return
    
    amount = promo['amount']
    db.use_promo(code, u['user_id'])
    db.add_balance(u['user_id'], amount)
    await msg.answer(
        f"✅ Промокод активирован!\n"
        f"💰 +{format_balance(amount)} GRAM"
    )

# ══════════════════════════════════════════════
# ДОНАТ
# ══════════════════════════════════════════════

@router.message(F.text.in_(["💎 Донат", "донат", "/донат"]))
async def cmd_donate(msg: Message):
    await msg.answer(
        "💎 <b>Донат</b>\n\n"
        "Для пополнения баланса свяжитесь с администратором:\n"
        "@your_admin_username\n\n"
        "Принимаем: USDT, TON, крипту."
    )

# ══════════════════════════════════════════════
# СПИСОК КОМАНД
# ══════════════════════════════════════════════

@router.message(F.text.in_(["📋 Список команд", "/commands", "команды"]))
async def cmd_commands(msg: Message):
    text = (
        "📋 <b>Список команд</b>\n\n"
        "<b>Баланс:</b>\n"
        "• <code>б</code> или <code>баланс</code> — проверка баланса\n\n"
        "<b>Переводы:</b>\n"
        "• <code>п сумма</code> — перевод в ответ на сообщение\n"
        "• <code>п @username сумма</code> — перевод по юзернейму\n\n"
        "<b>Игры:</b>\n"
        "• <code>мины сумма</code> — минное поле\n"
        "• <code>джокер сумма</code> — игра джокер\n"
        "• <code>дуэль</code> — вызвать на дуэль (в ответ)\n\n"
        "<b>Прочее:</b>\n"
        "• <code>/top N</code> — топ игроков (макс. 50)\n"
        "• <code>промо КОД</code> — активировать промокод\n"
        "• <code>казна</code> — управление казной чата\n"
        "• <code>/профиль</code> — просмотр профиля\n"
        "• <code>/история</code> — история переводов\n"
    )
    await msg.answer(text)

# ══════════════════════════════════════════════
# ИСТОРИЯ
# ══════════════════════════════════════════════

@router.message(Command("история"))
async def cmd_history(msg: Message):
    u = await get_or_create_user(msg.from_user)
    history = db.get_history(u['user_id'], limit=10)
    if not history:
        await msg.answer("📜 История переводов пуста.")
        return
    lines = ["📜 <b>История переводов:</b>\n"]
    for h in history:
        sign = "+" if h['to_id'] == u['user_id'] else "-"
        other = h['from_name'] if h['to_id'] == u['user_id'] else h['to_name']
        lines.append(f"{sign}{format_balance(h['amount'])} GRAM {'от' if sign=='+' else 'для'} {other}")
    await msg.answer("\n".join(lines))

# ══════════════════════════════════════════════
# ПЕРЕВОД (в ответ на сообщение)
# ══════════════════════════════════════════════

@router.message(F.text.lower().regexp(r'^п\s+\d+$'))
async def cmd_transfer_reply(msg: Message):
    if not msg.reply_to_message:
        await msg.answer("❌ Используй эту команду в ответ на сообщение пользователя.")
        return
    
    target = msg.reply_to_message.from_user
    if target.id == msg.from_user.id:
        await msg.answer("❌ Нельзя переводить самому себе.")
        return
    if target.is_bot:
        await msg.answer("❌ Нельзя переводить боту.")
        return
    
    try:
        amount = int(msg.text.split()[1])
    except:
        await msg.answer("❌ Укажи сумму: <code>п 100</code>")
        return
    
    if amount <= 0:
        await msg.answer("❌ Сумма должна быть больше 0.")
        return
    
    sender = await get_or_create_user(msg.from_user)
    if sender['balance'] < amount:
        await msg.answer(f"❌ Недостаточно средств. Баланс: {format_balance(sender['balance'])} GRAM")
        return
    
    await get_or_create_user(target)
    db.transfer(msg.from_user.id, target.id, amount)
    db.add_history(msg.from_user.id, msg.from_user.full_name, target.id, target.full_name, amount)
    
    await msg.answer(
        f"✅ <b>{msg.from_user.full_name}</b> перевёл "
        f"<b>{format_balance(amount)} GRAM</b> для "
        f"<b>{target.full_name}</b>"
    )

# ══════════════════════════════════════════════
# ТОП
# ══════════════════════════════════════════════

@router.message(Command("top"))
async def cmd_top(msg: Message):
    args = msg.text.split()
    n = 10
    if len(args) > 1:
        try:
            n = min(int(args[1]), 50)
        except:
            pass
    
    top = db.get_top(n)
    if not top:
        await msg.answer("Топ пуст.")
        return
    
    lines = [f"🏆 <b>Топ {n} игроков:</b>\n"]
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    for i, u in enumerate(top, 1):
        medal = medals.get(i, f"{i}.")
        lines.append(f"{medal} {u['name']} — {format_balance(u['balance'])} GRAM")
    await msg.answer("\n".join(lines))

# ══════════════════════════════════════════════
# ДУЭЛЬ
# ══════════════════════════════════════════════

duel_pending = {}  # chat_id -> {challenger_id, target_id, amount}

@router.message(F.text.lower().startswith("дуэль"))
async def cmd_duel(msg: Message):
    if not msg.reply_to_message:
        await msg.answer("⚔️ Напиши <code>дуэль</code> в ответ на сообщение соперника!")
        return
    
    target = msg.reply_to_message.from_user
    if target.id == msg.from_user.id or target.is_bot:
        await msg.answer("❌ Нельзя вызвать на дуэль себя или бота.")
        return
    
    challenger = await get_or_create_user(msg.from_user)
    await get_or_create_user(target)
    
    stake = 100
    parts = msg.text.split()
    if len(parts) > 1:
        try:
            stake = int(parts[1])
        except:
            pass
    
    if challenger['balance'] < stake:
        await msg.answer(f"❌ Недостаточно средств для дуэли. Нужно {format_balance(stake)} GRAM")
        return
    
    chat_id = msg.chat.id
    duel_pending[chat_id] = {
        'challenger_id': msg.from_user.id,
        'challenger_name': msg.from_user.full_name,
        'target_id': target.id,
        'target_name': target.full_name,
        'stake': stake
    }
    
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⚔️ Принять дуэль", callback_data=f"duel_accept_{chat_id}"),
        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"duel_decline_{chat_id}")
    ]])
    
    await msg.answer(
        f"⚔️ <b>{msg.from_user.full_name}</b> вызывает "
        f"<b>{target.full_name}</b> на дуэль!\n"
        f"💰 Ставка: <b>{format_balance(stake)} GRAM</b>\n\n"
        f"{target.mention_html()}, принимаешь вызов?",
        reply_markup=kb
    )

@router.callback_query(F.data.startswith("duel_accept_"))
async def duel_accept(cb: CallbackQuery):
    chat_id = int(cb.data.split("_")[2])
    duel = duel_pending.get(chat_id)
    
    if not duel:
        await cb.answer("Дуэль устарела.", show_alert=True)
        return
    if cb.from_user.id != duel['target_id']:
        await cb.answer("Это не твоя дуэль!", show_alert=True)
        return
    
    challenger = db.get_user(duel['challenger_id'])
    target = db.get_user(duel['target_id'])
    stake = duel['stake']
    
    if challenger['balance'] < stake:
        await cb.message.edit_text("❌ У вызывающего недостаточно средств.")
        del duel_pending[chat_id]
        return
    if target['balance'] < stake:
        await cb.answer("У тебя недостаточно средств для дуэли!", show_alert=True)
        return
    
    # Бой
    winner_id = random.choice([duel['challenger_id'], duel['target_id']])
    loser_id = duel['target_id'] if winner_id == duel['challenger_id'] else duel['challenger_id']
    winner_name = duel['challenger_name'] if winner_id == duel['challenger_id'] else duel['target_name']
    loser_name = duel['target_name'] if winner_id == duel['challenger_id'] else duel['challenger_name']
    
    db.transfer(loser_id, winner_id, stake)
    db.increment_wins(winner_id)
    db.increment_losses(loser_id)
    del duel_pending[chat_id]
    
    await cb.message.edit_text(
        f"⚔️ <b>Дуэль завершена!</b>\n\n"
        f"🏆 Победитель: <b>{winner_name}</b>\n"
        f"💀 Проигравший: <b>{loser_name}</b>\n"
        f"💰 Выигрыш: <b>{format_balance(stake)} GRAM</b>"
    )

@router.callback_query(F.data.startswith("duel_decline_"))
async def duel_decline(cb: CallbackQuery):
    chat_id = int(cb.data.split("_")[2])
    duel = duel_pending.get(chat_id)
    if not duel:
        await cb.answer("Дуэль устарела.", show_alert=True)
        return
    if cb.from_user.id != duel['target_id']:
        await cb.answer("Это не твоя дуэль!", show_alert=True)
        return
    del duel_pending[chat_id]
    await cb.message.edit_text(f"❌ <b>{duel['target_name']}</b> отклонил дуэль.")

# ══════════════════════════════════════════════
# ИГРА: МИННОЕ ПОЛЕ
# ══════════════════════════════════════════════

mines_games = {}  # game_id -> {...}

@router.message(F.text.lower().regexp(r'^мины\s+\d+$'))
async def cmd_mines(msg: Message):
    u = await get_or_create_user(msg.from_user)
    try:
        stake = int(msg.text.split()[1])
    except:
        await msg.answer("❌ Укажи ставку: <code>мины 100</code>")
        return
    
    if stake <= 0:
        await msg.answer("❌ Ставка должна быть больше 0.")
        return
    if u['balance'] < stake:
        await msg.answer(f"❌ Недостаточно средств. Баланс: {format_balance(u['balance'])} GRAM")
        return
    
    db.add_balance(u['user_id'], -stake)
    
    # 5x5 сетка, 7 бомб
    bombs = random.sample(range(25), 7)
    game_id = random.randint(100000, 999999)
    multiplier = round(random.uniform(1.2, 1.8), 2)
    win_amount = int(stake * multiplier)
    
    mines_games[game_id] = {
        'user_id': u['user_id'],
        'stake': stake,
        'bombs': bombs,
        'revealed': [],
        'multiplier': multiplier,
        'win_amount': win_amount,
        'msg_id': None,
        'chat_id': msg.chat.id
    }
    
    sent = await msg.answer(
        f"💣 <b>{msg.from_user.full_name}</b>, вы начали игру минное поле!\n"
        f"💰 Ставка: {format_balance(stake)}\n"
        f"💸 Выигрыш: x{multiplier} | {format_balance(win_amount)} GRAM",
        reply_markup=mines_kb(game_id, [], bombs, finished=False)
    )
    mines_games[game_id]['msg_id'] = sent.message_id

@router.callback_query(F.data.startswith("mines_"))
async def mines_callback(cb: CallbackQuery):
    parts = cb.data.split("_")
    action = parts[1]
    
    if action == "done":
        await cb.answer()
        return
    
    if action == "cashout":
        game_id = int(parts[2])
        game = mines_games.get(game_id)
        if not game:
            await cb.answer("Игра не найдена.", show_alert=True)
            return
        if cb.from_user.id != game['user_id']:
            await cb.answer("Это не твоя игра!", show_alert=True)
            return
        
        if not game['revealed']:
            await cb.answer("Сначала открой хотя бы одну клетку!", show_alert=True)
            return
        
        win = game['win_amount']
        db.add_balance(game['user_id'], win)
        del mines_games[game_id]
        
        await cb.message.edit_text(
            f"✅ <b>Вы забрали выигрыш!</b>\n"
            f"💰 Сумма: {format_balance(win)} GRAM",
            reply_markup=mines_kb(game_id, game['revealed'], game['bombs'], finished=True)
        )
        return
    
    # Нажата клетка
    game_id = int(parts[1])
    cell = int(parts[2])
    game = mines_games.get(game_id)
    
    if not game:
        await cb.answer("Игра не найдена.", show_alert=True)
        return
    if cb.from_user.id != game['user_id']:
        await cb.answer("Это не твоя игра!", show_alert=True)
        return
    
    if cell in game['bombs']:
        # Взрыв
        await cb.message.edit_text(
            f"💥 <b>{cb.from_user.full_name}</b>, игра завершена!\n💸 Вы проиграли",
            reply_markup=mines_kb(game_id, game['revealed'], game['bombs'], finished=True)
        )
        del mines_games[game_id]
    else:
        game['revealed'].append(cell)
        # Повышаем множитель
        game['multiplier'] = round(game['multiplier'] + 0.1, 2)
        game['win_amount'] = int(game['stake'] * game['multiplier'])
        await cb.message.edit_reply_markup(
            reply_markup=mines_kb(game_id, game['revealed'], game['bombs'])
        )
        await cb.answer(f"✅ Безопасно! Выигрыш: {format_balance(game['win_amount'])} GRAM")

# ══════════════════════════════════════════════
# ИГРА: ДЖОКЕР
# ══════════════════════════════════════════════

joker_games = {}

@router.message(F.text.lower().regexp(r'^джокер\s+\d+$'))
async def cmd_joker(msg: Message):
    u = await get_or_create_user(msg.from_user)
    try:
        stake = int(msg.text.split()[1])
    except:
        await msg.answer("❌ Укажи ставку: <code>джокер 100</code>")
        return
    
    if stake <= 0:
        await msg.answer("❌ Ставка должна быть больше 0.")
        return
    if u['balance'] < stake:
        await msg.answer(f"❌ Недостаточно средств. Баланс: {format_balance(u['balance'])} GRAM")
        return
    
    db.add_balance(u['user_id'], -stake)
    
    # 3x3, одна смерть случайно
    death = random.randint(0, 8)
    game_id = random.randint(100000, 999999)
    multiplier = round(random.uniform(1.5, 2.0), 2)
    win_amount = int(stake * multiplier)
    
    joker_games[game_id] = {
        'user_id': u['user_id'],
        'stake': stake,
        'death': death,
        'revealed': [],
        'multiplier': multiplier,
        'win_amount': win_amount,
    }
    
    await msg.answer(
        f"🃏 <b>{msg.from_user.full_name}</b>, вы начали игру джокер!\n"
        f"💰 Ставка: {format_balance(stake)}\n"
        f"💸 Выигрыш: x{multiplier} | {format_balance(win_amount)} GRAM",
        reply_markup=joker_kb(game_id, [])
    )

@router.callback_query(F.data.startswith("joker_"))
async def joker_callback(cb: CallbackQuery):
    parts = cb.data.split("_")
    
    if parts[1] == "skip":
        await cb.answer()
        return
    
    if parts[1] == "cashout":
        game_id = int(parts[2])
        game = joker_games.get(game_id)
        if not game:
            await cb.answer("Игра не найдена.", show_alert=True)
            return
        if cb.from_user.id != game['user_id']:
            await cb.answer("Это не твоя игра!", show_alert=True)
            return
        if not game['revealed']:
            await cb.answer("Сначала открой хотя бы одну карту!", show_alert=True)
            return
        
        win = game['win_amount']
        db.add_balance(game['user_id'], win)
        del joker_games[game_id]
        await cb.message.edit_text(
            f"✅ <b>Вы забрали выигрыш!</b>\n"
            f"💰 Сумма: {format_balance(win)} GRAM"
        )
        return
    
    game_id = int(parts[1])
    cell = int(parts[2])
    game = joker_games.get(game_id)
    
    if not game:
        await cb.answer("Игра не найдена.", show_alert=True)
        return
    if cb.from_user.id != game['user_id']:
        await cb.answer("Это не твоя игра!", show_alert=True)
        return
    
    if cell == game['death']:
        # Проигрыш — показываем черепа
        all_cells = list(range(9))
        rows = []
        for r in range(3):
            row = []
            for c in range(3):
                idx = r * 3 + c
                if idx == game['death']:
                    row.append(InlineKeyboardButton(text="💀", callback_data="joker_skip"))
                elif idx in game['revealed']:
                    row.append(InlineKeyboardButton(text="🃏", callback_data="joker_skip"))
                else:
                    row.append(InlineKeyboardButton(text="🃏", callback_data="joker_skip"))
            rows.append(row)
        
        await cb.message.edit_text(
            f"💀 <b>{cb.from_user.full_name}</b>, вы проиграли!\n"
            f"💰 Ставка: {format_balance(game['stake'])} GRAM",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        del joker_games[game_id]
    else:
        game['revealed'].append(cell)
        game['multiplier'] = round(game['multiplier'] + 0.15, 2)
        game['win_amount'] = int(game['stake'] * game['multiplier'])
        await cb.message.edit_reply_markup(reply_markup=joker_kb(game_id, game['revealed']))
        await cb.answer(f"🃏 Карта! Выигрыш: {format_balance(game['win_amount'])} GRAM")

# ══════════════════════════════════════════════
# КАЗНА
# ══════════════════════════════════════════════

KAZNA_COST = 10000

@router.message(F.text.lower().startswith("казна"))
async def cmd_kazna(msg: Message):
    u = await get_or_create_user(msg.from_user)
    parts = msg.text.split()
    
    if msg.chat.type == "private":
        await msg.answer("❌ Казна доступна только в групповых чатах.")
        return
    
    chat_id = msg.chat.id
    kazna = db.get_kazna(chat_id)
    
    if len(parts) == 1:
        # Проверить/подключить казну
        if not kazna:
            await msg.answer(
                f"🏛️ <b>Казна</b>\n\n"
                f"Казна не подключена в этом чате.\n"
                f"Стоимость подключения: <b>{format_balance(KAZNA_COST)} GRAM</b>\n\n"
                f"Напиши <code>казна подключить</code> для активации."
            )
        else:
            await msg.answer(
                f"🏛️ <b>Казна чата</b>\n"
                f"💰 Баланс: <b>{format_balance(kazna['balance'])} GRAM</b>"
            )
        return
    
    sub = parts[1].lower()
    
    if sub == "подключить":
        if kazna:
            await msg.answer("✅ Казна уже подключена.")
            return
        if u['balance'] < KAZNA_COST:
            await msg.answer(f"❌ Недостаточно средств. Нужно {format_balance(KAZNA_COST)} GRAM")
            return
        db.add_balance(u['user_id'], -KAZNA_COST)
        db.create_kazna(chat_id, msg.chat.title or "Чат")
        await msg.answer(f"✅ Казна подключена! Списано {format_balance(KAZNA_COST)} GRAM.")
        return
    
    # казна N — пополнение
    try:
        amount = int(parts[1])
    except:
        await msg.answer("❌ Укажи сумму: <code>казна 500</code>")
        return
    
    if not kazna:
        await msg.answer("❌ Казна не подключена. Напиши <code>казна подключить</code>")
        return
    if amount <= 0:
        await msg.answer("❌ Сумма должна быть больше 0.")
        return
    if u['balance'] < amount:
        await msg.answer(f"❌ Недостаточно средств.")
        return
    
    db.add_balance(u['user_id'], -amount)
    db.add_kazna_balance(chat_id, amount)
    await msg.answer(f"🏛️ Пополнена казна на <b>{format_balance(amount)} GRAM</b>")

# ══════════════════════════════════════════════
# НАГРАДА ИЗ КАЗНЫ
# ══════════════════════════════════════════════

@router.message(F.text.lower().startswith("награда"))
async def cmd_reward(msg: Message):
    if msg.chat.type == "private":
        await msg.answer("❌ Команда доступна только в чатах.")
        return
    
    chat_id = msg.chat.id
    kazna = db.get_kazna(chat_id)
    
    if not kazna:
        await msg.answer("❌ Казна не подключена.")
        return
    
    parts = msg.text.split()
    if len(parts) < 2 or not msg.reply_to_message:
        await msg.answer("❌ Используй: <code>награда сумма</code> в ответ на сообщение")
        return
    
    try:
        amount = int(parts[1])
    except:
        await msg.answer("❌ Укажи сумму.")
        return
    
    # Проверяем что отправитель — владелец казны или admin
    member = await bot.get_chat_member(chat_id, msg.from_user.id)
    if member.status not in ("creator", "administrator"):
        await msg.answer("❌ Только администраторы могут выдавать награды.")
        return
    
    if kazna['balance'] < amount:
        await msg.answer(f"❌ Недостаточно средств в казне. Баланс: {format_balance(kazna['balance'])} GRAM")
        return
    
    amount = max(1000, min(2000, amount))
    target = msg.reply_to_message.from_user
    await get_or_create_user(target)
    
    db.add_kazna_balance(chat_id, -amount)
    db.add_balance(target.id, amount)
    
    await msg.answer(
        f"🏛️ <b>{target.full_name}</b> получил награду из казны: "
        f"<b>{format_balance(amount)} GRAM</b>"
    )

# ══════════════════════════════════════════════
# ADMIN: добавить баланс
# ══════════════════════════════════════════════

@router.message(Command("add"))
async def cmd_admin_add(msg: Message):
    if msg.from_user.id != ADMIN_ID:
        return
    parts = msg.text.split()
    if len(parts) < 3:
        await msg.answer("Использование: /add USER_ID AMOUNT")
        return
    try:
        uid = int(parts[1])
        amount = int(parts[2])
        db.add_balance(uid, amount)
        await msg.answer(f"✅ Начислено {format_balance(amount)} GRAM пользователю {uid}")
    except Exception as e:
        await msg.answer(f"Ошибка: {e}")

# ══════════════════════════════════════════════
# DAILY BONUS SCHEDULER (00:00 UTC)
# ══════════════════════════════════════════════

async def daily_bonus_task():
    while True:
        now = datetime.now(pytz.utc)
        next_midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if now >= next_midnight:
            from datetime import timedelta
            next_midnight += timedelta(days=1)
        wait = (next_midnight - now).total_seconds()
        await asyncio.sleep(wait)
        # Бонус уже выдаётся по запросу пользователя, здесь можно отправить уведомление

# ══════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════

async def main():
    db.init_db()
    db.init_promos()  # Инициализация промокодов
    asyncio.create_task(daily_bonus_task())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
