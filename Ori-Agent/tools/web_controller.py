import os
import subprocess
import webbrowser
import urllib.parse


class WebController:
    def open_in_chrome(self, url: str):
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
        ]
        for path in chrome_paths:
            if os.path.exists(path):
                subprocess.Popen([path, url])
                return
        webbrowser.open(url)

    def handle_web_command(self, clean_cmd: str) -> str:
        # e.g. "open chrome and search python tutorials"
        # e.g. "search iPhone 16 on flipkart"
        # e.g. "search arijit singh on youtube"
        query = clean_cmd
        for prefix in [
            "open chrome and search for", "open chrome and search",
            "open chrome search", "search for", "search"
        ]:
            if query.startswith(prefix):
                query = query[len(prefix):].strip()
                break

        # Platform-specific dynamic search
        if " on youtube" in query or " in youtube" in query:
            term = query.replace("on youtube", "").replace("in youtube", "").strip()
            self.open_in_chrome(f"https://www.youtube.com/results?search_query={urllib.parse.quote(term)}")
            return f"Searched '{term}' on YouTube"

        if " on flipkart" in query or " in flipkart" in query:
            term = query.replace("on flipkart", "").replace("in flipkart", "").strip()
            self.open_in_chrome(f"https://www.flipkart.com/search?q={urllib.parse.quote(term)}")
            return f"Searched '{term}' on Flipkart"

        if " on amazon" in query or " in amazon" in query:
            term = query.replace("on amazon", "").replace("in amazon", "").strip()
            self.open_in_chrome(f"https://www.amazon.in/s?k={urllib.parse.quote(term)}")
            return f"Searched '{term}' on Amazon"

        # Clean trailing "on chrome" / "on google"
        for suffix in ["on chrome", "in chrome", "on google", "in google"]:
            query = query.replace(suffix, "").strip()

        if query:
            self.open_in_chrome(f"https://www.google.com/search?q={urllib.parse.quote(query)}")
            return f"Searched '{query}' in Chrome"

        self.open_in_chrome("https://www.google.com")
        return "Opened Google Chrome"