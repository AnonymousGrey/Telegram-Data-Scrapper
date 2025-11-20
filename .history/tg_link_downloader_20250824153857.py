import os
import asyncio
import re
from pyrogram import Client
from pyrogram.errors import PeerIdInvalid

# ====== CONFIG ======
API_ID = 27711221
API_HASH = "7784652cb707f4b3a0bf751023b98a6c"
SESSION_NAME = "downloader_session"
DOWNLOAD_DIR = "./downloads"
CHUNK_SIZE = 1024 * 1024 * 2   # 2 MB
# ====================

# Regex patterns to handle public & internal Telegram links
LINK_PATTERNS = [
    re.compile(r"^https?://t(?:elegram)?\.me/([a-zA-Z0-9_]+)(?:/\d+)?/(\d+)$"),
    re.compile(r"^https?://t(?:elegram)?\.me/c/(\d+)/(\d+)$"),
]

def normalize_link(link: str):
    return link.strip().rstrip("/")

def parse_message_link(link: str):
    link = normalize_link(link)
    for pat in LINK_PATTERNS:
        m = pat.match(link)
        if m:
            if "/c/" in link:
                chat_id = int(f"-100{m.group(1)}")
                msg_id = int(m.group(2))
                return {"type": "internal", "chat_id": chat_id, "msg_id": msg_id}
            else:
                username = m.group(1)
                msg_id = int(m.group(2))
                return {"type": "public", "username": username, "msg_id": msg_id}
    raise ValueError("Invalid or unsupported Telegram message link.")

# ---------- PROGRESS CALLBACK ----------
def progress_callback(current, total):
    if total == 0:
        print(f"\rDownloading... {current} bytes", end="", flush=True)
        return
    percent = (current / total) * 100
    bar_len = 30
    filled = int(bar_len * current // total)
    bar = "█" * filled + "-" * (bar_len - filled)
    print(f"\r[{bar}] {percent:5.1f}% ({current/1024/1024:.2f} MB / {total/1024/1024:.2f} MB)", end="", flush=True)

async def download_from_link(client: Client, link: str):
    info = parse_message_link(link)
    chat_id = info.get("chat_id") or info.get("username")
    msg_id = info["msg_id"]

    try:
        msg = await client.get_messages(chat_id, msg_id)
    except PeerIdInvalid:
        raise ValueError("Invalid chat or message ID. Pehle Telegram app se check karo.")

    if not msg or not (msg.media or msg.document):
        raise FileNotFoundError("Media/file is message me nahi mila.")

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    print("Downloading file...")
    file_path = await client.download_media(
        msg,
        file=DOWNLOAD_DIR,
        progress=progress_callback,
        block_size=CHUNK_SIZE  # ⚡ Fast download
    )
    print("\nDone ✅")
    return file_path

# ---------- MAIN ----------
async def main():
    links = []
    print("Paste Telegram message links (one per line). Empty line to start download.")
    while True:
        try:
            line = input().strip()
        except EOFError:
            break
        if not line:
            break
        links.append(line)

    if not links:
        print("Koi link paste nahi kiya. Exiting.")
        return

    async with Client(SESSION_NAME, API_ID, API_HASH) as client:
        results = []
        errors_list = []
        for link in links:
            print(f"\nProcessing: {link}")
            try:
                file = await download_from_link(client, link)
                print(f"Saved: {file}")
                results.append(file)
            except Exception as e:
                print(f"Error: {e}")
                errors_list.append((link, str(e)))

        print("\n=== SUMMARY ===")
        if results:
            print("Downloaded files:")
            for f in results:
                print(" -", f)
        if errors_list:
            print("\nFailed links:")
            for link, err in errors_list:
                print(f" - {link} -> {err}")

if __name__ == "__main__":
    asyncio.run(main())
