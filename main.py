import telebot
import requests
import json
import sqlite3
import time
import re
import uuid
from datetime import datetime, timedelta
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
import threading
import os

# ==========================================
# 🔧 تنظیمات ربات
# ==========================================
BOT_TOKEN = "8938786384:AAGdBhGxAyXjjLvtQqohuXiZfMeWdzdmNns"  #  @BotFather بگیر
ADMIN_ID = 8916314219  # آیدی عددی تلگرامت

PANEL_URL = "http://آی‌پی_سرور:8000"  # آدرس پنل REZA GROOTZ
PANEL_PASSWORD = "reza grootz"  # رمز پنل

bot = telebot.TeleBot(BOT_TOKEN)
session = requests.Session()

# ==========================================
# 📦 دیتابیس ربات
# ==========================================
db = sqlite3.connect("reza_bot.db", check_same_thread=False)
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    telegram_id INTEGER UNIQUE,
    username TEXT,
    created_at TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    inbound_uuid TEXT,
    label TEXT,
    link TEXT,
    expiry TEXT,
    traffic_limit INTEGER,
    used_traffic INTEGER DEFAULT 0,
    status TEXT DEFAULT 'active',
    created_at TEXT
)
""")

db.commit()

# ==========================================
# 🔑 توابع اتصال به پنل
# ==========================================

def login_panel():
    """ورود به پنل و دریافت کوکی"""
    url = f"{PANEL_URL}/api/login"
    data = {"password": PANEL_PASSWORD}
    try:
        res = session.post(url, json=data, timeout=10)
        if res.status_code == 200:
            return session.cookies
        return None
    except:
        return None

def get_links():
    """دریافت لیست همه اینباندها"""
    cookies = login_panel()
    if not cookies:
        return None
    url = f"{PANEL_URL}/api/links"
    res = session.get(url, cookies=cookies)
    if res.status_code == 200:
        return res.json().get("links", [])
    return None

def create_inbound(label, limit_gb, days, max_ips=0):
    """ساخت اینباند جدید"""
    cookies = login_panel()
    if not cookies:
        return None
    url = f"{PANEL_URL}/api/links"
    data = {
        "label": label,
        "limit_value": limit_gb,
        "limit_unit": "GB",
        "max_connections": max_ips,
        "days_valid": days
    }
    res = session.post(url, json=data, cookies=cookies)
    if res.status_code == 200:
        return res.json()
    return None

def toggle_link(uuid, active):
    """فعال/غیرفعال کردن اینباند"""
    cookies = login_panel()
    if not cookies:
        return False
    url = f"{PANEL_URL}/api/links/{uuid}"
    data = {"active": active}
    res = session.patch(url, json=data, cookies=cookies)
    return res.status_code == 200

def delete_link(uuid):
    """حذف اینباند"""
    cookies = login_panel()
    if not cookies:
        return False
    url = f"{PANEL_URL}/api/links/{uuid}"
    res = session.delete(url, cookies=cookies)
    return res.status_code == 200

def reset_usage(uuid):
    """بازنشانی مصرف"""
    cookies = login_panel()
    if not cookies:
        return False
    url = f"{PANEL_URL}/api/links/{uuid}"
    data = {"reset_usage": True}
    res = session.patch(url, json=data, cookies=cookies)
    return res.status_code == 200

def get_stats():
    """دریافت آمار پنل"""
    cookies = login_panel()
    if not cookies:
        return None
    url = f"{PANEL_URL}/stats"
    res = session.get(url, cookies=cookies)
    if res.status_code == 200:
        return res.json()
    return None

# ==========================================
# ⌨️ کیبوردهای ربات
# ==========================================

def main_menu():
    """منوی اصلی"""
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("📊 آمار پنل", callback_data="stats"),
        InlineKeyboardButton("👥 لیست کاربران", callback_data="users"),
        InlineKeyboardButton("➕ ساخت کاربر", callback_data="create"),
        InlineKeyboardButton("🔝 پرمصرف‌ترین‌ها", callback_data="top"),
        InlineKeyboardButton("🌐 آی‌پی تمیز", callback_data="clean_ip"),
        InlineKeyboardButton("⚙️ تنظیمات", callback_data="settings"),
        InlineKeyboardButton("📥 اشتراک من", callback_data="my_sub"),
        InlineKeyboardButton("🔄 راهنما", callback_data="help")
    )
    return markup

def user_menu():
    """منوی کاربران عادی"""
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("📥 اشتراک من", callback_data="my_sub"),
        InlineKeyboardButton("📊 وضعیت حساب", callback_data="my_status"),
        InlineKeyboardButton("🔄 راهنما", callback_data="help")
    )
    return markup

# ==========================================
# 📝 هندلرهای ربات
# ==========================================

@bot.message_handler(commands=['start'])
def start(message):
    """دستور start"""
    user_id = message.chat.id
    username = message.chat.username or "Unknown"
    
    # ذخیره کاربر در دیتابیس
    cursor.execute("INSERT OR IGNORE INTO users (telegram_id, username, created_at) VALUES (?, ?, ?)",
                   (user_id, username, datetime.now().isoformat()))
    db.commit()
    
    welcome = f"""
🔥 **به ربات {PANEL_NAME} خوش اومدی!**

👤 کاربر: {message.chat.first_name}
🆔 آیدی: {user_id}

💡 از منوی زیر استفاده کن:
"""
    
    if user_id == ADMIN_ID:
        bot.reply_to(message, welcome, parse_mode="Markdown", reply_markup=main_menu())
    else:
        bot.reply_to(message, welcome, parse_mode="Markdown", reply_markup=user_menu())

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    """مدیریت دکمه‌ها"""
    if call.message.chat.id != ADMIN_ID and call.data not in ['my_sub', 'my_status', 'help']:
        bot.answer_callback_query(call.id, "⛔ دسترسی غیرمجاز!")
        return
    
    if call.data == "stats":
        show_stats(call.message)
    
    elif call.data == "users":
        show_users(call.message)
    
    elif call.data == "create":
        bot.send_message(call.message.chat.id, "📝 **ساخت کاربر جدید**\n\nلطفاً مشخصات رو وارد کن:\n\n`/create [نام] [حجم_GB] [روز]`\n\nمثال: `/create Reza 15 30`")
    
    elif call.data == "top":
        show_top_users(call.message)
    
    elif call.data == "clean_ip":
        bot.send_message(call.message.chat.id, "🌐 **آی‌پی تمیز**\n\nبرای افزودن آی‌پی جدید:\n`/addaddr [آی‌پی_یا_دامنه]`\n\nمثال: `/addaddr cf.example.com`")
    
    elif call.data == "settings":
        show_settings(call.message)
    
    elif call.data == "my_sub":
        show_my_subscription(call.message)
    
    elif call.data == "my_status":
        show_my_status(call.message)
    
    elif call.data == "help":
        show_help(call.message)
    
    elif call.data == "refresh":
        bot.answer_callback_query(call.id, "🔄 در حال بروزرسانی...")
        handle_callback(call)  # دوباره اجرا
    
    elif call.data == "back":
        if call.message.chat.id == ADMIN_ID:
            bot.edit_message_text("🔙 بازگشت به منوی اصلی", call.message.chat.id, call.message.message_id, reply_markup=main_menu())
        else:
            bot.edit_message_text("🔙 بازگشت به منوی اصلی", call.message.chat.id, call.message.message_id, reply_markup=user_menu())

# ==========================================
# 📊 توابع نمایش اطلاعات
# ==========================================

def show_stats(message):
    """نمایش آمار پنل"""
    stats = get_stats()
    if not stats:
        bot.send_message(message.chat.id, "❌ خطا در دریافت آمار!", reply_markup=main_menu())
        return
    
    text = f"""
📊 **آمار پنل {PANEL_NAME}**

👥 کاربران کل: {stats.get('links_count', 0)}
🔄 اتصالات فعال: {stats.get('active_connections', 0)}
📈 ترافیک کل: {stats.get('total_traffic_mb', 0)} MB
⏱ آپ‌تایم: {stats.get('uptime', '-')}
🔋 CPU: {stats.get('cpu_percent', 0):.1f}%
💾 RAM: {stats.get('memory_percent', 0):.1f}%
🌐 دامنه: `{stats.get('domain', '-')}`
"""
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu())

def show_users(message):
    """نمایش لیست کاربران"""
    links = get_links()
    if not links:
        bot.send_message(message.chat.id, "❌ خطا در دریافت لیست!", reply_markup=main_menu())
        return
    
    if not links:
        bot.send_message(message.chat.id, "📭 هیچ کاربری یافت نشد!", reply_markup=main_menu())
        return
    
    text = "👥 **لیست کاربران:**\n\n"
    for i, link in enumerate(links, 1):
        status = "✅" if link['active'] else "❌"
        used = link['used_bytes'] / (1024**3)  # تبدیل به GB
        limit = link['limit_bytes'] / (1024**3)
        limit_str = f"{limit:.1f}GB" if limit > 0 else "∞"
        text += f"{i}. {link['label']} | {status} | {used:.1f}GB / {limit_str}\n"
    
    # ارسال با دکمه بازگشت
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🔙 بازگشت", callback_data="back"))
    bot.send_message(message.chat.id, text, reply_markup=markup)

def show_top_users(message):
    """نمایش پرمصرف‌ترین‌ها"""
    links = get_links()
    if not links:
        bot.send_message(message.chat.id, "❌ خطا در دریافت لیست!", reply_markup=main_menu())
        return
    
    sorted_links = sorted(links, key=lambda x: x['used_bytes'], reverse=True)[:5]
    
    text = "🔝 **۵ کاربر پرمصرف:**\n\n"
    for i, link in enumerate(sorted_links, 1):
        used = link['used_bytes'] / (1024**3)
        limit = link['limit_bytes'] / (1024**3)
        limit_str = f"{limit:.1f}GB" if limit > 0 else "∞"
        text += f"{i}. {link['label']} | {used:.1f}GB / {limit_str}\n"
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🔙 بازگشت", callback_data="back"))
    bot.send_message(message.chat.id, text, reply_markup=markup)

def show_my_subscription(message):
    """نمایش اشتراک کاربر"""
    user_id = message.chat.id
    cursor.execute("SELECT * FROM subscriptions WHERE user_id = ? AND status = 'active'", (user_id,))
    subs = cursor.fetchall()
    
    if not subs:
        bot.send_message(message.chat.id, "📭 شما هیچ اشتراک فعالی ندارید!", reply_markup=user_menu())
        return
    
    text = "📥 **اشتراک‌های فعال شما:**\n\n"
    for sub in subs:
        text += f"""
🔹 {sub[3]}
📆 اعتبار: {sub[5][:10] if sub[5] else '∞'}
📊 ترافیک: {sub[6]}GB
🔗 [لینک اشتراک]({sub[4]})
"""
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=user_menu())

def show_my_status(message):
    """نمایش وضعیت کاربر"""
    user_id = message.chat.id
    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (user_id,))
    user = cursor.fetchone()
    
    cursor.execute("SELECT COUNT(*) FROM subscriptions WHERE user_id = ? AND status = 'active'", (user_id,))
    sub_count = cursor.fetchone()[0]
    
    text = f"""
📊 **وضعیت حساب شما**

🆔 آیدی: {user_id}
👤 نام: {message.chat.first_name}
📥 اشتراک فعال: {sub_count} عدد
📅 تاریخ عضویت: {user[3] if user else 'نامشخص'}
"""
    bot.send_message(message.chat.id, text, reply_markup=user_menu())

def show_settings(message):
    """نمایش تنظیمات"""
    text = """
⚙️ **تنظیمات ربات**

🔹 **دستورات مدیریتی:**

`/create [نام] [حجم_GB] [روز]` - ساخت کاربر
`/enable [نام]` - فعال‌سازی کاربر
`/disable [نام]` - غیرفعال‌سازی کاربر
`/reset [نام]` - بازنشانی مصرف
`/delete [نام]` - حذف کاربر
`/addaddr [آی‌پی]` - افزودن آی‌پی تمیز

🔹 **دستورات کاربری:**

`/start` - منوی اصلی
`/sub` - دریافت اشتراک
`/status` - وضعیت حساب
"""
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu())

def show_help(message):
    """نمایش راهنما"""
    text = """
🔄 **راهنمای ربات**

✅ **ساخت کاربر جدید:**
`/create [نام] [حجم_GB] [روز]`
مثال: `/create Reza 15 30`

✅ **فعال/غیرفعال کردن:**
`/enable [نام]` یا `/disable [نام]`

✅ **بازنشانی مصرف:**
`/reset [نام]`

✅ **حذف کاربر:**
`/delete [نام]`

✅ **افزودن آی‌پی تمیز:**
`/addaddr [آی‌پی]`

✅ **دریافت اشتراک:**
`/sub [نام]` یا از منو
"""
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

# ==========================================
# ⌨️ دستورات مدیریتی
# ==========================================

@bot.message_handler(commands=['create'])
def create_user(message):
    """ساخت کاربر جدید"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "⛔ دسترسی غیرمجاز!")
        return
    
    parts = message.text.split()
    if len(parts) < 4:
        bot.reply_to(message, "❌ فرمت: `/create [نام] [حجم_GB] [روز]`\nمثال: `/create Reza 15 30`", parse_mode="Markdown")
        return
    
    label = parts[1]
    try:
        limit_gb = float(parts[2])
        days = int(parts[3])
    except:
        bot.reply_to(message, "❌ حجم و روز باید عدد باشند!")
        return
    
    # ساخت کاربر در پنل
    result = create_inbound(label, limit_gb, days)
    if not result:
        bot.reply_to(message, "❌ خطا در ساخت کاربر!")
        return
    
    # ذخیره در دیتابیس
    cursor.execute("""
        INSERT INTO subscriptions (user_id, inbound_uuid, label, link, expiry, traffic_limit, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (message.chat.id, result['uuid'], label, result.get('vless_link', ''), 
          (datetime.now() + timedelta(days=days)).isoformat() if days > 0 else None,
          limit_gb, datetime.now().isoformat()))
    db.commit()
    
    text = f"""
✅ **کاربر {label} ساخته شد!**

📊 حجم: {limit_gb}GB
📆 اعتبار: {days} روز
🔗 لینک: `{result.get('vless_link', '')}`
"""
    bot.reply_to(message, text, parse_mode="Markdown")

@bot.message_handler(commands=['enable', 'disable'])
def toggle_user(message):
    """فعال/غیرفعال کردن کاربر"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "⛔ دسترسی غیرمجاز!")
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "❌ فرمت: `/enable [نام]` یا `/disable [نام]`", parse_mode="Markdown")
        return
    
    label = parts[1]
    links = get_links()
    if not links:
        bot.reply_to(message, "❌ خطا در دریافت لیست!")
        return
    
    # پیدا کردن کاربر
    target = None
    for link in links:
        if link['label'].lower() == label.lower():
            target = link
            break
    
    if not target:
        bot.reply_to(message, f"❌ کاربر «{label}» پیدا نشد!")
        return
    
    # تغییر وضعیت
    active = message.text.startswith('/enable')
    if toggle_link(target['uuid'], active):
        status = "فعال" if active else "غیرفعال"
        bot.reply_to(message, f"✅ کاربر «{label}» {status} شد!")
    else:
        bot.reply_to(message, "❌ خطا در تغییر وضعیت!")

@bot.message_handler(commands=['reset'])
def reset_user(message):
    """بازنشانی مصرف کاربر"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "⛔ دسترسی غیرمجاز!")
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "❌ فرمت: `/reset [نام]`", parse_mode="Markdown")
        return
    
    label = parts[1]
    links = get_links()
    if not links:
        bot.reply_to(message, "❌ خطا در دریافت لیست!")
        return
    
    target = None
    for link in links:
        if link['label'].lower() == label.lower():
            target = link
            break
    
    if not target:
        bot.reply_to(message, f"❌ کاربر «{label}» پیدا نشد!")
        return
    
    if reset_usage(target['uuid']):
        bot.reply_to(message, f"✅ مصرف کاربر «{label}» بازنشانی شد!")
    else:
        bot.reply_to(message, "❌ خطا در بازنشانی!")

@bot.message_handler(commands=['delete'])
def delete_user(message):
    """حذف کاربر"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "⛔ دسترسی غیرمجاز!")
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "❌ فرمت: `/delete [نام]`", parse_mode="Markdown")
        return
    
    label = parts[1]
    links = get_links()
    if not links:
        bot.reply_to(message, "❌ خطا در دریافت لیست!")
        return
    
    target = None
    for link in links:
        if link['label'].lower() == label.lower():
            target = link
            break
    
    if not target:
        bot.reply_to(message, f"❌ کاربر «{label}» پیدا نشد!")
        return
    
    if delete_link(target['uuid']):
        cursor.execute("UPDATE subscriptions SET status = 'deleted' WHERE inbound_uuid = ?", (target['uuid'],))
        db.commit()
        bot.reply_to(message, f"✅ کاربر «{label}» حذف شد!")
    else:
        bot.reply_to(message, "❌ خطا در حذف!")

@bot.message_handler(commands=['addaddr'])
def add_addr(message):
    """افزودن آی‌پی تمیز"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "⛔ دسترسی غیرمجاز!")
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "❌ فرمت: `/addaddr [آی‌پی_یا_دامنه]`", parse_mode="Markdown")
        return
    
    addr = parts[1]
    cookies = login_panel()
    if not cookies:
        bot.reply_to(message, "❌ خطا در اتصال به پنل!")
        return
    
    url = f"{PANEL_URL}/api/addresses"
    res = session.post(url, json={"address": addr}, cookies=cookies)
    
    if res.status_code == 200:
        bot.reply_to(message, f"✅ آی‌پی/دامنه `{addr}` با موفقیت اضافه شد!", parse_mode="Markdown")
    else:
        bot.reply_to(message, f"❌ خطا در افزودن `{addr}`!", parse_mode="Markdown")

@bot.message_handler(commands=['sub'])
def get_sub(message):
    """دریافت لینک اشتراک"""
    parts = message.text.split()
    if len(parts) < 2:
        bot.reply_to(message, "❌ فرمت: `/sub [نام]`", parse_mode="Markdown")
        return
    
    label = parts[1]
    links = get_links()
    if not links:
        bot.reply_to(message, "❌ خطا در دریافت لیست!")
        return
    
    target = None
    for link in links:
        if link['label'].lower() == label.lower():
            target = link
            break
    
    if not target:
        bot.reply_to(message, f"❌ کاربر «{label}» پیدا نشد!")
        return
    
    sub_url = f"https://{PANEL_URL.replace('http://', '').replace('https://', '').split(':')[0]}/sub/{target['uuid']}"
    bot.reply_to(message, f"🔗 لینک اشتراک `{label}`:\n`{sub_url}`", parse_mode="Markdown")

# ==========================================
# 🚀 اجرای ربات
# ==========================================

if __name__ == "__main__":
    print(f"""
🔥 **ربات {PANEL_NAME} روشن شد!**
👑 ادمین: {ADMIN_ID}
📡 در حال پینگ کردن...
""")
    
    while True:
        try:
            bot.infinity_polling(timeout=60)
        except Exception as e:
            print(f"❌ خطا: {e}")
            time.sleep(5)
