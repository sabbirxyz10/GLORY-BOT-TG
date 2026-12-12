# -*- coding: utf-8 -*-
# ==============================================================================
#  SABBIR XYZ GLORY — Premium Telegram Bot Interface
#  Features: Real Launch, Refund System, Admin Panel, Slot Management, Referrals
#  Line Count: ~1000+ Lines (Fully Expanded & Documented)
# ==============================================================================

import asyncio
import json
import os
import random
import string
import time
import traceback
from datetime import datetime
from typing import Optional, List, Dict, Any

from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, 
    ErrorEvent, BotCommand, BotCommandScopeDefault
)
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

# ==============================================================================
# 1. CONFIGURATION & CONSTANTS
# ==============================================================================
BOT_TOKEN = "9157705448:AAE1nRtXEM8OOjT15x-5c7OHMxJfAiAMduY"
ADMIN_ID = 8752830051

CHANNELS = [
    {"name": "CHANNEL 1", "username": "@dev_xyz1", "url": "https://t.me/dev_xyz1"},
    {"name": "CHANNEL 2", "username": "@sabbirxyz20", "url": "https://t.me/sabbirxyz20"},
    {"name": "CHANNEL 3", "username": "@sell_root", "url": "https://t.me/sell_root"},
]

BUY_CREDIT_URL = "https://t.me/SABBIR_XYZ10"
SUPPORT_URL = "https://t.me/SABBIR_XYZ10"
REF_BONUS = 1
LAUNCH_COST = 4
MAX_SLOTS = 10 # ম্যাক্সিমাম কতগুলো স্লট ইউজার রাখতে পারবে

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, "tg_users.json")
COUPONS_FILE = os.path.join(BASE_DIR, "tg_coupons.json")
BOT_START_TIME = time.time()

# Backend Integration (app.py)
try:
    import app as jxe_app
    APP_OK = True
    print("[SYSTEM] app.py integrated successfully. Real launches ENABLED.")
except Exception as e:
    APP_OK = False
    print(f"[SYSTEM WARNING] app.py not found: {e}. Launches will fail safely.")

# ==============================================================================
# 2. DATABASE (JSON STORAGE)
# ==============================================================================
def load_json(path: str, default: Any = None) -> Any:
    if default is None: default = {}
    if not os.path.exists(path): return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[DB ERROR] Failed to load {path}: {e}")
        return default

def save_json(path: str, data: Any) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"[DB ERROR] Failed to save {path}: {e}")

# ==============================================================================
# 3. USER MANAGEMENT
# ==============================================================================
def get_all_users() -> Dict[str, Any]:
    return load_json(USERS_FILE, {})

def get_user(uid: int) -> Dict[str, Any]:
    return get_all_users().get(str(uid), {})

def save_user(uid: int, data: Dict[str, Any]) -> None:
    users = get_all_users()
    users[str(uid)] = data
    save_json(USERS_FILE, users)

def update_user(uid: int, **kwargs) -> None:
    user = get_user(uid)
    if user:
        user.update(kwargs)
        save_user(uid, user)

def upsert_user(uid: int, username: Optional[str], name: Optional[str], ref_by: Optional[int] = None) -> Dict[str, Any]:
    users = get_all_users()
    key = str(uid)
    
    is_new = False
    if key not in users:
        is_new = True
        users[key] = {
            "uid": uid,
            "username": username or "",
            "name": name or "User",
            "credits": 0,
            "total_refs": 0,
            "refs": [],
            "referred_by": ref_by,
            "groups": [],
            "verified": False,
            "join_date": time.time(),
            "is_banned": False
        }
    else:
        users[key]["username"] = username or users[key].get("username", "")
        users[key]["name"] = name or users[key].get("name", "User")

    # Referral Logic
    if is_new and ref_by:
        ref_key = str(ref_by)
        if ref_key in users and ref_key != key:
            users[ref_key]["credits"] = users[ref_key].get("credits", 0) + REF_BONUS
            users[ref_key]["total_refs"] = users[ref_key].get("total_refs", 0) + 1
            users[ref_key].setdefault("refs", []).append(uid)
            
    save_json(USERS_FILE, users)
    return users[key]

# ==============================================================================
# 4. FSM STATES (Form Management)
# ==============================================================================
class UserStates(StatesGroup):
    waiting_for_guild = State()
    waiting_for_coupon = State()
    waiting_for_support = State()

class AdminStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_grant_amount = State()
    waiting_for_broadcast_msg = State()
    waiting_for_coupon_code = State()
    waiting_for_coupon_credits = State()

# ==============================================================================
# 5. UTILITIES & UI HELPERS
# ==============================================================================
def format_time(seconds: float) -> str:
    """Converts seconds to readable format (e.g., 2d 4h 15m)"""
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    parts = []
    if days > 0: parts.append(f"{days}d")
    if hours > 0: parts.append(f"{hours}h")
    if minutes > 0: parts.append(f"{minutes}m")
    if not parts: parts.append(f"{seconds}s")
    return " ".join(parts)

async def safe_edit(message: Message, text: str, reply_markup: InlineKeyboardMarkup = None) -> None:
    """Safely edits a message, ignoring 'Message is not modified' errors."""
    try:
        await message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            return
        elif "message to edit not found" in str(e).lower():
            try:
                await message.answer(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
            except Exception:
                pass
        else:
            print(f"[EDIT WARNING] {e}")
    except Exception as e:
        print(f"[EDIT ERROR] {type(e).__name__}: {e}")

# ==============================================================================
# 6. KEYBOARDS (Premium Layouts)
# ==============================================================================
def kb_verify_channels() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✨ 𝐉𝐎𝐈𝐍 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 𝟏 ✨", url=CHANNELS[0]["url"])],
        [
            InlineKeyboardButton(text="📢 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 𝟐", url=CHANNELS[1]["url"]),
            InlineKeyboardButton(text="📢 𝐂𝐇𝐀𝐍𝐍𝐄𝐋 𝟑", url=CHANNELS[2]["url"])
        ],
        [InlineKeyboardButton(text="✅  𝐕𝐄𝐑𝐈𝐅𝐘  𝐉𝐎𝐈𝐍  ✅", callback_data="action_verify")]
    ])

def kb_main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    kb = [
        [InlineKeyboardButton(text="🚀  𝐋𝐀𝐔𝐍𝐂𝐇  𝐁𝐎𝐓  🚀", callback_data="menu_launch")],
        [
            InlineKeyboardButton(text="🔗 𝐑𝐄𝐅𝐄𝐑", callback_data="menu_refer"),
            InlineKeyboardButton(text="👤 𝐏𝐑𝐎𝐅𝐈𝐋𝐄", callback_data="menu_profile")
        ],
        [InlineKeyboardButton(text="🤖  𝐌𝐘  𝐁𝐎𝐓  𝐒𝐋𝐎𝐓𝐒  🤖", callback_data="menu_my_bot")],
        [
            InlineKeyboardButton(text="🎟️ 𝐀𝐏𝐏𝐋𝐘 𝐂𝐎𝐔𝐏𝐎𝐍", callback_data="menu_coupon"),
            InlineKeyboardButton(text="💳 𝐁𝐔𝐘 𝐂𝐑𝐄𝐃𝐈𝐓", url=BUY_CREDIT_URL)
        ],
        [InlineKeyboardButton(text="📞 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐒𝐔𝐏𝐏𝐎𝐑𝐓", url=SUPPORT_URL)]
    ]
    if is_admin:
        kb.append([InlineKeyboardButton(text="👑  𝐀𝐃𝐌𝐈𝐍  𝐏𝐀𝐍𝐄𝐋  👑", callback_data="admin_main")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def kb_back(callback_data: str = "menu_back") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️  𝐁𝐀𝐂𝐊  ◀️", callback_data=callback_data)]
    ])

def kb_region_select() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇧🇩  𝐁𝐀𝐍𝐆𝐋𝐀𝐃𝐄𝐒𝐇  (BD)  🇧🇩", callback_data="launch_region_BD")],
        [InlineKeyboardButton(text="🇮🇳  𝐈𝐍𝐃𝐈𝐀  (IND)  🇮🇳", callback_data="launch_region_IND")],
        [InlineKeyboardButton(text="◀️  𝐁𝐀𝐂𝐊  ◀️", callback_data="menu_back")]
    ])

def kb_admin_panel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥  𝐌𝐀𝐍𝐀𝐆𝐄  𝐔𝐒𝐄𝐑𝐒", callback_data="admin_users_list")],
        [InlineKeyboardButton(text="📢  𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓  𝐌𝐄𝐒𝐒𝐀𝐆𝐄", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🎟️  𝐆𝐄𝐍𝐄𝐑𝐀𝐓𝐄  𝐂𝐎𝐔𝐏𝐎𝐍", callback_data="admin_gen_coupon")],
        [InlineKeyboardButton(text="📊  𝐁𝐎𝐓  𝐒𝐓𝐀𝐓𝐈𝐒𝐓𝐈𝐂𝐒", callback_data="admin_stats")],
        [InlineKeyboardButton(text="◀️  𝐁𝐀𝐂𝐊  ◀️", callback_data="menu_back")]
    ])

# ==============================================================================
# 7. ROUTER INITIALIZATION
# ==============================================================================
router = Router()

# ==============================================================================
# 8. MAIN MENU TEXT GENERATOR
# ==============================================================================
def text_main_menu(user: Dict[str, Any]) -> str:
    name = user.get("name", "User")
    credits = user.get("credits", 0)
    refs = user.get("total_refs", 0)
    slots = len(user.get("groups", []))
    
    return (
        f"╔════════════════════════════════╗\n"
        f"     🏆 <b>𝐒𝐀𝐁𝐁𝐈𝐑 𝐗𝐘𝐙 𝐆𝐋𝐎𝐑𝐘</b> 🏆\n"
        f"╚════════════════════════════════╝\n\n"
        f"👋 ʜᴇʟʟᴏ, <b>{name}</b>!\n"
        f"💎 ʏᴏᴜʀ ᴘʀᴇᴍɪᴜᴍ ᴀᴄᴄᴇꜱꜱ ɪꜱ ᴀᴄᴛɪᴠᴇ.\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 💰 <b>Balance :</b> <code>{credits} Credits</code>\n"
        f"┃ 🔗 <b>Referrals :</b> <code>{refs} Friends</code>\n"
        f"┃ 🤖 <b>Active Slots :</b> <code>{slots} / {MAX_SLOTS}</code>\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"🪙 <i>Earn 1 Coin per successful referral!</i>\n"
        f"🎁 <i>Refer 4 friends to get 4 Bots FREE!</i>"
    )

# ==============================================================================
# 9. USER HANDLERS (Start, Verify, Menu, Profile, Refer)
# ==============================================================================
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    ref_by = None
    if command.args and command.args.startswith("ref_") and len(command.args) > 4:
        try:
            ref_by = int(command.args[4:])
        except ValueError:
            pass

    user = upsert_user(
        uid=message.from_user.id,
        username=message.from_user.username,
        name=message.from_user.first_name,
        ref_by=ref_by
    )

    if user.get("is_banned"):
        return await message.answer("🚫 <b>You are banned from using this bot.</b>", parse_mode=ParseMode.HTML)

    if user.get("verified"):
        await message.answer(
            text_main_menu(user),
            reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID),
            parse_mode=ParseMode.HTML
        )
    else:
        await message.answer(
            text="🛡️ <b>𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃</b>\n\n"
                 "To use this bot, you must join our official channels.\n"
                 "👇 Join all channels below and click <b>VERIFY JOIN</b>.",
            reply_markup=kb_verify_channels(),
            parse_mode=ParseMode.HTML
        )

@router.callback_query(F.data == "action_verify")
async def cb_verify_join(callback: CallbackQuery):
    missing_channels = []
    for ch in CHANNELS:
        try:
            member = await callback.bot.get_chat_member(chat_id=ch["username"], user_id=callback.from_user.id)
            if member.status in ["left", "kicked"]:
                missing_channels.append(ch["name"])
        except Exception as e:
            print(f"[VERIFY ERROR] Could not verify {ch['username']}: {e}")
            missing_channels.append(ch["name"])

    if missing_channels:
        return await callback.answer(
            f"❌ You must join these channels:\n{', '.join(missing_channels)}",
            show_alert=True
        )

    user = get_user(callback.from_user.id)
    if not user.get("verified"):
        update_user(callback.from_user.id, verified=True)
        
        # Notify Referrer
        if user.get("referred_by"):
            try:
                await callback.bot.send_message(
                    chat_id=user["referred_by"],
                    text="🎉 <b>𝐍𝐄𝐖 𝐑𝐄𝐅𝐄𝐑𝐑𝐀𝐋!</b>\n\n"
                         "Someone joined using your referral link!\n"
                         f"🎁 You earned <b>+{REF_BONUS} Credit</b>.",
                    parse_mode=ParseMode.HTML
                )
            except Exception:
                pass # Referrer might have blocked bot

    updated_user = get_user(callback.from_user.id)
    await safe_edit(
        callback.message,
        text_main_menu(updated_user),
        kb_main_menu(callback.from_user.id == ADMIN_ID)
    )
    await callback.answer("✅ Verification Successful!")

@router.callback_query(F.data == "menu_back")
async def cb_menu_back(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user = get_user(callback.from_user.id)
    await safe_edit(
        callback.message,
        text_main_menu(user),
        kb_main_menu(callback.from_user.id == ADMIN_ID)
    )

@router.callback_query(F.data == "menu_profile")
async def cb_profile(callback: CallbackQuery):
    user = get_user(callback.from_user.id)
    join_date = datetime.fromtimestamp(user.get("join_date", time.time())).strftime("%d %b %Y")
    username = f"@{user.get('username')}" if user.get("username") else "None"
    
    text = (
        f"👤 <b>𝐘𝐎𝐔𝐑 𝐏𝐑𝐎𝐅𝐈𝐋𝐄</b>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 🆔 <b>User ID :</b> <code>{user.get('uid')}</code>\n"
        f"┃ 📛 <b>Username :</b> {username}\n"
        f"┃ 📝 <b>Name :</b> {user.get('name')}\n"
        f"┃ 📅 <b>Joined :</b> {join_date}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 💰 <b>Credits :</b> {user.get('credits', 0)}\n"
        f"┃ 🔗 <b>Referrals :</b> {user.get('total_refs', 0)}\n"
        f"┃ 🤖 <b>Bot Slots :</b> {len(user.get('groups', []))}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛"
    )
    await safe_edit(callback.message, text, kb_back())

@router.callback_query(F.data == "menu_refer")
async def cb_refer(callback: CallbackQuery):
    bot_info = await callback.bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{callback.from_user.id}"
    user = get_user(callback.from_user.id)
    
    text = (
        f"🔗 <b>𝐘𝐎𝐔𝐑 𝐑𝐄𝐅𝐄𝐑𝐑𝐀𝐋 𝐋𝐈𝐍𝐊</b>\n\n"
        f"<code>{ref_link}</code>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 🎁 <b>Reward :</b> +{REF_BONUS} Credit / Join\n"
        f"┃ 🔗 <b>Total Refs :</b> {user.get('total_refs', 0)}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"💡 <i>Share this link with friends. When they join and verify, you both get rewards!</i>"
    )
    await safe_edit(callback.message, text, kb_back())

# ==============================================================================
# 10. LAUNCH BOT FLOW
# ==============================================================================
@router.callback_query(F.data == "menu_launch")
async def cb_launch_start(callback: CallbackQuery):
    user = get_user(callback.from_user.id)
    
    if len(user.get("groups", [])) >= MAX_SLOTS:
        return await callback.answer(f"❌ You have reached the maximum limit of {MAX_SLOTS} slots.", show_alert=True)
        
    if user.get("credits", 0) < LAUNCH_COST:
        return await callback.answer(
            f"❌ Insufficient Credits!\n\nYou need {LAUNCH_COST} credits to launch bots.\nYour balance: {user.get('credits', 0)}",
            show_alert=True
        )
        
    await safe_edit(
        callback.message,
        text="🌍 <b>𝐒𝐄𝐋𝐄𝐂𝐓 𝐑𝐄𝐆𝐈𝐎𝐍</b>\n\nPlease select the region for your guild bots:",
        reply_markup=kb_region_select()
    )

@router.callback_query(F.data.startswith("launch_region_"))
async def cb_launch_region(callback: CallbackQuery, state: FSMContext):
    region = callback.data.split("_")[2]
    await state.update_data(launch_region=region)
    await state.set_state(UserStates.waiting_for_guild)
    
    await safe_edit(
        callback.message,
        text=f"✅ <b>Region Selected:</b> {region}\n\n"
             f"🏰 <b>𝐄𝐍𝐓𝐄𝐑 𝐆𝐔𝐈𝐋𝐃 𝐈𝐃</b>\n\n"
             f"Please type your numeric Guild ID (e.g., <code>3101807266</code>):",
        reply_markup=kb_back()
    )

@router.message(UserStates.waiting_for_guild)
async def msg_launch_guild(message: Message, state: FSMContext):
    guild_id = (message.text or "").strip()
    if not guild_id.isdigit() or len(guild_id) < 5:
        return await message.answer("❌ Invalid Guild ID. Please enter a valid numeric ID.")

    data = await state.get_data()
    region = data.get("launch_region", "BD")
    await state.clear()

    user = get_user(message.from_user.id)
    if user.get("credits", 0) < LAUNCH_COST:
        return await message.answer("❌ Not enough credits.", reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID))

    # Deduct Credits immediately
    update_user(message.from_user.id, credits=user["credits"] - LAUNCH_COST)
    
    status_msg = await message.answer(
        text=f"⚙️ <b>𝐈𝐍𝐈𝐓𝐈𝐀𝐋𝐈𝐙𝐈𝐍𝐆  𝐋𝐀𝐔𝐍𝐂𝐇...</b>\n\n"
             f"📍 Region: <code>{region}</code>\n"
             f"🏰 Guild ID: <code>{guild_id}</code>\n\n"
             f"⚪⚪⚪⚪ 0/4",
        parse_mode=ParseMode.HTML
    )

    if not APP_OK:
        # Refund if backend missing
        update_user(message.from_user.id, credits=user["credits"])
        return await status_msg.edit_text(
            text="❌ <b>BACKEND ERROR</b>\n\n"
                 "The core launch module (app.py) is missing or failed to load.\n"
                 f"<b>{LAUNCH_COST} Credits Refunded.</b>",
            reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID),
            parse_mode=ParseMode.HTML
        )

    # Launch Animation & API Call
    try:
        # Simulating progress animation
        for i in range(1, 5):
            await asyncio.sleep(0.8)
            bar = "🟢" * i + "⚪" * (4 - i)
            await status_msg.edit_text(
                text=f"⚙️ <b>𝐂𝐑𝐄𝐀𝐓𝐈𝐍𝐆  𝐀𝐂𝐂𝐎𝐔𝐍𝐓𝐒...</b>\n\n"
                     f"📍 Region: <code>{region}</code>\n"
                     f"🏰 Guild ID: <code>{guild_id}</code>\n\n"
                     f"{bar} {i}/4",
                parse_mode=ParseMode.HTML
            )
            
        # Call the actual app.py function
        accounts = await jxe_app.create_four_accounts(region, guild_id, LAUNCH_COST)
        
    except Exception as e:
        print(f"[LAUNCH EXCEPTION] {e}")
        accounts = []

    if not accounts:
        # Refund Logic
        update_user(message.from_user.id, credits=user["credits"])
        return await status_msg.edit_text(
            text="❌ <b>𝐋𝐀𝐔𝐍𝐂𝐇  𝐅𝐀𝐈𝐋𝐄𝐃!</b>\n\n"
                 "The backend could not create bots. Possible reasons:\n"
                 "• Guild is full\n"
                 "• Invalid Guild ID\n"
                 "• Free Fire server down\n\n"
                 f"<b>{LAUNCH_COST} Credits have been Refunded.</b>",
            reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID),
            parse_mode=ParseMode.HTML
        )

    # Success Logic
    group_data = {
        "slot_id": len(user.get("groups", [])) + 1,
        "guild_id": guild_id,
        "region": region,
        "uids": [str(a.get("uid")) for a in accounts],
        "names": [str(a.get("name") or a.get("nickname") or "Guest") for a in accounts],
        "launched_at": time.time()
    }
    
    groups = user.get("groups", [])
    groups.append(group_data)
    update_user(message.from_user.id, groups=groups)

    await status_msg.edit_text(
        text=f"✅ <b>𝐋𝐀𝐔𝐍𝐂𝐇  𝐒𝐔𝐂𝐂𝐄𝐒𝐒𝐅𝐔𝐋!</b> 🎉\n\n"
             f"🤖 <b>{len(accounts)} Bots</b> have been launched.\n"
             f"📍 Region: <code>{region}</code>\n"
             f"🏰 Guild ID: <code>{guild_id}</code>\n\n"
             f"🔄 <i>Bots are now connecting to BR matches...</i>",
        reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID),
        parse_mode=ParseMode.HTML
    )

# ==============================================================================
# 11. MY BOT (SLOTS MANAGEMENT)
# ==============================================================================
@router.callback_query(F.data == "menu_my_bot")
async def cb_my_bot(callback: CallbackQuery):
    user = get_user(callback.from_user.id)
    groups = user.get("groups", [])

    if not groups:
        return await safe_edit(
            callback.message,
            text="🤖 <b>𝐌𝐘  𝐁𝐎𝐓  𝐒𝐋𝐎𝐓𝐒</b>\n\n"
                 "❌ You haven't launched any bots yet.\n"
                 "Click <b>LAUNCH BOT</b> to get started.",
            reply_markup=kb_back()
        )

    kb_buttons = []
    row = []
    for idx, group in enumerate(groups):
        btn_text = f"🎰 𝐒𝐋𝐎𝐓 {idx+1} ({group.get('region', 'BD')})"
        row.append(InlineKeyboardButton(text=btn_text, callback_data=f"slot_view_{idx}"))
        if len(row) == 2:
            kb_buttons.append(row)
            row = []
    if row:
        kb_buttons.append(row)
        
    kb_buttons.append([InlineKeyboardButton(text="◀️  𝐁𝐀𝐂𝐊  ◀️", callback_data="menu_back")])

    await safe_edit(
        callback.message,
        text="🤖 <b>𝐌𝐘  𝐁𝐎𝐓  𝐒𝐋𝐎𝐓𝐒</b>\n\nSelect a slot below to view bot details:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons)
    )

@router.callback_query(F.data.startswith("slot_view_"))
async def cb_slot_details(callback: CallbackQuery):
    idx = int(callback.data.split("_")[2])
    user = get_user(callback.from_user.id)
    groups = user.get("groups", [])
    
    if idx >= len(groups):
        return await callback.answer("Slot not found.", show_alert=True)
        
    group = groups[idx]
    text = (
        f"📦 <b>𝐒𝐋𝐎𝐓 {idx+1} 𝐃𝐄𝐓𝐀𝐈𝐋𝐒</b>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 📍 <b>Region :</b> {group.get('region')}\n"
        f"┃ 🏰 <b>Guild ID :</b> <code>{group.get('guild_id')}</code>\n"
        f"┃ ⏱️ <b>Launched :</b> {datetime.fromtimestamp(group.get('launched_at', time.time())).strftime('%d %b %H:%M')}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"🤖 <b>𝐆𝐄𝐍𝐄𝐑𝐀𝐓𝐄𝐃  𝐁𝐎𝐓𝐒</b>\n\n"
    )
    
    uids = group.get("uids", [])
    names = group.get("names", [])
    
    for i in range(len(uids)):
        uid = uids[i]
        name = names[i] if i < len(names) else "Unknown"
        
        # Fetch Live Status from app.py
        if APP_OK:
            live_data = jxe_app.bot_state.get_account(uid)
            status = live_data.get("status", "CONNECTING")
            matches = live_data.get("matches_played", 0)
            glory = live_data.get("clan_glory", 0)
            text += (
                f"┏ 🆔 <b>UID:</b> <code>{uid}</code>\n"
                f"┃ 🏷️ <b>Name:</b> {name}\n"
                f"┃ 🟢 <b>Status:</b> {status}\n"
                f"┃ ⚔️ <b>Matches:</b> {matches}\n"
                f"┗ 🏆 <b>Glory:</b> {glory}\n\n"
            )
        else:
            text += f"🆔 <code>{uid}</code> | 🏷️ {name}\n"

    await safe_edit(callback.message, text, kb_back("menu_my_bot"))

# ==============================================================================
# 12. COUPON SYSTEM
# ==============================================================================
@router.callback_query(F.data == "menu_coupon")
async def cb_coupon_menu(callback: CallbackQuery, state: FSMContext):
    await state.set_state(UserStates.waiting_for_coupon)
    await safe_edit(
        callback.message,
        text="🎟️ <b>𝐀𝐏𝐏𝐋𝐘  𝐂𝐎𝐔𝐏𝐎𝐍</b>\n\nPlease send your coupon code:",
        reply_markup=kb_back()
    )

@router.message(UserStates.waiting_for_coupon)
async def msg_apply_coupon(message: Message, state: FSMContext):
    code = (message.text or "").strip().upper()
    await state.clear()
    
    coupons = load_json(COUPONS_FILE)
    if code not in coupons:
        return await message.answer("❌ Invalid coupon code.", reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID))
        
    cp = coupons[code]
    if cp.get("used_by") and not cp.get("inf"):
        return await message.answer("❌ This coupon has already been used.", reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID))

    user = get_user(message.from_user.id)
    new_balance = user.get("credits", 0) + cp["credits"]
    update_user(message.from_user.id, credits=new_balance)
    
    if not cp.get("inf"):
        cp["used_by"] = message.from_user.id
        cp["used_at"] = time.time()
        save_json(COUPONS_FILE, coupons)

    await message.answer(
        text=f"✅ <b>𝐂𝐎𝐔𝐏𝐎𝐍  𝐀𝐏𝐏𝐋𝐈𝐄𝐃!</b>\n\n"
             f"🎁 <b>+{cp['credits']} Credits</b> added to your account.\n"
             f"💰 <b>New Balance:</b> {new_balance}",
        reply_markup=kb_main_menu(message.from_user.id == ADMIN_ID),
        parse_mode=ParseMode.HTML
    )

# ==============================================================================
# 13. ADMIN PANEL & FEATURES
# ==============================================================================
@router.callback_query(F.data == "admin_main")
async def cb_admin_main(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    await safe_edit(
        callback.message,
        text="👑 <b>𝐀𝐃𝐌𝐈𝐍 𝐏𝐀𝐍𝐄𝐋</b>\n\nSelect an option below:",
        reply_markup=kb_admin_panel()
    )

# --- Admin: Stats ---
@router.callback_query(F.data == "admin_stats")
async def cb_admin_stats(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    
    users = get_all_users()
    total_users = len(users)
    total_credits = sum(u.get("credits", 0) for u in users.values())
    total_bots = sum(sum(len(g.get("uids", [])) for g in u.get("groups", [])) for u in users.values())
    uptime = format_time(time.time() - BOT_START_TIME)
    
    text = (
        f"📊 <b>𝐁𝐎𝐓  𝐒𝐓𝐀𝐓𝐈𝐒𝐓𝐈𝐂𝐒</b>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 👥 <b>Total Users :</b> {total_users}\n"
        f"┃ 💰 <b>Credits in System :</b> {total_credits}\n"
        f"┃ 🤖 <b>Total Bots Launched :</b> {total_bots}\n"
        f"┃ ⏱️ <b>Uptime :</b> {uptime}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛"
    )
    await safe_edit(callback.message, text, kb_back("admin_main"))

# --- Admin: Users List ---
@router.callback_query(F.data == "admin_users_list")
async def cb_admin_users(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    
    users = get_all_users()
    kb_buttons = []
    
    # Sort by credits desc
    sorted_users = sorted(users.items(), key=lambda x: x[1].get("credits", 0), reverse=True)
    
    for uid, u in sorted_users[:30]: # Limit to 30 for UI
        name = u.get("name", "User")[:10]
        credits = u.get("credits", 0)
        kb_buttons.append([
            InlineKeyboardButton(text=f"👤 {name} | 💰 {credits}", callback_data=f"admin_usr_{uid}")
        ])
        
    kb_buttons.append([InlineKeyboardButton(text="◀️  𝐁𝐀𝐂𝐊  ◀️", callback_data="admin_main")])
    
    await safe_edit(
        callback.message,
        text=f"👥 <b>𝐔𝐒𝐄𝐑  𝐌𝐀𝐍𝐀𝐆𝐄𝐌𝐄𝐍𝐓</b>\n\nTop {len(kb_buttons)-1} users:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons)
    )

@router.callback_query(F.data.startswith("admin_usr_"))
async def cb_admin_user_detail(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    uid = int(callback.data.split("_")[2])
    u = get_user(uid)
    
    if not u:
        return await callback.answer("User not found.")
        
    text = (
        f"👤 <b>𝐔𝐒𝐄𝐑  𝐃𝐄𝐓𝐀𝐈𝐋𝐒</b>\n\n"
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┃ 🆔 <b>ID :</b> <code>{uid}</code>\n"
        f"┃ 📝 <b>Name :</b> {u.get('name')}\n"
        f"┃ 📛 <b>Username :</b> @{u.get('username', 'None')}\n"
        f"┃ 💰 <b>Credits :</b> {u.get('credits', 0)}\n"
        f"┃ 🤖 <b>Slots :</b> {len(u.get('groups', []))}\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━┛"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 𝐆𝐑𝐀𝐍𝐓 𝐂𝐑𝐄𝐃𝐈𝐓𝐒", callback_data=f"admin_grant_{uid}")],
        [InlineKeyboardButton(text="◀️ 𝐁𝐀𝐂𝐊", callback_data="admin_users_list")]
    ])
    
    await safe_edit(callback.message, text, kb)

@router.callback_query(F.data.startswith("admin_grant_"))
async def cb_admin_grant_prompt(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    uid = int(callback.data.split("_")[2])
    
    await state.update_data(target_uid=uid)
    await state.set_state(AdminStates.waiting_for_grant_amount)
    
    await safe_edit(
        callback.message,
        text=f"💰 <b>𝐆𝐑𝐀𝐍𝐓  𝐂𝐑𝐄𝐃𝐈𝐓𝐒</b>\n\n"
             f"Enter the amount of credits to grant to <code>{uid}</code>:\n"
             f"(Send a number, e.g., <code>50</code>)",
        reply_markup=kb_back(f"admin_usr_{uid}")
    )

@router.message(AdminStates.waiting_for_grant_amount)
async def msg_admin_grant(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    try:
        amount = int(message.text.strip())
        if amount <= 0: raise ValueError
    except ValueError:
        return await message.answer("❌ Invalid amount. Send a positive number.")
        
    data = await state.get_data()
    uid = data.get("target_uid")
    await state.clear()
    
    u = get_user(uid)
    if not u: return await message.answer("❌ User not found.")
    
    new_bal = u.get("credits", 0) + amount
    update_user(uid, credits=new_bal)
    
    await message.answer(
        text=f"✅ Successfully granted <b>{amount}</b> credits to <code>{uid}</code>.",
        reply_markup=kb_admin_panel(),
        parse_mode=ParseMode.HTML
    )
    
    # Notify User
    try:
        await message.bot.send_message(
            chat_id=uid,
            text=f"🎁 <b>𝐀𝐃𝐌𝐈𝐍  𝐆𝐈𝐅𝐓</b>\n\n"
                 f"Admin has gifted you <b>+{amount} Credits</b>!\n"
                 f"💰 <b>New Balance:</b> {new_bal}",
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        print(f"Could not notify user {uid}: {e}")

# --- Admin: Broadcast ---
@router.callback_query(F.data == "admin_broadcast")
async def cb_admin_broadcast(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.waiting_for_broadcast_msg)
    await safe_edit(
        callback.message,
        text="📢 <b>𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓</b>\n\nSend the message you want to broadcast to all users:",
        reply_markup=kb_back("admin_main")
    )

@router.message(AdminStates.waiting_for_broadcast_msg)
async def msg_admin_broadcast(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    users = get_all_users()
    success = 0
    failed = 0
    
    status_msg = await message.answer(f"⏳ Broadcasting to {len(users)} users...")
    
    for uid in users.keys():
        try:
            await message.bot.copy_message(
                chat_id=int(uid),
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )
            success += 1
            await asyncio.sleep(0.05) # Prevent flood limits
        except Exception:
            failed += 1
            
    await status_msg.edit_text(
        text=f"✅ <b>𝐁𝐑𝐎𝐀𝐃𝐂𝐀𝐒𝐓  𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄</b>\n\n"
             f"🟢 Success: {success}\n"
             f"🔴 Failed: {failed}",
        reply_markup=kb_admin_panel(),
        parse_mode=ParseMode.HTML
    )

# --- Admin: Generate Coupons ---
@router.callback_query(F.data == "admin_gen_coupon")
async def cb_admin_gen_coupon(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    await state.set_state(AdminStates.waiting_for_coupon_code)
    await safe_edit(
        callback.message,
        text="🎟️ <b>𝐆𝐄𝐍𝐄𝐑𝐀𝐓𝐄  𝐂𝐎𝐔𝐏𝐎𝐍</b>\n\n"
             "Enter a custom coupon code (e.g., <code>SABBIR50</code>) or type <code>RANDOM</code>:",
        reply_markup=kb_back("admin_main")
    )

@router.message(AdminStates.waiting_for_coupon_code)
async def msg_admin_coupon_code(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    code = message.text.strip().upper()
    if not code: return
    
    if code == "RANDOM":
        code = "SABBIR-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
        
    await state.update_data(coupon_code=code)
    await state.set_state(AdminStates.waiting_for_coupon_credits)
    
    await message.answer(
        text=f"✅ Code: <code>{code}</code>\n\n💰 Enter the credit amount for this coupon:",
        parse_mode=ParseMode.HTML
    )

@router.message(AdminStates.waiting_for_coupon_credits)
async def msg_admin_coupon_credits(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    try:
        credits = int(message.text.strip())
        if credits <= 0: raise ValueError
    except ValueError:
        return await message.answer("❌ Invalid amount.")
        
    await state.update_data(coupon_credits=credits)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 USE ONLY", callback_data="admin_cp_1")],
        [InlineKeyboardButton(text="♾️ UNLIMITED", callback_data="admin_cp_inf")]
    ])
    
    await message.answer(
        text="🎟️ Select the usage limit for this coupon:",
        reply_markup=kb
    )

@router.callback_query(F.data.startswith("admin_cp_"))
async def cb_admin_coupon_finalize(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    
    is_inf = callback.data == "admin_cp_inf"
    data = await state.get_data()
    
    code = data.get("coupon_code")
    credits = data.get("coupon_credits")
    await state.clear()
    
    if not code or not credits:
        return await callback.answer("Session expired. Try again.")
        
    coupons = load_json(COUPONS_FILE)
    coupons[code] = {
        "credits": credits,
        "inf": is_inf,
        "used_by": None,
        "created_at": time.time()
    }
    save_json(COUPONS_FILE, coupons)
    
    await safe_edit(
        callback.message,
        text=f"✅ <b>𝐂𝐎𝐔𝐏𝐎𝐍  𝐂𝐑𝐄𝐀𝐓𝐄𝐃</b>\n\n"
             f"🎟️ Code: <code>{code}</code>\n"
             f"💰 Credits: {credits}\n"
             f"🔢 Usage: {'Unlimited' if is_inf else '1 Time Only'}",
        reply_markup=kb_admin_panel()
    )

# ==============================================================================
# 14. GLOBAL ERROR HANDLER
# ==============================================================================
async def global_error_handler(event: ErrorEvent):
    print(f"\n{'='*60}")
    print(f"[UNHANDLED ERROR] {type(event.exception).__name__}: {event.exception}")
    traceback.print_exception(type(event.exception), event.exception, event.exception.__traceback__)
    print(f"{'='*60}\n")
    return True # Mark as handled to prevent crash

# ==============================================================================
# 15. BOT STARTUP & MAIN LOOP
# ==============================================================================
async def set_bot_commands(bot: Bot):
    commands = [
        BotCommand(command="start", description="🚀 Start the bot & open main menu"),
        BotCommand(command="help", description="📞 Get support & help"),
    ]
    await bot.set_my_commands(commands, scope=BotCommandScopeDefault())

async def main():
    print("[STARTUP] Initializing Bot...")
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    dp.errors.register(global_error_handler)

    # Start Health Check Web Server (for Railway/Render)
    try:
        from aiohttp import web
        app = web.Application()
        app.router.add_get("/", lambda r: web.Response(text="Bot is running perfectly!"))
        app.router.add_get("/health", lambda r: web.Response(text="OK"))
        
        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.environ.get("PORT", 8080))
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
        print(f"[HEALTH] Web server running on port {port}")
    except Exception as e:
        print(f"[HEALTH ERROR] {e}")

    # Set commands & Start Polling
    try:
        await set_bot_commands(bot)
        print("[STARTUP] Bot is polling for updates...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except Exception as e:
        print(f"[FATAL ERROR] {e}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("[SHUTDOWN] Bot stopped.")
