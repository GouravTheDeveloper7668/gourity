import re
import ctypes
import psutil

try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None
    win32con = None

try:
    import screen_brightness_control as sbc
except Exception:
    sbc = None

try:
    from pycaw.pycaw import AudioUtilities
except ImportError:
    AudioUtilities = None


class SystemController:
    # Virtual Key Codes for Media & Volume
    VK_VOLUME_MUTE = 0xAD
    VK_VOLUME_DOWN = 0xAE
    VK_VOLUME_UP = 0xAF
    VK_MEDIA_NEXT_TRACK = 0xB0
    VK_MEDIA_PREV_TRACK = 0xB1
    VK_MEDIA_STOP = 0xB2
    VK_MEDIA_PLAY_PAUSE = 0xB3
    KEYEVENTF_KEYUP = 0x0002

    def __init__(self):
        self.user32 = ctypes.windll.user32

    def _press_key(self, vk_code: int):
        self.user32.keybd_event(vk_code, 0, 0, 0)
        self.user32.keybd_event(vk_code, 0, self.KEYEVENTF_KEYUP, 0)

    # ==========================================
    # 1. VOLUME CONTROLS
    # ==========================================
    def get_volume(self) -> int:
        if AudioUtilities:
            try:
                speakers = AudioUtilities.GetSpeakers()
                return int(round(speakers.volume_percent))
            except Exception:
                pass
        return -1

    def set_volume(self, percent: int) -> str:
        target = max(0, min(percent, 100))
        if AudioUtilities:
            try:
                speakers = AudioUtilities.GetSpeakers()
                speakers.EndpointVolume.SetMasterVolumeLevelScalar(target / 100.0, None)
                # Unmute if muted
                if speakers.EndpointVolume.GetMute():
                    speakers.EndpointVolume.SetMute(0, None)
                return f"Volume set to {target}%"
            except Exception as e:
                return f"Volume adjustment error: {e}"
        return "Audio controller unavailable"

    def adjust_volume(self, delta: int) -> str:
        current = self.get_volume()
        if current >= 0:
            return self.set_volume(current + delta)
        # Fallback to key presses
        steps = abs(delta) // 2
        key = self.VK_VOLUME_UP if delta > 0 else self.VK_VOLUME_DOWN
        for _ in range(max(1, steps)):
            self._press_key(key)
        dir_word = "increased" if delta > 0 else "decreased"
        return f"Volume {dir_word}"

    def mute(self) -> str:
        if AudioUtilities:
            try:
                speakers = AudioUtilities.GetSpeakers()
                speakers.EndpointVolume.SetMute(1, None)
                return "Sound muted"
            except Exception:
                pass
        self._press_key(self.VK_VOLUME_MUTE)
        return "Sound muted"

    def unmute(self) -> str:
        if AudioUtilities:
            try:
                speakers = AudioUtilities.GetSpeakers()
                speakers.EndpointVolume.SetMute(0, None)
                return "Sound unmuted"
            except Exception:
                pass
        self._press_key(self.VK_VOLUME_MUTE)
        return "Sound unmuted"

    # ==========================================
    # 2. BRIGHTNESS CONTROLS
    # ==========================================
    def get_brightness(self) -> int:
        if sbc:
            try:
                val = sbc.get_brightness()
                if isinstance(val, list) and val:
                    return val[0]
                elif isinstance(val, int):
                    return val
            except Exception:
                pass
        return -1

    def set_brightness(self, percent: int) -> str:
        target = max(5, min(percent, 100))
        if sbc:
            try:
                sbc.set_brightness(target)
                return f"Brightness set to {target}%"
            except Exception as e:
                return f"Could not adjust brightness: {e}"
        return "Brightness controller not supported on this display"

    def adjust_brightness(self, delta: int) -> str:
        current = self.get_brightness()
        if current >= 0:
            return self.set_brightness(current + delta)
        if sbc:
            try:
                new_b = sbc.set_brightness(f"{'+' if delta > 0 else ''}{delta}")
                return f"Brightness adjusted by {delta}%"
            except Exception as e:
                return f"Brightness error: {e}"
        return "Brightness adjustment unavailable"

    # ==========================================
    # 3. BATTERY & SYSTEM HEALTH
    # ==========================================
    def get_battery_info(self, lang: str = "en") -> str:
        try:
            battery = psutil.sensors_battery()
            if not battery:
                return "No battery detected (Desktop PC plugged into power)." if lang == "en" else "Battery detect nahi hui, system power par chal raha hai."

            pct = int(battery.percent)
            plugged = battery.power_plugged

            if lang == "hi":
                status = "charger connected hai" if plugged else "charger connected nahi hai"
                return f"Battery {pct}% hai aur {status} sir."
            else:
                status = "currently charging" if plugged else "on battery power"
                return f"Battery is at {pct}%, and {status}, sir."
        except Exception as e:
            return f"Battery status unavailable: {e}"

    def get_system_health(self, lang: str = "en") -> str:
        try:
            cpu = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory()
            ram_pct = int(mem.percent)
            ram_used = mem.used / (1024 ** 3)
            ram_total = mem.total / (1024 ** 3)

            batt_info = ""
            battery = psutil.sensors_battery()
            if battery:
                batt_info = f", Battery {int(battery.percent)}%"

            if lang == "hi":
                return f"CPU usage {cpu}% hai, aur RAM {ram_pct}% use ho rahi hai ({ram_used:.1f} GB of {ram_total:.1f} GB){batt_info} sir."
            else:
                return f"CPU usage is at {cpu}%, and RAM usage is {ram_pct}% ({ram_used:.1f} GB of {ram_total:.1f} GB used){batt_info}, sir."
        except Exception as e:
            return f"System health error: {e}"

    # ==========================================
    # 4. MEDIA & MUSIC CONTROLS
    # ==========================================
    def play_pause(self) -> str:
        self._press_key(self.VK_MEDIA_PLAY_PAUSE)
        return "Toggled Play / Pause"

    def next_track(self) -> str:
        self._press_key(self.VK_MEDIA_NEXT_TRACK)
        return "Skipped to next track"

    def prev_track(self) -> str:
        self._press_key(self.VK_MEDIA_PREV_TRACK)
        return "Switched to previous track"

    def stop_media(self) -> str:
        self._press_key(self.VK_MEDIA_STOP)
        return "Stopped media playback"

    # ==========================================
    # 5. WINDOW MANAGEMENT
    # ==========================================
    def _find_window(self, app_name: str):
        if not win32gui:
            return None
        target = app_name.lower().strip()
        found_hwnd = None

        alias_map = {
            "vs code": "visual studio code",
            "vscode": "visual studio code",
            "code": "visual studio code",
            "chrome": "google chrome",
            "browser": "google chrome",
            "file explorer": "explorer",
            "folder": "explorer"
        }
        search_term = alias_map.get(target, target)

        def enum_cb(hwnd, extra):
            nonlocal found_hwnd
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd).strip()
                if title:
                    title_lower = title.lower()
                    if search_term in title_lower or target in title_lower:
                        found_hwnd = hwnd
                        return False
            return True

        try:
            win32gui.EnumWindows(enum_cb, None)
        except Exception:
            pass
        return found_hwnd

    def minimize_window(self, app_name: str) -> str:
        if not win32gui or not win32con:
            return "Window management not supported"
        hwnd = self._find_window(app_name)
        if hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            return f"Minimized {app_name.capitalize()}"
        return f"Window for '{app_name}' not found"

    def focus_window(self, app_name: str) -> str:
        if not win32gui or not win32con:
            return "Window management not supported"
        hwnd = self._find_window(app_name)
        if hwnd:
            try:
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                return f"Brought {app_name.capitalize()} to focus"
            except Exception as e:
                return f"Focused {app_name.capitalize()}"
        return f"Window for '{app_name}' not found"

    def maximize_window(self, app_name: str) -> str:
        if not win32gui or not win32con:
            return "Window management not supported"
        hwnd = self._find_window(app_name)
        if hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            return f"Maximized {app_name.capitalize()}"
        return f"Window for '{app_name}' not found"

    # ==========================================
    # 6. UNIFIED COMMAND PARSER & DISPATCHER
    # ==========================================
    def handle_command(self, raw_cmd: str, lang: str = "en") -> tuple[bool, str]:
        """
        Detects and executes system, hardware, media, and window commands.
        Returns (handled: bool, result_message: str)
        """
        clean = raw_cmd.lower().strip()

        # --- A. VOLUME CONTROLS ---
        # "volume 50", "volume 50% kardo", "set volume to 80"
        vol_num_match = re.search(r'\bvolume\b.*?(\d{1,3})', clean)
        if vol_num_match:
            val = int(vol_num_match.group(1))
            res = self.set_volume(val)
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["volume badhao", "volume up", "increase volume", "awaz badhao", "awaz tez karo"]):
            res = self.adjust_volume(15)
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["volume kam karo", "volume down", "decrease volume", "awaz kam karo", "volume ghatao"]):
            res = self.adjust_volume(-15)
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["unmute", "unmute kardo", "awaz chalu karo", "sound chalu karo", "sound unmute"]):
            res = self.unmute()
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["mute", "mute kardo", "sound band karo", "awaz band karo", "sound mute"]):
            res = self.mute()
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["volume kitna", "volume status", "what is the volume", "sound kitna hai"]):
            vol = self.get_volume()
            reply = f"Current volume {vol}% hai sir." if lang == "hi" else f"Current master volume is at {vol}%, sir."
            return True, reply

        # --- B. BRIGHTNESS CONTROLS ---
        # "brightness 70", "brightness 70% kardo", "set brightness to 60"
        bright_num_match = re.search(r'\bbrightness\b.*?(\d{1,3})', clean)
        if bright_num_match:
            val = int(bright_num_match.group(1))
            res = self.set_brightness(val)
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["brightness badhao", "brightness up", "increase brightness", "roshni badhao"]):
            res = self.adjust_brightness(15)
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["brightness kam karo", "brightness down", "decrease brightness", "roshni kam karo"]):
            res = self.adjust_brightness(-15)
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in ["brightness kitni", "brightness status", "what is the brightness"]):
            b = self.get_brightness()
            reply = f"Screen brightness {b}% hai sir." if lang == "hi" else f"Screen brightness is currently {b}%, sir."
            return True, reply

        # --- C. BATTERY & HARDWARE HEALTH ---
        if any(w in clean for w in ["battery kitni", "battery status", "battery percentage", "battery kitni bachi", "check battery", "charge kitna hai"]):
            res = self.get_battery_info(lang=lang)
            return True, res

        if any(w in clean for w in ["ram usage", "ram kitni", "cpu usage", "system health", "system status", "hardware status", "performance kaisa hai"]):
            res = self.get_system_health(lang=lang)
            return True, res

        # --- D. MEDIA & MUSIC CONTROLS ---
        if any(w in clean for w in [
            "next song", "next track", "agla gaana", "next music", "song change", "gaana badlo", "next audio"
        ]):
            res = self.next_track()
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in [
            "previous song", "prev song", "previous track", "prev track", "pichhla gaana", "pichla gana"
        ]):
            res = self.prev_track()
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        if any(w in clean for w in [
            "play music", "pause music", "play song", "pause song", "gaana chalao", "gaana roko",
            "music play", "music pause", "song play", "song pause", "toggle music", "resume music"
        ]):
            res = self.play_pause()
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        # Single word "play" or "pause"
        if clean in ["play", "pause", "resume"]:
            res = self.play_pause()
            return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        # --- E. WINDOW MANAGEMENT ---
        # "minimize chrome", "chrome minimize kardo", "minimize vs code"
        min_match = re.search(r'(?:minimize\s+([a-zA-Z\s]+)|([a-zA-Z\s]+)\s+minimize)', clean)
        if min_match:
            app_target = (min_match.group(1) or min_match.group(2)).replace("kardo", "").replace("karo", "").strip()
            if app_target and app_target not in ["window", "app"]:
                res = self.minimize_window(app_target)
                return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        # "focus chrome", "vs code ko focus me lao", "chrome samne lao"
        focus_match = re.search(r'(?:focus\s+([a-zA-Z\s]+)|([a-zA-Z\s]+)\s+(?:ko\s+)?(?:focus|samne\s+lao))', clean)
        if focus_match:
            app_target = (focus_match.group(1) or focus_match.group(2)).replace("ko", "").replace("me lao", "").strip()
            if app_target and app_target not in ["window", "app"]:
                res = self.focus_window(app_target)
                return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        # "maximize chrome", "chrome maximize kardo"
        max_match = re.search(r'(?:maximize\s+([a-zA-Z\s]+)|([a-zA-Z\s]+)\s+maximize)', clean)
        if max_match:
            app_target = (max_match.group(1) or max_match.group(2)).replace("kardo", "").replace("karo", "").strip()
            if app_target and app_target not in ["window", "app"]:
                res = self.maximize_window(app_target)
                return True, f"Ho gaya sir, {res}" if lang == "hi" else res

        return False, ""
