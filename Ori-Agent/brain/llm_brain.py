import re
import json
import subprocess
import urllib.request
from datetime import datetime


class OllamaBrain:
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url
        self.selected_model = self.get_fastest_available_model()
        self.vision_model = self.get_vision_model()

    def list_installed_models(self) -> list:
        try:
            result = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=4)
            lines = result.stdout.strip().splitlines()
            models = [line.split()[0] for line in lines[1:] if line.strip()]
            return models
        except Exception:
            return ["qwen3:0.6b", "gemma3:4b", "qwen3:8b"]

    def get_fastest_available_model(self) -> str:
        installed = self.list_installed_models()
        for p in ["qwen3:0.6b", "gemma3:4b", "qwen3:8b"]:
            if p in installed:
                return p
        return installed[0] if installed else "qwen3:0.6b"

    def get_vision_model(self) -> str:
        installed = self.list_installed_models()
        vision_candidates = [
            "gemma3:4b", "llama3.2-vision", "llava", "qwen2.5-vl",
            "minicpm-v", "bakllava", "gemma3"
        ]
        for v in vision_candidates:
            for inst in installed:
                if v in inst:
                    return inst
        return "gemma3:4b"

    def set_model(self, model_name: str):
        if model_name:
            self.selected_model = model_name

    def set_vision_model(self, model_name: str):
        if model_name:
            self.vision_model = model_name

    def _call_ollama(self, system_prompt: str, user_prompt: str, max_tokens: int = 240) -> str:
        payload = {
            "model": self.selected_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.45,
                "num_predict": max_tokens
            }
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            reply = data.get("message", {}).get("content", "").strip()
            reply = re.sub(r'<think>.*?</think>', '', reply, flags=re.DOTALL).strip()
            # Markdown symbols (*, #, -) hatana taaki TTS smooth bole
            reply = re.sub(r'[*#`\-•]+', ' ', reply)
            return re.sub(r'\s+', ' ', reply).strip()

    def ask_vision(self, prompt: str, image_b64: str, lang: str = "en") -> str:
        """
        Takes a base64 encoded screen image and answers the user's query about what is visible.
        """
        lang_instruction = (
            "Explain what you see on the screen in simple spoken Hindi (Hinglish) in 2 to 3 clear, complete sentences."
            if lang == "hi"
            else "Explain what you see on the screen in natural spoken English in 2 to 3 clear, complete sentences."
        )
        system_prompt = (
            "You are ORI, an intelligent personal desktop AI assistant with screen vision. "
            f"{lang_instruction} "
            "Explain clearly, directly, and conversationally. Do not use markdown, bullet points, asterisks, or formatting symbols."
        )
        user_text = prompt if prompt.strip() else "What is visible on my screen right now?"

        payload = {
            "model": self.vision_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text, "images": [image_b64]}
            ],
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.35,
                "num_predict": 220
            }
        }

        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=85) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                reply = data.get("message", {}).get("content", "").strip()
                reply = re.sub(r'<think>.*?</think>', '', reply, flags=re.DOTALL).strip()
                reply = re.sub(r'[*#`\-•]+', ' ', reply)
                return re.sub(r'\s+', ' ', reply).strip()
        except Exception as e:
            err_msg = str(e)
            if "timed out" in err_msg.lower():
                return "Screen vision processing timed out on this device, sir. Screenshot is saved in cache." if lang == "en" else "Screen vision process me time out ho gaya sir, screenshot cache me save hai."
            return f"Vision processing issue: {err_msg[:45]}"

    def understand_natural_command(self, user_text: str, lang: str = "en", memory_context: str = "") -> dict:
        now_str = datetime.now().strftime("%I:%M %p, %A, %d %B %Y")
        lang_hint = "simple spoken Hindi (Hinglish)" if lang == "hi" else "clear spoken English"
        mem_block = f"\n{memory_context}\n" if memory_context else ""

        sys_prompt = (
            "You are ORI, an intelligent personal desktop AI assistant. Analyze the user's input and respond ONLY with a valid JSON object.\n"
            f"{mem_block}"
            "Intents:\n"
            '1. {"intent": "OPEN_APP", "target": "<english app name e.g. chrome, xampp, camera, notepad, calculator, vs code>"}\n'
            '2. {"intent": "SEARCH", "target": "<search query>", "platform": "<google|youtube|flipkart|amazon>"}\n'
            '3. {"intent": "SCREEN_VISION", "query": "<what user wants to know about screen, e.g. what is open, explain error, summarize page>"}\n'
            '4. {"intent": "SYSTEM_CONTROL", "action": "<system action e.g. volume 50, mute, unmute, brightness 70, battery, ram, play, pause, next song, minimize chrome, focus vs code>"}\n'
            '5. {"intent": "FILE_ACTION", "action": "<file action e.g. clean downloads, filter pdf, search file <name>, summarize document <name>, open <file> with antigravity, folder size <name>, rename folder, delete file <name>>"}\n'
            '6. {"intent": "INPUT_ACTION", "action": "<input action e.g. start window search chrome, select profile, new tab flipkart, close tab, press enter, type <text>, scroll down, click>"}\n'
            '7. {"intent": "MEMORY_SAVE", "key": "<preference_key>", "value": "<preference_value>", "reply": "<short spoken confirmation in ' + lang_hint + '>"}\n'
            '8. {"intent": "CLOSE_ORI", "target": ""}\n'
            '9. {"intent": "CHAT", "reply": "<Provide a deep, well-explained, informative spoken answer in 3 to 4 complete sentences in ' + lang_hint + '. Explain concepts clearly with practical examples, without markdown or bullet points.>"}\n'
            f"Current local time: {now_str}.\n"
            "Output ONLY JSON."
        )

        try:
            raw = self._call_ollama(sys_prompt, user_text, max_tokens=250)
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception:
            pass

        return {"intent": "CHAT", "reply": self.ask(user_text, lang, memory_context=memory_context)}

    def ask(self, prompt: str, lang: str = "en", memory_context: str = "") -> str:
        lang_instruction = (
            "Explain deeply and clearly in simple spoken Hindi (Hinglish) in 3 to 4 complete sentences with practical examples."
            if lang == "hi"
            else "Explain deeply and clearly in natural spoken English in 3 to 4 complete sentences with practical examples."
        )
        mem_block = f" {memory_context}" if memory_context else ""
        system_prompt = (
            f"You are ORI, an intelligent desktop AI assistant.{mem_block} {lang_instruction} "
            "Do not use markdown, bullet points, or special formatting symbols."
        )
        try:
            return self._call_ollama(system_prompt, prompt, max_tokens=250)
        except Exception as e:
            return f"Ollama connection issue: {str(e)[:40]}"
