import telebot
from telebot import types
import random
import datetime
import threading
import time
import json
import os
import requests

from telebot.types import BotCommand
from translations_data import translations
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telebot.types import ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton

from deep_translator import GoogleTranslator
from news_viewer import NewsViewer
from position_calculator import PositionSizeCalculator
from position_calculator import PositionSizeCalculator
from capital_manager import PositionCapitalManager
from risk_reward_tool import RiskRewardTool
from days_to_target_tool import DaysToTargetTool

TOKEN = "7728811663:AAEfDlH7DiQd5MPJoan9jiZcLjwgnna3LTo"
ADMIN_CHAT_ID = 6547883364
API_KEY = "089wRXsDWUqMEP0jXUTUysIFMCtwHkak43WmMDZS"  # ← حط مفتاحك هنا

bot = telebot.TeleBot(TOKEN)

bot.set_my_commands([
    BotCommand("start", "ابدأ"),
])

user_data = {}
temp_signal = {}
user_states = {}
admin_state = {}
admin_temp = {}

# استرجاع البيانات من الملف عند بداية تشغيل البوت
def load_data():
    global user_data
    if os.path.exists("user_data.json"):
        with open("user_data.json", "r") as f:
            data = json.load(f)
            # نعيد تحويل التواريخ النصية إلى datetime
            for uid, info in data.items():
                if info.get("active_package") and info["active_package"].get("start_date"):
                    info["active_package"]["start_date"] = datetime.datetime.fromisoformat(info["active_package"]["start_date"])
                    info["active_package"]["last_profit_date"] = datetime.datetime.fromisoformat(info["active_package"]["last_profit_date"])
            user_data = {int(k): v for k, v in data.items()}

# حفظ البيانات في ملف
def save_data():
    with open("user_data.json", "w") as f:
        json.dump(user_data, f, default=str)

# دوال عامة للتحميل والحفظ لأي ملف JSON
def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r") as f:
            return json.load(f)
    return {}

def save_json(filename, data):
    with open(filename, "w") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_signals():
    global live_signals
    try:
        with open("live_signals.json", "r", encoding="utf-8") as f:
            live_signals = json.load(f)
    except FileNotFoundError:
        live_signals = []
    except Exception as e:
        print(f"❌ فشل في تحميل التوصيات: {e}")
        live_signals = []

load_signals()

def save_signals():
    with open("live_signals.json", "w", encoding="utf-8") as f:
        json.dump(live_signals, f, ensure_ascii=False, indent=2)

def tg_int(x):
    """حوّل أي قيمة رقمية/نصية لint بشكل آمن."""
    return int(str(x).strip())

def chunk_text(text, size=4096):
    for i in range(0, len(text), size):
        yield text[i:i+size]

def send_safe(chat_id, text):
    """يرسل مع تجزئة لو الرسالة أطول من 4096، ويعيد (True/False, error)."""
    try:
        cid = tg_int(chat_id)
        if len(text) <= 4096:
            bot.send_message(cid, text)
        else:
            for part in chunk_text(text):
                bot.send_message(cid, part)
                time.sleep(0.05)
        return True, None
    except Exception as e:
        return False, e

def send_welcome(user_id, first_name):
    lang = user_data[user_id].get("language", "ar")

    captions = {
        "ar": f"👑 *أهلاً {first_name} في Capital Vision*\n\n💼 استثمر بذكاء، واربح بعقلية النخبة.\n\n👇 اختر من القائمة للبدء:",
        "en": f"👑 *Welcome {first_name} to Capital Vision*\n\n💼 Invest smart, earn like the elite.\n\n👇 Select to begin:",
        "ru": f"👑 *Добро пожаловать, {first_name}, в Capital Vision*\n\n💼 Инвестируйте умно – зарабатывайте как элита.\n\n👇 Выберите из меню:"
    }

    # ارسال صورة الترحيب (ضع الصورة داخل مجلد البوت بإسم welcome.jpg أو اكتب رابط مباشر)
    photo_path = "welcome.jpg"  # أو رابط مباشر إذا تحب

    bot.send_photo(user_id, open(photo_path, "rb"), caption=captions[lang], parse_mode="Markdown")

    # اظهار القائمة
    send_main_menu(user_id)


def send_main_menu(user_id):
    lang = user_data.get(user_id, {}).get("language", "ar")
    
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(t("trading_btn", lang), t("trading_assistant_btn", lang)) 
    markup.add(t("analysis_center_btn", lang), t("analyst_mode_btn", lang))
    markup.add(t("change_lang_btn", lang), t("support_btn", lang))
    markup.add(t("referral_btn", lang))

    bot.send_message(user_id, t("main_menu_text", lang), reply_markup=markup)

load_data()
save_data()

def translate_text(text, target="ar"):
    try:
        return GoogleTranslator(source="auto", target=target).translate(text)
    except:
        return text  # لو حصل خطأ، رجّع النص الأصلي

def get_user_lang(chat_id):
    """يرجع لغة المستخدم بأمان سواء كان مفتاحه str أو int"""
    uid_str = str(chat_id)
    return (
        user_data.get(uid_str, {}) or user_data.get(chat_id, {})
    ).get("language", "ar")

def get_user_doc(user_id):
    """يرجع مرجع دكشنري المستخدم بأمان للتعديل والحفظ"""
    uid_str = str(user_id)
    if uid_str in user_data:
        return user_data[uid_str], uid_str
    if user_id in user_data:
        return user_data[user_id], user_id
    # لو مستخدم جديد
    user_data[uid_str] = {"language": "ar", "balance": 0.0, "profits": 0.0}
    return user_data[uid_str], uid_str

# 📌 دالة مساعدة لإرسال رسالة مع زر /start
def send_with_cancel(user_id, text, markup=None):
    cancel_btn = types.KeyboardButton("/start")
    if markup:
        markup.add(cancel_btn)
    else:
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add(cancel_btn)
    bot.send_message(user_id, text, reply_markup=markup)

def t(key, lang):
    return translations.get(key, {}).get(lang, translations.get(key, {}).get("ar", key))

news = NewsViewer(bot, user_data, t)
psc = PositionSizeCalculator(bot, user_data, t)
pcm = PositionCapitalManager(bot, user_data, t)
rr_tool = RiskRewardTool(bot, user_data, t)
days_to_target_tool = DaysToTargetTool(bot, user_data, t)

@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.chat.id
    args = message.text.split()
    referrer_id = int(args[1]) if len(args) > 1 and args[1].isdigit() else None

    # إنشاء بيانات المستخدم لو مش موجود
    if user_id not in user_data:
        user_data[user_id] = {
            'balance': 0,
            'active_package': None,
            'profits': 0,
            'referrals': 0,
            'ref_code': f"ref{user_id}",
            'ref_by': referrer_id,
            'ref_bonus_claimed': False,
            'currency': 'USD',
            'language': None
        }
        save_data()

    # التحقق من اللغة
    lang = user_data[user_id].get("language")
    if not lang:
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("🇸🇦 العربية", callback_data="lang_ar"),
            types.InlineKeyboardButton("🇺🇸 English", callback_data="lang_en"),
            types.InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru")
        )
        bot.send_message(user_id, "🌐 Please choose your language / الرجاء اختيار اللغة:", reply_markup=markup)
        return  # إيقاف الكود هنا لحين اختيار اللغة

    # لو اللغة موجودة بالفعل، نرسل الترحيب
    send_welcome(user_id, message.from_user.first_name)
    
@bot.callback_query_handler(func=lambda call: call.data.startswith("lang_"))
def set_language(call):
    user_id = call.message.chat.id
    lang = call.data.split("_")[1]

    if user_id in user_data:
        user_data[user_id]["language"] = lang
        save_data()
        
        # إرسال رسالة الترحيب بناءً على اللغة المختارة
        send_welcome(user_id, call.from_user.first_name)

    bot.answer_callback_query(call.id)

@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.chat.id != ADMIN_CHAT_ID:
        return

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📊 قائمة المستخدمين", callback_data="admin_users"),
        types.InlineKeyboardButton("➕ إضافة رصيد", callback_data="admin_add_balance"),
        types.InlineKeyboardButton("➖ خصم رصيد", callback_data="admin_deduct_balance"),
        types.InlineKeyboardButton("📤 إرسال رسالة للعميل", callback_data="admin_send_user"),
        types.InlineKeyboardButton("📢 إرسال رسالة للجميع", callback_data="admin_broadcast"),
    )
    markup.add(types.InlineKeyboardButton("➕ إضافة توصية", callback_data="admin_add_live_signal"),
        types.InlineKeyboardButton("🗑️ حذف توصية", callback_data="admin_delete_signal")
    )
    
    bot.send_message(ADMIN_CHAT_ID, "⚙️ لوحة تحكم الإدارة:", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "admin_add_live_signal")
def start_add_signal(call):
    admin_state[call.message.chat.id] = "awaiting_pair"
    temp_signal[call.message.chat.id] = {}
    bot.send_message(call.message.chat.id, "📌 أرسل اسم الزوج (مثل: XAU/USD):")

@bot.message_handler(func=lambda m: m.chat.id in admin_state and admin_state[m.chat.id].startswith("awaiting_"))
def handle_signal_steps(message):
    user_id = message.chat.id
    step = admin_state[user_id]
    text = message.text.strip()
    
    temp = temp_signal.get(user_id, {})

    if step == "awaiting_pair":
        temp["pair"] = text
        admin_state[user_id] = "awaiting_type"
        bot.send_message(user_id, "✍️ نوع الصفقة (شراء/بيع):")
    
    elif step == "awaiting_type":
        temp["type"] = text
        admin_state[user_id] = "awaiting_entry"
        bot.send_message(user_id, "💵 سعر الدخول:")
    
    elif step == "awaiting_entry":
        temp["entry"] = text
        admin_state[user_id] = "awaiting_target"
        bot.send_message(user_id, "🎯 الهدف:")
    
    elif step == "awaiting_target":
        temp["target"] = text
        admin_state[user_id] = "awaiting_stop"
        bot.send_message(user_id, "🛡️ وقف الخسارة:")
    
    elif step == "awaiting_stop":
        temp["stoploss"] = text
        admin_state[user_id] = "awaiting_status"
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("⏳ قيد التنفيذ", callback_data="signal_status_active"),
            types.InlineKeyboardButton("✅ منتهية", callback_data="signal_status_closed")
        )
        bot.send_message(user_id, "⏱️ اختر الحالة:", reply_markup=markup)

    temp_signal[user_id] = temp

@bot.callback_query_handler(func=lambda call: call.data.startswith("signal_status_"))
def finish_add_signal(call):
    user_id = call.message.chat.id
    status = "قيد التنفيذ" if call.data.endswith("active") else "منتهية"

    temp = temp_signal.get(user_id)
    if not temp:
        bot.send_message(user_id, "❌ خطأ في البيانات.")
        return

    temp["status"] = status
    temp["date"] = datetime.datetime.now().strftime("%Y-%m-%d")

    # توليد ID جديد
    new_id = max([s["id"] for s in live_signals], default=0) + 1
    temp["id"] = new_id

    # إضافة للتوصيات الحية
    live_signals.append(temp)
    save_signals()

    bot.send_message(user_id, f"✅ تم حفظ التوصية #{new_id} بنجاح.")
    
    # حذف الحالة المؤقتة
    admin_state.pop(user_id, None)
    temp_signal.pop(user_id, None)

    # إرسال إشعار للمستخدمين اللي فعلوا التنبيه
    for uid, data in user_data.items():
        if data.get("alerts_enabled"):
            msg = f"""🔔 توصية جديدة متاحة الآن!

📊 {temp['pair']} - {temp['type']}
💵 دخول: {temp['entry']}
🎯 هدف: {temp['target']}
🛡️ وقف خسارة: {temp['stoploss']}

📍 الحالة: {temp['status']}
📆 التاريخ: {temp['date']}

📌 اضغط على "صفقات جارية" لمشاهدتها.
"""
            try:
                bot.send_message(uid, msg)
            except:
                continue

@bot.callback_query_handler(func=lambda call: call.data == "admin_delete_signal")
def admin_delete_signal_callback(call):
    user_id = call.message.chat.id

    if not live_signals:
        bot.send_message(user_id, "❌ لا توجد توصيات لحذفها.")
        return

    markup = types.InlineKeyboardMarkup()
    for signal in live_signals:
            btn_text = f"{signal['id']} - {signal['pair']}"
            markup.add(types.InlineKeyboardButton(btn_text, callback_data=f"delete_signal_{signal['id']}"))

    bot.send_message(user_id, "🗑️ اختر التوصية التي تريد حذفها:", reply_markup=markup)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_signal_"))
def confirm_delete_signal(call):
    user_id = call.message.chat.id

    try:
        signal_id = int(call.data.split("_")[-1])
        signal_to_delete = next((s for s in live_signals if s["id"] == signal_id), None)

        if not signal_to_delete:
            bot.answer_callback_query(call.id, text="❌ لم يتم العثور على التوصية.")
            return

        live_signals.remove(signal_to_delete)
        save_signals()  # تأكد إن عندك الدالة دي شغالة

        bot.edit_message_text(
            f"✅ تم حذف التوصية رقم #{signal_id} بنجاح.",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id
        )

    except Exception as e:
        print(f"❌ خطأ أثناء حذف التوصية: {e}")
        bot.answer_callback_query(call.id, text="❌ حدث خطأ أثناء الحذف.")


@bot.message_handler(func=lambda message: message.text in [
    t("referral_btn", "ar"), t("referral_btn", "en"), t("referral_btn", "ru")
])
def referral(message):
    user_id = message.chat.id
    user = user_data.get(user_id)
    lang = user.get("language", "ar")
    link = f"https://t.me/{bot.get_me().username}?start={user_id}"
    bot.send_message(user_id, t("send_referral_link", lang).format(link=link))

@bot.message_handler(func=lambda message: message.text in [
    t("analysis_center_btn", "ar"), t("analysis_center_btn", "en"), t("analysis_center_btn", "ru"),
    t("analyst_mode_btn", "ar"), t("analyst_mode_btn", "en"), t("analyst_mode_btn", "ru")
])
def handle_maintenance_buttons(message):
    lang = user_data.get(user_id, {}).get("language", "ar")
    bot.reply_to(message, t("under_maintenance", lang))

@bot.message_handler(func=lambda message: message.text in [
    t("trading_assistant_btn", "ar"), t("trading_assistant_btn", "en"), t("trading_assistant_btn", "ru")
])
def open_trading_assistant(message):
    user_id = message.chat.id
    lang = user_data.get(user_id, {}).get("language", "ar")

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)

    # الصف الأول
    markup.add("📐 " + t("tool_position_size", lang), "📏 " + t("tool_risk_reward", lang))
    # الصف الثالث
    markup.add("📅 " + t("tool_days_to_target", lang))
    # الصف الرابع
    markup.add("🛡️ " + t("tool_capital_management", lang))
    # الصف الخامس
    markup.add("🕒 " + t("tool_market_hours", lang), "🌐 " + t("tool_market_news", lang))
    # زر الرجوع
    markup.add(t("back_to_main_menu", lang))

    bot.send_message(user_id, t("choose_trading_tool", lang), reply_markup=markup)

@bot.message_handler(func=lambda message: message.text in [
    "📅 " + t("tool_days_to_target", "ar"),
    "📅 " + t("tool_days_to_target", "en"),
    "📅 " + t("tool_days_to_target", "ru"),
])
def handle_days_to_target(message):
    days_to_target_tool.open_form(message)

@bot.message_handler(func=lambda message: message.chat.id in days_to_target_tool.form_state)
def handle_days_to_target_input(message):
    days_to_target_tool.process_input(message)

@bot.message_handler(func=lambda m: m.text in [
    "📏 " + t("tool_risk_reward", "ar"),
    "📏 " + t("tool_risk_reward", "en"),
    "📏 " + t("tool_risk_reward", "ru"),
])
def open_risk_reward_tool(message):
    rr_tool.open_form(message)

@bot.message_handler(func=lambda m: m.chat.id in getattr(rr_tool, "form_state", {}))
def handle_risk_reward_inputs(message):
    rr_tool.process_input(message)

@bot.callback_query_handler(func=lambda c: c.data == "tool_risk_reward")
def open_risk_reward_from_callback(call):
    rr_tool.open_form(call.message)
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda m: m.text and "🛡️" in m.text)
def open_capital_mng(message):
    pcm.open_menu(message)

@bot.callback_query_handler(func=lambda c: c.data.startswith(("cm_",)))
def handle_cm_callbacks(call):
    data = call.data

    if data == "cm_conservative":
        pcm.choose_plan(call, "conservative")
    elif data == "cm_balanced":
        pcm.choose_plan(call, "balanced")
    elif data == "cm_aggressive":
        pcm.choose_plan(call, "aggressive")
    elif data == "cm_info":
        pcm.send_info(call)

@bot.message_handler(func=lambda m: m.text and "🕒" in m.text)
def market_hours(message):
    user_id = message.chat.id
    lang = user_data.get(user_id, {}).get("language", "ar")

    if lang == "ar":
        hours_text = (
            "⏰ *أوقات عمل الأسواق:*\n\n"
            "🇺🇸 السوق الأمريكي (NYSE & NASDAQ):\n"
            "🕒 يفتح: 4:30 م بتوقيت مصر\n"
            "🕘 يغلق: 11:00 م بتوقيت مصر\n\n"
            "🇪🇬 البورصة المصرية (EGX):\n"
            "🕒 يفتح: 10:00 ص\n"
            "🕘 يغلق: 2:30 م\n\n"
            "🌍 أسواق الفوركس (24 ساعة):\n"
            "🔹 سيدني: 12:00 ص - 9:00 ص\n"
            "🔹 طوكيو: 2:00 ص - 11:00 ص\n"
            "🔹 لندن: 10:00 ص - 7:00 م\n"
            "🔹 نيويورك: 3:00 م - 12:00 ص\n\n"
            "⚡️ مواعيد قد تتغير في العطلات الرسمية."
        )
    elif lang == "en":
        hours_text = (
            "⏰ *Market Hours:*\n\n"
            "🇺🇸 US Market (NYSE & NASDAQ):\n"
            "🕒 Opens: 4:30 PM Cairo Time\n"
            "🕘 Closes: 11:00 PM Cairo Time\n\n"
            "🇪🇬 Egyptian Exchange (EGX):\n"
            "🕒 Opens: 10:00 AM\n"
            "🕘 Closes: 2:30 PM\n\n"
            "🌍 Forex Markets (24 Hours):\n"
            "🔹 Sydney: 12:00 AM - 9:00 AM\n"
            "🔹 Tokyo: 2:00 AM - 11:00 AM\n"
            "🔹 London: 10:00 AM - 7:00 PM\n"
            "🔹 New York: 3:00 PM - 12:00 AM\n\n"
            "⚡️ Hours may vary on official holidays."
        )
    elif lang == "ru":
        hours_text = (
            "⏰ *Время работы рынков:*\n\n"
            "🇺🇸 Американский рынок (NYSE & NASDAQ):\n"
            "🕒 Открывается: 16:30 по Каирскому времени\n"
            "🕘 Закрывается: 23:00 по Каирскому времени\n\n"
            "🇪🇬 Египетская биржа (EGX):\n"
            "🕒 Открывается: 10:00\n"
            "🕘 Закрывается: 14:30\n\n"
            "🌍 Валютный рынок (24 часа):\n"
            "🔹 Сидней: 00:00 - 09:00\n"
            "🔹 Токио: 02:00 - 11:00\n"
            "🔹 Лондон: 10:00 - 19:00\n"
            "🔹 Нью-Йорк: 15:00 - 00:00\n\n"
            "⚡️ В праздничные дни время работы может меняться."
        )
    else:
        hours_text = "⚠️ Language not supported yet."

    bot.send_message(user_id, hours_text, parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text and "🌐" in m.text)
def open_news(message):
    news.open_menu(message)

@bot.callback_query_handler(func=lambda c: c.data.startswith(("news_", "next", "prev", "tr_", "back_trading_menu")))
def news_callbacks(call):
    data = call.data
    if data.startswith("news_"):
        code = data.split("_")[1]
        news.handle_region(call, code)
    elif data == "back_trading_menu":
        open_trading_assistant(call.message)
        bot.answer_callback_query(call.id)
    else:
        news.handle_callback(call)

@bot.message_handler(func=lambda m: m.text and t("tool_position_size", user_data.get(m.chat.id,{}).get("language","ar")) in m.text)
def open_tool_ps(message):
    psc.open_market_menu(message)

@bot.callback_query_handler(func=lambda c: c.data.startswith(("ps_",)))
def handle_ps_callbacks(call):
    data = call.data
    if data.startswith("ps_") and data != "ps_calc":
        market = data.replace("ps_","")
        psc.start_form(call, market)
    elif data == "ps_calc":
        psc.calculate(call)

@bot.message_handler(func=lambda message: message.text in [
    t("support_btn", "ar"), t("support_btn", "en"), t("support_btn", "ru")
])
def support(message):
    user = user_data.get(message.chat.id)
    lang = user.get("language", "ar") if user else "ar"
    bot.send_message(message.chat.id, t("support_text", lang))

@bot.message_handler(func=lambda message: message.text in [
    t("change_lang_btn", "ar"), t("change_lang_btn", "en"), t("change_lang_btn", "ru")
])
def show_language_options(message):
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("🇸🇦 العربية", callback_data="lang_ar"),
        types.InlineKeyboardButton("🇺🇸 English", callback_data="lang_en"),
        types.InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru")
    )
    user = user_data.get(message.chat.id)
    lang = user.get("language", "ar") if user else "ar"
    bot.send_message(message.chat.id, t("choose_language", lang), reply_markup=markup)

@bot.message_handler(func=lambda message: message.text in [
    "📊 قسم التداول", "📊 Trading Section", "📊 Раздел трейдинга"
])
def trading_section(message):
    user_id = message.chat.id
    lang = user_data.get(user_id, {}).get("language", "ar")

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(
        t("trading_active_signals_btn", lang),
    )
    markup.add(
        t("trading_stats_btn", lang),
        t("trading_channel_btn", lang)
    )
    markup.add(
        t("trading_contact_btn", lang),
        t("trading_help_btn", lang)  # ← زر الشرح الجديد
    )
    markup.add(t("back_to_main_menu", lang))

    bot.send_message(user_id, t("trading_section_welcome", lang), reply_markup=markup)

@bot.message_handler(func=lambda message: message.text in ["🔙 رجوع للقائمة الرئيسية", "🔙 Back to Main Menu", "🔙 Назад в главное меню"])
def back_to_main_menu(message):
    user_id = message.chat.id
    send_main_menu(user_id)

@bot.message_handler(func=lambda message: message.text in [
    "🟢 صفقات جارية", "🟢 Active Trades", "🟢 Активные сделки"
])
def show_live_signals(message):
    user_id = message.chat.id
    lang = user_data.get(user_id, {}).get("language", "ar")

    if not live_signals:
        bot.send_message(user_id, t("no_active_signals", lang))
        return

    markup = types.InlineKeyboardMarkup()
    for signal in live_signals:
        label = f"{signal['pair']} ({signal['type']})"
        markup.add(types.InlineKeyboardButton(label, callback_data=f"signal_{signal['id']}"))

    bot.send_message(user_id, t("choose_live_signal", lang), reply_markup=markup)

@bot.message_handler(func=lambda message: message.text in [
    "📢 قناة التوصيات", "📢 Signals Channel", "📢 Канал сигналов"
])
def trading_channel(message):
    bot.send_message(message.chat.id, "تابعنا على قناة التوصيات: https://t.me/Capital_Vision_PRO_Forex")

@bot.message_handler(func=lambda message: message.text in [
    "📨 مراسلة المنسق", "📨 Contact Support", "📨 Связаться с поддержкой"
])
def trading_contact(message):
    bot.send_message(message.chat.id, "للتواصل معنا مباشرة: https://t.me/Ahmed_afifi_trader")

@bot.message_handler(func=lambda message: message.text in ["❓ شرح قسم التداول", "❓ Trading Guide", "❓ О разделе трейдинга"])
def trading_help(message):
    user_id = message.chat.id
    lang = user_data.get(user_id, {}).get("language", "ar")

    help_text = {
        "ar": (
            "📘 *شرح قسم التداول:*\n\n"
            "🔹 *التوصيات الجارية*: هنا بتلاقي الفرص المفتوحة مع نقاط الدخول والخروج.\n"
            "🔹 *إدارة رأس المال*: إزاي تحدد حجم الصفقة المناسب لرصيدك.\n"
            "🔹 *معدل المخاطرة*: ننصحك متخاطرش بأكتر من 20% من رأس المال في الصفقة.\n"
            "🔹 *توضيح الإشارات*: كل توصية بيكون معاها *هدف* و *وقف خسارة*.\n\n"
            "⚡️ هدفنا نوفرلك قرارات تداول أوضح وأسهل."
        ),
        "en": (
            "📘 *Trading Section Guide:*\n\n"
            "🔹 *Active Signals*: Shows open opportunities with entry/exit points.\n"
            "🔹 *Capital Management*: How to calculate the right lot size.\n"
            "🔹 *Risk Ratio*: Never risk more than 20% per trade.\n"
            "🔹 *Signal Explanation*: Each signal includes *Take Profit* and *Stop Loss*.\n\n"
            "⚡️ Our goal is to make trading decisions clearer and easier."
        ),
        "ru": (
            "📘 *Раздел торговли:*\n\n"
            "🔹 *Активные сигналы*: Открытые возможности с точками входа/выхода.\n"
            "🔹 *Управление капиталом*: Как рассчитать правильный размер сделки.\n"
            "🔹 *Риск*: Не рискуйте более 20% капитала на сделку.\n"
            "🔹 *Сигналы*: Каждый сигнал содержит *Take Profit* и *Stop Loss*.\n\n"
            "⚡️ Наша цель — сделать торговлю проще и понятнее."
        )
    }

    bot.send_message(user_id, help_text[lang], parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data.startswith("signal_"))
def show_signal_detail(call):
    user_id = call.message.chat.id
    signal_id = int(call.data.split("_")[1])
    lang = user_data.get(user_id, {}).get("language", "ar")

    signal = next((s for s in live_signals if s["id"] == signal_id), None)
    if not signal:
        bot.send_message(user_id, t("signal_not_found", lang))
        return

    text = f"""📊 *توصية مباشرة (ID: #{signal['id']})*

🔹 *الزوج:* {signal['pair']}
🔹 *النوع:* {signal['type']}
🔹 *الدخول:* {signal['entry']}
🎯 *الهدف:* {signal['target']}
🛡️ *وقف الخسارة:* {signal['stoploss']}

📅 *التاريخ:* {signal['date']}
⏱️ *الحالة:* {signal['status']}"""

    bot.send_message(user_id, text, parse_mode="Markdown")
    bot.answer_callback_query(call.id)

@bot.message_handler(func=lambda message: message.text not in [
    *[t(key, lang) for key in [
        "packages_btn", "deposit_btn", "withdraw_btn", "balance_btn", 
        "package_status_btn", "referral_btn", "support_btn", 
        "trial_btn", "change_currency_btn", "change_lang_btn"
    ] for lang in ["ar", "en", "ru"]]
])
def debug_all_messages(message):
    user = user_data.get(message.chat.id)
    lang = user.get("language", "ar") if user else "ar"
    bot.send_message(message.chat.id, t("unknown_message", lang))

bot.polling(none_stop=True)
