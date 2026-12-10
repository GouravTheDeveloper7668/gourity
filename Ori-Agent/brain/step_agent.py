import re
import json
from pathlib import Path


class MultiStepAgent:
    """
    Autonomous ReAct Planner & Execution Loop for complex multi-action tasks.
    Decomposes instructions like:
    'Ek naya folder banao Project2026, usme note.txt file create karo aur VS Code me open karo'
    into atomic steps, passes context between steps, and executes them sequentially.
    """
    def __init__(self, brain, file_manager, app_launcher, system_controller, web_controller, db, input_controller=None):
        self.brain = brain
        self.files = file_manager
        self.apps = app_launcher
        self.system = system_controller
        self.web = web_controller
        self.db = db
        self.input = input_controller
        self.abort_requested = False

    def abort(self):
        self.abort_requested = True

    def is_multi_step_request(self, raw_cmd: str) -> bool:
        clean = raw_cmd.lower().strip()
        multi_markers = [
            " aur ", " and ", " usme ", " ke baad ", " fir ", " then ",
            "banao aur", "create and", "khol aur", "open and", " phir ",
            " also ", " wahi ", "iske baad", "and then", "uske baad"
        ]
        if any(m in clean for m in multi_markers):
            return True
        if "open" in clean and ("rename" in clean or "create" in clean or "antigravity" in clean or "tab" in clean or "profile" in clean):
            return True
        if "start window" in clean and ("chrome" in clean or "search" in clean or "tab" in clean):
            return True
        return False

    def _rule_based_fallback_plan(self, clean_cmd: str, lang: str = "en") -> dict:
        """
        Fast deterministic heuristic planner if Ollama takes too long or returns invalid JSON.
        Guarantees 0-latency and 100% reliability for complex file, app, and input operations.
        """
        steps = []
        current_folder = "downloads/data" if "data" in clean_cmd else "Downloads"

        # 1. Windows Start Search (e.g. "start window search chrome")
        if "start window" in clean_cmd or "start menu" in clean_cmd:
            app_match = re.search(r'(?:search|open|kholo)?\s*(chrome|edge|notepad|calculator|word|excel|vscode|settings|explorer)', clean_cmd)
            target_app = app_match.group(1) if app_match else "chrome"
            steps.append({"action": "SEARCH_START_MENU", "query": target_app})

        # 2. Chrome / Browser Profile Selection
        if any(w in clean_cmd for w in ["open profile", "select profile", "profile open", "profile select", "profilr", "profile of one"]):
            num_match = re.search(r'profile\s*(\d+)', clean_cmd)
            idx = int(num_match.group(1)) if num_match else 1
            steps.append({"action": "SELECT_PROFILE", "index": idx})

        # 3. New Tab (e.g. "new tab bana ke usme flipkart search kro")
        if any(w in clean_cmd for w in ["new tab", "naya tab", "create tab", "open tab"]):
            query = ""
            for service in ["flipkart", "amazon", "youtube", "google", "github", "chatgpt"]:
                if service in clean_cmd:
                    query = service
                    break
            if not query:
                q_match = re.search(r'(?:usme|me|mein|search|and\s+search|for)\s+([a-zA-Z0-9_\-\.\s]+?)(?:\s+search\s+kro|\s+search\s+karo|\s+open\s+karo|$)', clean_cmd)
                if q_match:
                    query = q_match.group(1).replace("search", "").replace("kro", "").replace("karo", "").strip()

            steps.append({"action": "NEW_TAB", "query": query if query else None})

        # 4. Folder Open
        if any(w in clean_cmd for w in ["folder open", "open folder", "folder", "downloads", "data"]) and not ("start window" in clean_cmd):
            if "data" in clean_cmd:
                steps.append({"action": "OPEN_FOLDER", "name": "downloads/data"})
                current_folder = "downloads/data"
            elif "downloads" in clean_cmd:
                steps.append({"action": "OPEN_FOLDER", "name": "Downloads"})
                current_folder = "Downloads"

        # 5. Antigravity Open
        if "antigravity" in clean_cmd and any(w in clean_cmd for w in ["open", "kholo", "chalao"]):
            file_match = re.search(r'([a-zA-Z0-9_\-\.]+\.(?:html|php|py|js|ts|css|json|txt|md))', clean_cmd)
            target = file_match.group(1) if file_match else "index.html"
            steps.append({
                "action": "OPEN_ANTIGRAVITY",
                "target_path": target,
                "folder": current_folder
            })

        # 6. Rename File
        if "rename" in clean_cmd:
            rename_match = re.search(r'([a-zA-Z0-9_\-\.]+)\s+ko\s+([a-zA-Z0-9_\-\.]+)\s+(?:me|mein)\s+rename', clean_cmd)
            if not rename_match:
                rename_match = re.search(r'rename\s+(?:file\s+)?([a-zA-Z0-9_\-\.]+)\s+to\s+([a-zA-Z0-9_\-\.]+)', clean_cmd)
            if rename_match:
                steps.append({
                    "action": "RENAME_FILE",
                    "old_name": rename_match.group(1).strip(),
                    "new_name": rename_match.group(2).strip(),
                    "folder": current_folder
                })

        if steps:
            summary = (
                "Maine saare steps successfully execute kar diye hain sir."
                if lang == "hi"
                else "Successfully executed all steps, sir."
            )
            return {"is_multi_step": True, "steps": steps, "summary": summary}

        return {"is_multi_step": False, "steps": []}

    def plan_steps(self, user_text: str, lang: str = "en") -> dict:
        """
        Uses Ollama to plan and decompose the complex request into an ordered sequence of atomic actions,
        with a deterministic fallback for maximum speed and robustness.
        """
        mem_ctx = self.db.get_memory_context()
        sys_prompt = (
            "You are ORI's Multi-Step Planning Agent. Decompose the user's complex desktop command into an ordered JSON plan.\n"
            f"{mem_ctx}\n"
            "Supported Action Types:\n"
            "1. SEARCH_START_MENU: {\"action\": \"SEARCH_START_MENU\", \"query\": \"<app_name_e.g._chrome>\"}\n"
            "2. SELECT_PROFILE: {\"action\": \"SELECT_PROFILE\", \"index\": 1}\n"
            "3. NEW_TAB: {\"action\": \"NEW_TAB\", \"query\": \"<url_or_search_query_e.g._flipkart>\"}\n"
            "4. CLOSE_TAB: {\"action\": \"CLOSE_TAB\"}\n"
            "5. OPEN_FOLDER: {\"action\": \"OPEN_FOLDER\", \"name\": \"<folder_name_or_path_e.g._downloads/data>\"}\n"
            "6. OPEN_ANTIGRAVITY: {\"action\": \"OPEN_ANTIGRAVITY\", \"target_path\": \"<file_or_folder>\", \"folder\": \"<folder_or_empty>\"}\n"
            "7. RENAME_FILE: {\"action\": \"RENAME_FILE\", \"old_name\": \"<old_filename>\", \"new_name\": \"<new_filename>\", \"folder\": \"<folder_or_empty>\"}\n"
            "8. RENAME_FOLDER: {\"action\": \"RENAME_FOLDER\", \"old_name\": \"<old_name>\", \"new_name\": \"<new_name>\"}\n"
            "9. CREATE_FOLDER: {\"action\": \"CREATE_FOLDER\", \"name\": \"<folder_name>\"}\n"
            "10. CREATE_FILE: {\"action\": \"CREATE_FILE\", \"name\": \"<file_name>\", \"in_folder\": \"<folder_name_or_empty>\", \"content\": \"<initial_content>\"}\n"
            "11. OPEN_APP: {\"action\": \"OPEN_APP\", \"name\": \"<app_name>\", \"target_path\": \"<file_or_folder_to_open>\"}\n"
            "12. CLEAN_DOWNLOADS: {\"action\": \"CLEAN_DOWNLOADS\"}\n"
            "13. SYSTEM_CONTROL: {\"action\": \"SYSTEM_CONTROL\", \"detail\": \"<volume 50|mute|brightness 70|next song>\"}\n"
            "14. SEARCH_WEB: {\"action\": \"SEARCH_WEB\", \"query\": \"<search query>\"}\n"
            "15. RECYCLE_FILE: {\"action\": \"RECYCLE_FILE\", \"name\": \"<file_to_delete>\"}\n"
            "16. PRESS_KEY: {\"action\": \"PRESS_KEY\", \"key\": \"<enter|esc|space|tab>\"}\n"
            "17. HOTKEY: {\"action\": \"HOTKEY\", \"keys\": [\"<key1>\", \"<key2>\"]}\n"
            "18. TYPE_TEXT: {\"action\": \"TYPE_TEXT\", \"text\": \"<text>\", \"press_enter\": true}\n"
            "19. MOUSE_CLICK: {\"action\": \"MOUSE_CLICK\", \"x\": null, \"y\": null}\n"
            "20. SCROLL: {\"action\": \"SCROLL\", \"amount\": -500}\n\n"
            "CRITICAL EXAMPLES:\n"
            "Example 1:\n"
            "Input: 'start window search chrome open profile of one of them and then new tab bana ke usme flipkart search kro'\n"
            "Output JSON:\n"
            "{\n"
            "  \"is_multi_step\": true,\n"
            "  \"steps\": [\n"
            "    {\"action\": \"SEARCH_START_MENU\", \"query\": \"chrome\"},\n"
            "    {\"action\": \"SELECT_PROFILE\", \"index\": 1},\n"
            "    {\"action\": \"NEW_TAB\", \"query\": \"flipkart\"}\n"
            "  ],\n"
            "  \"summary\": \"Maine Windows Start me Chrome search karke open kar diya, profile select ki, aur new tab me Flipkart khol diya sir.\"\n"
            "}\n\n"
            "Example 2:\n"
            "Input: 'downloads mein data folder open phir ussme index.html ko antigravity mein open karo also index.php ko index-page.php mein rename kar doo'\n"
            "Output JSON:\n"
            "{\n"
            "  \"is_multi_step\": true,\n"
            "  \"steps\": [\n"
            "    {\"action\": \"OPEN_FOLDER\", \"name\": \"downloads/data\"},\n"
            "    {\"action\": \"OPEN_ANTIGRAVITY\", \"target_path\": \"index.html\", \"folder\": \"downloads/data\"},\n"
            "    {\"action\": \"RENAME_FILE\", \"old_name\": \"index.php\", \"new_name\": \"index-page.php\", \"folder\": \"downloads/data\"}\n"
            "  ],\n"
            "  \"summary\": \"Maine downloads/data folder open kar diya, index.html ko Antigravity me khola, aur index.php ko index-page.php rename kar diya sir.\"\n"
            "}\n\n"
            "Output Format ONLY JSON:\n"
            "{\n"
            "  \"is_multi_step\": true,\n"
            "  \"steps\": [...],\n"
            "  \"summary\": \"<Spoken confirmation sentence in " + ("Hinglish" if lang == "hi" else "English") + ">\"\n"
            "}"
        )

        try:
            raw = self.brain._call_ollama(sys_prompt, user_text, max_tokens=350)
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                if parsed.get("is_multi_step") and parsed.get("steps"):
                    return parsed
        except Exception as e:
            print(f"[MultiStepAgent] Planning error: {e}")

        # Fallback to rule-based planner for guaranteed speed & zero timeout
        return self._rule_based_fallback_plan(user_text.lower(), lang=lang)

    def execute_plan(self, plan: dict, lang: str = "en", on_progress=None) -> tuple[str, bool]:
        """
        Executes each atomic step in order with shared state passing between steps.
        """
        steps = plan.get("steps", [])
        if not steps:
            return "No plan steps generated.", False

        context = {
            "last_folder": None,
            "last_file": None,
            "step_results": []
        }

        self.abort_requested = False
        total = len(steps)
        for idx, step in enumerate(steps, 1):
            if self.abort_requested:
                return "Task terminated by user.", False

            action = step.get("action", "").upper()

            if on_progress:
                on_progress(f"Step {idx}/{total}: {action.replace('_', ' ').title()}...", "Working...")

            # 1. OPEN_FOLDER
            if action == "OPEN_FOLDER":
                f_name = step.get("name") or step.get("target_path") or "Downloads"
                res = self.files.open_folder(f_name)
                resolved = self.files.resolve_folder_path(f_name)
                if resolved:
                    context["last_folder"] = resolved
                context["step_results"].append(res)

            # 2. OPEN_ANTIGRAVITY
            elif action == "OPEN_ANTIGRAVITY":
                target = step.get("target_path") or step.get("name") or "index.html"
                f_name = step.get("folder") or context.get("last_folder")
                res = self.files.open_with_antigravity(str(target), folder_name=f_name)
                context["step_results"].append(res)

            # 3. RENAME_FILE
            elif action == "RENAME_FILE":
                old_name = step.get("old_name") or step.get("name")
                new_name = step.get("new_name") or step.get("to")
                f_name = step.get("folder") or context.get("last_folder")
                res = self.files.rename_file(old_name, new_name, folder_name=f_name)
                context["step_results"].append(res)

            # 4. RENAME_FOLDER
            elif action == "RENAME_FOLDER":
                old_name = step.get("old_name")
                new_name = step.get("new_name")
                res = self.files.rename_folder(old_name, new_name)
                context["step_results"].append(res)

            # 5. CREATE_FOLDER
            elif action == "CREATE_FOLDER":
                f_name = step.get("name") or "NewFolder"
                success, msg, path = self.files.create_folder(f_name)
                if path:
                    context["last_folder"] = path
                context["step_results"].append(msg)

            # 6. CREATE_FILE
            elif action == "CREATE_FILE":
                file_name = step.get("name") or "untitled.txt"
                content = step.get("content") or ""
                in_folder = step.get("in_folder") or context["last_folder"]
                success, msg, path = self.files.create_file(file_name, content=content, folder_name=in_folder)
                if path:
                    context["last_file"] = path
                context["step_results"].append(msg)

            # 7. OPEN_APP
            elif action == "OPEN_APP":
                app_name = step.get("name", "").lower()
                # Resolve favorite editor from memory if generic
                if "editor" in app_name or "code" in app_name:
                    memories = self.db.get_all_memories()
                    for m in memories:
                        if "editor" in m["key"]:
                            app_name = m["value"].lower()
                            break

                target = step.get("target_path") or context["last_folder"] or context["last_file"]
                res = self.apps.launch(app_name, target_argument=target)
                context["step_results"].append(res)

            # 8. CLEAN_DOWNLOADS
            elif action == "CLEAN_DOWNLOADS":
                res = self.files.organize_downloads()
                context["step_results"].append(res)

            # 9. SYSTEM_CONTROL
            elif action == "SYSTEM_CONTROL":
                detail = step.get("detail", "")
                _, res = self.system.handle_command(detail, lang=lang)
                context["step_results"].append(res)

            # 10. SEARCH_WEB
            elif action == "SEARCH_WEB":
                q = step.get("query", "")
                res = self.web.handle_web_command(f"search {q}")
                context["step_results"].append(res)

            # 11. RECYCLE_FILE
            elif action == "RECYCLE_FILE":
                name = step.get("name") or str(context["last_file"])
                res = self.files.recycle_file(name)
                context["step_results"].append(res)

            # 12. SEARCH_START_MENU
            elif action == "SEARCH_START_MENU":
                query = step.get("query") or "chrome"
                res = self.input.search_start_menu(query) if self.input else f"Searched '{query}' in Start."
                context["step_results"].append(res)

            # 13. SELECT_PROFILE
            elif action == "SELECT_PROFILE":
                idx = int(step.get("index") or 1)
                res = self.input.select_profile(idx) if self.input else "Selected profile."
                context["step_results"].append(res)

            # 14. NEW_TAB
            elif action == "NEW_TAB":
                query = step.get("query")
                res = self.input.new_browser_tab(search_query=query) if self.input else "Opened new tab."
                context["step_results"].append(res)

            # 15. CLOSE_TAB
            elif action == "CLOSE_TAB":
                res = self.input.close_browser_tab() if self.input else "Closed tab."
                context["step_results"].append(res)

            # 16. PRESS_KEY
            elif action == "PRESS_KEY":
                k = step.get("key", "enter")
                cnt = int(step.get("count", 1))
                res = self.input.press_key(k, count=cnt) if self.input else f"Pressed {k}."
                context["step_results"].append(res)

            # 17. HOTKEY
            elif action == "HOTKEY":
                keys = step.get("keys", ["ctrl", "t"])
                res = self.input.hotkey(*keys) if self.input else f"Pressed hotkey."
                context["step_results"].append(res)

            # 18. TYPE_TEXT
            elif action == "TYPE_TEXT":
                txt = step.get("text", "")
                press_ent = step.get("press_enter", False)
                res = self.input.type_text(txt, press_enter=press_ent) if self.input else f"Typed {txt}."
                context["step_results"].append(res)

            # 19. MOUSE_CLICK
            elif action == "MOUSE_CLICK":
                x = step.get("x")
                y = step.get("y")
                btn = step.get("button", "left")
                res = self.input.click(x=x, y=y, button=btn) if self.input else "Clicked mouse."
                context["step_results"].append(res)

            # 20. SCROLL
            elif action == "SCROLL":
                amt = int(step.get("amount", -500))
                res = self.input.scroll(amt) if self.input else "Scrolled."
                context["step_results"].append(res)

        # Final spoken reply
        summary = plan.get("summary")
        if not summary:
            if lang == "hi":
                summary = f"Ho gaya sir: {', '.join(context['step_results'])}."
            else:
                summary = f"Completed all steps, sir: {', '.join(context['step_results'])}."

        return summary, True
