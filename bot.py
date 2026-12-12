# -*- coding: utf-8 -*-
import asyncio
import json
import os
import random
import string
import time
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest

# ================ CONFIG ================
BOT_TOKEN = "9157705448:AAEqLiUWd4dk97PlUg7G4UwEliA9dDguwIs"
ADMIN_ID = 8752830051

CHANNELS = [
    {"name": "CHANNEL 1", "username": "@dev_xyz1", "url": "https://t.me/dev_xyz1"},
    {"name": "CHANNEL 2", "username": "@sabbirxyz20", "url": "https://t.me/sabbirxyz20"},
    {"name": "CHANNEL 3", "username": "@sell_root", "url": "https://t.me/sell_root"},
]

BUY_CREDIT_URL = "https://t.me/SABBIR_XYZ10"
REF_BONUS = 1
LAUNCH_COST = 4

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, "tg_users.json")
COUPONS_FILE = os.path.join(BASE_DIR, "tg_coupons.json")

# app.py ইন্টিগ্রেশন (রিয়েল বট লঞ্চের জন্য)
try:
    import app as jxe_app
    APP_OK = True
    print("[SUCCESS] app.py connected!")
except Exception as e:
    APP_OK = False
    print(f"[WARNING] app.py not found: {e}")

# ================ STORAGE ================
def load_json(path, default=None):
    if default is None: default = {}
    if not os.path.exists(path): return default
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except: return default

def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Save error: {e}")

def get_user(uid):
    return load_json(USERS_FILE).get(str(uid), {})

def save_user(uid, data):
    users = load_json(USERS_FILE)
    users[str(uid)] = data
    save_json(USERS_FILE, users)

def upsert_user(uid, username, name, ref_by=None):
    users = load_json(USERS_FILE)
    k = str(uid)
    if k not in users:
        users[k] = {
            "uid": uid, "username": username or "", "name": name or "User", 
            "credits": 0, "refs": [], "referred_by": ref_by, "groups": [], "verified": False
        }
        if ref_by and str(ref_by) in users and str(ref_by) != k:
            users[str(ref_by)]["credits"] = users[str(ref_by)].get("credits", 0) + REF_BONUS
            users[str(ref_by)].setdefault("refs", []).append(uid)
            save_json(USERS_FILE, users)
            return users[k], users[str(ref_by)]
    else:
        users[k]["username"] = username or users[k].get("username")
        users[k]["name"] = name or users[k].get("name")
    
    save_json(USERS_FILE, users)
    return users[k], None

def update_user(uid, **kwargs):
    u = get_user(uid)
    if u:
        u.update(kwargs)
        save_user(uid, u)

# ================ PREMIUM UI ================
def kb_verify():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✨ 𝐉𝐎𝐈𝐍 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 𝟏 ✨", url=CHANNELS[0]["url"])],
        [
            InlineKeyboardButton(text="📢 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 𝟐", url=CHANNELS[1]["url"]), 
            InlineKeyboardButton(text="📢 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 𝟑", url=CHANNELS[2]["url"])
        ],
        [InlineKeyboardButton(text="✅ 𝐕𝐄𝐑𝐈𝐅𝐘 𝐉𝐎𝐈𝐍", callback_data="do_verify")]
    ])

def kb_main(is_admin=False):
    kb = [
        [InlineKeyboardButton(text="🚀  𝐋𝐀𝐔𝐍𝐂𝐇  𝐁𝐎𝐓  🚀", callback_data="launch")],
        [
            InlineKeyboardButton(text="🔗 𝐑𝐄𝐅𝐄𝐑", callback_data="refer"), 
            InlineKeyboardButton(text="👤 𝐏𝐑𝐎𝐅𝐈𝐋𝐄", callback_data="profile")
        ],
        [InlineKeyboardButton(text="🤖  𝐌𝐘  𝐁𝐎𝐓  🤖", callback_data="my_bot")],
        [
            InlineKeyboardButton(text="🎟️ 𝐀𝐏𝐏𝐋𝐘 𝐂𝐎𝐔𝐏𝐎𝐍", callback_data="coupon"), 
            InlineKeyboardButton(text="💳 𝐁𝐔𝐘 𝐂𝐑𝐄𝐃𝐈𝐓", url=BUY_CREDIT_URL)
        ]
    ]
    if is_admin: 
        kb.append([InlineKeyboardButton(text="👑 𝐀𝐃𝐌𝐈𝐍 𝐏𝐀𝐍𝐄𝐋", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def kb_back(cb="back"):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data=cb)]])

def main_text(user):
    return (
        f"╔══════════════════════════╗\n"
        f"   🏆 <b>𝐒𝐀𝐁𝐁𝐈𝐑 𝐗𝐘𝐙 𝐆𝐋𝐎𝐑𝐘</b> 🏆\n"
        f"╚══════════════════════════╝\n\n"
        f"✨ ʜᴇʟʟᴏ, <b>{user.get('name', 'User')}</b>!\n"
        f"💎 ʏᴏᴜʀ ᴘʀᴇᴍɪᴜᴍ ᴀᴄᴄᴇꜱꜱ ɪꜱ ɢʀᴀɴᴛᴇᴅ.\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 💰 <b>Balance :</b> <code>{user.get('credits', 0)} Credits</code>\n"
        f"┃ 🔗 <b>Referrals :</b> <code>{len(user.get('refs', []))} Friends</code>\n"
        f"┃ 🤖 <b>Active Slots :</b> <code>{len(user.get('groups', []))}</code>\n"
        f"┗━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"🪙 <i>Earn 1 Coin per Referral!</i>\n"
        f"🎁 <i>Refer 4 friends to get 4 Bots FREE!</i>"
    )

# ================ STATES ================
class BotStates(StatesGroup):
    wait_guild = State()
    wait_coupon = State()
    wait_grant_amt = State()
    wait_cpn_code = State()
    wait_cpn_cred = State()

router = Router()

# ================ HANDLERS ================
@router.message(CommandStart())
async def cmd_start(msg: Message, cmd: CommandObject):
    ref = int(cmd.args[4:]) if cmd.args and cmd.args.startswith("ref_") else None
    user, referrer = upsert_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name, ref)
    
    if user.get("verified"): 
        await msg.answer(main_text(user), reply_markup=kb_main(msg.from_user.id == ADMIN_ID), parse_mode="HTML")
    else: 
        await msg.answer("🛡️ <b>𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃</b>\n\nJoin all channels below and click verify.", reply_markup=kb_verify(), parse_mode="HTML")

@router.callback_query(F.data == "do_verify")
async def cb_verify(call: CallbackQuery):
    missing = []
    for ch in CHANNELS:
        try:
            member = await call.bot.get_chat_member(ch["username"], call.from_user.id)
            if member.status in ["left", "kicked"]: missing.append(ch["name"])
        except: missing.append(ch["name"])
        
    if missing: return await call.answer(f"❌ Join missing: {', '.join(missing)}", show_alert=True)
    
    u = get_user(call.from_user.id)
    if not u.get("verified") and u.get("referred_by"):
        try: 
            await call.bot.send_message(u["referred_by"], "🎉 <b>𝐍𝐄𝐖 𝐑𝐄𝐅𝐄𝐑𝐑𝐀𝐋!</b>\n\nSomeone joined using your link. You earned <b>+1 Credit</b>.", parse_mode="HTML")
        except: pass
    
    update_user(call.from_user.id, verified=True)
    await call.message.edit_text(main_text(get_user(call.from_user.id)), reply_markup=kb_main(call.from_user.id == ADMIN_ID), parse_mode="HTML")
    await call.answer("✅ Verified!")

@router.callback_query(F.data == "back")
async def cb_back(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text(main_text(get_user(call.from_user.id)), reply_markup=kb_main(call.from_user.id == ADMIN_ID), parse_mode="HTML")

@router.callback_query(F.data == "profile")
async def cb_profile(call: CallbackQuery):
    u = get_user(call.from_user.id)
    text = (
        f"👤 <b>𝐘𝐎𝐔𝐑 𝐏𝐑𝐎𝐅𝐈𝐋𝐄</b>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 🆔 <b>ID:</b> <code>{u['uid']}</code>\n"
        f"┃ 📛 <b>Name:</b> {u.get('name')}\n"
        f"┃ 💰 <b>Credits:</b> {u.get('credits', 0)}\n"
        f"┃ 🔗 <b>Refs:</b> {len(u.get('refs', []))}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━┛"
    )
    await call.message.edit_text(text, reply_markup=kb_back(), parse_mode="HTML")

@router.callback_query(F.data == "refer")
async def cb_refer(call: CallbackQuery):
    link = f"https://t.me/{(await call.bot.get_me()).username}?start=ref_{call.from_user.id}"
    text = f"🔗 <b>𝐘𝐎𝐔𝐑 𝐑𝐄𝐅𝐄𝐑𝐑𝐀𝐋 𝐋𝐈𝐍𝐊</b>\n\n<code>{link}</code>\n\n🪙 Earn <b>+1 Credit</b> per friend."
    await call.message.edit_text(text, reply_markup=kb_back(), parse_mode="HTML")

# ================ LAUNCH (REAL) ================
@router.callback_query(F.data == "launch")
async def cb_launch(call: CallbackQuery):
    if get_user(call.from_user.id).get("credits", 0) < LAUNCH_COST: 
        return await call.answer(f"❌ Need {LAUNCH_COST} credits!", show_alert=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇧🇩 𝐁𝐃 (Bangladesh)", callback_data="reg_BD")], 
        [InlineKeyboardButton(text="🇮🇳 𝐈𝐍𝐃 (India)", callback_data="reg_IND")], 
        [InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="back")]
    ])
    await call.message.edit_text("🌍 <b>𝐒𝐄𝐋𝐄𝐂𝐓 𝐑𝐄𝐆𝐈𝐎𝐍</b>\n\nChoose your guild region.", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("reg_"))
async def cb_region(call: CallbackQuery, state: FSMContext):
    await state.update_data(reg=call.data.split("_")[1])
    await state.set_state(BotStates.wait_guild)
    await call.message.edit_text("🏰 <b>𝐄𝐍𝐓𝐄𝐑 𝐆𝐔𝐈𝐋𝐃 𝐈𝐃</b>\n\nPlease type your numeric Guild ID:", reply_markup=kb_back(), parse_mode="HTML")

@router.message(BotStates.wait_guild)
async def msg_guild(msg: Message, state: FSMContext):
    gid = (msg.text or "").strip()
    if not gid.isdigit() or len(gid) < 5: 
        return await msg.answer("❌ Invalid Guild ID!")
    
    d = await state.get_data()
    reg = d.get("reg", "BD")
    await state.clear()
    
    u = get_user(msg.from_user.id)
    if u.get("credits", 0) < LAUNCH_COST: 
        return await msg.answer("❌ Not enough credits!", reply_markup=kb_main(msg.from_user.id == ADMIN_ID))

    # ডিডাক্ট ক্রেডিট
    update_user(msg.from_user.id, credits=u["credits"] - LAUNCH_COST)
    status = await msg.answer(f"⚙️ <b>𝐈𝐍𝐈𝐓𝐈𝐀𝐋𝐈𝐙𝐈𝐍𝐆...</b>\n\n📍 Region: {reg}\n🏰 Guild: {gid}\n\n⚪⚪⚪⚪ 0/4", parse_mode="HTML")

    if not APP_OK:
        update_user(msg.from_user.id, credits=u["credits"])
        return await status.edit_text("❌ <b>Backend Error:</b> app.py not found. Credits refunded.", reply_markup=kb_main(msg.from_user.id == ADMIN_ID))

    try: 
        accounts = await jxe_app.create_four_accounts(reg, gid, LAUNCH_COST)
    except Exception as e: 
        accounts = []
        print(f"Launch Error: {e}")

    if not accounts:
        # ফেইল হলে ৪ ক্রেডিট রিফান্ড
        update_user(msg.from_user.id, credits=u["credits"])
        return await status.edit_text(
            f"❌ <b>𝐋𝐀𝐔𝐍𝐂𝐇 𝐅𝐀𝐈𝐋𝐄𝐃!</b>\n\n"
            f"Bot could not join guild. Possible reasons:\n"
            f"- Guild is Full\n"
            f"- Invalid Guild ID\n"
            f"- Server Down\n\n"
            f"<b>{LAUNCH_COST} Credits Refunded!</b>", 
            reply_markup=kb_main(msg.from_user.id == ADMIN_ID), parse_mode="HTML"
        )

    # সফল হলে UID ও নাম সেভ
    group = {
        "gid": gid, "reg": reg, 
        "uids": [str(a.get("uid")) for a in accounts], 
        "names": [str(a.get("name") or "Guest") for a in accounts], 
        "time": time.time()
    }
    groups = u.get("groups", [])
    groups.append(group)
    update_user(msg.from_user.id, groups=groups)

    await status.edit_text(
        f"✅ <b>𝐋𝐀𝐔𝐍𝐂𝐇 𝐒𝐔𝐂𝐂𝐄𝐒𝐒𝐅𝐔𝐋!</b> 🎉\n\n"
        f"🤖 <b>{len(accounts)} Bots</b> launched successfully!\n"
        f"📍 Region: {reg}\n"
        f"🏰 Guild: {gid}", 
        reply_markup=kb_main(msg.from_user.id == ADMIN_ID), parse_mode="HTML"
    )

# ================ MY BOT (SLOTS) ================
@router.callback_query(F.data == "my_bot")
async def cb_my_bot(call: CallbackQuery):
    u = get_user(call.from_user.id)
    groups = u.get("groups", [])
    
    if not groups: 
        return await call.message.edit_text("🤖 <b>𝐌𝐘 𝐁𝐎𝐓</b>\n\n❌ You haven't launched any bots yet.", reply_markup=kb_back(), parse_mode="HTML")

    kb, row = [], []
    for idx, g in enumerate(groups):
        row.append(InlineKeyboardButton(text=f"🎰 𝐒𝐋𝐎𝐓 {idx+1} ({g['reg']})", callback_data=f"slot_{idx}"))
        if len(row) == 2: 
            kb.append(row)
            row = []
    if row: kb.append(row)
    kb.append([InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="back")])
    await call.message.edit_text("⚡ <b>𝐁𝐎𝐓 𝐒𝐋𝐎𝐓𝐒</b>\n\nSelect a slot to view bot details:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="HTML")

@router.callback_query(F.data.startswith("slot_"))
async def cb_slot(call: CallbackQuery):
    idx = int(call.data.split("_")[1])
    g = get_user(call.from_user.id).get("groups", [])[idx]
    
    text = f"📦 <b>𝐒𝐋𝐎𝐓 {idx+1} 𝐃𝐄𝐓𝐀𝐈𝐋𝐒</b>\n\n┏━━━━━━━━━━━━━━━━━━━━┓\n┃ 📍 <b>Region:</b> {g['reg']}\n┃ 🏰 <b>Guild:</b> <code>{g['gid']}</code>\n┃ ⏱️ <b>Launched:</b> {datetime.fromtimestamp(g['time']).strftime('%Y-%m-%d %H:%M')}\n┗━━━━━━━━━━━━━━━━━━━━┛\n\n"
    
    for i, uid in enumerate(g["uids"]):
        live = jxe_app.bot_state.get_account(uid) if APP_OK else {}
        st = live.get("status", "UNKNOWN")
        matches = live.get("matches_played", 0)
        text += f"🤖 <b>UID:</b> <code>{uid}</code>\n┃ 🏷️ <b>Name:</b> {g['names'][i]}\n┃ 🟢 <b>Status:</b> {st} | ⚔️ {matches} Matches\n\n"
    
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="my_bot")]]), parse_mode="HTML")

# ================ COUPON ================
@router.callback_query(F.data == "coupon")
async def cb_coupon(call: CallbackQuery, state: FSMContext):
    await state.set_state(BotStates.wait_coupon)
    await call.message.edit_text("🎟️ <b>𝐀𝐏𝐏𝐋𝐘 𝐂𝐎𝐔𝐏𝐎𝐍</b>\n\nSend your coupon code:", reply_markup=kb_back(), parse_mode="HTML")

@router.message(BotStates.wait_coupon)
async def msg_coupon(msg: Message, state: FSMContext):
    code = (msg.text or "").strip().upper()
    await state.clear()
    
    cps = load_json(COUPONS_FILE)
    if code not in cps: 
        return await msg.answer("❌ Invalid coupon!", reply_markup=kb_main(msg.from_user.id == ADMIN_ID))
    
    cp = cps[code]
    if cp.get("used_by") and not cp.get("inf"): 
        return await msg.answer("❌ Coupon already used!", reply_markup=kb_main(msg.from_user.id == ADMIN_ID))

    u = get_user(msg.from_user.id)
    new_bal = u.get("credits", 0) + cp["credits"]
    update_user(msg.from_user.id, credits=new_bal)
    
    if not cp.get("inf"): 
        cp["used_by"] = msg.from_user.id
        save_json(COUPONS_FILE, cps)
    
    await msg.answer(f"✅ <b>𝐂𝐎𝐔𝐏𝐎𝐍 𝐀𝐏𝐏𝐋𝐈𝐄𝐃!</b>\n🎁 +{cp['credits']} credits!\n💰 Balance: {new_bal}", reply_markup=kb_main(msg.from_user.id == ADMIN_ID), parse_mode="HTML")

# ================ ADMIN ================
@router.callback_query(F.data == "admin")
async def cb_admin(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    kb = [
        [InlineKeyboardButton(text="👥 𝐀𝐋𝐋 𝐔𝐒𝐄𝐑𝐒", callback_data="adm_users")], 
        [InlineKeyboardButton(text="🎟️ 𝐆𝐄𝐍𝐄𝐑𝐀𝐓𝐄 𝐂𝐎𝐔𝐏𝐎𝐍", callback_data="adm_coupon")], 
        [InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="back")]
    ]
    await call.message.edit_text("👑 <b>𝐀𝐃𝐌𝐈𝐍 𝐏𝐀𝐍𝐄𝐋</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="HTML")

@router.callback_query(F.data == "adm_users")
async def cb_adm_users(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    users = load_json(USERS_FILE)
    kb = []
    for uid, u in list(users.items())[:40]:
        kb.append([InlineKeyboardButton(text=f"{u.get('name')} — 💰{u.get('credits', 0)}", callback_data=f"usr_{uid}")])
    kb.append([InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="admin")])
    await call.message.edit_text(f"👥 <b>𝐀𝐋𝐋 𝐔𝐒𝐄𝐑𝐒 ({len(users)})</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="HTML")

@router.callback_query(F.data.startswith("usr_"))
async def cb_usr(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    uid = call.data.split("_")[1]
    u = get_user(uid)
    kb = [[InlineKeyboardButton(text="💰 𝐆𝐑𝐀𝐍𝐓 𝐂𝐑𝐄𝐃𝐈𝐓𝐒", callback_data=f"grant_{uid}")], [InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="adm_users")]]
    text = f"👤 <b>USER:</b> <code>{uid}</code>\n💰 <b>Credits:</b> {u.get('credits', 0)}\n🤖 <b>Slots:</b> {len(u.get('groups', []))}"
    await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="HTML")

@router.callback_query(F.data.startswith("grant_"))
async def cb_grant(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    uid = call.data.split("_")[1]
    await state.update_data(uid=uid)
    await state.set_state(BotStates.wait_grant_amt)
    await call.message.edit_text(f"💰 Enter credits to grant <code>{uid}</code>:", reply_markup=kb_back(f"usr_{uid}"), parse_mode="HTML")

@router.message(BotStates.wait_grant_amt)
async def msg_grant(msg: Message, state: FSMContext):
    if msg.from_user.id != ADMIN_ID: return
    try: 
        amt = int(msg.text.strip())
    except: 
        return
    
    uid = (await state.get_data()).get("uid")
    await state.clear()
    
    u = get_user(uid)
    new_bal = u.get("credits", 0) + amt
    update_user(uid, credits=new_bal)
    
    await msg.answer(f"✅ Granted {amt} credits to <code>{uid}</code>.", reply_markup=kb_main(True), parse_mode="HTML")
    try: 
        await msg.bot.send_message(int(uid), f"🎁 <b>+{amt} Credits Granted!</b>\n\nAdmin gifted you credits. Balance: <b>{new_bal}</b>.", parse_mode="HTML")
    except: 
        pass

@router.callback_query(F.data == "adm_coupon")
async def cb_adm_cpn(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(BotStates.wait_cpn_code)
    await call.message.edit_text("🎟️ Enter coupon code (or type RANDOM):", reply_markup=kb_back("admin"), parse_mode="HTML")

@router.message(BotStates.wait_cpn_code)
async def msg_cpn_code(msg: Message, state: FSMContext):
    if msg.from_user.id != ADMIN_ID: return
    code = msg.text.strip().upper()
    if code == "RANDOM": 
        code = "SABBIR-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=10))
    await state.update_data(cpn=code)
    await state.set_state(BotStates.wait_cpn_cred)
    await msg.answer(f"✅ Code: <code>{code}</code>\n💰 Enter credits amount:", parse_mode="HTML")

@router.message(BotStates.wait_cpn_cred)
async def msg_cpn_cred(msg: Message, state: FSMContext):
    if msg.from_user.id != ADMIN_ID: return
    try: 
        cred = int(msg.text.strip())
    except: 
        return
    await state.update_data(cred=cred)
    kb = [[InlineKeyboardButton(text="1 USE ONLY", callback_data="cpn_1")], [InlineKeyboardButton(text="♾️ UNLIMITED", callback_data="cpn_inf")]]
    await msg.answer("🎟️ Select usage type:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

@router.callback_query(F.data.startswith("cpn_"))
async def cb_cpn(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    inf = call.data == "cpn_inf"
    d = await state.get_data()
    cps = load_json(COUPONS_FILE)
    cps[d["cpn"]] = {"credits": d["cred"], "inf": inf, "used_by": None}
    save_json(COUPONS_FILE, cps)
    await state.clear()
    await call.message.edit_text(f"✅ Coupon <code>{d['cpn']}</code> created!", reply_markup=kb_main(True), parse_mode="HTML")

# ================ MAIN RUNNER & HEALTH SERVER ================
async def main():
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    # Railway Health Check (Render/Railway সার্ভার সচল রাখার জন্য)
    try:
        from aiohttp import web
        app = web.Application()
        app.router.add_get("/", lambda r: web.Response(text="Bot is running!"))
        app.router.add_get("/health", lambda r: web.Response(text="OK"))
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 8080))
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
        print(f"[HEALTH] Server running on port {port}")
    except Exception as e:
        print(f"[HEALTH ERR] {e}")

    print("[START] Bot polling started...")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == "__main__":
    asyncio.run(main())
