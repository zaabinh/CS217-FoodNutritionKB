"""Máy chủ giả trả lời theo khuôn của Responses API, để kiểm thử mà không cần mạng hay API key."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from llm.client import Client


def message(payload, status="completed", kind="output_text"):
    """Phản hồi thành công của OpenAI; payload là nội dung AI viết."""
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    part = {"type": kind, "refusal" if kind == "refusal" else "text": text}
    return 200, {"id": "resp_1", "object": "response", "status": status, "output": [
        {"type": "reasoning", "summary": []}, {"type": "message", "role": "assistant", "content": [part]}],
        "usage": {"input_tokens": 900, "output_tokens": 150}}


def error(http, code, param=None, text="Incorrect API key provided: sk-bi-mat"):
    return http, {"error": {"message": text, "type": "invalid_request_error", "code": code, "param": param}}


def retell(body):
    """AI ngoan: chép lại đúng các dữ kiện bắt buộc."""
    facts = json.loads(body["input"][1]["content"])["du_kien"]
    return message({"sentences": [{"text": f["text"], "facts": [f["id"]]} for f in facts if f["must"]]})


class FakeOpenAI:
    """``with FakeOpenAI(buoc_1, buoc_2) as api``: mỗi lượt gọi dùng một bước, bước cuối được lặp lại.

    Mỗi bước là (mã HTTP, JSON), hoặc hàm nhận body và trả về cặp đó.
    """

    def __init__(self, *steps, delay=0.0):
        self.steps, self.delay, self.requests, self.headers = list(steps), delay, [], []

    def __enter__(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                step = fake.steps[min(len(fake.requests), len(fake.steps) - 1)]
                fake.requests.append(body)
                fake.headers.append((self.path, dict(self.headers)))
                time.sleep(fake.delay)
                status, answer = step(body) if callable(step) else step
                data = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except OSError:                # phía gọi đã hết kiên nhẫn và ngắt
                    pass

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()

    def client(self, **changes):
        return Client(**{"key": "sk-bi-mat", "base_url": self.url, "timeout": 5, **changes})
