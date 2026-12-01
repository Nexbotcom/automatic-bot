import os, asyncio, random, requests
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.account import CheckUsernameRequest
from telethon.errors import FloodWaitError, UsernameInvalidError
try:
    from telethon.errors import UsernamePurchaseAvailableError
except ImportError:
    class UsernamePurchaseAvailableError(Exception):
        pass

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION = os.environ["SESSION"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
MIN_LEN = int(os.getenv("MIN_LEN", 5))
MAX_LEN = int(os.getenv("MAX_LEN", 6))

C = "bcdfghjklmnprstvwxyz"
SOFT = "bdfgklmnprstvz"
V = "aeiou"
ENDINGS = ["ly", "io", "fy", "ex", "ix", "ox", "on", "ia", "ro", "to", "go", "ta", "ra", "ix", "us", "or"]
PATTERNS = ["cvcvc", "cvccv", "ccvcv", "cvcv", "vcvcv", "cvcvcv", "cvccvc", "ccvccv"]

def notify(text):
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text}, timeout=15)
    except Exception as e:
        print("notify failed", e)

def load_custom():
    try:
        with open("words.txt") as f:
            return [w.strip().lower() for w in f
                    if w.strip().isalpha() and w.strip().isascii()]
    except FileNotFoundError:
        return []

def from_pattern():
    p = random.choice(PATTERNS)
    return "".join(random.choice(SOFT if ch == "c" else V) if ch != "c"
                   else random.choice(C) for ch in p)

def from_custom(custom):
    if len(custom) < 2:
        return from_pattern()
    a, b = random.choice(custom), random.choice(custom)
    mode = random.random()
    if mode < 0.4:
        return a[:random.randint(2, 3)] + b[-random.randint(2, 3):]
    if mode < 0.7:
        return a[:random.randint(3, 4)] + random.choice(ENDINGS)
    return random.choice(C) + a[1:] if len(a) >= MIN_LEN else a + random.choice(V)

def candidates(custom):
    seen = set()
    for w in custom:
        if MIN_LEN <= len(w) <= MAX_LEN:
            seen.add(w)
            yield w
    while True:
        w = from_pattern() if random.random() < 0.6 else from_custom(custom)
        if MIN_LEN <= len(w) <= MAX_LEN and w.isalpha() and w not in seen:
            seen.add(w)
            yield w

async def main():
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    await client.start()
    custom = load_custom()
    notify(f"Scanner started. Custom words: {len(custom)}")
    checked = free = errors = streak = fragment = 0
    for w in candidates(custom):
        try:
            ok = await client(CheckUsernameRequest(w))
            checked += 1
            streak = 0
            if ok:
                free += 1
                notify(f"FREE: @{w}")
        except FloodWaitError as e:
            notify(f"Flood wait {e.seconds}s, pausing")
            await asyncio.sleep(e.seconds + 5)
    
        except UsernameInvalidError:
            pass
        except UsernamePurchaseAvailableError:
            checked += 1
            streak = 0
            fragment += 1

        except Exception as e:
            errors += 1
            streak += 1
            print("error", w, type(e).__name__, str(e))
            if errors <= 3:
                notify(f"Error on {w}: {type(e).__name__}: {str(e)[:200]}")
            if streak >= 10:
                await asyncio.sleep(60)
                
        if checked and checked % 500 == 0:
            notify(f"Checked {checked}, free {free}, errors {errors}")
        await asyncio.sleep(random.uniform(2.5, 4.5))

asyncio.run(main())
