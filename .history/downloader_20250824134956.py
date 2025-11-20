from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

api_id = 27711221
api_hash = "7784652cb707f4b3a0bf751023b98a6c"
bot_token = "YOUR_BOT_TOKEN"

app = Client("downloader_bot", api_id=api_id, api_hash=api_hash, bot_token=bot_token)

@app.on_message(filters.video | filters.document)
async def add_download_button(client, message):
    await message.reply_text(
        "👇 Click below to download this file:",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("⬇️ Download", callback_data=f"download_{message.id}")]]
        )
    )

@app.on_callback_query()
async def handle_download(client, callback_query):
    if callback_query.data.startswith("download_"):
        msg_id = int(callback_query.data.split("_")[1])
        chat_id = callback_query.message.chat.id
        msg = await client.get_messages(chat_id, msg_id)

        if msg.video or msg.document:
            file_path = await msg.download(file_name="./downloads/")
            await callback_query.message.reply_text(f"✅ Downloaded: {file_path}")

app.run()
