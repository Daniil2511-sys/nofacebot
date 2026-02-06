import telebot
from telebot import types
import sqlite3
import time
import re

TOKEN = "8436429844:AAEd2gDalZWPlvFhbFdG7YU5q2e9tnu8ZF4"
TARGET_CHANNEL_ID = -1003866421824
ADMIN_ID = 7668704684

bot = telebot.TeleBot(TOKEN, parse_mode='HTML')
user_states = {}
admin_states = {}

# ---------- БАЗА ----------
def init_db():
    conn = sqlite3.connect('anon_bot.db')
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            accepted INTEGER,
            mute_until INTEGER,
            last_msg_time INTEGER
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            channel_msg_id INTEGER PRIMARY KEY,
            user_id INTEGER
        )
    """)
    conn.commit()
    conn.close()

init_db()

def get_user(uid):
    conn = sqlite3.connect('anon_bot.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id=?", (uid,))
    u = c.fetchone()
    if not u:
        c.execute("INSERT INTO users VALUES (?,0,0,0)", (uid,))
        conn.commit()
        u = (uid, 0, 0, 0)
    conn.close()
    return u

def update_user(uid, col, val):
    conn = sqlite3.connect('anon_bot.db')
    c = conn.cursor()
    c.execute(f"UPDATE users SET {col}=? WHERE id=?", (val, uid))
    conn.commit()
    conn.close()

# ---------- КЛАВЫ ----------
def main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("✉️ Отправить сообщение")
    return kb

def accept_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("✅ Я принимаю правила", callback_data="accept"))
    return kb

def admin_kb(msg_id):
    kb = types.InlineKeyboardMarkup()
    kb.add(
        types.InlineKeyboardButton("🔇 Мут", callback_data=f"mute:{msg_id}"),
        types.InlineKeyboardButton("⛔ Бан", callback_data=f"ban:{msg_id}")
    )
    kb.add(
        types.InlineKeyboardButton("🔓 Размут", callback_data=f"unmute:{msg_id}")
    )
    return kb

# ---------- START ----------
@bot.message_handler(commands=['start'])
def start(m):
    u = get_user(m.from_user.id)
    if not u[1]:
        bot.send_message(
            m.chat.id,
            "<b>NoFace Anon</b>\n\n"
            "🤬 Оскорбления — мут\n"
            "🔞 18+ — бан\n"
            "👤 Докс — бан\n"
            "🏛 Политика — мут",
            reply_markup=accept_kb()
        )
    else:
        bot.send_message(m.chat.id, "🏠 Главное меню", reply_markup=main_menu())

@bot.callback_query_handler(func=lambda c: c.data == "accept")
def accept(c):
    update_user(c.from_user.id, "accepted", 1)
    bot.delete_message(c.message.chat.id, c.message.message_id)
    bot.send_message(c.message.chat.id, "🎉 Готово", reply_markup=main_menu())

# ---------- ПОДГОТОВКА ----------
@bot.message_handler(func=lambda m: m.text == "✉️ Отправить сообщение")
def prep(m):
    u = get_user(m.from_user.id)
    if u[2] > time.time():
        bot.send_message(m.chat.id, "🚫 Ты в муте")
        return
    user_states[m.from_user.id] = "wait"
    bot.send_message(
        m.chat.id,
        "💬 Отправь сообщение",
        reply_markup=types.ReplyKeyboardRemove()
    )

# ---------- ОТПРАВКА ----------
@bot.message_handler(
    content_types=['text','photo','video','audio','voice','document'],
    func=lambda m: user_states.get(m.from_user.id) == "wait"
)
def send(m):
    u = get_user(m.from_user.id)

    if time.time() - u[3] < 50:
        bot.send_message(m.chat.id, "⏳ Подожди 50 сек")
        return

    caption = "<b>⤷ @NoFaceAnon_bot</b>"

    try:
        if m.content_type == 'text':
            sent = bot.send_message(TARGET_CHANNEL_ID, f"{m.text}\n{caption}")
        elif m.content_type == 'photo':
            sent = bot.send_photo(TARGET_CHANNEL_ID, m.photo[-1].file_id, caption=caption)
        elif m.content_type == 'video':
            sent = bot.send_video(TARGET_CHANNEL_ID, m.video.file_id, caption=caption)
        elif m.content_type == 'audio':
            sent = bot.send_audio(TARGET_CHANNEL_ID, m.audio.file_id, caption=caption)
        elif m.content_type == 'voice':
            sent = bot.send_voice(TARGET_CHANNEL_ID, m.voice.file_id, caption=caption)
        elif m.content_type == 'document':
            sent = bot.send_document(TARGET_CHANNEL_ID, m.document.file_id, caption=caption)
    except:
        bot.send_message(m.chat.id, "❌ Ошибка отправки")
        return

    conn = sqlite3.connect('anon_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO messages VALUES (?,?)", (sent.message_id, m.from_user.id))
    conn.commit()
    conn.close()

    update_user(m.from_user.id, "last_msg_time", int(time.time()))
    user_states[m.from_user.id] = None

    bot.send_message(m.chat.id, "✅ Отправлено!", reply_markup=main_menu())

    # ---------- АДМИНУ ----------
    if m.content_type == "text":
        bot.send_message(
            ADMIN_ID,
            f"📩 <b>Аноним</b>\n\n{m.text}\n\n<code>ID: {sent.message_id}</code>",
            reply_markup=admin_kb(sent.message_id)
        )
    else:
        bot.copy_message(
            ADMIN_ID,
            m.chat.id,
            m.message_id,
            reply_markup=admin_kb(sent.message_id)
        )

# ---------- АДМИН КНОПКИ ----------
@bot.callback_query_handler(func=lambda c: c.from_user.id == ADMIN_ID and ":" in c.data)
def admin_buttons(c):
    action, msg_id = c.data.split(":")
    msg_id = int(msg_id)

    if action == "unmute":
        conn = sqlite3.connect('anon_bot.db')
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM messages WHERE channel_msg_id=?", (msg_id,))
        r = cur.fetchone()
        conn.close()

        if not r:
            bot.answer_callback_query(c.id, "❌ Не найдено", show_alert=True)
            return

        update_user(r[0], "mute_until", 0)
        bot.send_message(r[0], "🔓 С тебя снят мут / бан")
        bot.answer_callback_query(c.id, "✅ Наказание снято")
        return

    admin_states[ADMIN_ID] = (action, msg_id)
    bot.send_message(
        ADMIN_ID,
        "⏱ Укажи срок:\n<b>30m</b> — 30 минут\n<b>2d</b> — 2 дня"
    )
    bot.answer_callback_query(c.id)

# ---------- АДМИН ВРЕМЯ ----------
@bot.message_handler(func=lambda m: m.from_user.id == ADMIN_ID and ADMIN_ID in admin_states)
def admin_time(m):
    action, msg_id = admin_states.pop(ADMIN_ID)

    match = re.match(r"(\d+)([md])", m.text.lower())
    if not match:
        bot.send_message(ADMIN_ID, "❌ Формат: 30m или 2d")
        return

    value, unit = match.groups()
    seconds = int(value) * (60 if unit == "m" else 86400)

    conn = sqlite3.connect('anon_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM messages WHERE channel_msg_id=?", (msg_id,))
    r = c.fetchone()
    conn.close()

    if not r:
        bot.send_message(ADMIN_ID, "❌ Пользователь не найден")
        return

    target = r[0]
    update_user(target, "mute_until", int(time.time() + seconds))

    if action == "mute":
        bot.send_message(target, "🔇 Тебе выдан мут")
        bot.send_message(ADMIN_ID, "✅ Мут выдан")
    elif action == "ban":
        bot.send_message(target, "⛔ Ты забанен")
        bot.send_message(ADMIN_ID, "✅ Бан выдан")

bot.infinity_polling()
