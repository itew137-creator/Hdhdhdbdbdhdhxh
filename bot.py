import asyncio
import logging
import random
import json
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from telethon import TelegramClient, errors
from telethon.sessions import StringSession

import aiosqlite

logging.basicConfig(level=logging.INFO)

TOKEN = "8579620609:AAEx3Z3IcCznSyL77e6fHOtJ5_XRA0fM4QQ"
API_ID = 23240710
API_HASH = "82e7937e024576912272fd27ada8a786"
ADMIN = 7849560608
ADMIN_USERNAME = "@bygtanI"
CHANNEL = "@legitrassilka"

PROXY = None

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class States(StatesGroup):
    phone = State()
    code = State()
    password = State()
    groups = State()
    text_msg = State()
    photo_msg = State()
    confirm = State()

async def db():
    return aiosqlite.connect("bot.db")

async def init_db():
    async with await db() as conn:
        await conn.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, pro BOOL, expires TEXT)""")
        await conn.execute("""CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, phone TEXT,
            session TEXT, active BOOL DEFAULT 1, sent INTEGER DEFAULT 0)""")
        await conn.execute("""CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, acc_id INTEGER,
            group_id TEXT, title TEXT, UNIQUE(user_id, group_id))""")
        await conn.execute("""CREATE TABLE IF NOT EXISTS stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, acc_id INTEGER,
            group_id TEXT, ok BOOL, error TEXT, time DATETIME DEFAULT CURRENT_TIMESTAMP)""")
        await conn.commit()

def row_to_dict(row):
    return {key: row[key] for key in row.keys()}

async def get_accs(user_id):
    async with await db() as conn:
        conn.row_factory = aiosqlite.Row
        cur = await conn.execute("SELECT * FROM accounts WHERE user_id=? AND active=1", (user_id,))
        rows = await cur.fetchall()
        return [row_to_dict(row) for row in rows]

async def get_groups(user_id):
    async with await db() as conn:
        conn.row_factory = aiosqlite.Row
        cur = await conn.execute("SELECT DISTINCT group_id, title FROM groups WHERE user_id=? ORDER BY title", (user_id,))
        rows = await cur.fetchall()
        return [row_to_dict(row) for row in rows]

async def is_pro(user_id):
    async with await db() as conn:
        conn.row_factory = aiosqlite.Row
        cur = await conn.execute("SELECT pro, expires FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        if not row: return False
        if row['expires'] and datetime.fromisoformat(row['expires']) < datetime.now(): return False
        return bool(row['pro'])

async def limit(user_id):
    return 10 if await is_pro(user_id) else 1

def save_session(phone, session):
    try:
        with open("sessions.json") as f: data = json.load(f)
    except:
        data = {}
    data[phone] = session
    with open("sessions.json", "w") as f: json.dump(data, f)

def client(session=None):
    if session:
        return TelegramClient(StringSession(session), API_ID, API_HASH)
    return TelegramClient(StringSession(), API_ID, API_HASH)

async def check_sub(user_id):
    try:
        m = await bot.get_chat_member(CHANNEL, user_id)
        return m.status in ["member", "administrator", "creator"]
    except:
        return False

def main_kb():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="📤 Ручная рассылка", callback_data="mail"))
    b.row(InlineKeyboardButton(text="📱 Мои аккаунты", callback_data="accs"))
    b.row(InlineKeyboardButton(text="📋 Список групп", callback_data="groups"))
    b.row(InlineKeyboardButton(text="🔄 Обновить группы", callback_data="update_groups"))
    b.row(InlineKeyboardButton(text="⭐ PRO подписка", callback_data="pro"))
    return b.as_markup()

def back_kb():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    return b.as_markup()

def sub_kb():
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="📢 Подписаться на канал", url=f"https://t.me/{CHANNEL.replace('@','')}"))
    b.row(InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check"))
    return b.as_markup()

async def need_sub(event):
    if not await check_sub(event.from_user.id):
        msg = event.message if hasattr(event, 'message') else event
        await msg.edit_text(
            f"❌ Для использования бота необходимо подписаться на канал {CHANNEL}\n\nНажмите кнопку ниже, чтобы подписаться, затем проверьте подписку:",
            reply_markup=sub_kb()
        )
        return False
    return True

@dp.message(Command("start"))
async def start(msg: Message, state: FSMContext):
    await state.clear()
    async with await db() as conn:
        await conn.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (msg.from_user.id,))
        await conn.commit()
    
    if not await check_sub(msg.from_user.id):
        await msg.answer(
            f"❌ Для использования бота необходимо подписаться на канал {CHANNEL}\n\nНажмите кнопку ниже, чтобы подписаться, затем проверьте подписку:",
            reply_markup=sub_kb()
        )
        return
    
    await msg.answer(
        "👋 Добро пожаловать в бот для массовой рассылки!\n\n📌 Чтобы начать:\n1. Добавьте аккаунт Telegram\n2. Обновите список групп\n3. Запустите рассылку\n\nВыберите действие:",
        reply_markup=main_kb()
    )

@dp.callback_query(F.data == "check")
async def check(call: CallbackQuery):
    if await check_sub(call.from_user.id):
        await call.message.edit_text(
            "✅ Подписка подтверждена!\n\n👋 Добро пожаловать в бот для массовой рассылки!\n\n📌 Чтобы начать:\n1. Добавьте аккаунт Telegram\n2. Обновите список групп\n3. Запустите рассылку\n\nВыберите действие:",
            reply_markup=main_kb()
        )
        await call.answer("✅ Подписка подтверждена!")
    else:
        await call.answer("❌ Вы не подписаны на канал!", True)

@dp.message(Command("givepro"))
async def givepro(msg: Message):
    if msg.from_user.id != ADMIN:
        await msg.answer("❌ Нет доступа")
        return
    try:
        uid = int(msg.text.split()[1])
        async with await db() as conn:
            await conn.execute("UPDATE users SET pro=1, expires=? WHERE user_id=?",
                             ((datetime.now() + timedelta(days=30)).isoformat(), uid))
            await conn.commit()
        await msg.answer(f"✅ PRO подписка выдана пользователю {uid} на 30 дней")
        await bot.send_message(uid, "🎉 Вам выдана PRO подписка на 30 дней!\n\nТеперь вам доступно:\n• До 10 аккаунтов\n• Рассылки без водяного знака")
    except:
        await msg.answer("❌ Использование: /givepro ID")

@dp.callback_query(F.data == "menu")
async def menu(call: CallbackQuery, state: FSMContext):
    await state.clear()
    if not await need_sub(call): return
    await call.message.edit_text("👋 Выберите действие:", reply_markup=main_kb())
    await call.answer()

@dp.callback_query(F.data == "update_groups")
async def update_groups(call: CallbackQuery):
    if not await need_sub(call): return
    user_id = call.from_user.id
    
    accs = await get_accs(user_id)
    if not accs:
        await call.answer("❌ Сначала добавьте аккаунт!", True)
        return
    
    await call.message.edit_text("🔄 Обновление списка групп...\n\nЭто может занять некоторое время.", reply_markup=back_kb())
    
    total = 0
    for a in accs:
        try:
            cl = client(a['session'])
            await cl.connect()
            dialogs = await cl.get_dialogs()
            
            async with await db() as conn:
                for d in dialogs:
                    if d.is_group or d.is_channel:
                        await conn.execute(
                            "INSERT OR IGNORE INTO groups (user_id, acc_id, group_id, title) VALUES (?, ?, ?, ?)",
                            (user_id, a['id'], str(d.id), d.title or "Без названия")
                        )
                        total += 1
                await conn.commit()
            await cl.disconnect()
        except Exception as e:
            logging.error(f"Ошибка обновления групп: {e}")
    
    groups = await get_groups(user_id)
    
    await call.message.edit_text(
        f"✅ Обновление завершено!\n\n📊 Найдено групп: {total}\n📋 Уникальных групп: {len(groups)}\n\nТеперь вы можете выбрать группы для рассылки.",
        reply_markup=main_kb()
    )
    await call.answer()

@dp.callback_query(F.data == "accs")
async def accs(call: CallbackQuery):
    if not await need_sub(call): return
    user_id = call.from_user.id
    accs = await get_accs(user_id)
    lim = await limit(user_id)
    
    text = f"📱 Мои аккаунты ({len(accs)}/{lim})\n\n"
    if accs:
        for a in accs:
            text += f"📞 {a['phone']}\n   • Отправлено сегодня: {a['sent']}\n\n"
    else:
        text += "У вас пока нет добавленных аккаунтов.\n\n💡 Чтобы добавить аккаунт, нажмите кнопку '➕ Добавить'"
    
    b = InlineKeyboardBuilder()
    if len(accs) < lim:
        b.row(InlineKeyboardButton(text="➕ Добавить аккаунт", callback_data="add"))
    if accs:
        b.row(InlineKeyboardButton(text="❌ Удалить аккаунт", callback_data="del"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(text, reply_markup=b.as_markup())
    await call.answer()

@dp.callback_query(F.data == "add")
async def add(call: CallbackQuery, state: FSMContext):
    if not await need_sub(call): return
    user_id = call.from_user.id
    
    if len(await get_accs(user_id)) >= await limit(user_id):
        await call.answer("❌ Достигнут лимит аккаунтов!", True)
        return
    
    await call.message.edit_text("📞 Введите номер телефона в международном формате:\n\nПример: +79001234567\n\n⚠️ Убедитесь, что номер правильный, иначе код не придёт.", reply_markup=back_kb())
    await state.set_state(States.phone)
    await call.answer()

@dp.message(States.phone)
async def phone(msg: Message, state: FSMContext):
    phone = msg.text.strip()
    if not phone.startswith('+') or not phone[1:].isdigit():
        await msg.answer("❌ Неверный формат. Используйте +79001234567")
        return
    
    await state.update_data(phone=phone)
    try:
        cl = client()
        await cl.connect()
        await cl.send_code_request(phone)
        await state.update_data(client=cl)
        await msg.answer("📨 Код подтверждения отправлен в Telegram!\n\nВведите код, который пришёл в сообщении:", reply_markup=back_kb())
        await state.set_state(States.code)
    except Exception as e:
        await msg.answer(f"❌ Ошибка: {str(e)}\n\nПопробуйте снова.", reply_markup=back_kb())
        await state.clear()

@dp.message(States.code)
async def code(msg: Message, state: FSMContext):
    data = await state.get_data()
    cl = data.get('client')
    phone = data.get('phone')
    
    if not cl:
        await msg.answer("❌ Ошибка, попробуйте снова", reply_markup=back_kb())
        await state.clear()
        return
    
    try:
        await cl.sign_in(phone, msg.text.strip())
        session = cl.session.save()
        await cl.disconnect()
        
        async with await db() as conn:
            await conn.execute("INSERT INTO accounts (user_id, phone, session) VALUES (?, ?, ?)",
                             (msg.from_user.id, phone, session))
            await conn.commit()
        
        save_session(phone, session)
        
        await msg.answer(f"✅ Аккаунт {phone} успешно добавлен!\n\nТеперь вы можете обновить список групп и запустить рассылку.", reply_markup=main_kb())
        await state.clear()
    except errors.SessionPasswordNeededError:
        await msg.answer("🔐 Требуется пароль двухфакторной аутентификации.\n\nВведите пароль 2FA:", reply_markup=back_kb())
        await state.set_state(States.password)
    except Exception as e:
        await msg.answer(f"❌ Ошибка: {str(e)}", reply_markup=back_kb())
        await state.clear()

@dp.message(States.password)
async def password(msg: Message, state: FSMContext):
    data = await state.get_data()
    cl = data.get('client')
    phone = data.get('phone')
    
    if not cl:
        await msg.answer("❌ Ошибка, попробуйте снова", reply_markup=back_kb())
        await state.clear()
        return
    
    try:
        await cl.sign_in(password=msg.text.strip())
        session = cl.session.save()
        await cl.disconnect()
        
        async with await db() as conn:
            await conn.execute("INSERT INTO accounts (user_id, phone, session) VALUES (?, ?, ?)",
                             (msg.from_user.id, phone, session))
            await conn.commit()
        
        save_session(phone, session)
        
        await msg.answer(f"✅ Аккаунт {phone} успешно добавлен!\n\nТеперь вы можете обновить список групп и запустить рассылку.", reply_markup=main_kb())
        await state.clear()
    except Exception as e:
        await msg.answer(f"❌ Ошибка: {str(e)}", reply_markup=back_kb())
        await state.clear()

@dp.callback_query(F.data == "del")
async def del_acc(call: CallbackQuery):
    if not await need_sub(call): return
    accs = await get_accs(call.from_user.id)
    
    if not accs:
        await call.answer("❌ Нет аккаунтов для удаления", True)
        return
    
    b = InlineKeyboardBuilder()
    for a in accs:
        b.row(InlineKeyboardButton(text=f"❌ {a['phone']}", callback_data=f"del_{a['id']}"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="accs"))
    
    await call.message.edit_text("🗑️ Выберите аккаунт для удаления:\n\n⚠️ Внимание: аккаунт будет удалён безвозвратно.", reply_markup=b.as_markup())
    await call.answer()

@dp.callback_query(F.data.startswith("del_"))
async def del_confirm(call: CallbackQuery):
    aid = int(call.data.split("_")[1])
    async with await db() as conn:
        await conn.execute("UPDATE accounts SET active=0 WHERE id=?", (aid,))
        await conn.commit()
    await call.answer("✅ Аккаунт удалён", True)
    await accs(call)

@dp.callback_query(F.data == "groups")
async def groups(call: CallbackQuery):
    if not await need_sub(call): return
    user_id = call.from_user.id
    
    groups = await get_groups(user_id)
    if not groups:
        await call.message.edit_text("📋 Список групп пуст.\n\nЧтобы загрузить группы:\n1️⃣ Добавьте аккаунт\n2️⃣ Нажмите '🔄 Обновить группы'", reply_markup=main_kb())
        await call.answer()
        return
    
    text = f"📋 Список групп ({len(groups)}):\n\n"
    for g in groups[:30]:
        text += f"• {g['title']}\n"
    if len(groups) > 30:
        text += f"\n... и еще {len(groups) - 30} групп"
    
    await call.message.edit_text(text, reply_markup=main_kb())
    await call.answer()

@dp.callback_query(F.data == "mail")
async def mail(call: CallbackQuery, state: FSMContext):
    if not await need_sub(call): return
    user_id = call.from_user.id
    
    accs = await get_accs(user_id)
    if not accs:
        await call.answer("❌ Сначала добавьте аккаунт!", True)
        return
    
    groups = await get_groups(user_id)
    if not groups:
        await call.answer("❌ Сначала обновите список групп!", True)
        return
    
    await state.update_data(selected=[])
    b = InlineKeyboardBuilder()
    for g in groups[:50]:
        b.row(InlineKeyboardButton(text=f"⬜ {g['title'][:30]}", callback_data=f"sel_{g['group_id']}"))
    if len(groups) > 50:
        b.row(InlineKeyboardButton(text=f"⚠️ Показаны первые 50 групп из {len(groups)}", callback_data="ignore"))
    b.row(InlineKeyboardButton(text="✅ Выбрать все", callback_data="select_all"))
    b.row(InlineKeyboardButton(text="✅ Готово", callback_data="done"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(
        f"📤 Выберите группы для рассылки ({len(groups)} всего):\n\nНажмите на группу, чтобы выбрать/отменить выбор.\nПосле выбора нажмите 'Готово'.",
        reply_markup=b.as_markup()
    )
    await state.set_state(States.groups)
    await call.answer()

@dp.callback_query(F.data == "select_all", States.groups)
async def select_all(call: CallbackQuery, state: FSMContext):
    groups = await get_groups(call.from_user.id)
    all_ids = [g['group_id'] for g in groups]
    await state.update_data(selected=all_ids)
    
    b = InlineKeyboardBuilder()
    for g in groups[:50]:
        b.row(InlineKeyboardButton(text=f"✅ {g['title'][:30]}", callback_data=f"sel_{g['group_id']}"))
    if len(groups) > 50:
        b.row(InlineKeyboardButton(text=f"⚠️ Показаны первые 50 групп из {len(groups)}", callback_data="ignore"))
    b.row(InlineKeyboardButton(text="❌ Очистить всё", callback_data="clear_all"))
    b.row(InlineKeyboardButton(text="✅ Готово", callback_data="done"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(f"✅ Выбраны все группы ({len(all_ids)})\n\nНажмите 'Готово' для продолжения.", reply_markup=b.as_markup())
    await call.answer()

@dp.callback_query(F.data == "clear_all", States.groups)
async def clear_all(call: CallbackQuery, state: FSMContext):
    await state.update_data(selected=[])
    groups = await get_groups(call.from_user.id)
    
    b = InlineKeyboardBuilder()
    for g in groups[:50]:
        b.row(InlineKeyboardButton(text=f"⬜ {g['title'][:30]}", callback_data=f"sel_{g['group_id']}"))
    if len(groups) > 50:
        b.row(InlineKeyboardButton(text=f"⚠️ Показаны первые 50 групп из {len(groups)}", callback_data="ignore"))
    b.row(InlineKeyboardButton(text="✅ Выбрать все", callback_data="select_all"))
    b.row(InlineKeyboardButton(text="✅ Готово", callback_data="done"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(f"📤 Выберите группы для рассылки ({len(groups)} всего):\n\nНажмите на группу, чтобы выбрать/отменить выбор.", reply_markup=b.as_markup())
    await call.answer()

@dp.callback_query(F.data.startswith("sel_"), States.groups)
async def sel(call: CallbackQuery, state: FSMContext):
    group_id = call.data.split("_")[1]
    data = await state.get_data()
    selected = data.get('selected', [])
    
    if group_id in selected:
        selected.remove(group_id)
    else:
        selected.append(group_id)
    
    await state.update_data(selected=selected)
    
    groups = await get_groups(call.from_user.id)
    b = InlineKeyboardBuilder()
    for g in groups[:50]:
        check = "✅" if g['group_id'] in selected else "⬜"
        b.row(InlineKeyboardButton(text=f"{check} {g['title'][:30]}", callback_data=f"sel_{g['group_id']}"))
    if len(groups) > 50:
        b.row(InlineKeyboardButton(text=f"⚠️ Показаны первые 50 групп из {len(groups)}", callback_data="ignore"))
    b.row(InlineKeyboardButton(text="✅ Выбрать все", callback_data="select_all"))
    b.row(InlineKeyboardButton(text="✅ Готово", callback_data="done"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(f"✅ Выбрано групп: {len(selected)} из {len(groups)}\n\nНажмите 'Готово' для продолжения.", reply_markup=b.as_markup())
    await call.answer()

@dp.callback_query(F.data == "done", States.groups)
async def done(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    selected = data.get('selected', [])
    
    if not selected:
        await call.answer("❌ Выберите хотя бы одну группу!", True)
        return
    
    await state.update_data(selected_groups=selected)
    
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="🟢 Обычный режим (20-45 сек)", callback_data="mode_norm"))
    b.row(InlineKeyboardButton(text="🛡️ Безопасный режим (60-120 сек)", callback_data="mode_safe"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(
        f"⚙️ Выбрано групп: {len(selected)}\n\nВыберите режим безопасности рассылки:\n\n🟢 Обычный - быстрее, но выше риск блокировки\n🛡️ Безопасный - медленнее, но безопаснее",
        reply_markup=b.as_markup()
    )
    await state.set_state(States.text_msg)
    await call.answer()

@dp.callback_query(F.data.startswith("mode_"), States.text_msg)
async def mode(call: CallbackQuery, state: FSMContext):
    mode = call.data.split("_")[1]
    await state.update_data(mode=mode)
    
    await call.message.edit_text(
        "✏️ Введите текст сообщения для рассылки:\n\nМожно использовать обычный текст.\nПоддерживаются эмодзи и смайлики.",
        reply_markup=back_kb()
    )
    await state.set_state(States.text_msg)
    await call.answer()

@dp.message(States.text_msg, F.text)
async def get_text(msg: Message, state: FSMContext):
    await state.update_data(text=msg.text)
    
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="⏭️ Пропустить фото", callback_data="skip_photo"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await msg.answer(
        "📎 Теперь отправьте фото для рассылки (или нажмите 'Пропустить фото'):",
        reply_markup=b.as_markup()
    )
    await state.set_state(States.photo_msg)

@dp.callback_query(F.data == "skip_photo", States.photo_msg)
async def skip_photo(call: CallbackQuery, state: FSMContext):
    await state.update_data(photo=None)
    await show_preview(call, state)

@dp.message(States.photo_msg, F.photo)
async def get_photo(msg: Message, state: FSMContext):
    photo = msg.photo[-1].file_id
    await state.update_data(photo=photo)
    await show_preview(msg, state)

@dp.message(States.photo_msg, F.document)
async def get_document(msg: Message, state: FSMContext):
    if msg.document.mime_type and msg.document.mime_type.startswith('image/'):
        photo = msg.document.file_id
        await state.update_data(photo=photo)
        await show_preview(msg, state)
    else:
        await msg.answer("❌ Пожалуйста, отправьте изображение (фото или документ с картинкой).")

async def show_preview(event, state: FSMContext):
    data = await state.get_data()
    text = data.get('text', '')
    photo = data.get('photo')
    selected = data.get('selected_groups', [])
    mode = data.get('mode', 'norm')
    
    if not text:
        await event.answer("❌ Сначала введите текст сообщения!")
        return
    
    user_id = event.from_user.id
    if not await is_pro(user_id):
        text += "\n\n~~~~~~~~~~~~~~~~~~~~~~~\n🔥 Отправленно free рассылкой @legitrasilkabot"
    
    groups = await get_groups(user_id)
    selected_count = len([g for g in groups if g['group_id'] in selected])
    
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="✅ Подтвердить отправку", callback_data="send"))
    b.row(InlineKeyboardButton(text="❌ Отмена", callback_data="menu"))
    
    is_pro_user = await is_pro(user_id)
    status = "⭐ PRO (без водяного знака)" if is_pro_user else "🔒 FREE (с водяным знаком)"
    
    preview_text = (
        f"📝 Предпросмотр сообщения:\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"{text[:500]}{'...' if len(text) > 500 else ''}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📊 Статистика:\n"
        f"• Групп: {selected_count}\n"
        f"• Статус: {status}\n"
        f"• Режим: {'Обычный' if mode == 'norm' else 'Безопасный'}\n"
        f"• Фото: {'✅ Есть' if photo else '❌ Нет'}"
    )
    
    if photo:
        await event.message.answer_photo(photo, caption=preview_text, reply_markup=b.as_markup())
    else:
        await event.message.answer(preview_text, reply_markup=b.as_markup())

@dp.callback_query(F.data == "send")
async def send(call: CallbackQuery, state: FSMContext):
    if not await need_sub(call): return
    user_id = call.from_user.id
    
    await call.message.edit_text("🔄 Начинаем рассылку...\n\nПожалуйста, подождите. Это может занять некоторое время.", reply_markup=back_kb())
    
    data = await state.get_data()
    selected = data.get('selected_groups', [])
    text = data.get('text', '')
    photo = data.get('photo')
    mode = data.get('mode', 'norm')
    
    if not await is_pro(user_id):
        text += "\n\n~~~~~~~~~~~~~~~~~~~~~~~\n🔥 Отправленно free рассылкой @legitrasilkabot"
    
    accs = await get_accs(user_id)
    groups = await get_groups(user_id)
    sel_groups = [g for g in groups if g['group_id'] in selected]
    
    delays = (20, 45) if mode == "norm" else (60, 120)
    ok = 0
    err = 0
    total = len(sel_groups) * len(accs)
    
    for a in accs:
        try:
            cl = client(a['session'])
            await cl.connect()
            
            for g in sel_groups:
                try:
                    entity = await cl.get_entity(int(g['group_id']))
                    if photo:
                        await cl.send_file(entity, photo, caption=text)
                    else:
                        await cl.send_message(entity, text)
                    ok += 1
                    
                    async with await db() as conn:
                        await conn.execute("UPDATE accounts SET sent = sent + 1 WHERE id = ?", (a['id'],))
                        await conn.commit()
                    
                    await call.message.edit_text(
                        f"🔄 Отправка...\n\n📤 Прогресс: {ok+err}/{total}\n✅ Успешно: {ok}\n❌ Ошибок: {err}",
                        reply_markup=back_kb()
                    )
                    await asyncio.sleep(random.randint(delays[0], delays[1]))
                except Exception as e:
                    err += 1
                    logging.error(f"Ошибка отправки: {e}")
            
            await cl.disconnect()
        except Exception as e:
            logging.error(f"Ошибка аккаунта: {e}")
    
    await call.message.edit_text(
        f"✅ Рассылка завершена!\n\n📊 Статистика:\n• Всего отправок: {total}\n• ✅ Успешно: {ok}\n• ❌ Ошибок: {err}\n\nДля новой рассылки нажмите '📤 Ручная рассылка'",
        reply_markup=main_kb()
    )
    await state.clear()

@dp.callback_query(F.data == "pro")
async def pro(call: CallbackQuery):
    if not await need_sub(call): return
    user_id = call.from_user.id
    
    if await is_pro(user_id):
        async with await db() as conn:
            conn.row_factory = aiosqlite.Row
            cur = await conn.execute("SELECT expires FROM users WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            expires = datetime.fromisoformat(row['expires']).strftime("%d.%m.%Y")
        
        await call.message.edit_text(
            f"⭐ У вас активна PRO подписка!\n\n📅 Действует до: {expires}\n\n📋 Ваши преимущества:\n• До 10 аккаунтов (вместо 1)\n• Рассылки без водяного знака\n• Приоритетная поддержка\n\nСпасибо, что пользуетесь ботом! 🙌",
            reply_markup=main_kb()
        )
    else:
        b = InlineKeyboardBuilder()
        b.row(InlineKeyboardButton(text="⭐ Купить PRO", callback_data="buy"))
        b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
        
        await call.message.edit_text(
            f"⭐ PRO подписка\n\n💰 Цена: 100 Telegram Stars\n\n📋 Преимущества PRO:\n• До 10 аккаунтов (вместо 1)\n• Рассылки без водяного знака\n• Приоритетная поддержка\n\n🔹 Как купить:\n1. Переведите 100 Stars админу {ADMIN_USERNAME}\n2. Нажмите кнопку '✅ Я отправил Stars'\n\nПосле проверки PRO будет активирован в течение 24 часов.",
            reply_markup=b.as_markup()
        )
    await call.answer()

@dp.callback_query(F.data == "buy")
async def buy(call: CallbackQuery):
    if await is_pro(call.from_user.id):
        await call.answer("⭐ У вас уже есть PRO!", True)
        return
    
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="✅ Я отправил Stars", callback_data="gift"))
    b.row(InlineKeyboardButton(text="🔙 Назад", callback_data="menu"))
    
    await call.message.edit_text(
        f"💳 Оплата PRO подписки\n\n1️⃣ Переведите 100 Stars админу:\n👤 {ADMIN_USERNAME}\n\n2️⃣ Нажмите кнопку ниже\n3️⃣ Ожидайте активации (до 24 часов)\n\n⚠️ Не забудьте приложить скриншот перевода!",
        reply_markup=b.as_markup()
    )
    await call.answer()

@dp.callback_query(F.data == "gift")
async def gift(call: CallbackQuery):
    try:
        await bot.send_message(
            ADMIN,
            f"🔔 Пользователь отправил Stars!\n\n👤 ID: {call.from_user.id}\n👤 Username: @{call.from_user.username or 'нет'}\n📝 Для выдачи PRO используйте команду:\n/givepro {call.from_user.id}"
        )
    except:
        await bot.send_message(
            ADMIN,
            f"🔔 Пользователь {call.from_user.id} отправил Stars!\n/givepro {call.from_user.id}"
        )
    
    await call.message.edit_text(
        "✅ Уведомление отправлено админу!\n\n⏳ Ожидайте активации PRO подписки.\nОбычно это занимает до 24 часов.\n\nСпасибо за поддержку! 🙌",
        reply_markup=main_kb()
    )
    await call.answer()

async def main():
    await init_db()
    logging.info("🚀 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())