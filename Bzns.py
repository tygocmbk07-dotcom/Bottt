import logging
import asyncio
import random
import re
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# Асосий созламалар
TOKEN = "8700227562:AAHFZ-xfJE4xmb37veUB_YrrUTdCQHx5kAs"
ADMINS = [6325997673] # Ўзингнинг ID ни ёзиб қўй
CARD_NUMBER = "8600 0000 0000 0000" # Ўз картангни ёз

# Маълумотлар базаси (Оддий вариант)
db = {
    "users": set(),
    "waiting": {},
    "langs": {},
    "history": {},
    "balances": {},
    "usernames": {},
    "stats_data": {"orders_count": 0, "total_earned": 0},
    "settings": {"rate": 1.0}
}

# Таржималар ва Анимацияли эможилар
# Анимацияли эможилар учун <tg-emoji emoji-id='...'> теги ишлатилади
T = {
    "uz": {
        "ok_msg": "<tg-emoji emoji-id='5447644880824633543'>✅</tg-emoji> Тўловингиз тасдиқланди!",
        "no_msg": "<tg-emoji emoji-id='5465296011407048214'>❌</tg-emoji> Тўлов рад этилди.",
        "wait": "<tg-emoji emoji-id='5451963283375808753'>⏳</tg-emoji> Тўлов текширилмоқда...",
        "pay_final": "📦 <b>{type}:</b> {item}\n💳 <b>Карта:</b> <code>{c}</code>\n💰 <b>Нархи:</b> {pr} UZS\n👤 <b>Кимга:</b> {un}\n🆔 <b>ID:</b> {oid}\n\n<tg-emoji emoji-id='5431475730335070222'>📸</tg-emoji> Тўлов қилгач, чекингизни расм кўринишида юборинг!",
        "back": "⬅️ Орқага",
        "user_err": "❌ Username ёки ID хато!"
    }
}

def save_db(data): pass # Серверда ишлаши учун базани сақлаш кодини қўшиш мумкин

def update_user_data(user):
    db["users"].add(str(user.id))
    db["usernames"][str(user.id)] = user.username

async def check_sub(uid, context): return True # Каналга аъзоликни текшириш (ихтиёрий)

def get_price(item):
    # Нархларни ҳисоблаш логикаси
    return 10000 # Мисол учун

STARS = ["50", "100", "250"]
PREMS = ["1", "3", "12"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    update_user_data(update.effective_user)
    await update.message.reply_text("👋 <b>Хуш келибсиз!</b>\nБот орқали Stars ва Premium олишингиз мумкин.", parse_mode="HTML")

async def cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    uid = str(q.from_user.id)
    d = q.data
    back_btn = InlineKeyboardButton("⬅️ Орқага", callback_data="admin_main")

    if d == "adm_st" and int(uid) in ADMINS:
        total_u = len(db['users'])
        total_ord = db["stats_data"]["orders_count"]
        total_cash = db["stats_data"]["total_earned"]
        stat_text = (f"📊 <b>Статистика</b>\n"
                     f"<tg-emoji emoji-id='5332574335801793742'>👤</tg-emoji> Фойдаланувчилар: {total_u}\n"
                     f"<tg-emoji emoji-id='5424757425121464362'>📦</tg-emoji> Буюртмалар: {total_ord}\n"
                     f"<tg-emoji emoji-id='5406716035787595733'>💰</tg-emoji> Айланма: {total_cash:,} UZS")
        await q.edit_message_text(stat_text, reply_markup=InlineKeyboardMarkup([[back_btn]]), parse_mode="HTML")

    elif d.startswith("ok_"):
        target = d.split("_")[1]
        # Бу ерда маълумотларни янгилаш кодингиз...
        try: await context.bot.send_message(target, T["uz"]["ok_msg"], parse_mode="HTML")
        except: pass
        await q.edit_message_caption("✅ ТАСДИҚЛАНДИ")

    elif d.startswith("no_"):
        target = d.split("_")[1]
        try: await context.bot.send_message(target, T["uz"]["no_msg"], parse_mode="HTML")
        except: pass
        await q.edit_message_caption("❌ РАД ЭТИЛДИ")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = str(update.effective_user.id)
    if uid in db["waiting"] and db["waiting"][uid].startswith("pay_"):
        state = db["waiting"][uid]
        info = state.replace("pay_", "").split("_")
        item, target = info[0], info[1]
        
        for a in ADMINS:
            kb = [[InlineKeyboardButton("✅ OK", callback_data=f"ok_{uid}"), 
                   InlineKeyboardButton("❌ NO", callback_data=f"no_{uid}")]]
            caption = f"📩 <b>Янги Чек!</b>\n👤 ID: <code>{uid}</code>\n📦 {item}\n🌀 {target}"
            await context.bot.send_photo(a, update.message.photo[-1].file_id, caption=caption, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        
        progress_msg = await update.message.reply_text(T["uz"]["wait"] + "\n\n<code>[□□□□□□□□□□] 0%</code>", parse_mode="HTML")
        
        async def run_progress_and_success(chat_id, order_item, username, msg_to_edit):
            bars = ["□"*10, "■□□□□□□□□□", "■■□□□□□□□□", "■■■□□□□□□□", "■■■■□□□□□□", "■■■■■□□□□□", "■■■■■■□□□□", "■■■■■■■□□□", "■■■■■■■■□□", "■■■■■■■■■□", "■■■■■■■■■■"]
            for i in range(1, 11):
                await asyncio.sleep(0.4)
                try: await context.bot.edit_message_text(chat_id=chat_id, message_id=msg_to_edit.message_id, text=T["uz"]["wait"] + f"\n\n<code>[{bars[i]}] {i*10}%</code>", parse_mode="HTML")
                except: pass
            
            await asyncio.sleep(0.5)
            msg_text = f"✅ <b>Буюртма қабул қилинди!</b>\nТез орада админлар томонидан кўриб чиқилади."
            await context.bot.send_message(chat_id=chat_id, text=msg_text, parse_mode="HTML")
            
        asyncio.create_task(run_progress_and_success(uid, item, target, progress_msg))

# Қолган handle_text ва бошқа функциялар...

if __name__ == '__main__':
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    # Қолган handlerларни ҳам шу ерга қўшинг...
    app.run_polling()
