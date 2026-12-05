# =====================================================
# Тэнгэр Трайвэл: энгийн вэб сервер (Python)
# Ажиллуулах: терминалд  python3 server.py  гэж бичнэ.
# Нэмэлт сан суулгах шаардлагагүй.
# =====================================================

import html
import json
import os
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import admin
import ai_assistant
from config import (
    BASE_DIR,
    CHIMEGE_TOKEN,
    OPENAI_API_KEY as OPENAI_KEY,
    open_https,
    supabase,
)  # 1. .env-ээс тохиргоо уншина

PUBLIC_DIR = BASE_DIR / "public"
# Өөрийн компьютер дээр: http://localhost:3000
# Интернетийн сервер дээр: платформ PORT-ыг өөрөө өгнө, тэгээд гаднаас хандах боломжтой болгоно
PORT = int(os.environ.get("PORT", 3000))
# Сервер дээр гаднаас хандах ёстой тул "" (бүх сүлжээ), өөрийн компьютер дээр зөвхөн localhost
HOST = "" if "PORT" in os.environ else "127.0.0.1"


# 2. Supabase-ээс аяллын жагсаалт авах (түлхүүр зөвхөн сервер дээр үлдэнэ)
def get_trips():
    return supabase("GET", "trips?select=id,name,days,price,description&order=id")


# 3. Нэг аяллыг карт болгох
def trip_card(trip):
    price = f"{int(float(trip['price'])):,}".replace(",", " ")
    return f"""
          <article class="card trip-card">
            <div class="band"></div>
            <div class="body">
              <span class="pill">{int(trip['days'])} хоног</span>
              <h3>{html.escape(trip['name'])}</h3>
              <p class="desc">{html.escape(trip.get('description') or '')}</p>
              <div class="foot">
                <div class="price"><small>Үнэ</small><strong>{price}₮</strong></div>
                <a class="btn btn-primary" href="#contact">Захиалах</a>
              </div>
            </div>
          </article>"""


def render_home():
    try:
        trips = get_trips()
        cards = "".join(trip_card(t) for t in trips) or \
            '<p class="status">Одоогоор аялал бүртгэгдээгүй байна.</p>'
    except Exception as error:
        print("Supabase алдаа:", error)
        cards = '<p class="status">Аяллын мэдээллийг ачаалж чадсангүй. Түр хүлээгээд дахин оролдоно уу.</p>'
    page = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    return page.replace("{{TRIPS}}", cards)


# 4. «AI туслах» чатын хуудас (баруун доод буланд цонх дотор харагдана)
WELCOME = "Сайн байна уу! Би Тэнгэр Трайвэлийн AI туслах. Аяллын үнэ, хугацаа, хөтөлбөрийн талаар асуугаарай."
MAX_HISTORY_KEEP = 20  # Чатад хадгалах мессежийн дээд тоо


def render_message(msg):
    css = "msg-user" if msg["role"] == "user" else "msg-bot"
    sources = ""
    if msg.get("sources"):
        pills = "".join(f'<span class="pill">{html.escape(s)}</span>' for s in msg["sources"])
        sources = f'<div class="sources">Эх сурвалж: {pills}</div>'
    return f'<div class="msg {css}"><p>{html.escape(msg["text"])}</p>{sources}</div>'


def render_chat(history):
    messages = [{"role": "assistant", "text": WELCOME}] + history
    # Шинэ мессеж доор харагдахын тулд урвуу дарааллаар зурна (CSS: column-reverse)
    items = "".join(render_message(m) for m in reversed(messages))
    history_json = html.escape(json.dumps(history, ensure_ascii=False))
    return f"""<!doctype html>
<html lang="mn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="/styles/brand.css">
<link rel="stylesheet" href="/styles/chat.css">
</head><body class="chat-page">
  <div class="messages">{items}</div>
  <form method="post" action="/chat" class="chat-form" id="chat-form">
    <input type="hidden" name="history" value="{history_json}">
    <button type="button" class="mic-button" id="mic-button" aria-label="Яриагаар бичих" title="Яриагаар бичих">🎤</button>
    <input type="text" name="question" id="question" maxlength="{ai_assistant.MAX_QUESTION}" required
           placeholder="Асуултаа бичнэ үү…" autocomplete="off" aria-label="Асуулт" autofocus>
    <button class="btn btn-primary" type="submit">Илгээх</button>
  </form>
  <span class="sr-only" id="mic-status" aria-live="polite"></span>
  <script>
  (() => {{
    const button = document.getElementById("mic-button");
    const input = document.getElementById("question");
    const status = document.getElementById("mic-status");
    let recorder = null;
    let chunks = [];

    function writeWavSamples(buffer, sampleRate) {{
      const channels = 1;
      const byteRate = sampleRate * 2;
      const blockAlign = 2;
      const pcmLength = buffer.length * 2;
      const wav = new ArrayBuffer(44 + pcmLength);
      const view = new DataView(wav);

      function text(offset, value) {{
        for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i));
      }}

      text(0, "RIFF");
      view.setUint32(4, 36 + pcmLength, true);
      text(8, "WAVE");
      text(12, "fmt ");
      view.setUint32(16, 16, true);
      view.setUint16(20, 1, true);
      view.setUint16(22, channels, true);
      view.setUint32(24, sampleRate, true);
      view.setUint32(28, byteRate, true);
      view.setUint16(32, blockAlign, true);
      view.setUint16(34, 16, true);
      text(36, "data");
      view.setUint32(40, pcmLength, true);

      let offset = 44;
      for (let i = 0; i < buffer.length; i++) {{
        const sample = Math.max(-1, Math.min(1, buffer[i]));
        view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
        offset += 2;
      }}
      return new Blob([wav], {{ type: "audio/wav" }});
    }}

    async function resampleToWav(blob) {{
      const context = new AudioContext();
      const decoded = await context.decodeAudioData(await blob.arrayBuffer());
      const targetRate = 16000;
      const length = Math.ceil(decoded.duration * targetRate);
      const offline = new OfflineAudioContext(1, length, targetRate);
      const source = offline.createBufferSource();
      source.buffer = decoded;
      source.connect(offline.destination);
      source.start();
      const rendered = await offline.startRendering();
      await context.close();
      return writeWavSamples(rendered.getChannelData(0), targetRate);
    }}

    button.addEventListener("click", async () => {{
      if (recorder && recorder.state !== "inactive") {{
        recorder.stop();
        return;
      }}

      if (!navigator.mediaDevices || !window.MediaRecorder) {{
        status.textContent = "Энэ хөтөч микрофоныг дэмжихгүй байна.";
        return;
      }}

      try {{
        const stream = await navigator.mediaDevices.getUserMedia({{ audio: true }});
        chunks = [];
        recorder = new MediaRecorder(stream);
        recorder.addEventListener("dataavailable", event => {{
          if (event.data.size) chunks.push(event.data);
        }});
        recorder.addEventListener("stop", async () => {{
          stream.getTracks().forEach(track => track.stop());
          button.classList.remove("is-recording");
          button.disabled = true;
          status.textContent = "Яриаг текст болгож байна…";
          try {{
            const wav = await resampleToWav(new Blob(chunks, {{ type: recorder.mimeType }}));
            const response = await fetch("/transcribe", {{
              method: "POST",
              headers: {{ "Content-Type": "audio/wav" }},
              body: wav
            }});
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || "Яриаг текст болгож чадсангүй.");
            input.value = result.text || "";
            input.focus();
            status.textContent = "Яриаг текст болгов.";
          }} catch (error) {{
            status.textContent = error.message;
          }} finally {{
            button.disabled = false;
          }}
        }});
        recorder.start();
        button.classList.add("is-recording");
        status.textContent = "Бичиж байна. Дахин дарж зогсооно уу.";
        button.title = "Бичлэгийг зогсоох";
      }} catch (error) {{
        status.textContent = "Микрофоны зөвшөөрөл өгөөгүй байна.";
      }}
    }});
  }})();
  </script>
</body></html>"""


def read_history(raw):
    """Хуудаснаас ирсэн чатын түүхийг шалгаж уншина."""
    try:
        items = json.loads(raw or "[]")
        clean = [
            {"role": m["role"], "text": str(m["text"])[:2000],
             "sources": [str(s) for s in m.get("sources", [])][:5]}
            for m in items if m.get("role") in ("user", "assistant")
        ]
        return clean[-MAX_HISTORY_KEEP:]
    except (ValueError, TypeError, KeyError, AttributeError):
        return []


def content_length(handler, limit):
    """Хүсэлтийн хэмжээг аюулгүйгээр уншина (буруу утга ирвэл 0)."""
    try:
        return max(0, min(int(handler.headers.get("Content-Length") or 0), limit))
    except ValueError:
        return 0


def send_json(handler, payload, status=200):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def transcribe_audio(audio):
    if not CHIMEGE_TOKEN:
        raise ValueError("CHIMEGE_TOKEN тохируулагдаагүй байна.")
    request = urllib.request.Request(
        "https://api.chimege.com/v1.2/transcribe",
        data=audio,
        headers={
            "Content-Type": "application/octet-stream",
            "Punctuate": "true",
            "Token": CHIMEGE_TOKEN,
        },
        method="POST",
    )
    with open_https(request, timeout=30) as response:
        text = response.read().decode("utf-8", "replace").strip()
    return text


# OpenAI-ийн зардлыг хамгаалах: нэг хүн 10 минутад 20-оос олон асуулт асууж болохгүй
CHAT_LIMIT, CHAT_WINDOW = 20, 10 * 60
CHAT_LOG = {}  # ip -> асуусан цагуудын жагсаалт


def too_many_questions(ip):
    now = time.time()
    recent = [t for t in CHAT_LOG.get(ip, []) if now - t < CHAT_WINDOW]
    if len(recent) >= CHAT_LIMIT:
        CHAT_LOG[ip] = recent
        return True
    CHAT_LOG[ip] = recent + [now]
    return False


def answer_question(question, history):
    try:
        trips = get_trips()
        text, sources = ai_assistant.ask(question, history, trips, OPENAI_KEY)
    except Exception as error:
        print("AI туслахын алдаа:", error)
        text, sources = "Уучлаарай, түр алдаа гарлаа. Хэсэг хугацааны дараа дахин оролдоно уу.", []
    return {"role": "assistant", "text": text, "sources": sources}


# 5. Хүсэлт хүлээн авч хариулах.
# Зөвхөн public хавтасны файлуудыг үзүүлнэ (.env хэзээ ч гарахгүй).
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def send_html(self, text):
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def list_directory(self, path):
        # Хавтасны доторх файлын жагсаалтыг гаднаас харуулахгүй
        self.send_error(404)
        return None

    @staticmethod
    def is_admin(path):
        return path == "/admin" or path.startswith("/admin/")

    def do_GET(self):
        path = self.path.split("?")[0]
        if self.is_admin(path):
            admin.handle(self, "GET")
        elif path in ("/", "/index.html"):
            self.send_html(render_home())
        elif path == "/chat":
            self.send_html(render_chat([]))
        else:
            super().do_GET()

    def do_POST(self):
        if self.is_admin(self.path.split("?")[0]):
            admin.handle(self, "POST")
            return
        if self.path.split("?")[0] == "/transcribe":
            audio = self.rfile.read(content_length(self, 3 * 1024 * 1024))
            if len(audio) < 2000:
                send_json(self, {"error": "Аудио өгөгдөл байхгүй эсвэл хэт богино байна."}, 400)
                return
            try:
                text = transcribe_audio(audio)
                send_json(self, {"text": text})
            except ValueError as error:
                send_json(self, {"error": str(error)}, 500)
            except urllib.error.HTTPError as error:
                detail = error.read().decode("utf-8", "replace")[:300]
                print("Chimege алдаа:", error.code, detail)
                send_json(self, {"error": "Яриаг текст болгох үйлчилгээгээр алдаа гарлаа."}, 502)
            except Exception as error:
                print("Chimege холболтын алдаа:", error)
                send_json(self, {"error": "Яриаг текст болгох үйлчилгээнд холбогдож чадсангүй."}, 502)
            return
        if self.path.split("?")[0] != "/chat":
            self.send_error(404)
            return
        form = parse_qs(self.rfile.read(content_length(self, 100_000)).decode("utf-8", "replace"))
        history = read_history(form.get("history", [""])[0])
        question = form.get("question", [""])[0].strip()[:ai_assistant.MAX_QUESTION]
        if question and too_many_questions(self.client_address[0]):
            history.append({"role": "user", "text": question, "sources": []})
            history.append({"role": "assistant", "sources": [],
                            "text": "Та богино хугацаанд олон асуулт илгээлээ. Хэдэн минутын дараа дахин асуугаарай."})
        elif question:
            history.append({"role": "user", "text": question, "sources": []})
            history.append(answer_question(question, history[:-1]))
        self.send_html(render_chat(history[-MAX_HISTORY_KEEP:]))


if __name__ == "__main__":
    print(f"Сайт ажиллаж байна: http://localhost:{PORT}  (зогсоох: Ctrl+C)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
