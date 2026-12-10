import json
import os
from config import SETTINGS_PATH


class SettingsManager:
    DEFAULT_SETTINGS = {
        "mic_permission_granted": False,
        "selected_mic_index": None,
        "use_custom_voice": False  # False = Default System Voice, True = My Cloned Voice
    }

    def __init__(self, path=SETTINGS_PATH):
        self.path = str(path)
        self.settings = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    merged = self.DEFAULT_SETTINGS.copy()
                    merged.update(data)
                    return merged
            except Exception:
                pass
        return self.DEFAULT_SETTINGS.copy()

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
        except Exception as e:
            print(f"[Settings Save Error] {e}")

    def get(self, key: str):
        return self.settings.get(key, self.DEFAULT_SETTINGS.get(key))

    def set(self, key: str, value):
        self.settings[key] = value
        self.save()