import os
import glob
import subprocess
import difflib
from pathlib import Path


class DynamicAppLauncher:
    def __init__(self):
        self.app_map = self._scan_installed_apps()

    def _scan_installed_apps(self) -> dict:
        apps = {}
        start_menu_paths = [
            os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
            os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
        ]

        for base_path in start_menu_paths:
            if os.path.exists(base_path):
                for lnk in glob.glob(os.path.join(base_path, "**", "*.lnk"), recursive=True):
                    app_name = Path(lnk).stem.lower()
                    if not any(x in app_name for x in ["uninstall", "help", "readme", "manual"]):
                        apps[app_name] = lnk

        built_in = {
            "camera": "start microsoft.windows.camera:",
            "settings": "start ms-settings:",
            "calculator": "calc.exe",
            "notepad": "notepad.exe",
            "paint": "mspaint.exe",
            "cmd": "cmd.exe",
            "terminal": "wt.exe",
            "task manager": "taskmgr.exe",
            "file explorer": "explorer.exe",
            "explorer": "explorer.exe",
        }
        apps.update(built_in)

        # C:, D:, E: drives par XAMPP check karna
        for drive in ["C", "D", "E"]:
            xampp_exe = f"{drive}:\\xampp\\xampp-control.exe"
            if os.path.exists(xampp_exe):
                apps["xampp"] = xampp_exe
                apps["xampp control panel"] = xampp_exe
                break

        return apps

    def launch(self, requested_app: str, target_argument: str = None) -> str:
        # "open", "launch", "start" ya repeat words clean karna (e.g. "xampp open xampp open" -> "xampp")
        words = requested_app.lower().strip().split()
        ignore_verbs = {"open", "launch", "start", "run", "please", "app", "application", "software", "me", "in", "with"}
        clean_words = []
        for w in words:
            if w not in ignore_verbs and w not in clean_words:
                clean_words.append(w)

        target = " ".join(clean_words).strip()
        if not target:
            return "No app name specified."

        # 1. Exact ya substring match
        for name, path in self.app_map.items():
            if target == name or target in name:
                return self._execute_path(name, path, target_argument=target_argument)

        # 2. Fuzzy match (pronunciation variations ke liye)
        matches = difflib.get_close_matches(target, self.app_map.keys(), n=1, cutoff=0.6)
        if matches:
            best_name = matches[0]
            return self._execute_path(best_name, self.app_map[best_name], target_argument=target_argument)

        # 3. Safe fallback (agar app na mile toh Windows error popup ke bajaye clean message de)
        return f"App '{target}' not found on this laptop"

    def _execute_path(self, app_name: str, path: str, target_argument: str = None) -> str:
        try:
            # Special handling for VS Code with folder/file argument
            if any(k in app_name.lower() for k in ["code", "vs code", "visual studio code"]):
                code_bin = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Microsoft VS Code" / "bin" / "code.cmd"
                if code_bin.exists():
                    cmd = [str(code_bin)]
                    if target_argument:
                        cmd.append(str(target_argument))
                    subprocess.Popen(cmd)
                    arg_str = f" with {Path(target_argument).name}" if target_argument else ""
                    return f"Opened {app_name.title()}{arg_str}"

            if target_argument:
                t_str = str(target_argument)
                if path.startswith("start "):
                    subprocess.Popen(f'{path} "{t_str}"', shell=True)
                elif path.endswith(".exe"):
                    subprocess.Popen([path, t_str])
                else:
                    os.startfile(t_str)
                return f"Opened {app_name.title()} with {Path(target_argument).name}"

            if path.startswith("start "):
                subprocess.Popen(path, shell=True)
            else:
                work_dir = os.path.dirname(path) if os.path.exists(path) else None
                subprocess.Popen([path], cwd=work_dir) if path.endswith(".exe") else os.startfile(path)
            return f"Opened {app_name.title()}"
        except Exception as e:
            return f"Failed to open {app_name}: {e}"