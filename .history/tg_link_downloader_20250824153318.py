import re
import os
import asyncio
from telethon import TelegramClient, errors
from telethon.tl.functions.channels import JoinChannelRequest

# ====== CONFIG ======
API_ID = 27711221
API_HASH = "7784652cb707f4b3a0bf751023b98a6c"
SESSION_NAME = "downloader_session"
DOWNLOAD_DIR = "./downloads"
CHUNK_SIZE = 1024 * 1024 * 2   # ⚡ 2 MB chunks for faster download
# ====================

# Regex patterns to handle 2 or 3 segment public links, and /c/ internal links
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

async def ensure_entity(client: TelegramClient, info: dict):
    if info["type"] == "public":
        username = info["username"]
        try:
            entity = await client.get_entity(username)
        except (errors.UsernameInvalidError, errors.UsernameNotOccupiedError):
            raise ValueError("Username link invalid ya exist nahi karta.")
        except errors.ChannelPrivateError:
            try:
                await client(JoinChannelRequest(username))
                entity = await client.get_entity(username)
            except Exception as e:
                raise PermissionError("Channel private hai ya join required. Pehle Telegram app se join karo.") from e
        return entity
    else:
        chat_id = info["chat_id"]
        try:
            entity = await client.get_entity(chat_id)
        except Exception as e:
            raise PermissionError("Private group/channel. Access nahi hai. Pehle Telegram app se join karo.") from e
        return entity

# ---------- PROGRESS CALLBACK ----------
def progress_callback(received_bytes, total_bytes):
    if total_bytes <= 0:
        print(f"\rDownloading... {received_bytes} bytes", end="", flush=True)
        return
    percent = (received_bytes / total_bytes) * 100
    bar_len = 30
    filled = int(bar_len * received_bytes // total_bytes)
    bar = "█" * filled + "-" * (bar_len - filled)
    speed = received_bytes / 1024 / 1024
    total = total_bytes / 1024 / 1024
    print(f"\r[{bar}] {percent:5.1f}% ({speed:.2f} MB / {total:.2f} MB)", end="", flush=True)

# ---------- DOWNLOAD ----------
async def download_from_link(client: TelegramClient, link: str, outdir: str):
    info = parse_message_link(link)
    entity = await ensure_entity(client, info)
    msg_id = info["msg_id"]

    msg = await client.get_messages(entity, ids=msg_id)
    if not msg:
        raise FileNotFoundError("Message nahi mila. ID galat ho sakti hai.")

    os.makedirs(outdir, exist_ok=True)
    downloaded_files = []

    async def _download(m):
        if m.file or m.media:
            return await m.download_media(
                file=outdir,
                progress_callback=progress_callback,
                chunk_size=CHUNK_SIZE   # ⚡ Bigger chunk size for faster speed
            )

    if msg.file or msg.media:
        print("Downloading file...")
        path = await _download(msg)
        print("\nDone ✅")
        downloaded_files.append(path)
    elif msg.grouped_id:
        print("Downloading album in parallel...")
        tasks = []
        async for m in client.iter_messages(entity, min_id=msg_id-20, max_id=msg_id+20):
            if m.grouped_id == msg.grouped_id and (m.file or m.media):
                tasks.append(asyncio.create_task(_download(m)))
        results = await asyncio.gather(*tasks)
        for p in results:
            if p: downloaded_files.append(p)
        print("\nAlbum Download Complete ✅")

    if not downloaded_files:
        raise FileNotFoundError("Is message me download karne layak media/file nahi mila.")

    return downloaded_files

# ---------- MAIN ----------
async def main():
    print("Paste Telegram message links (one per line). Empty line to start download.")
    links = []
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

    async with TelegramClient(SESSION_NAME, API_ID, API_HASH) as client:
        results = []
        errors_list = []
        for link in links:
            link = link.strip()
            if not link:
                continue
            print(f"\nProcessing: {link}")
            try:
                files = await download_from_link(client, link, DOWNLOAD_DIR)
                for f in files:
                    print(f"Saved: {f}")
                results.extend(files)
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
