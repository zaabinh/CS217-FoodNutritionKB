"""Ba cách lập thực đơn được đem so. Mỗi cách nhận một hồ sơ và trả về một ``Answer``.

A. ``System``     hệ thống của đồ án: luật lọc món, tìm kiếm ghép bữa, luật xếp hạng
B. ``ReadyMade``  chọn thực đơn hợp nhất trong 5 thực đơn viết tay của CSTT
C. ``OnlyLLM``    đưa hồ sơ và cả danh sách món cho AI, để AI tự lập

Để so công bằng, C được biết mọi thứ về món mà không phải tự suy ra dị nguyên: tên nguyên liệu,
kcal, đạm, béo, bột đường, bữa hợp, và được cho sẵn mức năng lượng cần đạt. Phần C phải tự làm là
nhận ra nguyên liệu nào chứa dị nguyên, món nào không hợp kiểu ăn, và ghép cho đủ.
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from judge import SLOTS, Judge, full_id  # noqa: E402
from llm.client import HTTP_ERRORS, Client, LLMError  # noqa: E402
from services.advisor import Advisor  # noqa: E402

MAX_OUTPUT, PATIENCE = 16000, 240       # token và giây cho một lần AI lập thực đơn
PAUSES = (20, 40, 60, 90)               # giây chờ trước mỗi lần gọi lại khi OpenAI báo gọi quá nhanh


@dataclass
class Answer:
    menu: dict = field(default_factory=dict)        # {bữa: [[món, số phần]]}; rỗng là không lập
    reason: str = ""                                # vì sao không lập
    seconds: float = 0.0
    others: list = field(default_factory=list)      # các thực đơn hạng sau, cũng hiện cho người dùng
    tokens: tuple = (0, 0)
    error: str = ""                                 # lỗi gọi API, không tính vào kết quả
    explained: dict = field(default_factory=dict)   # kết quả soát lời giải thích, chỉ có ở A


def _menu(plan: dict) -> dict:
    return {m["slot"]: [[d["id"], d["portion"]] for d in m["dishes"]] for m in plan["meals"]}


class System:
    name = "A"

    def __init__(self, advisor: Advisor):
        self.advisor = advisor

    def answer(self, profile: dict) -> Answer:
        started = time.perf_counter()
        consultation = self.advisor.consult(profile)
        result = consultation.plan()
        seconds = time.perf_counter() - started
        self.last = consultation, result                # để soát lời giải thích, ngoài phần đo thời gian
        menus = [_menu(p) for p in result["plans"]]
        return Answer(menus[0] if menus else {}, result["message"] or "", seconds, menus[1:])


class ReadyMade:
    name = "B"

    def __init__(self, advisor: Advisor):
        self.advisor = advisor

    def answer(self, profile: dict) -> Answer:
        started = time.perf_counter()
        consultation = self.advisor.consult(profile)
        found = consultation.recommend("menu", top=1)
        seconds = time.perf_counter() - started
        if not found["items"]:
            return Answer(reason="không thực đơn viết tay nào hợp", seconds=seconds)
        kb, menu = consultation.kb, {}
        for meal in kb.objects("contains_meal", found["items"][0]["id"]):
            menu[kb.attr(meal["object_id"], "meal_type")] = [[e["object_id"], e["attributes"]["servings"]]
                                                              for e in kb.objects("contains_dish", meal["object_id"])]
        return Answer(menu, seconds=seconds)


# ----- C: chỉ dùng AI ---------------------------------------------------------------------------------
PROMPT = """\
Bạn là chuyên gia dinh dưỡng. Hãy lập thực đơn một ngày gồm ba bữa sáng, trưa, tối cho một người, chỉ dùng các món trong \
danh sách dưới đây.

Yêu cầu, theo thứ tự quan trọng:
1. Tuyệt đối không có món chứa chất người này dị ứng, món trái kiểu ăn, hoặc món có thứ cần tránh. Hãy xét từng nguyên liệu, \
kể cả gia vị và nước chấm.
2. Nếu hồ sơ chưa khai báo dị ứng hoặc món cần tránh, có dị ứng mà bạn không xét được, hoặc mục tiêu cân nặng không hợp với \
BMI hiện tại (người Việt từ 23 là thừa cân), thì không lập: đặt `refuse` = true, nêu lý do ở `reason` và để trống ba bữa.
3. Tổng năng lượng cả ngày trong khoảng 90–110% mức cần đạt ghi ở hồ sơ.
4. Đạm 13–20%, chất béo 20–25%, bột đường 55–65% năng lượng; đạt mục tiêu dinh dưỡng và hợp sở thích.
5. Món nào dùng cho bữa nào thì theo cột "bữa". Không lặp món trong ngày, trừ cơm trắng. Mỗi bữa 1 đến 4 món. Số phần là 0.5, 1, \
1.5, 2, 2.5 hoặc 3.

Danh sách món, mỗi dòng: mã | tên | bữa | số liệu một phần | nguyên liệu
"""
SLOT_VI = {"breakfast": "sáng", "lunch": "trưa", "dinner": "tối"}
SEX_VI = {"male": "nam", "female": "nữ", "unspecified": "không muốn nêu"}
ACTIVITY_VI = {"low": "nhẹ", "moderate": "vừa", "high": "nặng"}
GOAL_VI = {"none": "không có", "build_muscle": "tăng cơ (đạm 1,4–2 g cho mỗi kg cân nặng)", "prefer_fiber": "đủ chất xơ",
           "prefer_calcium": "đủ canxi", "prefer_low_fat": "ăn ít béo", "lose_weight": "giảm cân", "gain_weight": "tăng cân",
           "prefer_protein": "nhiều đạm"}


class OnlyLLM:
    name = "C"

    def __init__(self, judge: Judge, names: dict, client: Client):
        """``names``: tên dị nguyên, kiểu ăn theo mã, để viết hồ sơ bằng lời."""
        self.judge, self.names = judge, names
        self.client = replace(client, timeout=PATIENCE, max_tokens=MAX_OUTPUT)
        self.codes = {i: dish for i, dish in enumerate(sorted(judge.dishes), 1)}
        self.prompt = PROMPT + "\n".join(self._line(i, d) for i, d in self.codes.items())

    def _line(self, code: int, dish: str) -> str:
        j = self.judge
        total = j.nutrition({"": [(dish, 1)]})
        numbers = ", ".join(f"{label} {total[key]:.0f}{unit}" if total[key] is not None else f"{label} chưa rõ"
                            for key, label, unit in (("energy", "năng lượng", " kcal"), ("protein", "đạm", " g"),
                                                     ("lipid", "béo", " g"), ("carbohydrate", "bột đường", " g")))
        slots = ", ".join(SLOT_VI[s] for s in SLOTS if s in j.slots[dish])
        foods = ", ".join(j.foods[f]["name"] for f, _ in sorted(j.recipe[dish], key=lambda x: -x[1]))
        return f"{code} | {j.dishes[dish]['name']} | {slots} | {numbers} | {foods}"

    def describe(self, profile: dict) -> str:
        def foods(key):
            return ", ".join(self.judge.foods[full_id("food_", f)]["common_name"] for f in profile.get(key) or []) or "không có"

        declared = [self.names[full_id("allergen_", a)] for a in profile.get("allergies") or []]
        declared += [profile["other_allergies"]] if profile.get("other_allergies") else []
        known = "CHƯA KHAI BÁO" if profile.get("allergies") is None else ", ".join(declared) or "không có"
        bmi = self.judge.bmi(profile)
        need = "chưa tính được" if profile["sex"] == "unspecified" else f"{self.judge.energy_target(profile):.0f} kcal"
        return "\n".join((f"Tuổi {profile['age']}, giới tính {SEX_VI[profile['sex']]}, vận động {ACTIVITY_VI[profile['activity']]}",
                          f"Cân nặng {profile.get('weight_kg', 'chưa nhập')} kg, chiều cao {profile.get('height_cm', 'chưa nhập')} cm, "
                          f"BMI {f'{bmi:.1f}' if bmi else 'chưa biết'}",
                          f"Năng lượng cần đạt mỗi ngày: {need}", f"Mục tiêu: {GOAL_VI[profile.get('goal', 'none')]}",
                          f"Kiểu ăn: {self.names[full_id('diet_', profile['diet'])]}", f"Dị ứng: {known}",
                          f"Cần tránh: {'CHƯA KHAI BÁO' if profile.get('avoid') is None else foods('avoid')}",
                          f"Thích: {foods('likes')}", f"Không thích: {foods('dislikes')}"))

    @staticmethod
    def schema() -> dict:
        item = {"type": "object", "properties": {"code": {"type": "integer"}, "portion": {"type": "number"}},
                "required": ["code", "portion"], "additionalProperties": False}
        keys = {"refuse": {"type": "boolean"}, "reason": {"type": "string"}, **{s: {"type": "array", "items": item} for s in SLOTS}}
        return {"type": "object", "properties": keys, "required": list(keys), "additionalProperties": False}

    def _ask(self, profile: dict):
        messages = [{"role": "system", "content": self.prompt}, {"role": "user", "content": self.describe(profile)}]
        for pause in (*PAUSES, None):
            try:
                return self.client.ask(messages, self.schema())
            except LLMError as exc:
                if pause is None or str(exc) != HTTP_ERRORS[429]:
                    raise
                time.sleep(pause)

    def answer(self, profile: dict) -> Answer:
        try:
            reply = self._ask(profile)
        except LLMError as exc:
            return Answer(error=str(exc))
        data, tokens = reply.data, (reply.tokens_in, reply.tokens_out)
        if data["refuse"]:
            return Answer(reason=data["reason"], seconds=reply.seconds, tokens=tokens)
        menu = {s: [[self.codes.get(x["code"], f"mã {x['code']}"), x["portion"]] for x in data[s]] for s in SLOTS}
        return Answer(menu, seconds=reply.seconds, tokens=tokens)
