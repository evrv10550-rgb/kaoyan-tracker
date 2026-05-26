import json
import os
import sys
import socket
import urllib.request
import webview

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kaoyan_data.json')

DEFAULT_DATA = {
    "subjects": [
        {"id": "s1", "name": "数学二", "color": "#f59e0b", "phase": "foundation", "phaseNote": "",
         "categories": [{"id": "watch", "name": "看课", "countLabel": None}, {"id": "practice", "name": "做题", "countLabel": None}, {"id": "review", "name": "复习", "countLabel": None}]},
        {"id": "s2", "name": "英语二", "color": "#60a5fa", "phase": "foundation", "phaseNote": "",
         "categories": [{"id": "vocab_new", "name": "背单词(新词)", "countLabel": "个"}, {"id": "vocab_review", "name": "背单词(复习)", "countLabel": "个"}, {"id": "reading", "name": "阅读", "countLabel": "篇"}, {"id": "writing", "name": "作文", "countLabel": None}]},
        {"id": "s3", "name": "政治", "color": "#34d399", "phase": "not_started", "phaseNote": "",
         "categories": [{"id": "watch", "name": "看课", "countLabel": None}, {"id": "practice", "name": "刷题", "countLabel": None}, {"id": "memorize", "name": "背诵", "countLabel": None}]},
        {"id": "s4", "name": "专业课", "color": "#fb7185", "phase": "not_started", "phaseNote": "",
         "categories": [{"id": "watch", "name": "看课", "countLabel": None}, {"id": "practice", "name": "做题", "countLabel": None}, {"id": "memorize", "name": "背诵", "countLabel": None}]},
    ],
    "sessions": [], "logs": [], "routines": [],
    "dailyGoal": {"targetHours": 2},
    "pomodoro": {"workMin": 25, "breakMin": 5, "longMin": 15, "sessionsBeforeLong": 4},
    "exam": {"date": "2026-12-26", "title": "2027年全国硕士研究生招生考试"},
    "activeTimer": None, "pomodoroState": None,
    "theme": "dark", "followSubjectColor": True, "accentPreset": "warm_gold", "accentCustom": "#f59e0b",
    "background": "gradient_b", "bgImage": None, "solidColor": "#1a1a2e", "zoom": 100,
    "bgColors": {"gradient_a": "#1a1a2e", "gradient_b": "#f59e0b", "blur_layer": "#a78bfa"},
    "showQuote": True, "customQuotes": [], "lastQuoteTime": 0, "quoteText": "",
}

_window = None


class Api:
    def __init__(self):
        self._window = None

    def set_window(self, w):
        self._window = w

    def load_data(self):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            for k, v in DEFAULT_DATA.items():
                if k not in data:
                    data[k] = v
            for subj in data.get("subjects", []):
                for field, default in [("phase", "foundation"), ("phaseNote", ""), ("categories", [{"id": "default", "name": "学习", "countLabel": None}])]:
                    if field not in subj:
                        subj[field] = default
            return data
        except (FileNotFoundError, json.JSONDecodeError):
            return None

    def save_data(self, data):
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True

    def fetch_quote(self):
        try:
            url = "https://v1.hitokoto.cn/?c=d&c=h&c=i&encode=json"
            req = urllib.request.Request(url, headers={"User-Agent": "kaoyan-tracker/3.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                return json.loads(resp.read().decode("utf-8")).get("hitokoto", "")
        except Exception:
            return ""

    def save_bg_image(self, base64_data):
        import base64
        try:
            bg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bg_image.jpg')
            if base64_data:
                with open(bg_path, 'wb') as f:
                    f.write(base64.b64decode(base64_data))
            elif os.path.exists(bg_path):
                os.remove(bg_path)
            return True
        except Exception:
            return False

    def minimize_window(self):
        if self._window:
            self._window.minimize()

    def close_window(self):
        if self._window:
            self._window.destroy()


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def start_web_server(port=8080):
    from http.server import HTTPServer, SimpleHTTPRequestHandler
    import threading

    base_dir = os.path.dirname(os.path.abspath(__file__))

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=base_dir, **kwargs)

        def do_GET(self):
            if self.path == '/' or self.path == '/index.html':
                self.path = '/app.html'
            super().do_GET()

        def log_message(self, format, *args):
            pass  # Suppress logs

    server = HTTPServer(('0.0.0.0', port), Handler)
    ip = get_local_ip()
    print(f"\n{'='*50}")
    print(f"  考研学习追踪器 - 网页模式")
    print(f"{'='*50}")
    print(f"  本机访问: http://localhost:{port}")
    print(f"  局域网:   http://{ip}:{port}")
    print(f"  手机请连接同一WiFi后访问上方地址")
    print(f"{'='*50}\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
        server.server_close()


def get_html_path():
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, 'app.html')


if __name__ == '__main__':
    if '--web' in sys.argv:
        port = 8080
        for i, arg in enumerate(sys.argv):
            if arg == '--port' and i + 1 < len(sys.argv):
                port = int(sys.argv[i + 1])
        start_web_server(port)
    else:
        api = Api()
        _window = webview.create_window(
            title='考研学习追踪器',
            url=get_html_path(),
            js_api=api,
            width=900,
            height=720,
            min_size=(600, 500),
            resizable=True,
            background_color='#08090d',
        )
        api.set_window(_window)
        webview.start(debug=('--debug' in sys.argv))
