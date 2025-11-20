from telethon import TelegramClient
import re
import os
import asyncio

# === Apne credentials dalna yaha ===
api_id = 27711221
api_hash = "7784652cb707f4b3a0bf751023b98a6c"

# Session name
client = TelegramClient("downloader_session", api_id, api_hash)

# Progress callback function
def progress(current, total):
    percent = (current / total) * 100
    print(f"\rDownloading... {percent:.2f}% ({current}/{total} bytes)", end="")

async def download_from_link(link):
    # Link parse karna
    match = re.match(r"https://t\.me/([^/]+)/(\d+)", link)
    if not match:
        print("❌ Invalid or unsupported Telegram message link.")
        return

    chat = match.group(1)
    message_id = int(match.group(2))

    try:
        # Connect
        await client.start()

        # Message fetch karna
        message = await client.get_messages(chat, ids=message_id)

        if message and message.media:
            filename = await client.download_media(message, progress_callback=progress)
            print(f"\n✅ Download complete! File saved as: {filename}")
        else:
            print("❌ No downloadable media found in this message.")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    link = input("🔗 Enter Telegram file/message link: ")
    with client:
        client.loop.run_until_complete(download_from_link(link))
