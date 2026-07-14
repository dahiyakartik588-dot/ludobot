"""
Ludo Telegram Bot - skeleton
Requires: python-telegram-bot>=22, Pillow
Put your bot token in BOT_TOKEN below (or set env var TELEGRAM_BOT_TOKEN).

Run: python3 bot.py
"""

import os
import logging
import threading
from dataclasses import dataclass, field

from flask import Flask

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

from ludo_logic import LudoGame, COLORS
from render_state import render_game
import persistence

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("ludo_bot")

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "8721816353:AAFKiOaYfPHpKRDsM7tsSHGL6xAqPcQuW6E")

BOARD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "boards")
os.makedirs(BOARD_DIR, exist_ok=True)

# --- Keep-alive web server (so Render's free "web service" tier can host this) ---
flask_app = Flask(__name__)


@flask_app.route("/")
def home():
    return "Ludo bot is running!"


def run_flask():
    port = int(os.environ.get("PORT", 10000))
    flask_app.run(host="0.0.0.0", port=port)

COLOR_EMOJI = {"red": "🔴", "green": "🟢", "yellow": "🟡", "blue": "🔵"}


@dataclass
class GameSession:
    chat_id: int
    host_id: int
    state: str = "lobby"          # "lobby" or "playing"
    join_order: list = field(default_factory=list)   # list of (user_id, display_name)
    color_of: dict = field(default_factory=dict)      # user_id -> color
    game: LudoGame = None
    board_msg_id: int = None

    def assign_color(self, user_id, name):
        if len(self.join_order) >= 4:
            return None
        color = COLORS[len(self.join_order)]
        self.join_order.append((user_id, name))
        self.color_of[user_id] = color
        return color

    def current_user_id(self):
        current_color = self.game.current_color
        for uid, color in self.color_of.items():
            if color == current_color:
                return uid
        return None


# chat_id -> GameSession
SESSIONS = {}


def persist(session):
    try:
        persistence.save_session(session)
    except Exception:
        logger.exception("Failed to persist session for chat %s", session.chat_id)


def lobby_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Join Game", callback_data="join")],
        [InlineKeyboardButton("Start Game", callback_data="start")],
    ])


def roll_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🎲 Roll Dice", callback_data="roll")]])


def token_choice_keyboard(movable):
    row = [InlineKeyboardButton(f"Token {i+1}", callback_data=f"move:{i}") for i in movable]
    return InlineKeyboardMarkup([row])


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎲 Ludo Bot Commands\n\n"
        "/newgame — Start a new game in this chat (2-4 players)\n"
        "/endgame — End the current game\n"
        "/help — Show this message\n\n"
        "How to play:\n"
        "1. Someone sends /newgame\n"
        "2. Others tap Join (up to 4 players)\n"
        "3. The host taps Start\n"
        "4. On your turn, tap Roll Dice — if you have multiple legal moves, "
        "you'll be asked which token to move\n"
        "5. Roll a 6 to leave your yard, capture opponents by landing on them, "
        "get all 4 tokens home to win!"
    )


async def newgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id in SESSIONS and SESSIONS[chat_id].state == "playing":
        await update.message.reply_text("A game is already in progress in this chat.")
        return
    session = GameSession(chat_id=chat_id, host_id=update.effective_user.id)
    SESSIONS[chat_id] = session
    name = update.effective_user.first_name
    color = session.assign_color(update.effective_user.id, name)
    persist(session)
    await update.message.reply_text(
        f"🎲 New Ludo game started by {name}!\n"
        f"{COLOR_EMOJI[color]} {name} joined as {color}.\n\n"
        f"Tap Join to play (2-4 players), then the host taps Start.",
        reply_markup=lobby_keyboard(),
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = query.message.chat_id
    user = query.from_user
    session = SESSIONS.get(chat_id)

    if session is None:
        await query.answer("No active game. Use /newgame to start one.", show_alert=True)
        return

    data = query.data

    # --- Lobby actions ---
    if data == "join":
        if session.state != "lobby":
            await query.answer("Game already started.", show_alert=True)
            return
        if user.id in session.color_of:
            await query.answer("You already joined.", show_alert=True)
            return
        color = session.assign_color(user.id, user.first_name)
        if color is None:
            await query.answer("Game is full (max 4 players).", show_alert=True)
            return
        await query.answer(f"Joined as {color}!")
        persist(session)
        joined_list = "\n".join(f"{COLOR_EMOJI[c]} {n}" for (_, n), c in
                                 zip(session.join_order, [session.color_of[u] for u, _ in session.join_order]))
        await query.edit_message_text(
            f"🎲 Ludo Lobby\n\n{joined_list}\n\nTap Join to play (2-4 players), then the host taps Start.",
            reply_markup=lobby_keyboard(),
        )
        return

    if data == "start":
        if session.state != "lobby":
            await query.answer("Game already started.", show_alert=True)
            return
        if user.id != session.host_id:
            await query.answer("Only the host can start the game.", show_alert=True)
            return
        if len(session.join_order) < 2:
            await query.answer("Need at least 2 players to start.", show_alert=True)
            return
        colors_in_order = [session.color_of[uid] for uid, _ in session.join_order]
        session.game = LudoGame(colors_in_order)
        session.state = "playing"
        persist(session)
        await query.answer("Game started!")
        await query.edit_message_text("Game started! 🎉")
        await post_turn(context, session)
        return

    # --- In-game actions ---
    if session.state != "playing":
        await query.answer("Game hasn't started yet.", show_alert=True)
        return

    current_uid = session.current_user_id()

    if data == "roll":
        if user.id != current_uid:
            await query.answer("It's not your turn.", show_alert=True)
            return
        roll = session.game.roll_dice()
        movable = session.game.movable_tokens(session.game.current_color, roll)
        await query.answer(f"You rolled a {roll}!")

        if not movable:
            session.game.advance_turn(extra_turn=False)
            persist(session)
            await post_turn(context, session, prefix=f"🎲 Rolled {roll} — no valid moves, turn passes.\n\n")
            return

        if len(movable) == 1:
            await do_move(context, session, movable[0], roll)
        else:
            await update_game_message(
                context, session,
                f"🎲 Rolled {roll} — choose a token to move:",
                token_choice_keyboard(movable),
            )
        return

    if data.startswith("move:"):
        if user.id != current_uid:
            await query.answer("It's not your turn.", show_alert=True)
            return
        token_idx = int(data.split(":")[1])
        roll = session.game.last_roll
        await query.answer()
        await do_move(context, session, token_idx, roll)
        return


async def do_move(context, session: GameSession, token_idx: int, roll: int):
    color = session.game.current_color
    token = session.game.players[color].tokens[token_idx]
    result = session.game.move_token(color, token_idx, roll)

    prefix = f"{COLOR_EMOJI[color]} moved token {token_idx + 1} (rolled {roll}).\n"
    if result["captured"]:
        cap_names = ", ".join(f"{COLOR_EMOJI[c]}" for c, _ in result["captured"])
        prefix += f"💥 Captured: {cap_names} sent home!\n"
    if result["finished"]:
        prefix += "🏁 Token reached home!\n"

    if session.game.winner:
        caption = prefix + f"\n🏆 {COLOR_EMOJI[session.game.winner]} wins the game!"
        session.state = "finished"
        persistence.delete_session(session.chat_id)
        await update_game_message(context, session, caption, keyboard=None)
        return

    prefix += "\n"
    session.game.advance_turn(extra_turn=result["extra_turn"])
    persist(session)
    await post_turn(context, session, prefix=prefix)


async def update_game_message(context, session: GameSession, caption: str, keyboard=None):
    """Edit the existing board photo+caption+buttons in place, or send a new one
    the first time (or if the old message can no longer be edited)."""
    path = render_game(session.game, out_path=os.path.join(BOARD_DIR, f"ludo_board_{session.chat_id}.png"))

    if session.board_msg_id:
        try:
            with open(path, "rb") as f:
                await context.bot.edit_message_media(
                    chat_id=session.chat_id,
                    message_id=session.board_msg_id,
                    media=InputMediaPhoto(f, caption=caption),
                    reply_markup=keyboard,
                )
            persist(session)
            return
        except Exception:
            logger.warning("Could not edit existing board message, sending a new one.", exc_info=True)

    with open(path, "rb") as f:
        msg = await context.bot.send_photo(session.chat_id, f, caption=caption, reply_markup=keyboard)
    session.board_msg_id = msg.message_id
    persist(session)


async def post_turn(context, session: GameSession, prefix: str = ""):
    current_color = session.game.current_color
    current_name = next(n for uid, n in session.join_order if session.color_of[uid] == current_color)
    caption = f"{prefix}{COLOR_EMOJI[current_color]} {current_name}'s turn — roll the dice!"
    await update_game_message(context, session, caption, roll_keyboard())


async def endgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id in SESSIONS:
        del SESSIONS[chat_id]
        persistence.delete_session(chat_id)
        await update.message.reply_text("Game ended.")
    else:
        await update.message.reply_text("No active game to end.")


def main():
    if BOT_TOKEN == "PUT_YOUR_BOT_TOKEN_HERE":
        raise SystemExit("Set your bot token: edit BOT_TOKEN in bot.py or set TELEGRAM_BOT_TOKEN env var.")
    global SESSIONS
    try:
        SESSIONS = persistence.load_all_sessions(GameSession, LudoGame)
        if SESSIONS:
            logger.info("Restored %d game session(s) from disk.", len(SESSIONS))
    except Exception:
        logger.exception("Failed to load saved sessions, starting fresh.")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("newgame", newgame))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("endgame", endgame))
    app.add_handler(CallbackQueryHandler(button_handler))

    threading.Thread(target=run_flask, daemon=True).start()
    logger.info("Keep-alive web server started.")

    logger.info("Ludo bot starting (polling)...")
    app.run_polling()


if __name__ == "__main__":
    main()
