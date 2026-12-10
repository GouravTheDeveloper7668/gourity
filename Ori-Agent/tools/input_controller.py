import time
import re
from typing import Optional, Tuple

try:
    import pyautogui
    # Configure safety defaults
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.05
except ImportError:
    pyautogui = None

try:
    import pyperclip
except ImportError:
    pyperclip = None


class InputController:
    """
    Direct Desktop Mouse & Keyboard Automation Controller.
    Allows Ori to perform native OS and application interactions:
    - Windows Start menu searching & launching
    - Browser tab creation, closing, and URL navigation
    - Chrome profile selection
    - Keyboard typing, hotkeys, and special key strokes
    - Mouse movement, clicking, and scrolling
    """

    COMMON_URLS = {
        "flipkart": "https://www.flipkart.com",
        "amazon": "https://www.amazon.in",
        "youtube": "https://www.youtube.com",
        "google": "https://www.google.com",
        "github": "https://github.com",
        "chatgpt": "https://chatgpt.com",
        "gmail": "https://mail.google.com",
        "twitter": "https://x.com",
        "x": "https://x.com",
        "linkedin": "https://www.linkedin.com"
    }

    KEY_ALIASES = {
        "windows": "win",
        "window": "win",
        "win key": "win",
        "start": "win",
        "escape": "esc",
        "return": "enter",
        "page down": "pagedown",
        "page up": "pageup",
        "arrow up": "up",
        "arrow down": "down",
        "arrow left": "left",
        "arrow right": "right"
    }

    def __init__(self):
        self.enabled = pyautogui is not None

    # ==========================================
    # 1. WINDOWS START & LAUNCH AUTOMATION
    # ==========================================
    def search_start_menu(self, query: str, press_enter: bool = True) -> str:
        """
        Simulates pressing the Windows key, typing the query into Windows Search,
        and pressing Enter to launch the best match.
        """
        if not self.enabled:
            return "Input automation (pyautogui) is not available."

        try:
            clean_q = query.strip()
            # Press Windows Start
            pyautogui.press('win')
            time.sleep(0.4)

            # Type search query
            pyautogui.write(clean_q, interval=0.03)

            if press_enter:
                time.sleep(0.6)
                pyautogui.press('enter')
                return f"Searched '{clean_q}' in Windows Start and launched."
            return f"Typed '{clean_q}' in Windows Start."
        except Exception as e:
            return f"Error in Windows Start search: {e}"

    # ==========================================
    # 2. CHROME / BROWSER PROFILE SELECTION
    # ==========================================
    def select_profile(self, profile_index: int = 1) -> str:
        """
        When Chrome or another browser opens with a profile picker dialog:
        - Default (index 1): Hits 'enter' to select the primary / active profile.
        - Other index: Navigates with arrow keys and presses 'enter'.
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            # Brief pause to allow the profile window animation to complete
            time.sleep(0.8)

            if profile_index <= 1:
                pyautogui.press('enter')
            else:
                for _ in range(profile_index - 1):
                    pyautogui.press('right')
                    time.sleep(0.1)
                pyautogui.press('enter')

            return f"Selected Chrome profile {profile_index}."
        except Exception as e:
            return f"Error selecting profile: {e}"

    # ==========================================
    # 3. BROWSER TAB CONTROLS
    # ==========================================
    def new_browser_tab(self, search_query: Optional[str] = None) -> str:
        """
        Simulates Ctrl+T to open a new browser tab.
        If search_query is supplied, navigates to the URL or performs a search.
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            # Press Ctrl + T
            pyautogui.hotkey('ctrl', 't')

            if search_query:
                time.sleep(0.4)
                target = search_query.strip()
                clean_lower = target.lower()

                # Check if it's a known service name (e.g. "flipkart", "youtube")
                if clean_lower in self.COMMON_URLS:
                    target_url = self.COMMON_URLS[clean_lower]
                elif "." in target and " " not in target:
                    target_url = target if target.startswith("http") else f"https://{target}"
                else:
                    # Google search query
                    target_url = target

                # Use clipboard for fast and Unicode-safe typing into address bar
                if pyperclip:
                    pyperclip.copy(target_url)
                    pyautogui.hotkey('ctrl', 'v')
                else:
                    pyautogui.write(target_url, interval=0.02)

                time.sleep(0.15)
                pyautogui.press('enter')
                return f"Opened new tab and navigated to '{target_url}'."

            return "Opened new browser tab."
        except Exception as e:
            return f"Error opening new tab: {e}"

    def close_browser_tab(self) -> str:
        """
        Closes current active browser tab (Ctrl+W).
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            pyautogui.hotkey('ctrl', 'w')
            return "Closed active browser tab."
        except Exception as e:
            return f"Error closing tab: {e}"

    def switch_browser_tab(self, direction: str = "next") -> str:
        """
        Switches to next or previous tab.
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            if direction.lower() in ["prev", "previous", "pichla"]:
                pyautogui.hotkey('ctrl', 'shift', 'tab')
                return "Switched to previous tab."
            else:
                pyautogui.hotkey('ctrl', 'tab')
                return "Switched to next tab."
        except Exception as e:
            return f"Error switching tab: {e}"

    # ==========================================
    # 4. KEYBOARD TYPING & HOTKEYS
    # ==========================================
    def type_text(self, text: str, press_enter: bool = False) -> str:
        """
        Types the given text into the active focused window.
        Uses clipboard for fast and Unicode-safe paste.
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            if pyperclip and (not text.isascii() or len(text) > 15):
                pyperclip.copy(text)
                pyautogui.hotkey('ctrl', 'v')
            else:
                pyautogui.write(text, interval=0.02)

            if press_enter:
                time.sleep(0.1)
                pyautogui.press('enter')
                return f"Typed '{text}' and pressed Enter."
            return f"Typed '{text}'."
        except Exception as e:
            return f"Error typing text: {e}"

    def press_key(self, key_name: str, count: int = 1) -> str:
        """
        Presses a single key (e.g. 'enter', 'esc', 'space', 'backspace', 'win', 'tab').
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            clean_k = key_name.lower().strip()
            actual_key = self.KEY_ALIASES.get(clean_k, clean_k)
            for _ in range(count):
                pyautogui.press(actual_key)
                if count > 1:
                    time.sleep(0.05)
            times_str = f" {count} times" if count > 1 else ""
            return f"Pressed '{actual_key}'{times_str}."
        except Exception as e:
            return f"Error pressing key '{key_name}': {e}"

    def hotkey(self, *keys) -> str:
        """
        Presses a combination of keys together (e.g. 'ctrl', 'c' or 'win', 'd').
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            clean_keys = [self.KEY_ALIASES.get(k.lower().strip(), k.lower().strip()) for k in keys]
            pyautogui.hotkey(*clean_keys)
            return f"Pressed hotkey: {' + '.join(clean_keys)}."
        except Exception as e:
            return f"Error pressing hotkey: {e}"

    # ==========================================
    # 5. MOUSE ACTIONS & SCROLLING
    # ==========================================
    def click(self, x: Optional[int] = None, y: Optional[int] = None, button: str = "left", clicks: int = 1) -> str:
        """
        Clicks the mouse at current position or specified coordinates.
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            if x is not None and y is not None:
                pyautogui.click(x=x, y=y, button=button, clicks=clicks)
                return f"Clicked at ({x}, {y}) with {button} button."
            else:
                pyautogui.click(button=button, clicks=clicks)
                pos = pyautogui.position()
                return f"Clicked at ({pos.x}, {pos.y}) with {button} button."
        except Exception as e:
            return f"Error clicking mouse: {e}"

    def double_click(self, x: Optional[int] = None, y: Optional[int] = None) -> str:
        return self.click(x=x, y=y, button="left", clicks=2)

    def right_click(self, x: Optional[int] = None, y: Optional[int] = None) -> str:
        return self.click(x=x, y=y, button="right", clicks=1)

    def move_to(self, x: int, y: int, duration: float = 0.2) -> str:
        if not self.enabled:
            return "Input automation is not available."
        try:
            pyautogui.moveTo(x=x, y=y, duration=duration)
            return f"Moved mouse to ({x}, {y})."
        except Exception as e:
            return f"Error moving mouse: {e}"

    def scroll(self, amount: int = -500) -> str:
        """
        Scrolls the mouse wheel. Negative = down, Positive = up.
        """
        if not self.enabled:
            return "Input automation is not available."

        try:
            pyautogui.scroll(amount)
            direction = "down" if amount < 0 else "up"
            return f"Scrolled {direction}."
        except Exception as e:
            return f"Error scrolling: {e}"

    def get_mouse_position(self) -> Tuple[int, int]:
        if not self.enabled:
            return (0, 0)
        pos = pyautogui.position()
        return (pos.x, pos.y)

    # ==========================================
    # 6. UNIFIED VOICE COMMAND DISPATCHER
    # ==========================================
    def handle_command(self, raw_cmd: str, lang: str = "en") -> Tuple[bool, str]:
        """
        Detects and executes single-action input / mouse / keyboard commands.
        Returns: (handled: bool, reply_message: str)
        """
        if not self.enabled:
            return False, ""

        clean = raw_cmd.lower().strip()

        # 1. Windows Start Menu Search (e.g. "start window search chrome", "start me chrome search karo")
        start_match = re.search(r'(?:start\s+window|start\s+menu|windows?\s+search)\s*(?:search|me\s+search\s+karo)?\s*([a-zA-Z0-9_\-\.\s]*)', clean)
        if "start window" in clean or "start menu" in clean or clean.startswith("start search "):
            query = ""
            for p in ["start window search", "start window me search karo", "start menu search", "start window search for", "start search"]:
                if p in clean:
                    query = clean.replace(p, "").strip()
                    break
            if not query and start_match:
                query = start_match.group(1).replace("search", "").replace("karo", "").strip()

            if query:
                res = self.search_start_menu(query)
                reply = f"Ho gaya sir, {res}" if lang == "hi" else res
                return True, reply

        # 2. Select Profile (e.g. "open profile of one of them", "select profile", "profile open karo", "profile 1")
        if any(w in clean for w in ["open profile", "select profile", "profile open karo", "profile select karo", "choose profile"]):
            # Check if profile number is mentioned e.g. "profile 2"
            num_match = re.search(r'profile\s*(\d+)', clean)
            idx = int(num_match.group(1)) if num_match else 1
            res = self.select_profile(profile_index=idx)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 3. New Browser Tab (with optional search query)
        # e.g. "new tab bana ke usme flipkart search kro", "new tab me flipkart search karo", "new tab banao"
        if any(w in clean for w in ["new tab", "naya tab", "create tab", "open tab"]):
            # Check if query is provided
            query = ""
            q_match = re.search(r'(?:usme|me|mein|search|and\s+search|for)\s+([a-zA-Z0-9_\-\.\s]+?)(?:\s+search\s+kro|\s+search\s+karo|\s+open\s+karo|$)', clean)
            if q_match:
                query = q_match.group(1).replace("search", "").replace("kro", "").replace("karo", "").strip()
            
            # Direct keyword extraction if user just said "new tab flipkart" or "new tab me flipkart"
            if not query:
                for service in self.COMMON_URLS.keys():
                    if service in clean:
                        query = service
                        break

            res = self.new_browser_tab(search_query=query if query else None)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 4. Close Tab
        if any(w in clean for w in ["close tab", "tab band karo", "tab close karo", "close this tab"]):
            res = self.close_browser_tab()
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 5. Switch Tab
        if any(w in clean for w in ["next tab", "agla tab", "switch tab", "tab badlo"]):
            res = self.switch_browser_tab("next")
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply
        if any(w in clean for w in ["previous tab", "pichla tab", "prev tab"]):
            res = self.switch_browser_tab("prev")
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 6. Press Enter
        if any(w in clean for w in ["press enter", "enter dabao", "hit enter", "enter press karo"]):
            res = self.press_key("enter")
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 7. Press Escape / Esc
        if any(w in clean for w in ["press esc", "press escape", "escape dabao", "esc dabao"]):
            res = self.press_key("esc")
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 8. Type Text
        type_match = re.search(r'(?:type\s+karo|type|likho)\s+([a-zA-Z0-9_\-\.\s]+)', clean)
        if type_match and not any(w in clean for w in ["search", "open", "folder", "file"]):
            text_to_type = type_match.group(1).replace("karo", "").strip()
            press_ent = "enter" in clean
            res = self.type_text(text_to_type, press_enter=press_ent)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 9. Scroll Down / Up
        if any(w in clean for w in ["scroll down", "neeche scroll", "page down", "scroll neeche"]):
            res = self.scroll(-600)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply
        if any(w in clean for w in ["scroll up", "upar scroll", "page up", "scroll upar"]):
            res = self.scroll(600)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 10. Mouse Click
        if any(w in clean for w in ["double click", "double click karo"]):
            res = self.double_click()
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply
        if any(w in clean for w in ["right click", "right click karo"]):
            res = self.right_click()
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply
        if any(w in clean for w in ["click karo", "mouse click", "click here", "yahan click karo"]):
            res = self.click()
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 11. Minimize All / Show Desktop
        if any(w in clean for w in ["minimize all", "desktop dikhao", "show desktop", "saari window minimize"]):
            res = self.hotkey("win", "d")
            reply = "Desktop dikha diya sir." if lang == "hi" else "Showing desktop, sir."
            return True, reply

        return False, ""
