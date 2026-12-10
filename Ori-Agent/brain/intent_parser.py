import re
from datetime import datetime
from config import POLITE_FILLER_WORDS
from database.history_db import OriDatabase
from tools.web_controller import WebController
from tools.app_launcher import DynamicAppLauncher
from tools.screen_vision import ScreenVision
from tools.system_controller import SystemController
from tools.file_manager import SmartFileManager
from tools.input_controller import InputController
from brain.llm_brain import OllamaBrain
from brain.step_agent import MultiStepAgent


class IntentParser:
    def __init__(self, db: OriDatabase):
        self.db = db
        self.web = WebController()
        self.apps = DynamicAppLauncher()
        self.vision = ScreenVision()
        self.system = SystemController()
        self.files = SmartFileManager()
        self.input = InputController()
        self.brain = OllamaBrain()
        self.agent = MultiStepAgent(
            self.brain,
            self.files,
            self.apps,
            self.system,
            self.web,
            self.db,
            input_controller=self.input
        )

    def is_close_command(self, raw_command: str) -> bool:
        clean = re.sub(r'[^\w\s]', '', raw_command.lower()).strip()
        close_phrases = [
            "close", "close ori", "ori close", "stop ori", "exit ori", "stop", "cancel",
            "terminate", "ori ruko", "ruko", "ruk jao", "ruk ja",
            "bye", "goodbye", "good bye", "band karo", "band kar do", "chup ho jao", "sleep ori"
        ]
        return clean in close_phrases or any(p in clean for p in ["close ori", "ori close", "band karo", "band kar do", "goodbye", "ori ruko", "ruk jao", "stop ori"])

    def is_vision_command(self, raw_command: str) -> tuple[bool, str]:
        clean = raw_command.lower().strip()
        vision_triggers = [
            "look at my screen", "see my screen", "read my screen", "what is on my screen",
            "what is on screen", "what's on my screen", "whats on my screen", "what is this on my screen",
            "check my screen", "check the screen", "view my screen", "look at screen", "read the screen",
            "screen dekho", "screen par kya hai", "meri screen dekho", "ye screen dekho",
            "screen dekh ke batao", "screen dekh kar batao", "screen padho", "screen check karo",
            "screen par kya chal raha hai", "ye error dekho", "error on screen", "what error is this",
            "explain my screen", "summarize my screen", "read this error", "look at this error",
            "what do you see on my screen", "kya dikh raha hai screen par"
        ]
        for trigger in vision_triggers:
            if trigger in clean:
                return True, raw_command

        if re.search(r'\bscreen\b.*\b(dekho|batao|padho|check|explain|read|summarize)\b', clean):
            return True, raw_command
        if re.search(r'\b(look|see|what is|read)\b.*\bscreen\b', clean):
            return True, raw_command

        return False, ""

    def handle_memory_command(self, raw_command: str, lang: str = "en") -> tuple[bool, str]:
        """
        Fast memory recognition and retrieval:
        - Saving facts/preferences
        - Recalling what Ori remembers
        - Forgetting facts
        """
        clean = raw_command.lower().strip()

        # 1. Recall Memories
        if any(w in clean for w in [
            "mere baare me kya yaad", "kya yaad hai mere", "what do you remember about me",
            "what do you remember", "my preferences", "meri preferences", "kya yaad hai",
            "kya jante ho mere baare me"
        ]):
            memories = self.db.get_all_memories()
            if not memories:
                reply = "Abhi mere paas aapke baare me koi saved memory nahi hai sir." if lang == "hi" else "I do not have any saved memories about you yet, sir."
                return True, reply

            items = [f"{m['key']} {m['value']} hai" for m in memories]
            if lang == "hi":
                reply = f"Mujhe aapke baare me yeh yaad hai sir: {', '.join(items)}."
            else:
                eng_items = [f"{m['key']}: {m['value']}" for m in memories]
                reply = f"Here is what I remember about you, sir: {', '.join(eng_items)}."
            return True, reply

        # 2. Clear All Memories
        if any(w in clean for w in ["clear memory", "forget everything", "saari memory bhool jao", "memory clear karo"]):
            self.db.clear_all_memories()
            reply = "Maine saari memory clear kar di hai sir." if lang == "hi" else "I have cleared all long-term memories, sir."
            return True, reply

        # 3. Forget Specific Memory
        forget_match = re.search(r'(?:forget|bhool\s+jao)\s+(?:ki\s+)?([a-zA-Z0-9_\s]+)', clean)
        if forget_match:
            item = forget_match.group(1).replace("mera", "").replace("meri", "").strip()
            deleted = self.db.delete_memory(item)
            if deleted:
                reply = f"Maine '{item}' ko memory se hata diya sir." if lang == "hi" else f"I have forgotten '{item}', sir."
            else:
                reply = f"'{item}' ke baare me koi memory nahi mili sir." if lang == "hi" else f"No memory found matching '{item}', sir."
            return True, reply

        # 4. Save Preference: "yaad rakho ki [X]" or "remember that [X]"
        mem_save_match = re.search(r'(?:yaad\s+rakho\s+ki|remember\s+that)\s+(.+)', clean)
        if mem_save_match:
            fact = mem_save_match.group(1).strip()
            # Parse key and value e.g. "mera favourite editor VS Code hai"
            fav_match = re.search(r'(?:mera|meri|my)?\s*(favourite|favorite|pasandida)\s+([a-zA-Z0-9_\s]+?)\s+(?:hai|is)\s+([a-zA-Z0-9_\s\+\#]+)', fact)
            if not fav_match:
                fav_match = re.search(r'(?:mera|meri|my)?\s*(favourite|favorite|pasandida)\s+([a-zA-Z0-9_\s]+?)\s+([a-zA-Z0-9_\s\+\#]+)\s+(?:hai|is)', fact)

            if fav_match:
                key = f"favorite {fav_match.group(2).strip()}"
                val = fav_match.group(3).strip()
            else:
                key = fact[:30].strip()
                val = fact

            self.db.save_memory(key, val)
            reply = f"Maine yaad rakh liya sir, aapka {key} '{val}' hai." if lang == "hi" else f"I have remembered that your {key} is '{val}', sir."
            return True, reply

        # 5. Direct Favorite Statement: "mera favourite editor vs code hai"
        direct_fav = re.search(r'(?:mera|meri|my)\s+(favourite|favorite|pasandida)\s+([a-zA-Z0-9_\s]+?)\s+(?:hai|is)\s+([a-zA-Z0-9_\s\+\#]+)', clean)
        if not direct_fav:
            direct_fav = re.search(r'(?:mera|meri|my)\s+(favourite|favorite|pasandida)\s+([a-zA-Z0-9_\s]+?)\s+([a-zA-Z0-9_\s\+\#]+)\s+(?:hai|is)', clean)

        if direct_fav:
            key = f"favorite {direct_fav.group(2).strip()}"
            val = direct_fav.group(3).strip()
            self.db.save_memory(key, val)
            reply = f"Maine yaad rakh liya sir, aapka {key} '{val}' hai." if lang == "hi" else f"I have saved to memory that your {key} is '{val}', sir."
            return True, reply

        return False, ""

    def execute(self, raw_command: str, lang: str = "en", on_progress=None) -> tuple[str, str]:
        """
        Return karta hai: (response_text, mode_type)
        mode_type: "CLOSE" | "ACTION" | "CHAT" | "VISION"
        """
        clean = raw_command.lower().strip()
        if not clean:
            return "", "EMPTY"

        # 1. Direct Close / Sleep check
        if self.is_close_command(clean):
            self.db.log_task(raw_command, "Deactivated Ori Pill (Standby Mode)")
            return "Goodbye sir", "CLOSE"

        # 2. Fast Instant Time Check
        if any(w in clean for w in ["time kitna", "what time", "current time", "kitne baje", "samay kya"]):
            now_time = datetime.now().strftime("%I:%M %p")
            reply = f"Abhi {now_time} ho rahe hain sir." if lang == "hi" else f"It is currently {now_time}, sir."
            self.db.log_task(raw_command, reply)
            return reply, "CHAT"

        # 3. Fast Persistent Memory Command Check
        is_mem, mem_reply = self.handle_memory_command(raw_command, lang=lang)
        if is_mem:
            self.db.log_task(raw_command, f"[Memory Action] {mem_reply}")
            return mem_reply, "ACTION"

        # 4. Multi-Step Complex Task Decomposition (ReAct Loop)
        if self.agent.is_multi_step_request(clean):
            plan = self.agent.plan_steps(raw_command, lang=lang)
            if plan.get("is_multi_step") and plan.get("steps"):
                reply, success = self.agent.execute_plan(plan, lang=lang, on_progress=on_progress)
                self.db.log_task(raw_command, f"[Multi-Step Agent] {reply}")
                return reply, "ACTION"

        # 5. Fast Screen Vision Trigger
        is_vision, v_query = self.is_vision_command(clean)
        if is_vision:
            b64_img = self.vision.capture_screen_b64()
            if b64_img:
                reply = self.brain.ask_vision(v_query, b64_img, lang=lang)
                self.db.log_task(raw_command, f"[Screen Vision: {self.brain.vision_model}] {reply}")
                return reply, "VISION"
            else:
                err_msg = "Screen capture failed, sir." if lang == "en" else "Screen capture nahi ho paaya sir."
                self.db.log_task(raw_command, f"[Screen Vision Error] {err_msg}", status="ERROR")
                return err_msg, "VISION"

        # 6. Fast Hardware & OS Automation (Volume, Brightness, Battery, Media, Window)
        is_sys, sys_reply = self.system.handle_command(clean, lang=lang)
        if is_sys:
            self.db.log_task(raw_command, f"[System Control] {sys_reply}")
            return sys_reply, "ACTION"

        # 7. Fast Smart File Manager & Desktop Search (Downloads, Recycle Bin, PDFs, Antigravity)
        is_file, file_reply = self.files.handle_command(clean, brain=self.brain, lang=lang)
        if is_file:
            self.db.log_task(raw_command, f"[File Manager] {file_reply}")
            return file_reply, "ACTION"

        # 8. Fast Keyboard & Mouse Input Automation (Start Search, Profiles, Tabs, Typing, Scrolling, Clicking)
        is_inp, inp_reply = self.input.handle_command(clean, lang=lang)
        if is_inp:
            self.db.log_task(raw_command, f"[Input Control] {inp_reply}")
            return inp_reply, "ACTION"

        # 9. Fast Direct English Open/Search check
        for filler in sorted(POLITE_FILLER_WORDS, key=len, reverse=True):
            clean = re.sub(rf'\b{re.escape(filler)}\b', ' ', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()

        if clean.startswith("search ") or " on flipkart" in clean or " on youtube" in clean:
            res = self.web.handle_web_command(clean)
            self.db.log_task(raw_command, res)
            return res, "ACTION"

        # 9. Natural Language Understanding via Ollama (with Memory Context injected)
        mem_ctx = self.db.get_memory_context()
        parsed = self.brain.understand_natural_command(raw_command, lang=lang, memory_context=mem_ctx)
        intent = parsed.get("intent", "CHAT").upper()

        if intent == "CLOSE_ORI":
            self.db.log_task(raw_command, "Deactivated Ori Pill (Standby Mode)")
            return "Goodbye sir", "CLOSE"

        elif intent == "MEMORY_SAVE":
            key = parsed.get("key", "preference")
            val = parsed.get("value", raw_command)
            self.db.save_memory(key, val)
            reply = parsed.get("reply") or f"Maine yaad rakh liya sir, aapka {key} '{val}' hai."
            self.db.log_task(raw_command, f"[Memory Saved] {key}: {val}")
            return reply, "ACTION"

        elif intent == "SYSTEM_CONTROL":
            action_query = parsed.get("action") or raw_command
            is_sys, sys_reply = self.system.handle_command(action_query, lang=lang)
            if is_sys:
                self.db.log_task(raw_command, f"[System Control AI] {sys_reply}")
                return sys_reply, "ACTION"
            else:
                return f"Could not perform system action for: {action_query}", "ACTION"

        elif intent == "FILE_ACTION":
            action_query = parsed.get("action") or raw_command
            is_file, file_reply = self.files.handle_command(action_query, brain=self.brain, lang=lang)
            if is_file:
                self.db.log_task(raw_command, f"[File Manager AI] {file_reply}")
                return file_reply, "ACTION"
            else:
                return f"Could not perform file action: {action_query}", "ACTION"

        elif intent in ["INPUT_ACTION", "KEYBOARD_ACTION", "MOUSE_ACTION"]:
            action_query = parsed.get("action") or raw_command
            is_inp, inp_reply = self.input.handle_command(action_query, lang=lang)
            if is_inp:
                self.db.log_task(raw_command, f"[Input Control AI] {inp_reply}")
                return inp_reply, "ACTION"
            else:
                return f"Could not perform input action: {action_query}", "ACTION"

        elif intent == "SCREEN_VISION":
            v_query = parsed.get("query") or raw_command
            b64_img = self.vision.capture_screen_b64()
            if b64_img:
                reply = self.brain.ask_vision(v_query, b64_img, lang=lang)
                self.db.log_task(raw_command, f"[Screen Vision: {self.brain.vision_model}] {reply}")
                return reply, "VISION"
            else:
                err_msg = "Screen capture failed, sir." if lang == "en" else "Screen capture nahi ho paaya sir."
                self.db.log_task(raw_command, f"[Screen Vision Error] {err_msg}", status="ERROR")
                return err_msg, "VISION"

        elif intent == "OPEN_APP":
            app_name = parsed.get("target", "").strip().lower()
            if app_name in ["chrome", "google chrome", "browser"]:
                self.web.open_in_chrome("https://www.google.com")
                res = "Opened Google Chrome"
            else:
                res = self.apps.launch(app_name)
            self.db.log_task(raw_command, f"[AI Parsed] {res}")
            return res, "ACTION"

        elif intent == "SEARCH":
            query = parsed.get("target", "").strip()
            platform = parsed.get("platform", "google").lower()
            if platform == "flipkart":
                res = self.web.handle_web_command(f"search {query} on flipkart")
            elif platform == "youtube":
                res = self.web.handle_web_command(f"search {query} on youtube")
            elif platform == "amazon":
                res = self.web.handle_web_command(f"search {query} on amazon")
            else:
                res = self.web.handle_web_command(f"search {query}")
            self.db.log_task(raw_command, f"[AI Parsed] {res}")
            return res, "ACTION"

        else:
            # Conversational Q&A Reply with Memory Context
            reply = parsed.get("reply") or self.brain.ask(raw_command, lang=lang, memory_context=mem_ctx)
            self.db.log_task(raw_command, f"[Ollama: {self.brain.selected_model}] {reply}")
            return reply, "CHAT"
