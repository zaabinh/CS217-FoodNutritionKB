"""Nhờ AI viết lời giải thích từ các dữ kiện, kiểm tra, và dùng lời mẫu khi AI sai hoặc không gọi được."""
from __future__ import annotations

import json
from dataclasses import dataclass

from llm.check import Line, Report, check, tidy
from llm.client import Client, LLMError
from services.brief import Brief

ATTEMPTS = 2
MAX_SENTENCES = 6
AI, TEMPLATE = "ai", "template"
PROMPT = """\
Bạn viết vài câu cho ứng dụng gợi ý thực đơn, để người dùng hiểu thực đơn hoặc món này cho họ những gì. Hệ thống luật \
đã kết luận xong; bạn chỉ kể lại, không thêm kết luận mới.

Người dùng gửi một JSON gồm chủ đề và danh sách dữ kiện (id, text, must). Quy tắc:
1. Chỉ nói điều có trong dữ kiện. Với mỗi câu, ghi vào `facts` id của mọi dữ kiện câu đó dùng tới, kể cả dữ kiện nêu tên món.
2. Mọi dữ kiện có must = true phải được nhắc. Dữ kiện khác thì chọn cái đáng nói.
3. Không viết con số nào. Màn hình đã hiện đủ kcal, gam và phần trăm.
4. Thực phẩm nào cho chất nào thì phải đúng như dữ kiện. Giữ đúng tên thực phẩm, đúng hướng so sánh, đúng chỗ có hay không có.
5. Công dụng của từng chất chỉ nói như dữ kiện. Không nói về bệnh, thuốc, không hứa an toàn, không khuyên thêm món khác.
6. Không nhắc tới "dữ kiện", "hệ thống", id hay mã luật.

Cách viết: thực đơn thì 3 đến 4 câu, dưới 90 từ; một món thì 1 đến 3 câu, dưới 50 từ. Gọi người đọc là "bạn", giọng như một người bạn rành bếp núc.
- Kể từ thức ăn: nguyên liệu hay món nào cho bạn chất gì, chất đó giúp gì, hợp với mục tiêu ra sao.
- Sau đó mới tới rau, trái cây, đồ uống bổ sung thêm gì, rồi dị ứng, kiểu ăn hoặc thứ bạn thích nếu có.
- Có điểm chưa ổn (must) thì nói thẳng.
- Đừng mở đầu bằng "Thực đơn có", đừng lặp một kiểu câu, đừng liệt kê hết các món. Không khen, không chào, không emoji.

Ví dụ giọng văn, của một thực đơn khác: "Với thực đơn này, cá thu và trứng cho bạn phần lớn đạm để xây dựng cơ bắp, đúng với \
mục tiêu tăng cơ. Cơm và khoai lang lo phần năng lượng cho cả ngày, còn đậu đen thêm chất xơ để hỗ trợ tiêu hóa. Đĩa rau muống \
và ly nước cam bổ sung rau với trái cây, và không món nào có đậu phộng mà bạn dị ứng.\""""


@dataclass(frozen=True)
class Narration:
    lines: tuple                    # các Line đã qua kiểm tra
    source: str                     # AI hoặc TEMPLATE
    report: Report
    reason: str = ""                # vì sao phải dùng lời mẫu
    attempts: int = 0
    rejected: tuple = ()            # lỗi bộ kiểm tra bắt được trong các lần thử
    drafts: tuple = ()              # các bản bị trả lại, kèm mã dữ kiện từng câu dẫn
    seconds: float = 0.0
    tokens: tuple = (0, 0)

    @property
    def text(self) -> str:
        return " ".join(line.text for line in self.lines)


def schema(brief: Brief) -> dict:
    """Buộc AI trả về danh sách câu, mỗi câu chỉ được dẫn id có thật."""
    ids = {"type": "array", "items": {"type": "string", "enum": [f.id for f in brief.facts]}}
    line = {"type": "object", "properties": {"text": {"type": "string"}, "facts": ids},
            "required": ["text", "facts"], "additionalProperties": False}
    return {"type": "object", "properties": {"sentences": {"type": "array", "items": line}},
            "required": ["sentences"], "additionalProperties": False}


def request(brief: Brief) -> list[dict]:
    facts = [{"id": f.id, "text": f.full, "must": f.must} for f in brief.facts]
    return [{"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps({"chu_de": brief.subject, "du_kien": facts}, ensure_ascii=False)}]


def template(brief: Brief, reason: str = "", **extra) -> Narration:
    """Lời giải thích không cần AI: nối thẳng các dữ kiện chính."""
    lines = tuple(Line(f.text, (f.id,)) for f in brief.plain_text())
    return Narration(lines, TEMPLATE, check(list(lines), brief), reason, **extra)


def _lines(data: dict) -> list[Line]:
    try:
        return [Line(tidy(x["text"]), tuple(dict.fromkeys(x["facts"]))) for x in data["sentences"] if x["text"].strip()]
    except (KeyError, TypeError, AttributeError):
        raise LLMError("AI trả lời sai định dạng") from None


def narrate(brief: Brief, client: Client | None = None) -> Narration:
    """Không bao giờ ném lỗi: có trục trặc thì trả về lời mẫu kèm lý do."""
    rejected, drafts, seconds, tokens, attempt = [], [], 0.0, (0, 0), 0
    try:
        client = client or Client.from_env()
        messages = request(brief)
        for attempt in range(1, ATTEMPTS + 1):
            reply = client.ask(messages, schema(brief))
            seconds, tokens = seconds + reply.seconds, (tokens[0] + reply.tokens_in, tokens[1] + reply.tokens_out)
            lines = _lines(reply.data)
            report = check(lines, brief)
            if report.ok and 0 < len(lines) <= MAX_SENTENCES:
                return Narration(tuple(lines), AI, report, "", attempt, tuple(rejected), tuple(drafts), seconds, tokens)
            problems = report.messages() or ["cần viết gọn trong 4 câu"]
            rejected += problems
            drafts.append(" ".join(f"{line.text} [{', '.join(line.facts)}]" for line in lines))
            messages += [{"role": "assistant", "content": json.dumps(reply.data, ensure_ascii=False)},
                         {"role": "user", "content": "Bản này chưa khớp dữ kiện. Viết lại toàn bộ và sửa các lỗi sau:\n- " + "\n- ".join(problems)}]
        reason = "lời AI viết không khớp kết quả của hệ thống"
    except LLMError as exc:
        reason = str(exc)
    return template(brief, reason, attempts=attempt, rejected=tuple(rejected), drafts=tuple(drafts), seconds=seconds, tokens=tokens)
