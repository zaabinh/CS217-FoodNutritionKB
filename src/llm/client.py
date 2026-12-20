"""Gọi Responses API của OpenAI bằng thư viện chuẩn. Mọi trục trặc đều thành ``LLMError`` có lời giải thích.

Cấu hình đọc từ biến môi trường, thiếu thì đọc tệp ``.env`` ở thư mục gốc:
``OPENAI_API_KEY`` (bắt buộc), ``OPENAI_MODEL``, ``OPENAI_REASONING``. Key không bao giờ được in ra.
"""
from __future__ import annotations

import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
DEFAULTS = {"OPENAI_MODEL": "gpt-6-luna", "OPENAI_REASONING": "none", "OPENAI_BASE_URL": "https://api.openai.com/v1"}
TIMEOUT = 15                    # giây; quá lâu thì dùng lời giải thích mẫu
MAX_TOKENS = 1200               # gồm cả phần model suy nghĩ
HTTP_ERRORS = {401: "API key không đúng hoặc đã bị thu hồi", 403: "API key không có quyền dùng model này",
               404: "không có model này", 429: "gọi quá nhanh, thử lại sau ít giây"}


class LLMError(Exception):
    """Không lấy được câu trả lời; nội dung là lý do, viết cho người dùng đọc."""


@dataclass(frozen=True)
class Reply:
    data: dict
    tokens_in: int
    tokens_out: int
    seconds: float


def read_env(path: Path) -> dict:
    """Đọc tệp .env dạng TEN=gia_tri; bỏ qua chú thích, dấu nháy và chữ export."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    found = (re.match(r"\s*(?:export\s+)?(\w+)\s*=\s*(.*?)\s*$", line) for line in lines)
    return {m[1]: m[2].strip("'\"") for m in found if m}


@dataclass(frozen=True)
class Client:
    key: str = field(repr=False)
    model: str = DEFAULTS["OPENAI_MODEL"]
    reasoning: str = DEFAULTS["OPENAI_REASONING"]
    base_url: str = DEFAULTS["OPENAI_BASE_URL"]
    timeout: float = TIMEOUT
    max_tokens: int = MAX_TOKENS

    @classmethod
    def from_env(cls) -> "Client":
        stored = read_env(ENV_FILE)
        values = {**DEFAULTS, **{k: v for k, v in {**stored, **os.environ}.items() if k.startswith("OPENAI_") and v}}
        if not values.get("OPENAI_API_KEY"):
            typo = next((k for k, v in stored.items() if v and "KEY" in k and "OPEN" in k), None)
            raise LLMError(f"trong .env có {typo}, tên đúng là OPENAI_API_KEY" if typo else "chưa có OPENAI_API_KEY trong tệp .env")
        return cls(values["OPENAI_API_KEY"], values["OPENAI_MODEL"], values["OPENAI_REASONING"], values["OPENAI_BASE_URL"].rstrip("/"))

    def ask(self, messages: list[dict], schema: dict) -> Reply:
        """Gửi hội thoại, nhận về JSON đúng ``schema``."""
        body = {"model": self.model, "input": messages, "max_output_tokens": self.max_tokens, "store": False,
                "text": {"format": {"type": "json_schema", "name": "answer", "strict": True, "schema": schema}}}
        if self.reasoning:
            body["reasoning"] = {"effort": self.reasoning}
        started = time.monotonic()
        answer = self._post(body)
        usage = answer.get("usage") or {}
        return Reply(_content(answer), usage.get("input_tokens", 0), usage.get("output_tokens", 0), time.monotonic() - started)

    def _post(self, body: dict) -> dict:
        request = urllib.request.Request(f"{self.base_url}/responses", json.dumps(body).encode(),
                                         {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise LLMError(_explain(exc, self.model)) from None
        except (TimeoutError, socket.timeout):
            raise LLMError(f"OpenAI không trả lời sau {self.timeout:g} giây") from None
        except urllib.error.URLError as exc:
            slow = isinstance(exc.reason, TimeoutError)
            raise LLMError(f"OpenAI không trả lời sau {self.timeout:g} giây" if slow else "không kết nối được tới OpenAI") from None
        except (OSError, ValueError):
            raise LLMError("kết nối tới OpenAI bị ngắt giữa chừng") from None


def _explain(exc: urllib.error.HTTPError, model: str) -> str:
    """Lý do lỗi HTTP. Không chép nguyên văn phản hồi vì trong đó có thể có một phần key."""
    try:
        error = json.loads(exc.read())["error"]
        code, param = str(error.get("code") or error.get("type") or ""), str(error.get("param") or "")
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        code = param = ""
    if code in ("insufficient_quota", "billing_hard_limit_reached"):
        return "tài khoản OpenAI đã hết tiền hoặc hết hạn mức"
    if code == "model_not_found":
        return f"tài khoản không dùng được model {model}"
    if param.startswith("reasoning"):
        return f"model {model} không nhận OPENAI_REASONING đang đặt"
    if exc.code >= 500:
        return "máy chủ OpenAI đang lỗi"
    return HTTP_ERRORS.get(exc.code, f"OpenAI từ chối yêu cầu (mã {exc.code}{', ' + code if code else ''})")


def _content(answer: dict) -> dict:
    """Lấy JSON trong phần output_text của phản hồi."""
    parts = [part for item in answer.get("output") or [] if item.get("type") == "message" for part in item.get("content") or []]
    if any(part.get("type") == "refusal" for part in parts):
        raise LLMError("AI từ chối trả lời")
    if answer.get("status") != "completed":
        raise LLMError("câu trả lời của AI bị cắt giữa chừng")
    try:
        return json.loads("".join(part["text"] for part in parts if part.get("type") == "output_text"))
    except (ValueError, KeyError):
        raise LLMError("AI trả lời sai định dạng") from None
