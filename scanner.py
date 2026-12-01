import os, asyncio, random, requests
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.account import CheckUsernameRequest
from telethon.errors import FloodWaitError, UsernameInvalidError

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION = os.environ["SESSION"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
MIN_LEN = int(os.getenv("MIN_LEN", 5))
MAX_LEN = int(os.getenv("MAX_LEN", 6))

def notify(text):
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text}, timeout=15)
    except Exception as e:
        print("notify failed", e)

def load_words():
    with open("words.txt") as f:
        words = {w.strip().lower() for w in f}
    return [w for w in words
            if w.isalpha() and w.isascii() and MIN_LEN <= len(w) <= MAX_LEN]

async def main():
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    await client.start()
    words = load_words()
    random.shuffle(words)
    notify(f"Scanner started: {len(words)} words")
    free = 0
    for i, w in enumerate(words, 1):
        try:
            ok = await client(CheckUsernameRequest(w))
            if ok:
                free += 1
                notify(f"FREE: @{w}")
        except FloodWaitError as e:
            print("flood wait", e.seconds)
            await asyncio.sleep(e.seconds + 5)
        except UsernameInvalidError:
            pass
        except Exception as e:
            print("error", w, e)
        if i % 500 == 0:
            notify(f"Progress {i}/{len(words)}, free so far: {free}")
        await asyncio.sleep(random.uniform(2.5, 4.5))
    notify(f"Done. Free found: {free}")

asyncio.run(main())
