import os
import sys
from pathlib import Path

os.environ["COQUI_TOS_AGREED"] = "1"

if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

try:
    USER_DATA_DIR = Path(os.environ.get("LOCALAPPDATA", BASE_DIR)) / "OriAgent"
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    USER_DATA_DIR = BASE_DIR / "database"
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = USER_DATA_DIR / "ori_history.db"
SETTINGS_PATH = USER_DATA_DIR / "settings.json"

ASSETS_DIR = BASE_DIR / "assets"
VOICE_SAMPLES_DIR = ASSETS_DIR / "voice_samples"
VOICE_CACHE_DIR = VOICE_SAMPLES_DIR / "cache"
VOICE_SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
VOICE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

MY_VOICE_WAV = VOICE_SAMPLES_DIR / "my_voice.wav"

# Strict English Wake-Words (Generic "hi" aur "hello" hata diye gaye hain)
ENGLISH_WAKE_WORDS = [
    "ori", "ory", "orie", "orrie", "orri", "auri", "aurie", "aurrie",
    "orry", "allie", "oli", "olly", "ari", "hori", "rori"
]

# Strict Hindi Wake-Words
HINDI_WAKE_WORDS = [
    "suno", "suniye", "suniye ji", "suniye jii", "madam ji", "madam jii",
    "aap sun rahe hain", "sun rahe ho", "sun rahi ho", "sun rahi hain",
    "सुनो", "सुनिए", "सुनिए जी", "मैडम जी", "आप सुन रहे हैं", "अरे ओरी", "ओरी"
]

POLITE_FILLER_WORDS = [
    "please", "kindly", "can you", "could you", "for me", "right now", "now",
    "just", "quickly", "hey", "hi", "hello", "ori", "ory", "orie", "bro", "yaar",
    "zara", "jara", "kardo", "kar do", "kholo", "khol do", "open karo"
]