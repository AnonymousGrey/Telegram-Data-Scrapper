import re
import os
import asyncio
from urllib.parse import urlparse
from telethon import TelegramClient, errors
from telethon.tl.functions.channels import JoinChannelRequest

# ====== CONFIG ======
API_ID = 27711221
API_HASH = "7784652cb707f4b3a0bf751023b98a6c"
SESSION_NAME = "downloader_session"
DOWNLOAD_DIR = "./downloads"   # change if you want
# ====================

LINK_PATTERNS = [
    # https://t.me/username/123
    re.compile(r"^https?://t(?:elegram)?\.me/([a-zA-Z0-9_]+)/(\d+)$"),
    re.compile(r"^https?://t\.me/([a-zA-Z0-9_]+)/(\d+)$"),
    # https://t.me/c/123456/789  (supergroup/channel internal ID)
    re.compile(r"^https?://t(?:elegram)?\.me/c/(\d+)/(\d+)$"),
]

def normalize_link(link: str):
    link = link.strip()
    # Remove trailing slashes/spaces
    if link.endswith('/'):
        link = link[:-1]
    return link

def parse_message_link(link: str):
    """
    Returns a dict with either:
      {'type': 'public', 'username': str, 'msg_id': int}
    or
      {'type': 'internal', 'chat_id': int, 'msg_id': int}   # chat_id like -100123456
    """
    link = normalize_link(link)
    for pat in LINK_PATTERNS:
        m = pat.match(link)
        if m:
            if "c/" in link:
                cid = int(m.group(1))
                mid = int(m.group(2))
                # Telethon uses -100 prefix for megagroups/channels
                chat_id = int(f"-100{cid}")
                return {"type": "internal", "chat_id": chat_id, "msg_id": mid}
            else:
                username = m.group(1)
                mid = int(m.group(2))
                if username.lower() in {"joinchat", "addstickers"}:
                    break
                return {"type": "public", "username": username, "msg_id": mid}
    raise ValueError("Invalid or unsupported Telegram message link.")

async def ensure_entity(client: TelegramClient, info: dict):
    """
    Resolve the entity (chat/channel) from parsed info.
    Will auto-join public channels if needed.
    """
    if info["type"] == "public":
        username = info["username"]
        try:
            entity = await client.get_entity(username)
        except (errors.UsernameInvalidError, errors.UsernameNotOccupiedError):
            raise ValueError("Username link invalid ya exist nahi karta.")
        except errors.ChannelPrivateError:
            # Try to join if it's public but not joined (rare)
            try:
                await client(JoinChannelRequest(username))
                entity = await client.get_entity(username)
            except Exception as e:
                raise PermissionError("Channel private hai ya join required. Pehle Telegram app se join karo.") from e
        except errors.ChannelPublicGroupNaError:
            # Try joining anyway
            try:
                await client(JoinChannelRequest(username))
                entity = await client.get_entity(username)
            except Exception as e:
                raise PermissionError("Group join required. Pehle Telegram app se join karo.") from e
        return entity

    else:
        # internal /c/<id> links
        chat_id = info["chat_id"]  # already negative -100xxxx
        try:
            entity = await client.get_entity(chat_id)
        except errors.ChannelPrivateError as e:
            raise PermissionError("Private group/channel. Access nahi hai. Pehle app se join karo.") from e
        except ValueError as e:
            raise PermissionError("Entity resolve nahi ho pa rahi. Shayad access nahi ya galat link.") from e
        return entity

async def download_from_link(client: TelegramClient, link: str, outdir: str):
    info = parse_message_link(link)
    entity = await ensure_entity(client, info)
    msg_id = info["msg_id"]

    msg = await client.get_messages(entity, ids=msg_id)
    if not msg:
        raise FileNotFoundError("Message nahi mila. ID galat ho sakti hai.")

    # Create output folder
    os.makedirs(outdir, exist_ok=True)

    if msg.file:
        path = await msg.download_media(file=outdir)
        return [path]

    # If no direct file, but media like photo/voice/etc.
    if msg.media:
        path = await msg.download_media(file=outdir)
        return [path]

    # If message is part of an album (grouped), try to fetch nearby messages with same grouped_id
    if msg.grouped_id:
        files = []
        # Pull a small window around the message to collect album parts
        async for m in client.iter_messages(entity, min_id=msg_id-20, max_id=msg_id+20):
            if m.grouped_id == msg.grouped_id and (m.file or m.media):
                p = await m.download_media(file=outdir)
                files.append(p)
        if files:
            return files

    raise FileNotFoundError("Is message me koi downloadable media/file nahi mila.")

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
        if line:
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
                    print(f"Downloaded: {f}")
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
