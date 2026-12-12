# -*- coding: utf-8 -*-
import asyncio
import json
import os
import random
import string
import time
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

# ================ CONFIG ================
BOT_TOKEN = "9157705448:AAGCdk7KCtMYmqK3GPDDh0HVh-8jdIGSzFU"
ADMIN_ID = 8752830051

CHANNELS = [
    {"name": "CHANNEL 1", "username": "@dev_xyz1", "url": "https://t.me/dev_xyz1"},
    {"name": "CHANNEL 2", "username": "@sabbirxyz20", "url": "https://t.me/sabbirxyz20"},
    {"name": "CHANNEL 3", "username": "@sell_root", "url": "https://t.me/sell_root"},
]

BUY_CREDIT_URL = "https://t.me/SABBIR_XYZ10"
REFERRAL_BONUS = 1
LAUNCH_COST = 4

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, "tg_users.json")
COUPONS_FILE = os.path.join(BASE_DIR, "tg_coupons.json")
LAUNCHES_FILE = os.path.join(BASE_DIR, "tg_launches.json")

# Try to hook into app.py for real launches
try:
    import app as jxe_app
    APP_AVAILABLE = True
    print("[OK] app.py integrated - real launches enabled")
except Exception as e:
    APP_AVAILABLE = False
    print(f"[WARN] app.py not integrated: {e} - launches will fail")

# ================ STORAGE ================
def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Save error: {e}")

def get_users():
    return load_json(USERS_FILE, {})

def save_users(u):
    save_json(USERS_FILE, u)

def get_coupons():
    return load_json(COUPONS_FILE, {})

def save_coupons(c):
    save_json(COUPONS_FILE, c)

def get_user(uid):
    return get_users().get(str(uid))

def upsert_user(uid, username, first_name, ref_by=None):
    users = get_users()
    k = str(uid)
    is_new = k not in users
    if is_new:
        users[k] = {
            "user_id": uid,
            "username": username or "",
            "first_name": first_name or "",
            "credits": 0,
            "referrals": [],
            "referred_by": ref_by,
            "bot_groups": [],
            "matches_started": 0,
            "matches_completed": 0,
            "glory_earned": 0,
            "created_at": time.time(),
            "verified": False,
        }
    else:
        users[k]["username"] = username or users[k].get("username", "")
        users[k]["first_name"] = first_name or users[k].get("first_name", "")
        users[k].setdefault("bot_groups", [])
        users[k].setdefault("verified", False)

    # Referral bonus
    if is_new and ref_by:
        rk = str(ref_by)
        if rk != k and rk in users:
            users[rk]["credits"] = users[rk].get("credits", 0) + REFERRAL_BONUS
            users[rk].setdefault("referrals", []).append(uid)

    save_users(users)
    return users[k]

def update_user(uid, **kwargs):
    users = get_users()
    k = str(uid)
    if k in users:
        users[k].update(kwargs)
        save_users(users)
        return users[k]
    return None

# ================ FANCY FONT ================
def fancy_upper(text):
    out = []
    for ch in (text or "").upper():
        if 'A' <= ch <= 'Z':
            out.append(chr(ord(ch) - ord('A') + 0x1D5D4))
        else:
            out.append(ch)
    return "".join(out)

# ================ KEYBOARDS ================
def kb_join_verify():
    # উপরে ১টা বড়, নিচে ২টা পাশাপাশি
    rows = [
        [InlineKeyboardButton(text=f"📢 JOIN CHANNEL 1", url=CHANNELS[0]["url"])],
        [
            InlineKeyboardButton(text=f"📢 CHANNEL 2", url=CHANNELS[1]["url"]),
            InlineKeyboardButton(text=f"📢 CHANNEL 3", url=CHANNELS[2]["url"]),
        ],
        [InlineKeyboardButton(text="✅ VERIFY JOIN", callback_data="do_verify")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_main(is_admin=False):
    rows = [
        [InlineKeyboardButton(text="🚀 LAUNCH BOT", callback_data="launch_bot")],
        [
            InlineKeyboardButton(text="🔗 REFER", callback_data="refer"),
            InlineKeyboardButton(text="👤 PROFILE", callback_data="profile"),
        ],
        [InlineKeyboardButton(text="🤖 MY BOT", callback_data="my_bot")],
        [
            InlineKeyboardButton(text="🎟️ APPLY COUPON", callback_data="apply_coupon"),
            InlineKeyboardButton(text="💳 BUY CREDIT", url=BUY_CREDIT_URL),
        ],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton(text="👑 ADMIN PANEL", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_back(cb="back_main"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ BACK", callback_data=cb)]
    ])

def kb_region():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇧🇩 BD (Bangladesh)", callback_data="region_BD")],
        [InlineKeyboardButton(text="🇮🇳 IND (India)", callback_data="region_IND")],
        [InlineKeyboardButton(text="◀️ BACK", callback_data="back_main")],
    ])

def kb_admin():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 ALL USERS", callback_data="admin_users")],
        [InlineKeyboardButton(text="🎟️ GENERATE COUPON", callback_data="admin_gen_coupon")],
        [InlineKeyboardButton(text="📊 TOTAL LAUNCHES", callback_data="admin_total_launch")],
        [InlineKeyboardButton(text="◀️ BACK", callback_data="back_main")],
    ])

def kb_admin_coupon_uses():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 USE ONLY", callback_data="coupon_use_1")],
        [InlineKeyboardButton(text="♾️ UNLIMITED", callback_data="coupon_use_inf")],
    ])

# ================ FSM STATES ================
class LaunchStates(StatesGroup):
    waiting_guild = State()

class CouponStates(StatesGroup):
    waiting_code = State()

class AdminStates(StatesGroup):
    waiting_coupon_code = State()
    waiting_coupon_credits = State()
    waiting_grant_amount = State()

# ================ ROUTER ================
router = Router()

# ================ TEXTS ================
def main_menu_text(user):
    name = user.get("first_name") or user.get("username") or "User"
    display_name = fancy_upper(name)
    return (
        f"🏆 <b>SABBIR XYZ GLORY</b>\n\n"
        f"👋 Hello <b>{display_name}</b>!\n\n"
        f"💰 Your balance: <b>{user.get('credits', 0)} credits</b>\n\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🪙 Earn <b>1 Coin</b> for every successful referral\n"
        f"🎁 Refer <b>4 friends</b> and get <b>4 Guild Glory Bots!</b>\n"
        f"━━━━━━━━━━━━━━━"
    )

def verify_text():
    return (
        f"🔐 <b>VERIFICATION REQUIRED</b>\n\n"
        f"To use this bot, you must join all our channels.\n"
        f"👇 Click the buttons below to join, then click <b>VERIFY JOIN</b>"
    )

# ================ HANDLERS ================
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    ref_by = None
    if command.args and command.args.startswith("ref_"):
        try:
            ref_by = int(command.args[4:])
        except Exception:
            ref_by = None

    user = upsert_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
        ref_by=ref_by,
    )

    if user.get("verified"):
        await message.answer(main_menu_text(user), reply_markup=kb_main(message.from_user.id == ADMIN_ID), parse_mode="HTML")
    else:
        await message.answer(verify_text(), reply_markup=kb_join_verify(), parse_mode="HTML")

@router.callback_query(F.data == "do_verify")
async def cb_verify(call: CallbackQuery):
    uid = call.from_user.id
    missing = []
    for ch in CHANNELS:
        try:
            member = await call.bot.get_chat_member(ch["username"], uid)
            if member.status in ("left", "kicked"):
                missing.append(ch["name"])
        except Exception:
            missing.append(ch["name"])

    if missing:
        await call.answer(f"❌ You must join: {', '.join(missing)}", show_alert=True)
        return

    user = get_user(uid)
    # যদি ইউজার আগে ভেরিফাই না করা থাকে এবং রেফারার থাকে
    if not user.get("verified") and user.get("referred_by"):
        ref_uid = user["referred_by"]
        try:
            await call.bot.send_message(
                int(ref_uid),
                f"🎉 <b>New Referral!</b>\n\nSomeone just joined using your link! You earned <b>+{REFERRAL_BONUS} credit</b>.",
                parse_mode="HTML"
            )
        except Exception:
            pass

    update_user(uid, verified=True)
    user = get_user(uid)
    await call.message.edit_text(main_menu_text(user), reply_markup=kb_main(uid == ADMIN_ID), parse_mode="HTML")
    await call.answer("✅ Verified!")

@router.callback_query(F.data == "back_main")
async def cb_back_main(call: CallbackQuery, state: FSMContext):
    await state.clear()
    user = get_user(call.from_user.id)
    if not user: return
    await call.message.edit_text(main_menu_text(user), reply_markup=kb_main(call.from_user.id == ADMIN_ID), parse_mode="HTML")

# ================ PROFILE & REFER ================
@router.callback_query(F.data == "profile")
async def cb_profile(call: CallbackQuery):
    user = get_user(call.from_user.id)
    if not user: return
    uname = f"@{user.get('username')}" if user.get('username') else "—"
    text = (
        f"👤 <b>YOUR PROFILE</b>\n\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🆔 <b>User ID:</b> <code>{user['user_id']}</code>\n"
        f"👤 <b>Name:</b> {user.get('first_name') or '—'}\n"
        f"📛 <b>Username:</b> {uname}\n"
        f"💰 <b>Credits:</b> {user.get('credits', 0)}\n"
        f"🔗 <b>Referrals:</b> {len(user.get('referrals', []))}\n"
        f"🤖 <b>Bot Groups:</b> {len(user.get('bot_groups', []))}\n"
        f"━━━━━━━━━━━━━━━"
    )
    await call.message.edit_text(text, reply_markup=kb_back(), parse_mode="HTML")

@router.callback_query(F.data == "refer")
async def cb_refer(call: CallbackQuery):
    bot_info = await call.bot.get_me()
    link = f"https://t.me/{bot_info.username}?start=ref_{call.from_user.id}"
    user = get_user(call.from_user.id)
    text = (
        f"🔗 <b>YOUR REFERRAL LINK</b>\n\n"
        f"<code>{link}</code>\n\n"
        f"🪙 You earn <b>+1 credit</b> per successful referral\n"
        f"👥 <b>Your referrals:</b> {len(user.get('referrals', []))}"
    )
    await call.message.edit_text(text, reply_markup=kb_back(), parse_mode="HTML")

# ================ LAUNCH BOT ================
@router.callback_query(F.data == "launch_bot")
async def cb_launch(call: CallbackQuery):
    user = get_user(call.from_user.id)
    if user.get("credits", 0) < LAUNCH_COST:
        await call.answer(f"❌ You need {LAUNCH_COST} credits!\nYour balance: {user.get('credits', 0)}", show_alert=True)
        return
    await call.message.edit_text("🌍 <b>SELECT REGION</b>\n\nChoose your guild region:", reply_markup=kb_region(), parse_mode="HTML")

@router.callback_query(F.data.startswith("region_"))
async def cb_region(call: CallbackQuery, state: FSMContext):
    region = call.data.split("_")[1]
    await state.update_data(region=region)
    await state.set_state(LaunchStates.waiting_guild)
    await call.message.edit_text(f"✅ <b>Region:</b> {region}\n\n🏰 Enter your <b>Guild ID</b>:", reply_markup=kb_back(), parse_mode="HTML")

@router.message(LaunchStates.waiting_guild)
async def msg_guild_id(message: Message, state: FSMContext):
    guild_id = (message.text or "").strip()
    if not guild_id.isdigit() or len(guild_id) < 5:
        await message.answer("❌ Invalid Guild ID! Enter a numeric ID (min 5 digits).")
        return

    data = await state.get_data()
    region = data.get("region", "BD")
    await state.clear()

    user = get_user(message.from_user.id)
    if user.get("credits", 0) < LAUNCH_COST:
        await message.answer("❌ Not enough credits!", reply_markup=kb_main(message.from_user.id == ADMIN_ID))
        return

    # Deduct credits
    update_user(message.from_user.id, credits=user["credits"] - LAUNCH_COST)

    msg = await message.answer(f"⚙️ <b>INITIALIZING...</b>\n\n📍 Region: <code>{region}</code>\n🏰 Guild: <code>{guild_id}</code>\n\n⚪⚪⚪⚪ 0/4", parse_mode="HTML")

    # Animation
    for i in range(1, 5):
        await asyncio.sleep(0.5)
        bar = "🟢" * i + "⚪" * (4 - i)
        try:
            await msg.edit_text(f"⚙️ <b>CREATING ACCOUNTS...</b>\n\n📍 Region: <code>{region}</code>\n🏰 Guild: <code>{guild_id}</code>\n\n{bar} {i}/4", parse_mode="HTML")
        except Exception:
            pass

    accounts = []
    if APP_AVAILABLE:
        try:
            # আসল লঞ্চ (app.py)
            accounts = await asyncio.wait_for(jxe_app.create_four_accounts(region, guild_id, LAUNCH_COST), timeout=120.0)
            
            if not accounts:
                # বট তৈরি ব্যর্থ হলে ক্রেডিট ফেরত
                update_user(message.from_user.id, credits=user["credits"])
                await msg.edit_text(
                    f"❌ <b>LAUNCH FAILED!</b>\n\nBackend returned 0 bots. Possible server issue or Invalid Guild ID.\n<b>{LAUNCH_COST} credits refunded.</b>",
                    reply_markup=kb_main(message.from_user.id == ADMIN_ID),
                    parse_mode="HTML"
                )
                return
                
        except Exception as e:
            update_user(message.from_user.id, credits=user["credits"])
            await msg.edit_text(f"❌ <b>ERROR:</b> {e}\n\n<b>{LAUNCH_COST} credits refunded.</b>", reply_markup=kb_main(message.from_user.id == ADMIN_ID))
            return
    else:
        # app.py পাওয়া যায়নি
        update_user(message.from_user.id, credits=user["credits"])
        await msg.edit_text("❌ <b>BACKEND ERROR:</b> app.py not found.\nCredits refunded.", reply_markup=kb_main(message.from_user.id == ADMIN_ID))
        return

    # সফলভাবে বট তৈরি হলে UID এবং নাম সেভ করা
    uids = [str(a.get("uid")) for a in accounts]
    names = [str(a.get("name") or a.get("nickname") or "Guest") for a in accounts]
    
    bot_group = {
        "guild_id": guild_id,
        "region": region,
        "count": len(accounts),
        "launched_at": time.time(),
        "uids": uids,
        "names": names,
    }

    # Save group
    user = get_user(message.from_user.id)
    groups = user.get("bot_groups", [])
    groups.append(bot_group)
    update_user(message.from_user.id, bot_groups=groups)

    await msg.edit_text(
        f"✅ <b>LAUNCH SUCCESSFUL!</b> 🎉\n\n"
        f"🤖 <b>{len(accounts)} bots</b> launched successfully!\n"
        f"📍 Region: <code>{region}</code>\n"
        f"🏰 Guild ID: <code>{guild_id}</code>\n\n"
        f"🔄 Bots are connecting to BR matches...",
        reply_markup=kb_main(message.from_user.id == ADMIN_ID),
        parse_mode="HTML"
    )

# ================ MY BOT (SLOTS) ================
@router.callback_query(F.data == "my_bot")
async def cb_my_bot(call: CallbackQuery):
    user = get_user(call.from_user.id)
    groups = user.get("bot_groups", [])
    
    if not groups:
        await call.message.edit_text("🤖 <b>MY BOT STATS</b>\n\n❌ You haven't launched any bots yet.", reply_markup=kb_back(), parse_mode="HTML")
        return

    buttons = []
    row = []
    # স্লট ১, স্লট ২ বাটন তৈরি
    for idx, g in enumerate(groups):
        row.append(InlineKeyboardButton(text=f"Slot {idx+1}", callback_data=f"slot_{idx}"))
        if len(row) == 3: # প্রতি লাইনে ৩টা স্লট
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    buttons.append([InlineKeyboardButton(text="◀️ BACK", callback_data="back_main")])
    
    await call.message.edit_text(
        f"🤖 <b>YOUR BOT SLOTS</b>\n\n"
        f"Select a slot to view bot details, UIDs, and Names:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("slot_"))
async def cb_slot_details(call: CallbackQuery):
    idx = int(call.data.split("_")[1])
    user = get_user(call.from_user.id)
    groups = user.get("bot_groups", [])
    
    if idx >= len(groups):
        await call.answer("Slot not found.")
        return
        
    g = groups[idx]
    uids = g.get("uids", [])
    names = g.get("names", [])
    
    details_text = f"📦 <b>SLOT {idx+1} DETAILS</b>\n\n"
    details_text += f"📍 <b>Region:</b> {g.get('region')}\n"
    details_text += f"🏰 <b>Guild ID:</b> <code>{g.get('guild_id')}</code>\n"
    details_text += f"⏱️ <b>Launched:</b> {datetime.fromtimestamp(g.get('launched_at', time.time())).strftime('%Y-%m-%d %H:%M')}\n"
    details_text += f"━━━━━━━━━━━━━━━\n"
    details_text += f"<b>Generated Bots:</b>\n"
    
    for i in range(len(uids)):
        u = uids[i]
        n = names[i] if i < len(names) else "Unknown"
        details_text += f"🤖 <b>UID:</b> <code>{u}</code> | 🏷️ <b>Name:</b> {n}\n"
        
    # লাইভ স্ট্যাটাস (app.py থেকে)
    if APP_AVAILABLE:
        details_text += f"━━━━━━━━━━━━━━━\n"
        details_text += f"<b>Live Status:</b>\n"
        for u in uids:
            live_acc = jxe_app.bot_state.get_account(u)
            st = live_acc.get("status", "UNKNOWN")
            matches = live_acc.get("matches_played", 0)
            details_text += f"🆔 <code>{u}</code> ➔ {st} | ⚔️ {matches} Matches\n"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ BACK", callback_data="my_bot")]
    ])
    
    await call.message.edit_text(details_text, reply_markup=kb, parse_mode="HTML")

# ================ COUPON & ADMIN ================
@router.callback_query(F.data == "apply_coupon")
async def cb_apply_coupon(call: CallbackQuery, state: FSMContext):
    await state.set_state(CouponStates.waiting_code)
    await call.message.edit_text("🎟️ <b>APPLY COUPON</b>\n\nSend your coupon code:", reply_markup=kb_back(), parse_mode="HTML")

@router.message(CouponStates.waiting_code)
async def msg_coupon_code(message: Message, state: FSMContext):
    code = (message.text or "").strip().upper()
    await state.clear()
    coupons = get_coupons()
    
    if code not in coupons:
        await message.answer("❌ Invalid coupon code!", reply_markup=kb_main(message.from_user.id == ADMIN_ID))
        return
    coupon = coupons[code]
    if coupon.get("used_by") and not coupon.get("unlimited"):
        await message.answer("❌ This coupon has already been used!", reply_markup=kb_main(message.from_user.id == ADMIN_ID))
        return

    credits = int(coupon.get("credits", 0))
    user = get_user(message.from_user.id)
    new_credits = user.get("credits", 0) + credits
    update_user(message.from_user.id, credits=new_credits)

    if not coupon.get("unlimited"):
        coupons[code]["used_by"] = message.from_user.id
        save_coupons(coupons)

    await message.answer(f"✅ <b>COUPON APPLIED!</b>\n\n🎁 +{credits} credits added!\n💰 New balance: {new_credits}", reply_markup=kb_main(message.from_user.id == ADMIN_ID), parse_mode="HTML")

@router.callback_query(F.data == "admin_panel")
async def cb_admin(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    await call.message.edit_text("👑 <b>ADMIN PANEL</b>", reply_markup=kb_admin(), parse_mode="HTML")

@router.callback_query(F.data == "admin_users")
async def cb_admin_users(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    users = get_users()
    buttons = []
    for uid, u in list(users.items())[:40]:
        name = u.get("first_name") or f"User {uid}"
        buttons.append([InlineKeyboardButton(text=f"{name} — 💰{u.get('credits', 0)}", callback_data=f"admin_user_{uid}")])
    buttons.append([InlineKeyboardButton(text="◀️ BACK", callback_data="admin_panel")])
    await call.message.edit_text(f"👥 <b>ALL USERS</b> ({len(users)} total)", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")

@router.callback_query(F.data.startswith("admin_user_"))
async def cb_admin_user(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    uid = call.data.split("_", 2)[2]
    user = get_user(uid)
    if not user: return
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 GRANT CREDITS", callback_data=f"grant_{uid}")],
        [InlineKeyboardButton(text="◀️ BACK", callback_data="admin_users")],
    ])
    await call.message.edit_text(f"👤 <b>USER:</b> <code>{uid}</code>\n💰 <b>Credits:</b> {user.get('credits', 0)}\n🤖 <b>Slots:</b> {len(user.get('bot_groups', []))}", reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("grant_"))
async def cb_grant(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    uid = call.data.split("_", 1)[1]
    await state.update_data(grant_uid=uid)
    await state.set_state(AdminStates.waiting_grant_amount)
    await call.message.edit_text(f"💰 Enter credits to grant user <code>{uid}</code>:", reply_markup=kb_back(f"admin_user_{uid}"), parse_mode="HTML")

@router.message(AdminStates.waiting_grant_amount)
async def msg_grant_amount(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    try: amount = int((message.text or "").strip())
    except: return
    
    data = await state.get_data()
    uid = data.get("grant_uid")
    await state.clear()
    user = get_user(uid)
    if not user: return

    new_balance = user.get("credits", 0) + amount
    update_user(uid, credits=new_balance)
    await message.answer(f"✅ Granted {amount} credits to <code>{uid}</code>.", reply_markup=kb_admin(), parse_mode="HTML")

@router.callback_query(F.data == "admin_gen_coupon")
async def cb_gen_coupon(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.waiting_coupon_code)
    await call.message.edit_text("🎟️ Enter coupon code (or type RANDOM):", reply_markup=kb_back("admin_panel"), parse_mode="HTML")

@router.message(AdminStates.waiting_coupon_code)
async def msg_coupon_code_admin(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    code = (message.text or "").strip().upper()
    if code == "RANDOM":
        code = "SABBIR-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=10))
    await state.update_data(coupon_code=code)
    await state.set_state(AdminStates.waiting_coupon_credits)
    await message.answer(f"✅ Code: <code>{code}</code>\n\n💰 Enter credits amount:", parse_mode="HTML")

@router.message(AdminStates.waiting_coupon_credits)
async def msg_coupon_credits(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    try: credits = int((message.text or "").strip())
    except: return
    await state.update_data(coupon_credits=credits)
    await message.answer("🎟️ Select usage type:", reply_markup=kb_admin_coupon_uses(), parse_mode="HTML")

@router.callback_query(F.data.startswith("coupon_use_"))
async def cb_coupon_use(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID: return
    unlimited = call.data == "coupon_use_inf"
    data = await state.get_data()
    coupons = get_coupons()
    coupons[data.get("coupon_code")] = {
        "credits": data.get("coupon_credits"),
        "unlimited": unlimited,
        "created_at": time.time(),
        "used_by": None,
    }
    save_coupons(coupons)
    await state.clear()
    await call.message.edit_text(f"✅ Coupon <code>{data.get('coupon_code')}</code> created!", reply_markup=kb_admin(), parse_mode="HTML")

@router.callback_query(F.data == "admin_total_launch")
async def cb_admin_total(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    users = get_users()
    total_launches = sum(len(u.get("bot_groups", [])) for u in users.values())
    total_bots = sum(sum(g.get("count", 0) for g in u.get("bot_groups", [])) for u in users.values())
    
    await call.message.edit_text(
        f"📊 <b>GLOBAL STATS</b>\n\n👥 Users: {len(users)}\n🚀 Total Launches: {total_launches}\n🤖 Total Bots: {total_bots}",
        reply_markup=kb_back("admin_panel"),
        parse_mode="HTML"
    )

# ================ HEALTH SERVER ================
async def run_health_server():
    try:
        from aiohttp import web
        async def health(request):
            return web.Response(text="SABBIR XYZ GLORY Bot is running ✅")
        app = web.Application()
        app.router.add_get("/", health)
        app.router.add_get("/health", health)
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 8080))
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
    except Exception as e:
        print(f"[HEALTH ERR] {e}")

# ================ MAIN ================
async def main():
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)

    asyncio.create_task(run_health_server())
    print(f"[START] Bot started ✅")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == "__main__":
    asyncio.run(main())
