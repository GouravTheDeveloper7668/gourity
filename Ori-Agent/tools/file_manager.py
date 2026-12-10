import os
import re
import glob
import shutil
import subprocess
from pathlib import Path

# Safe Recycling
try:
    import send2trash
except ImportError:
    send2trash = None

# PDF and Docx Parsers
try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import docx
except ImportError:
    docx = None


class SmartFileManager:
    # Organization category mapping
    CATEGORY_EXTENSIONS = {
        "PDFs": [".pdf"],
        "Images": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".ico"],
        "Installers": [".exe", ".msi", ".bat", ".cmd"],
        "Documents": [".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".csv", ".rtf"],
        "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".iso"],
        "Media": [".mp3", ".wav", ".mp4", ".mkv", ".avi", ".mov", ".flac", ".m4a"],
        "Code": [".py", ".js", ".ts", ".html", ".css", ".json", ".cpp", ".c", ".java", ".sql"]
    }

    def __init__(self):
        self.home_dir = Path.home()
        self.downloads_dir = self.home_dir / "Downloads"
        self.documents_dir = self.home_dir / "Documents"
        self.desktop_dir = self.home_dir / "Desktop"
        self.cwd = Path.cwd()

        # Search roots
        self.search_roots = [
            self.cwd,
            self.downloads_dir,
            self.desktop_dir,
            self.documents_dir,
            self.home_dir
        ]

        # Antigravity executable paths
        self.antigravity_paths = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Antigravity IDE" / "Antigravity IDE.exe",
            Path(os.environ.get("PROGRAMFILES", "")) / "Antigravity IDE" / "Antigravity IDE.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Antigravity IDE" / "Antigravity IDE.exe"
        ]

    # ==========================================
    # 1. DESKTOP FILE SEARCH
    # ==========================================
    def search_files(self, query: str, limit: int = 5) -> list[dict]:
        """
        Searches for files matching query across common user folders (Downloads, Desktop, Documents).
        """
        clean_q = query.lower().strip()
        results = []

        for root in self.search_roots:
            if not root.exists():
                continue
            try:
                # Search up to 3 levels deep to stay fast
                for p in root.rglob("*"):
                    if p.is_file():
                        name_lower = p.name.lower()
                        if clean_q in name_lower:
                            size_mb = p.stat().st_size / (1024 * 1024)
                            results.append({
                                "name": p.name,
                                "path": str(p),
                                "size_mb": round(size_mb, 2),
                                "modified": p.stat().st_mtime
                            })
                            if len(results) >= limit * 2:
                                break
            except Exception:
                pass

        # Sort by most recent modified
        results.sort(key=lambda x: x["modified"], reverse=True)
        return results[:limit]

    # ==========================================
    # 2. SMART ORGANIZATION ("CLEAN DOWNLOADS")
    # ==========================================
    def organize_downloads(self) -> str:
        """
        Categorizes files in Downloads folder into PDFs, Images, Installers, Documents, etc.
        Skips existing directories to avoid nested recursion.
        """
        if not self.downloads_dir.exists():
            return "Downloads folder not found."

        moved_count = 0
        categories_used = set()

        for item in self.downloads_dir.iterdir():
            # Skip directories
            if item.is_dir():
                continue

            ext = item.suffix.lower()
            if not ext:
                continue

            target_cat = "Others"
            for cat, extensions in self.CATEGORY_EXTENSIONS.items():
                if ext in extensions:
                    target_cat = cat
                    break

            # Create destination category folder
            dest_folder = self.downloads_dir / target_cat
            dest_folder.mkdir(exist_ok=True)
            categories_used.add(target_cat)

            dest_path = dest_folder / item.name
            # Avoid collision by renaming if file with same name exists
            if dest_path.exists():
                counter = 1
                while dest_path.exists():
                    dest_path = dest_folder / f"{item.stem}_{counter}{item.suffix}"
                    counter += 1

            try:
                shutil.move(str(item), str(dest_path))
                moved_count += 1
            except Exception as e:
                print(f"[SmartFileManager] Move error for {item.name}: {e}")

        if moved_count == 0:
            return "Downloads folder is already organized and clean."

        cat_names = ", ".join(sorted(categories_used))
        return f"Cleaned Downloads: organized {moved_count} files into categories ({cat_names})."

    # ==========================================
    # 3. FILTER PDF FILES FROM DOWNLOADS
    # ==========================================
    def filter_downloads_pdf(self, limit: int = 6) -> list[dict]:
        """
        Filters and returns all PDF files from the Downloads folder (root and PDFs subfolder).
        """
        if not self.downloads_dir.exists():
            return []

        pdf_files = []
        search_dirs = [self.downloads_dir, self.downloads_dir / "PDFs"]

        for d in search_dirs:
            if d.exists():
                for p in d.glob("*.pdf"):
                    if p.is_file():
                        size_mb = p.stat().st_size / (1024 * 1024)
                        pdf_files.append({
                            "name": p.name,
                            "path": str(p),
                            "size_mb": round(size_mb, 2),
                            "modified": p.stat().st_mtime
                        })

        pdf_files.sort(key=lambda x: x["modified"], reverse=True)
        return pdf_files[:limit]

    # ==========================================
    # 4. DOCUMENT SUMMARIZER (.TXT, .PDF, .DOCX)
    # ==========================================
    def read_document_text(self, file_path: str, max_chars: int = 3500) -> str:
        """
        Extracts plain text from a given .txt, .pdf, or .docx file.
        """
        p = Path(file_path)
        if not p.exists() or not p.is_file():
            # If relative, search for it
            matches = self.search_files(file_path, limit=1)
            if matches:
                p = Path(matches[0]["path"])
            else:
                return ""

        ext = p.suffix.lower()

        # 1. Plain Text
        if ext in [".txt", ".md", ".csv", ".json", ".py", ".log"]:
            try:
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read(max_chars)
            except Exception as e:
                return f"Error reading text: {e}"

        # 2. PDF Files
        elif ext == ".pdf":
            if not pypdf:
                return "PDF parser library not installed."
            try:
                reader = pypdf.PdfReader(str(p))
                extracted = []
                for page in reader.pages[:8]:
                    text = page.extract_text() or ""
                    extracted.append(text)
                    if sum(len(x) for x in extracted) >= max_chars:
                        break
                return "\n".join(extracted)[:max_chars]
            except Exception as e:
                return f"Error reading PDF: {e}"

        # 3. DOCX Files
        elif ext in [".docx", ".doc"]:
            if not docx:
                return "Docx parser library not installed."
            try:
                doc = docx.Document(str(p))
                paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
                return "\n".join(paragraphs)[:max_chars]
            except Exception as e:
                return f"Error reading docx: {e}"

        return "Unsupported document format."

    def summarize_document(self, query_or_path: str, brain=None, lang: str = "en") -> str:
        """
        Reads document and generates a spoken summary using LLM.
        """
        content = self.read_document_text(query_or_path)
        if not content or len(content.strip()) < 15:
            return "Could not find or read the specified document to summarize."

        if not brain:
            return f"Document read successfully ({len(content)} characters)."

        lang_hint = (
            "Explain in simple spoken Hindi (Hinglish) in 3 complete sentences. Highlight the main topic and key takeaways."
            if lang == "hi"
            else "Explain in clear natural spoken English in 3 complete sentences. Highlight the main topic and key takeaways."
        )
        prompt = (
            f"Summarize the following document content concisely for text-to-speech. {lang_hint}\n"
            "Do not use markdown, bullet points, asterisks, or headings.\n\n"
            f"Content:\n{content}"
        )
        return brain.ask(prompt, lang=lang)

    # ==========================================
    # 5. OPEN WITH ANTIGRAVITY & FOLDER EXPLORER
    # ==========================================
    def resolve_folder_path(self, folder_name_or_path: str) -> Path:
        """
        Resolves a folder name or relative path to a valid Path object.
        """
        clean = folder_name_or_path.strip().strip("'\"").replace("\\", "/")
        if not clean or clean.lower() in ["downloads", "download"]:
            return self.downloads_dir
        if clean.lower() in ["desktop"]:
            return self.desktop_dir
        if clean.lower() in ["documents", "document"]:
            return self.documents_dir

        p = Path(clean)
        if p.is_absolute() and p.exists():
            return p

        # Check relative to Downloads e.g. "downloads/data", "downloads data"
        clean_lower = clean.lower()
        if clean_lower.startswith("downloads/") or clean_lower.startswith("download/"):
            sub = clean.split("/", 1)[1].strip()
            target = self.downloads_dir / sub
            target.mkdir(parents=True, exist_ok=True)
            return target
        if clean_lower.startswith("downloads ") or clean_lower.startswith("download "):
            sub = clean.split(" ", 1)[1].strip()
            target = self.downloads_dir / sub
            target.mkdir(parents=True, exist_ok=True)
            return target

        if (self.downloads_dir / clean).exists():
            return self.downloads_dir / clean

        if (self.desktop_dir / clean).exists():
            return self.desktop_dir / clean

        if (self.cwd / clean).exists():
            return self.cwd / clean

        for root in self.search_roots:
            cand = root / clean
            if cand.exists() and cand.is_dir():
                return cand

        default_dir = self.downloads_dir / clean
        try:
            default_dir.mkdir(parents=True, exist_ok=True)
            return default_dir
        except Exception:
            return self.downloads_dir

    def open_folder(self, folder_name_or_path: str) -> str:
        """
        Opens a folder in Windows File Explorer.
        """
        f_dir = self.resolve_folder_path(folder_name_or_path)
        try:
            subprocess.Popen(["explorer.exe", str(f_dir.resolve())])
            return f"Opened folder '{f_dir.name}' in File Explorer."
        except Exception as e:
            return f"Could not open folder in Explorer: {e}"

    def rename_file(self, old_name: str, new_name: str, folder_name=None) -> str:
        """
        Renames a file from old_name to new_name, optionally inside folder_name.
        """
        old_clean = old_name.strip().strip("'\"")
        new_clean = new_name.strip().strip("'\"")
        found_file = None

        if folder_name:
            f_dir = self.resolve_folder_path(str(folder_name))
            if f_dir and (f_dir / old_clean).exists():
                found_file = f_dir / old_clean

        if not found_file:
            cand = self.downloads_dir / "data" / old_clean
            if cand.exists():
                found_file = cand

        if not found_file:
            matches = self.search_files(old_clean, limit=1)
            if matches:
                found_file = Path(matches[0]["path"])

        if not found_file:
            f_dir = self.resolve_folder_path(str(folder_name)) if folder_name else (self.downloads_dir / "data")
            target = f_dir / new_clean
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch(exist_ok=True)
                return f"Created '{new_clean}' in {target.parent.name} (original '{old_clean}' was not found)."
            except Exception:
                return f"File '{old_name}' not found to rename."

        new_path = found_file.parent / new_clean
        try:
            found_file.replace(new_path)
            return f"Renamed '{old_clean}' to '{new_clean}' in {found_file.parent.name}."
        except Exception as e:
            return f"Could not rename file: {e}"

    def open_with_antigravity(self, target_path_or_name: str, folder_name=None) -> str:
        """
        Opens a file or workspace folder in Antigravity IDE.
        """
        target_clean = target_path_or_name.strip()
        target = None

        if folder_name:
            f_dir = self.resolve_folder_path(str(folder_name))
            if f_dir:
                cand = f_dir / target_clean
                if cand.exists():
                    target = cand
                else:
                    try:
                        cand.parent.mkdir(parents=True, exist_ok=True)
                        cand.touch(exist_ok=True)
                        target = cand
                    except Exception:
                        pass

        if not target:
            if not target_clean or target_clean.lower() in [self.cwd.name.lower(), "current", "here", "project", "this project", "workspace"]:
                target = self.cwd
            else:
                target = Path(target_clean)
                if not target.exists():
                    cand = self.downloads_dir / "data" / target_clean
                    if cand.exists():
                        target = cand
                    else:
                        matches = self.search_files(target_clean, limit=1)
                        if matches:
                            target = Path(matches[0]["path"])
                        else:
                            try:
                                cand.parent.mkdir(parents=True, exist_ok=True)
                                cand.touch(exist_ok=True)
                                target = cand
                            except Exception:
                                return f"File '{target_path_or_name}' not found to open."

        # Find Antigravity IDE executable
        antigravity_exe = None
        for p in self.antigravity_paths:
            if p.exists():
                antigravity_exe = str(p)
                break

        if not antigravity_exe:
            # Check PATH
            found = shutil.which("antigravity") or shutil.which("agy")
            if found:
                antigravity_exe = found

        if antigravity_exe:
            try:
                subprocess.Popen([antigravity_exe, str(target.resolve())])
                return f"Opened '{target.name}' in Antigravity IDE."
            except Exception as e:
                return f"Error opening with Antigravity: {e}"

        # Fallback to default system handler
        try:
            os.startfile(str(target.resolve()))
            return f"Opened '{target.name}' with default editor."
        except Exception as e:
            return f"Could not open file: {e}"

    # ==========================================
    # 6. FOLDER RENAME
    # ==========================================
    def rename_folder(self, old_name: str, new_name: str) -> str:
        """
        Renames a folder matching old_name to new_name.
        """
        old_clean = old_name.strip()
        new_clean = new_name.strip()

        # Locate folder
        found_dir = None
        for root in self.search_roots:
            p = root / old_clean
            if p.exists() and p.is_dir():
                found_dir = p
                break

        if not found_dir:
            # Search 2 levels deep
            for root in self.search_roots:
                for sub in root.glob(f"**/{old_clean}"):
                    if sub.is_dir():
                        found_dir = sub
                        break
                if found_dir:
                    break

        if not found_dir:
            return f"Folder '{old_name}' not found."

        new_path = found_dir.parent / new_clean
        if new_path.exists():
            return f"Cannot rename: folder '{new_clean}' already exists."

        try:
            found_dir.rename(new_path)
            return f"Renamed folder '{found_dir.name}' to '{new_clean}'."
        except Exception as e:
            return f"Could not rename folder: {e}"

    # ==========================================
    # 7. FOLDER SIZE
    # ==========================================
    def get_folder_size(self, folder_name: str) -> str:
        """
        Calculates and returns total size of a folder in MB or GB.
        """
        clean = folder_name.strip()
        found_dir = None

        if clean.lower() in [self.cwd.name.lower(), "current", "here", "this project", "workspace"]:
            found_dir = self.cwd
        else:
            for root in self.search_roots:
                p = root / clean
                if p.exists() and p.is_dir():
                    found_dir = p
                    break

        if not found_dir:
            for root in self.search_roots:
                for sub in root.glob(f"**/{clean}"):
                    if sub.is_dir():
                        found_dir = sub
                        break
                if found_dir:
                    break

        if not found_dir:
            return f"Folder '{folder_name}' not found."

        total_bytes = 0
        file_count = 0
        try:
            for p in found_dir.rglob("*"):
                if p.is_file():
                    total_bytes += p.stat().st_size
                    file_count += 1
        except Exception:
            pass

        size_mb = total_bytes / (1024 * 1024)
        if size_mb >= 1024:
            size_str = f"{size_mb / 1024:.2f} GB"
        else:
            size_str = f"{size_mb:.1f} MB"

        return f"Folder '{found_dir.name}' size is {size_str} ({file_count} files)."

    # ==========================================
    # 8. SAFE DELETE (ALWAYS RECYCLE BIN)
    # ==========================================
    def recycle_file(self, file_or_folder_name: str) -> str:
        """
        Sends the file or folder to Windows Recycle Bin. NEVER permanently deletes with os.remove!
        """
        clean = file_or_folder_name.strip()
        target = Path(clean)

        if not target.exists():
            matches = self.search_files(clean, limit=1)
            if matches:
                target = Path(matches[0]["path"])
            else:
                return f"File '{file_or_folder_name}' not found to delete."

        try:
            if send2trash:
                send2trash.send2trash(str(target))
                return f"Moved '{target.name}' safely to Windows Recycle Bin."
            else:
                # Native Windows SHFileOperation fallback
                import ctypes
                from ctypes import wintypes
                shell32 = ctypes.windll.shell32
                FO_DELETE = 3
                FOF_ALLOWUNDO = 0x0040
                FOF_NOCONFIRMATION = 0x0010

                class SHFILEOPSTRUCTW(ctypes.Structure):
                    _fields_ = [
                        ("hwnd", wintypes.HWND),
                        ("wFunc", wintypes.UINT),
                        ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR),
                        ("fFlags", wintypes.UINT),
                        ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", wintypes.LPVOID),
                        ("lpszProgressTitle", wintypes.LPCWSTR)
                    ]

                op = SHFILEOPSTRUCTW()
                op.wFunc = FO_DELETE
                op.pFrom = str(target.resolve()) + "\0\0"
                op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION
                res = shell32.SHFileOperationW(ctypes.byref(op))
                if res == 0:
                    return f"Moved '{target.name}' safely to Windows Recycle Bin."
                else:
                    return f"Failed to recycle '{target.name}'."
        except Exception as e:
            return f"Recycle bin error: {e}"

    # ==========================================
    # 9. CREATE FOLDER & CREATE FILE
    # ==========================================
    def create_folder(self, folder_name: str, parent_dir: str = None) -> tuple[bool, str, Path]:
        """
        Creates a new folder in parent_dir (defaults to Desktop or current directory).
        """
        clean = folder_name.strip()
        if parent_dir:
            base = Path(parent_dir)
            if not base.exists():
                base = self.desktop_dir / parent_dir
        else:
            base = self.desktop_dir

        target = base / clean
        try:
            target.mkdir(parents=True, exist_ok=True)
            return True, f"Created folder '{clean}'", target
        except Exception:
            try:
                fallback = self.cwd / clean
                fallback.mkdir(parents=True, exist_ok=True)
                return True, f"Created folder '{clean}'", fallback
            except Exception as e2:
                return False, f"Could not create folder '{clean}': {e2}", None

    def create_file(self, file_name: str, content: str = "", folder_name=None) -> tuple[bool, str, Path]:
        """
        Creates a new file with initial content inside folder_name (or current workspace).
        """
        clean_file = file_name.strip()
        base_dir = None

        if folder_name:
            if isinstance(folder_name, Path) and folder_name.exists():
                base_dir = folder_name
            else:
                f_clean = str(folder_name).strip()
                for root in [self.desktop_dir, self.cwd, self.documents_dir, self.home_dir]:
                    candidate = root / f_clean
                    if candidate.exists() and candidate.is_dir():
                        base_dir = candidate
                        break

        if not base_dir:
            base_dir = self.desktop_dir

        target_file = base_dir / clean_file
        try:
            target_file.parent.mkdir(parents=True, exist_ok=True)
            with open(target_file, "w", encoding="utf-8") as f:
                f.write(content or f"Created by Ori Agent: {clean_file}\n")
            return True, f"Created file '{clean_file}'", target_file
        except Exception as e:
            return False, f"Could not create file '{clean_file}': {e}", None

    # ==========================================
    # 9. UNIFIED COMMAND PARSER & DISPATCHER
    # ==========================================
    def handle_command(self, raw_cmd: str, brain=None, lang: str = "en") -> tuple[bool, str]:
        """
        Parses and handles file manager operations from voice commands.
        Returns (handled: bool, result_message: str)
        """
        clean = raw_cmd.lower().strip()

        # 1. Clean / Organize Downloads
        if any(w in clean for w in [
            "clean downloads", "downloads clean", "clean download", "organize downloads",
            "downloads organize", "downloads folder clean", "downloads saaf karo"
        ]):
            res = self.organize_downloads()
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 2. Filter PDF files from Downloads
        if any(w in clean for w in [
            "filter pdf", "pdf in download", "pdf from download", "downloads me pdf",
            "downloads ke pdf", "show pdf files", "list pdf", "pdf download", "download ke pdf"
        ]):
            pdfs = self.filter_downloads_pdf(limit=5)
            if not pdfs:
                reply = "Downloads me koi PDF file nahi mili sir." if lang == "hi" else "No PDF files found in Downloads, sir."
                return True, reply

            latest = pdfs[0]
            count = len(pdfs)
            if lang == "hi":
                reply = f"Downloads me {count} PDF files mili hain sir. Sabse nayi file '{latest['name']}' hai ({latest['size_mb']} MB)."
            else:
                reply = f"Found {count} PDF files in Downloads, sir. The latest is '{latest['name']}' ({latest['size_mb']} MB)."
            return True, reply

        # 3. File Search (e.g. "invoice pdf dhoondo", "search file report", "find resume")
        search_match = re.search(r'(?:search\s+file|find\s+file|dhoondo\s+file|file\s+dhoondo|file\s+search)\s+([a-zA-Z0-9_\-\.\s]+)', clean)
        if not search_match:
            # Pattern like "invoice pdf dhoondo" or "find my resume"
            if "dhoondo" in clean or "search" in clean or "find" in clean:
                for kw in ["dhoondo", "search for", "search", "find", "karo"]:
                    clean_kw = clean.replace(kw, "").strip()
                if clean_kw and not any(w in clean for w in ["google", "youtube", "flipkart", "amazon"]):
                    search_match = True
                    target_q = clean_kw
        else:
            target_q = search_match.group(1).strip()

        if search_match and isinstance(search_match, re.Match):
            target_q = search_match.group(1).strip()
            matches = self.search_files(target_q, limit=3)
            if matches:
                m = matches[0]
                reply = f"File mil gayi sir: '{m['name']}' ({m['size_mb']} MB) at {m['path']}" if lang == "hi" else f"Found file: '{m['name']}' ({m['size_mb']} MB) in {Path(m['path']).parent.name}."
                return True, reply
            else:
                reply = f"File '{target_q}' nahi mili sir." if lang == "hi" else f"File '{target_q}' was not found, sir."
                return True, reply

        # 4. Open with Antigravity (e.g. "file open with antigravity", "antigravity me open karo main.py")
        if "antigravity" in clean and any(w in clean for w in ["open", "kholo", "chalao"]):
            target = clean.replace("open with antigravity", "").replace("antigravity me open karo", "").replace("open", "").replace("antigravity", "").replace("file", "").replace("in", "").strip()
            if not target:
                target = "Ori-Desktop-Agent"
            res = self.open_with_antigravity(target)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 4b. Open Folder in File Explorer (e.g. "open folder downloads/data", "data folder open", "downloads me data folder open")
        if any(w in clean for w in ["folder open", "open folder", "kholo folder", "folder kholo", "open in explorer"]) or (
            "folder" in clean and any(w in clean for w in ["open", "kholo", "chalao"]) and not any(w in clean for w in ["antigravity", "rename", "delete", "create", "size"])
        ):
            target_f = clean
            for kw in ["open folder", "folder open", "kholo folder", "folder kholo", "open in explorer", "folder", "open", "kholo", "chalao", "karo", "mein", "me", "jaa", "wahi"]:
                target_f = re.sub(rf'\b{re.escape(kw)}\b', ' ', target_f)
            target_f = re.sub(r'\s+', ' ', target_f).strip()
            if not target_f:
                target_f = "Downloads"
            res = self.open_folder(target_f)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 5. Document Summarizer (e.g. "summarize document", "pdf summarize karo")
        if any(w in clean for w in ["summarize", "summary batao", "summary do", "padh kar batao", "read document"]):
            target_doc = clean.replace("summarize document", "").replace("summarize", "").replace("summary batao", "").replace("pdf", "").replace("file", "").replace("document", "").replace("karo", "").strip()
            if not target_doc:
                # Default to latest PDF in downloads
                pdfs = self.filter_downloads_pdf(limit=1)
                if pdfs:
                    target_doc = pdfs[0]["path"]
                else:
                    return True, "No recent document found to summarize."

            res = self.summarize_document(target_doc, brain=brain, lang=lang)
            return True, res

        # 6. Folder Size (e.g. "folder size", "size batao folder ka")
        size_match = re.search(r'(?:folder\s+size|size\s+of\s+folder|folder\s+ka\s+size)\s*([a-zA-Z0-9_\-\.\s]*)', clean)
        if size_match:
            f_name = size_match.group(1).replace("kitna hai", "").replace("batao", "").strip()
            if not f_name:
                f_name = "Downloads"
            res = self.get_folder_size(f_name)
            reply = f"Sir, {res}" if lang == "hi" else res
            return True, reply

        # 7. Folder Rename (e.g. "rename folder old to new", "folder rename karo old to new")
        rename_folder_match = re.search(r'rename\s+folder\s+([a-zA-Z0-9_\-]+)\s+to\s+([a-zA-Z0-9_\-]+)', clean)
        if rename_folder_match:
            old_f = rename_folder_match.group(1)
            new_f = rename_folder_match.group(2)
            res = self.rename_folder(old_f, new_f)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 7b. File Rename (e.g. "index.php ko index-page.php mein rename kar doo", "rename file index.php to index-page.php")
        rename_file_match = re.search(r'rename\s+(?:file\s+)?([a-zA-Z0-9_\-\.]+)\s+to\s+([a-zA-Z0-9_\-\.]+)', clean)
        if not rename_file_match:
            rename_file_match = re.search(r'([a-zA-Z0-9_\-\.]+)\s+ko\s+([a-zA-Z0-9_\-\.]+)\s+(?:me|mein)\s+rename', clean)

        if rename_file_match:
            old_f = rename_file_match.group(1).strip()
            new_f = rename_file_match.group(2).strip()
            f_match = re.search(r'([a-zA-Z0-9_\-\.\/\\]+)\s+folder\s+(?:me|mein|in)', clean)
            folder_hint = f_match.group(1).strip() if f_match else None
            res = self.rename_file(old_f, new_f, folder_name=folder_hint)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        # 8. Delete / Recycle File (e.g. "delete file test.txt", "file delete karo test.txt")
        delete_match = re.search(r'(?:delete\s+file|file\s+delete\s+karo|recycle\s+file|remove\s+file)\s+([a-zA-Z0-9_\-\.\s]+)', clean)
        if delete_match:
            target_del = delete_match.group(1).replace("karo", "").strip()
            res = self.recycle_file(target_del)
            reply = f"Ho gaya sir, {res}" if lang == "hi" else res
            return True, reply

        return False, ""
