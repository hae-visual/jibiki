"""Server chạy trên máy cho app 字引 (Jibiki).

- Phục vụ thư mục app/ tại http://localhost:8780
- /media/<tên file> lấy âm thanh trực tiếp từ thư mục collection.media của Anki
- /api/viet (POST): nhận diện chữ viết tay qua Google Input Tools cho bảng vẽ (dự phòng: KanjiCanvas trên máy)
- /api/dich?q=…: dịch máy cả câu Nhật → Việt (gửi câu tới Google Translate) cho khung quét chữ
- /api/notes: ghi chú theo ngày, mỗi ngày một file notes/YYYY-MM-DD.md (chỉ trên máy, không đưa lên repo)
- /api/dong-gop (POST): ghi một dòng vào repo nhật ký học (nhat-ky/), commit và push để tích một ô contribution trên GitHub
- /api/cham-ngu-phap (POST): gửi ảnh bài dịch viết tay của đề ngữ pháp Minna cho Claude chấm (cần ANTHROPIC_API_KEY)
- /api/anki (POST): chuyển lệnh của app tới AnkiConnect trên máy, để cả điện thoại cũng học được với Anki
- /api/widget?lo=150: một loạt chữ kanji cần ôn và sắp học cho widget iPhone (widget.py); /widget-kanji.js: code widget
Server nhận kết nối từ chính máy và từ các thiết bị trong mạng Tailscale của bạn (địa chỉ 100.64.0.0/10),
không nhận từ mạng Wi-Fi/LAN. Chạy với --local-only để chỉ nhận từ chính máy.
Cách dùng: py server.py   (hoặc bấm đúp start.bat)
"""
import datetime, http.server, ipaddress, json, os, re, socket, socketserver, subprocess, sys, threading
import urllib.parse, urllib.request, webbrowser

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

PORT = 8780
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "app")


def find_media_dir():
    env = os.environ.get("ANKI_MEDIA_DIR")
    if env and os.path.isdir(env):
        return env
    root = os.path.join(os.environ.get("APPDATA", ""), "Anki2")
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            d = os.path.join(root, name, "collection.media")
            if os.path.isdir(d):
                return d
    return None


MEDIA = find_media_dir()
NOTES = os.path.join(HERE, "notes")
DAY = re.compile(r"^/api/notes/(\d{4}-\d{2}-\d{2})$")
CACHE = {}  # câu đã dịch trong phiên chạy server
LOG = os.environ.get("JIBIKI_LOG") or os.path.join(HERE, "nhat-ky")  # bản clone của repo nhật ký học
LOG_LOCK = threading.Lock()
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")  # mọi máy trong mạng Tailscale có địa chỉ trong dải này
LOCAL_ONLY = "--local-only" in sys.argv
ANKI = "http://127.0.0.1:8765"


def ip_ok(addr):
    """Máy gửi yêu cầu: chính máy này, hoặc (nếu không --local-only) một thiết bị trong mạng Tailscale."""
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    return ip.is_loopback or (not LOCAL_ONLY and ip in TAILSCALE)


def host_ok(host):
    """Tên trong header Host phải là tên của chính máy này (chặn DNS rebinding: trang lạ trỏ tên miền của nó về
    máy bạn). Nhận localhost, địa chỉ IP loopback/Tailscale, tên MagicDNS (*.ts.net) và tên máy không có dấu chấm."""
    h = (host or "").strip().lower()
    h = h[1:].split("]")[0] if h.startswith("[") else h.rsplit(":", 1)[0] if h.count(":") == 1 else h
    if not h:
        return False
    try:
        ipaddress.ip_address(h)
        return ip_ok(h)
    except ValueError:
        return h == "localhost" or h.endswith(".ts.net") or "." not in h


def tailscale_urls():
    """Địa chỉ Tailscale của máy này (để in ra khi chạy), nếu Tailscale đang bật."""
    try:
        ips = {a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    except OSError:
        return []
    return [f"http://{ip}:{PORT}/" for ip in sorted(ips) if ipaddress.ip_address(ip) in TAILSCALE]


def git(*args):
    """Chạy git trong repo nhật ký, không bật cửa sổ console (server chạy ngầm bằng pythonw)."""
    return subprocess.run(["git", "-C", LOG, *args], capture_output=True, text=True, encoding="utf-8",
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=60)


def dong_gop(text, once):
    """Ghi một dòng vào nhat-ky/YYYY-MM.md rồi commit và push. once=True: trong ngày đã ghi đúng dòng này thì thôi.
    Trả về (đã ghi?, lý do). Push lỗi (mất mạng) thì commit vẫn nằm trên máy và được đẩy lên ở lần sau."""
    if not os.path.isdir(os.path.join(LOG, ".git")):
        return False, "chưa có repo nhật ký (kanji-app/nhat-ky)"
    now = datetime.datetime.now()
    path = os.path.join(LOG, now.strftime("%Y-%m") + ".md")
    head = now.strftime("## %Y-%m-%d")
    with LOG_LOCK:
        old = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        today = old.split(head, 1)[1].split("\n## ", 1)[0] if head in old else ""
        if once and f" {text}\n" in today:
            return False, "hôm nay đã ghi rồi"
        add = ("" if head in old else ("\n" if old else "") + head + "\n\n") + f"- {now:%H:%M} {text}\n"
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(add)
        git("symbolic-ref", "HEAD", "refs/heads/main")  # repo mới tạo còn trống: nhánh đầu tiên là main
        git("add", os.path.basename(path))
        r = git("commit", "-q", "-m", text)
        if r.returncode:
            return False, (r.stderr or r.stdout).strip()[:200]
    threading.Thread(target=lambda: git("push", "-q", "origin", "main"), daemon=True).start()
    return True, "ok"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=APP, **kw)

    def parse_request(self):
        if not super().parse_request():
            return False
        if not ip_ok(self.client_address[0]) or not host_ok(self.headers.get("Host")):
            self.send_error(403)
            return False
        return True

    def same_origin(self, json_only=True):
        """Yêu cầu ghi dữ liệu chỉ nhận từ chính app: Origin (nếu có) trùng với địa chỉ đang mở app, và (với API
        JSON) Content-Type application/json — trang web khác gửi kiểu này phải hỏi CORS trước và bị chặn."""
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + (self.headers.get("Host") or ""):
            return False
        return not json_only or (self.headers.get("Content-Type") or "").startswith("application/json")

    def anki(self):
        """Chuyển nguyên lệnh {"action", "version", "params"} tới AnkiConnect rồi trả kết quả về. AnkiConnect chỉ
        nghe trên chính máy, nên điện thoại (qua Tailscale) học Anki thông qua đường này."""
        if not self.same_origin():
            return self.send_error(403)
        length = int(self.headers.get("Content-Length") or 0)
        if not length or length > 50_000_000:
            return self.send_error(413 if length else 400)
        body = self.rfile.read(length)
        try:
            req = urllib.request.Request(ANKI, body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
        except Exception:  # Anki chưa mở
            return self.send_body(502, json.dumps({"result": None, "error": "Anki chưa mở"}, ensure_ascii=False),
                                  "application/json; charset=utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_body(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def notes_get(self, path):
        if path == "/api/notes":
            # Danh sách ngày có ghi chú, mới nhất trước, kèm vài chữ đầu để xem nhanh.
            items = []
            if os.path.isdir(NOTES):
                for name in sorted(os.listdir(NOTES), reverse=True):
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", name):
                        text = open(os.path.join(NOTES, name), encoding="utf-8").read()
                        items.append({"date": name[:10], "text": text})
            return self.send_body(200, json.dumps(items, ensure_ascii=False), "application/json; charset=utf-8")
        m = DAY.match(path)
        if not m:
            return self.send_error(404)
        full = os.path.join(NOTES, m.group(1) + ".md")
        text = open(full, encoding="utf-8").read() if os.path.isfile(full) else ""
        self.send_body(200, text, "text/plain; charset=utf-8")

    def do_POST(self):
        """/api/viet: nhận diện chữ viết tay qua Google Input Tools. Body: {"ink": [[[x…], [y…], [t…]], …]}
        (toạ độ trên khung 300×300, t là mili giây từ lúc đặt bút nét đầu). Trả về danh sách chữ gợi ý."""
        if urllib.parse.urlparse(self.path).path == "/api/anki":
            return self.anki()
        if urllib.parse.urlparse(self.path).path == "/api/dong-gop":
            return self.dong_gop()
        if urllib.parse.urlparse(self.path).path == "/api/cham-ngu-phap":
            return self.cham_ngu_phap()
        if urllib.parse.urlparse(self.path).path != "/api/viet":
            return self.send_error(404)
        length = int(self.headers.get("Content-Length") or 0)
        if not length or length > 500_000:
            return self.send_error(400)
        try:
            ink = json.loads(self.rfile.read(length).decode("utf-8"))["ink"]
            body = {"options": "enable_pre_space", "requests": [{
                "writing_guide": {"writing_area_width": 300, "writing_area_height": 300},
                "ink": ink, "language": "ja", "max_num_results": 12, "max_completions": 0}]}
            req = urllib.request.Request("https://inputtools.google.com/request?itc=ja-t-i0-handwrit&app=translate",
                                         json.dumps(body).encode("utf-8"),
                                         {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                data = json.loads(r.read().decode("utf-8"))
            cands = data[1][0][1] if data and data[0] == "SUCCESS" else []
        except Exception as e:  # mất mạng, Google đổi API…
            return self.send_body(502, json.dumps({"error": str(e)}, ensure_ascii=False), "application/json; charset=utf-8")
        self.send_body(200, json.dumps(cands, ensure_ascii=False), "application/json; charset=utf-8")

    def dong_gop(self):
        """Body JSON {"text": "...", "once": true}. Chỉ nhận từ chính app: bắt buộc Content-Type application/json
        (trang web khác gửi kiểu này phải hỏi CORS trước và bị chặn) và Origin, nếu có, là chính app."""
        if not self.same_origin():
            return self.send_error(403)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(min(length, 4000)).decode("utf-8"))
            text = re.sub(r"\s+", " ", str(data.get("text") or "")).strip()[:200]
        except Exception:
            return self.send_error(400)
        if not text:
            return self.send_error(400)
        ok, why = dong_gop(text, bool(data.get("once")))
        self.send_body(200, json.dumps({"ok": ok, "why": why}, ensure_ascii=False), "application/json; charset=utf-8")

    def cham_ngu_phap(self):
        """Body JSON {"cap": "n4"|"n5", "items": [...], "images": ["data:image/jpeg;base64,..."]}: Claude đọc ảnh bài
        dịch viết tay và chấm từng câu (xem cham_ngu_phap.py). Chỉ nhận từ chính app, như /api/dong-gop."""
        if not self.same_origin():
            return self.send_error(403)
        length = int(self.headers.get("Content-Length") or 0)
        if not length or length > 30_000_000:
            return self.send_error(413 if length else 400)
        import cham_ngu_phap
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            kq = cham_ngu_phap.cham(data.get("cap"), data.get("items") or [], data.get("images") or [])
        except cham_ngu_phap.LoiCham as e:
            return self.send_body(400, json.dumps({"loi": str(e)}, ensure_ascii=False), "application/json; charset=utf-8")
        except (ValueError, KeyError, TypeError):
            return self.send_body(400, json.dumps({"loi": "Dữ liệu gửi lên không đúng."}, ensure_ascii=False), "application/json; charset=utf-8")
        self.send_body(200, json.dumps(kq, ensure_ascii=False), "application/json; charset=utf-8")

    def do_PUT(self):
        # Chỉ nhận PUT từ chính app (trình duyệt chặn PUT khác nguồn vì server không trả CORS).
        m = DAY.match(urllib.parse.urlparse(self.path).path)
        length = int(self.headers.get("Content-Length") or 0)
        if not self.same_origin(json_only=False):
            return self.send_error(403)
        if not m or length > 2_000_000:
            return self.send_error(400)
        text = self.rfile.read(length).decode("utf-8")
        full = os.path.join(NOTES, m.group(1) + ".md")
        if text.strip():
            os.makedirs(NOTES, exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(text)
        elif os.path.isfile(full):
            os.remove(full)  # ghi chú trống thì bỏ file của ngày đó
        self.send_body(200, "ok", "text/plain; charset=utf-8")

    def translate(self):
        """Dịch máy cả câu (Nhật → Việt) cho khung quét chữ, qua Google Translate; có bộ nhớ đệm trong phiên."""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("q", [""])[0].strip()[:500]
        if not q:
            return self.send_error(400)
        if q not in CACHE:
            url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=ja&tl=vi&dt=t&q="
                   + urllib.parse.quote(q))
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r:
                    data = json.loads(r.read().decode("utf-8"))
                CACHE[q] = "".join(seg[0] for seg in data[0] if seg and seg[0])
            except Exception as e:  # mất mạng, bị chặn…
                return self.send_body(502, json.dumps({"error": str(e)}, ensure_ascii=False), "application/json; charset=utf-8")
        self.send_body(200, json.dumps({"vi": CACHE[q]}, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if path == "/api/dich":
            return self.translate()
        if path == "/widget-kanji.js":
            # Code widget Scriptable, điền sẵn địa chỉ mà điện thoại đang dùng để mở Jibiki (đã qua host_ok).
            code = open(os.path.join(HERE, "tools", "widget-kanji.js"), encoding="utf-8").read()
            code = code.replace('"__JIBIKI__"', json.dumps("http://" + (self.headers.get("Host") or f"localhost:{PORT}")))
            return self.send_body(200, code, "text/plain; charset=utf-8")
        if path == "/api/widget":
            import widget
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            kq = widget.lo(min(300, int(q["lo"][0]))) if q.get("lo", [""])[0].isdigit() else widget.mot_chu()
            return self.send_body(200, json.dumps(kq, ensure_ascii=False), "application/json; charset=utf-8")
        if path.startswith("/api/notes"):
            return self.notes_get(path)
        if path.startswith("/media/"):
            name = path[len("/media/"):]
            # Chỉ cho phép tên file trong đúng thư mục media, không đi ra ngoài.
            if not MEDIA or not name or "/" in name or "\\" in name or name.startswith("."):
                self.send_error(404)
                return
            full = os.path.join(MEDIA, name)
            if not os.path.isfile(full):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(full))
            self.send_header("Content-Length", str(os.path.getsize(full)))
            self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            with open(full, "rb") as fh:
                self.wfile.write(fh.read())
            return
        super().do_GET()

    def end_headers(self):
        if not self.path.startswith("/media/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


# Trang Minna mở riêng (không qua khung của app) cũng cần biết là UTF-8.
Handler.extensions_map.update({".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mp3": "audio/mpeg",
                              ".webmanifest": "application/manifest+json"})

if __name__ == "__main__":
    url = f"http://localhost:{PORT}/"
    # Server đã chạy ngầm từ lúc bật máy thì không chạy thêm bản nữa, chỉ mở trình duyệt.
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            print(f"字引 Jibiki đã chạy sẵn tại {url}")
            if "--no-browser" not in sys.argv:
                webbrowser.open(url)
            sys.exit(0)
    with Server(("127.0.0.1" if LOCAL_ONLY else "0.0.0.0", PORT), Handler) as httpd:
        print(f"字引 Jibiki đang chạy tại {url}")
        for u in ([] if LOCAL_ONLY else tailscale_urls()):
            print(f"Trên điện thoại (Tailscale): {u}")
        print("Âm thanh Anki:", MEDIA or "không tìm thấy thư mục collection.media")
        print("Nhấn Ctrl+C để dừng.")
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
