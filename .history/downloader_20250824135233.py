from telethon import TelegramClient

# Yaha apna API ID aur API Hash dal
api_id = 27711221
api_hash = "7784652cb707f4b3a0bf751023b98a6c"

# Session name: ek file ban jaayegi login ke baad
client = TelegramClient("downloader_session", api_id, api_hash)

async def main():
    # Example: ek public channel se last 10 messages le
    chat = "telegram"   # public channel ka username (@ ke bina)
    messages = await client.get_messages(chat, limit=10)

    for msg in messages:
        if msg.file:  # Agar message me koi file hai
            path = await msg.download_media(file="./downloads/")
            print("Downloaded:", path)

with client:
    client.loop.run_until_complete(main())
