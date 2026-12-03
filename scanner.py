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
MAX_LEN = int(os.getenv("MAX_LEN", 5))
GOOD_MIN = int(os.getenv("GOOD_MIN", 5))   # score for a star
TOP_MIN = int(os.getenv("TOP_MIN", 8))     # score for a top pick

ONSETS = ["b","br","c","ch","d","dr","f","fl","g","gr","h","j","k","kr",
          "l","m","n","p","pl","pr","r","s","sh","sk","sl","sp","st","t",
          "tr","v","w","z"]
VOW = ["a","e","i","o","u","ai","ea","oo","io","ou"]
CODAS = ["","","n","r","l","x","m","s","k","t"]

SUFFIXES = ["io","ex","on","ia","ro","to","go","ra","us","or","eo",
            "ova","ora","ium","ar","en","el","an","is","um","ix","ol"]

VOWELS = set("aeiou")
GOOD_ENDINGS = ("io","ly","fy","ex","ix","on","ia","ro","to","go","ra",
                "us","or","eo","ova","ora","ium","ify","en","an","el","ar")
GOOD_STARTS = {"b","br","c","ch","d","dr","f","fl","g","gr","h","k","kr",
               "l","m","n","p","pl","pr","r","s","sh","sk","sl","sp","st",
               "t","tr","v","z"}
GOOD_PATTERNS = {"cvcvc","cvccv","ccvcv","cvcv","vcvcv","cvcvcv","cvccvc","ccvccv"}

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

def syllable():
    return random.choice(ONSETS) + random.choice(VOW) + random.choice(CODAS)

def from_pattern():
    if random.random() < 0.5:
        return syllable() + random.choice(SUFFIXES)
    return syllable() + syllable()

def from_custom(custom):
    if len(custom) < 2:
        return from_pattern()
    a, b = random.choice(custom), random.choice(custom)
    mode = random.random()
    if mode < 0.4:
        return a[:random.randint(2, 3)] + b[-random.randint(2, 3):]
    if mode < 0.8:
        return a[:random.randint(3, 4)] + random.choice(SUFFIXES)
    return random.choice(ONSETS) + a[-3:]

def candidates(custom):
    seen = set()
    while True:
        w = from_pattern() if random.random() < 0.5 else from_custom(custom)
        if MIN_LEN <= len(w) <= MAX_LEN and w.isalpha() and w not in seen:
            seen.add(w)
            yield w

def score(w, custom):
    s = 0
    pat = "".join("v" if ch in VOWELS else "c" for ch in w)
    if "ccc" in pat or "vvv" in pat:
        s -= 4
    vc = pat.count("v")
    s += 2 if 2 <= vc <= 3 else -2
    if pat in GOOD_PATTERNS:
        s += 2
    # starting consonant cluster must be a natural one
    lead = ""
    for ch in w:
        if ch in VOWELS:
            break
        lead += ch
    if lead and lead not in GOOD_STARTS:
        s -= 4
    # rare letters hurt, except x at the end
    for i, ch in enumerate(w):
        if ch in "jqwyz" or (ch == "x" and i != len(w) - 1):
            s -= 1
        if ch == "q":
            s -= 1
    # doubled letters look odd
    if any(w[i] == w[i + 1] for i in range(len(w) - 1)):
        s -= 1
    # brand-like ending
    if w.endswith(GOOD_ENDINGS):
        s += 2
    # contains a stem of one of your own words
    if any(len(c) >= 4 and c[:4] in w for c in custom):
        s += 2
    # ends in an awkward consonant pair
    if len(w) >= 2 and w[-1] not in VOWELS and w[-2] not in VOWELS:
        if w[-2:] not in ("nt","st","rt","nd","rk","lt","sk","ng","ck","rn","rs","ns","ls","ms","ks"):
            s -= 2
    return s

async def main():
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    await client.start()
    custom = load_custom()
    notify(f"Scanner started. Custom words: {len(custom)}. "
           f"Length {MIN_LEN}-{MAX_LEN}. Star at score {GOOD_MIN}+, top at {TOP_MIN}+")
    checked = free = fragment = errors = streak = 0
    for w in candidates(custom):
        try:
            ok = await client(CheckUsernameRequest(w))
            checked += 1
            streak = 0
            if ok:
                free += 1
                sc = score(w, custom)
                if sc >= TOP_MIN:
                    notify(f"🔥 TOP: @{w}  (score {sc})")
                elif sc >= GOOD_MIN:
                    notify(f"⭐ GOOD: @{w}  (score {sc})")
                else:
                    notify(f"FREE: @{w}  (score {sc})")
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
            notify(f"Checked {checked}, free {free}, fragment-only {fragment}, errors {errors}")
        await asyncio.sleep(random.uniform(8, 14))

asyncio.run(main())
