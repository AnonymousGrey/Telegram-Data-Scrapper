import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import asyncio
import os
import re
from telethon import TelegramClient, errors
from telethon.tl.functions.channels import JoinChannelRequest

# CONFIG
API_ID = 27711221
API_HASH = "7784652cb707f4b3a0bf751023b98a6c"
SESSION_NAME = "downloader_gui_session"
DEFAULT_DIR = os.path.join(os.getcwd(), "downloads")

LINK_PATTERNS = [
    re.compile(r"^https?://t(?:elegram)?\.me/([a-zA-Z0-9_]+)(?:/\d+)?/(\d+)$"),
    re.compile(r"^https?://t(?:elegram)?\.me/c/(\d+)/(\d+)$"),
]

# Helpers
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

async def ensure_entity(client, info):
    if info["type"] == "public":
        username = info["username"]
        try:
            entity = await client.get_entity(username)
        except errors.ChannelPrivateError:
            await client(JoinChannelRequest(username))
            entity = await client.get_entity(username)
        return entity
    else:
        return await client.get_entity(info["chat_id"])

async def download_media(client, link, outdir, log_callback, progress_var):
    info = parse_message_link(link)
    entity = await ensure_entity(client, info)
    msg_id = info["msg_id"]
    msg = await client.get_messages(entity, ids=msg_id)
    if not msg:
        raise FileNotFoundError("Message nahi mila.")
    os.makedirs(outdir, exist_ok=True)

    def progress_callback(received, total):
        if total > 0:
            percent = int(received / total * 100)
            progress_var.set(percent)
            log_callback(f"\r{percent}% ({received/1024/1024:.2f} MB / {total/1024/1024:.2f} MB)")

    files = []
    if msg.file or msg.media:
        log_callback("Downloading file...")
        path = await msg.download_media(file=outdir, progress_callback=progress_callback)
        progress_var.set(100)
        log_callback(f"\nSaved: {path}")
        files.append(path)
    elif msg.grouped_id:
        log_callback("Downloading album...")
        async for m in client.iter_messages(entity, min_id=msg_id-20, max_id=msg_id+20):
            if m.grouped_id == msg.grouped_id and (m.file or m.media):
                path = await m.download_media(file=outdir, progress_callback=progress_callback)
                progress_var.set(100)
                log_callback(f"\nSaved: {path}")
                files.append(path)
    return files

async def start_download(links, outdir, log_callback, progress_var):
    async with TelegramClient(SESSION_NAME, API_ID, API_HASH) as client:
        for link in links:
            log_callback(f"\nProcessing: {link}")
            try:
                await download_media(client, link, outdir, log_callback, progress_var)
            except Exception as e:
                log_callback(f"\nError: {e}")

# ---------- Tkinter GUI ----------
class TelegramDownloaderGUI:
    def __init__(self, root):
        self.root = root
        root.title("Telegram File Downloader")
        root.geometry("600x450")

        tk.Label(root, text="Paste Telegram links (one per line):").pack(pady=5)
        self.text_links = tk.Text(root, height=10)
        self.text_links.pack(fill="x", padx=10)

        tk.Label(root, text="Download Folder:").pack(pady=5)
        self.folder_label = tk.Label(root, text=DEFAULT_DIR)
        self.folder_label.pack()
        tk.Button(root, text="Select Folder", command=self.select_folder).pack(pady=5)

        tk.Button(root, text="Start Download", command=self.start).pack(pady=10)

        tk.Label(root, text="Download Progress:").pack()
        self.progress_var = tk.IntVar()
        self.progress_bar = ttk.Progressbar(root, length=500, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(pady=5)

        self.log_box = tk.Text(root, height=10, state="disabled")
        self.log_box.pack(fill="both", padx=10, pady=5)

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder_label.config(text=folder)

    def log(self, msg):
        self.log_box.config(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def start(self):
        links_raw = self.text_links.get("1.0", "end").strip()
        if not links_raw:
            messagebox.showerror("Error", "Please paste at least one Telegram link.")
            return
        links = links_raw.splitlines()
        outdir = self.folder_label.cget("text")
        asyncio.run(start_download(links, outdir, self.log, self.progress_var))

# Run GUI
if __name__ == "__main__":
    root = tk.Tk()
    app = TelegramDownloaderGUI(root)
    root.mainloop()
