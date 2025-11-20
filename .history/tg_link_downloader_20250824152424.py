from telethon import TelegramClient
import os
import re
import asyncio

# Apna API ID aur HASH yaha daal
api_id = 27711221
api_hash = '7784652cb707f4b3a0bf751023b98a6c'

# Session banayenge (automatic login ke liye)
client = TelegramClient('session_name', api_id, api_hash)

# Regex to parse message link
link_pattern = re.compile(r'https://t\.me/([^/]+)/(\d+)')

# Progress callback function
def progress_callback(received, total):
    percent = (received / total) * 100
    print(f"\rDownloading... {percent:.2f}%", end="")

async def main():
    link = input("Enter Telegram message link: ")

    match = link_pattern.match(link)
    if not match:
        print("Invalid link format!")
        return

    chat = match.group(1)
    msg_id = int(match.group(2))

    try:
        message = await client.get_messages(chat, ids=msg_id)
        if not message or not message.media:
            print("No downloadable file found in this message.")
            return

        os.makedirs("downloads", exist_ok=True)

        print(f"Processing: {link}")
        file_path = await message.download_media(file="downloads/", progress_callback=progress_callback)

        print(f"\n✅ Downloaded: {file_path}")

    except Exception as e:
        print(f"Error: {e}")

with client:
    client.loop.run_until_complete(main())
