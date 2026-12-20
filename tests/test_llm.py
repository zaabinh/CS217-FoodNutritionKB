"""Kiểm thử phần AI giải thích: dữ kiện, bộ đối chiếu, cách gọi API và đường lui. Không gọi mạng thật."""
import importlib.util
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from case_runner import ROOT, base_raw
from fake_openai import FakeOpenAI, error, message, retell

from kb_loader import KnowledgeBase
from llm import client as client_module
from llm.check import Line, check, line_problems
from llm.client import Client, LLMError, read_env
from llm.narrate import AI, TEMPLATE, narrate, request, schema, template
from services.advisor import Advisor
from services.brief import OWNER, dish_brief, menu_brief, why_menu
from wording import eaten

# Streamlit nhắc "missing ScriptRunContext" khi giao diện được gọi ngoài `streamlit run`; trong test thì vô hại
logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").disabled = True
ADVISOR = Advisor()
PROFILES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "examples" / "profiles").glob("*.json"))}
SOUP = "dish_canh_tom_chua_cay"
SHORT_OF_FOOD = {"age": 24, "sex": "female", "activity": "high", "diet": "vegan", "goal": "prefer_fiber",
                 "allergies": ["sesame"], "avoid": ["peanut_roasted"]}


class Cases:
    """Dữ kiện của mọi hồ sơ mẫu, chỉ lập thực đơn một lần cho cả tệp."""

    consultations = {name: ADVISOR.consult(data) for name, data in PROFILES.items()}
    menus = {name: [menu_brief(c, p) for p in c.plan()["plans"]] for name, c in consultations.items()}
    milk = menus["milk_allergy"][0]
    plan = consultations["milk_allergy"].plan()["plans"][0]
    few = Advisor(KnowledgeBase(base_raw())).consult(SHORT_OF_FOOD)         # chỉ 13 món soạn tay nên thực đơn còn thiếu
    poor = menu_brief(few, few.plan()["plans"][0])
    soup = dish_brief(consultations["milk_allergy"], SOUP)

    @classmethod
    def every_brief(cls):
        for name, consultation in cls.consultations.items():
            yield from cls.menus[name]
            yield from (dish_brief(consultation, d["id"]) for d in ADVISOR.kb.items("dish"))
        yield cls.poor


def lines(*pairs):
    return {"sentences": [{"text": text, "facts": list(ids)} for text, ids in pairs]}


def first_food(brief, fact):
    """Thực phẩm được nêu đầu tiên trong một dữ kiện 'chất đến từ đâu'; đọc từ engine để sửa dataset không phải sửa test."""
    text = next(f.text for f in brief.facts if f.id == fact)
    return re.split(r",| và |\.", re.split(r"(?:đến|nhiều nhất) từ |nhiều trong |(?:Rau củ|Trái cây) có ", text)[1])[0]


MEALS = {m["slot"]: m["dishes"][0]["name"] for m in Cases.plan["meals"]}
SAID = {"protein": first_food(Cases.milk, "source_protein"), "carb": first_food(Cases.milk, "source_carbohydrate"),
        "fiber": first_food(Cases.milk, "source_fiber"), "leaf": first_food(Cases.milk, "vegetables"),
        "fruit": first_food(Cases.milk, "fruits"), **MEALS}
GOOD = lines(("Với thực đơn này, {protein} cho bạn phần lớn đạm, đúng với mục tiêu tăng cơ.".format(**SAID), ["source_protein", "goal"]),
             ("Vì bạn dị ứng sữa nên không món nào có sữa.", ["allergy"]))
BAD = lines(("Thực đơn này có khoảng 2.700 kcal và rất tốt cho tim mạch.", ["energy"]))


class Facts(unittest.TestCase):
    def test_every_fact_survives_its_own_check(self):
        """Dữ kiện chép nguyên văn phải luôn đạt, nếu không bộ đối chiếu đang bắt nhầm."""
        total = 0
        for brief in Cases.every_brief():
            self.assertEqual(len({f.id for f in brief.facts}), len(brief.facts))
            told = template(brief)
            self.assertTrue(told.report.ok, (told.text, told.report.messages()))
            for fact in brief.facts:
                total += 1
                self.assertEqual(line_problems(Line(fact.text, (fact.id,)), brief), [], fact.text)
        self.assertGreater(total, 1000)

    def test_ai_is_given_no_figures(self):
        """Số đã có trên màn hình; không đưa số cho AI thì AI không thể chép lại hay chép sai."""
        dishes = {d["name"] for d in ADVISOR.kb.items("dish")}
        for brief in Cases.every_brief():
            for fact in brief.facts:
                text = fact.full
                for name in sorted((n for n in dishes if re.search(r"\d", n)), key=len, reverse=True):
                    text = text.replace(name, "")
                self.assertIsNone(re.search(r"\d", text), text)
        self.assertRegex(" ".join(f.text for f in why_menu(Cases.plan, "tăng cơ")), r"\d+ g, nằm trong khoảng")     # số nằm ở danh sách

    def test_sources_are_computed_from_the_recipes(self):
        """Tính lại bằng tay: thực phẩm được nêu đầu tiên phải góp nhiều nhất."""
        kb = ADVISOR.kb
        for name, consultation in Cases.consultations.items():
            for plan, brief in zip(consultation.plan()["plans"], Cases.menus[name]):
                for key in OWNER:
                    if not any(f.id == f"source_{key}" for f in brief.facts):
                        continue
                    amount = {}
                    for dish in (d for m in plan["meals"] for d in m["dishes"]):
                        for e in kb.objects("uses_ingredient", dish["id"]):
                            food = eaten(kb.attr(e["object_id"], "common_name"))
                            value = kb.nutrient_value(e["object_id"], f"nutrient_{key}") or 0
                            amount[food] = amount.get(food, 0) + (
                                value * e["attributes"]["amount_g"] * dish["portion"] / kb.attr(dish["id"], "servings"))
                    self.assertEqual(first_food(brief, f"source_{key}"), max(amount, key=amount.get), (name, key))

    def test_facts_repeat_what_the_engine_decided(self):
        for name, consultation in Cases.consultations.items():
            for dish in ADVISOR.kb.items("dish"):
                brief, detail = dish_brief(consultation, dish["id"]), consultation.explain(dish["id"])
                rules = {r for f in brief.facts if f.id.startswith("reason") for r in f.rules}
                self.assertEqual(rules, {r["rule_id"] for r in detail["reasons"]}, (name, dish["id"]))

    def test_template_covers_the_main_reasons(self):
        text = template(Cases.milk).text
        for part in ("Năng lượng cả ngày vừa đủ", "mục tiêu của bạn là tăng cơ", SAID["protein"], SAID["fruit"], "không chứa sữa"):
            self.assertIn(part.lower(), text.lower())

    def test_bad_news_must_be_told(self):
        must = " ".join(f.text for f in Cases.poor.facts if f.must)
        self.assertIn("Năng lượng cả ngày thấp hơn mức", must)
        self.assertIn("Bữa sáng không có món chính", must)

    def test_blocked_dish_comes_with_dishes_the_user_can_eat(self):
        consultation = Cases.consultations["milk_allergy"]
        text = next(f.text for f in Cases.soup.facts if f.id == "instead")
        offered = [d for d in ADVISOR.kb.items("dish") if d["name"] in text]
        self.assertTrue(offered)
        for dish in offered:
            self.assertEqual((consultation.result.status(dish["id"]), dish["role"]), ("eligible_in_model", "soup"))

    def test_undeclared_allergy_is_about_the_profile_not_the_dish(self):
        brief = dish_brief(Cases.consultations["undeclared_allergy"], SOUP)
        self.assertIn("Hồ sơ chưa khai báo đầy đủ dị ứng.", [f.text for f in brief.facts])


class Checker(unittest.TestCase):
    def verdict(self, text, *ids, brief=None):
        return line_problems(Line(text, ids), brief or Cases.milk)

    def test_faithful_sentences_pass(self):
        for text, *ids in (
            ("Với thực đơn này, {protein} cho bạn phần lớn đạm để xây dựng cơ bắp, đúng với mục tiêu tăng cơ.", "source_protein", "goal"),
            ("Nhờ {protein} mà bạn đã đủ đạm cho mục tiêu tăng cơ.", "source_protein", "goal"),
            ("{carb} lo phần năng lượng cho cả ngày, còn {fiber} thêm chất xơ để hỗ trợ tiêu hóa.", "source_carbohydrate", "source_fiber"),
            ("{leaf} bổ sung rau, {fruit} thêm trái cây cho đủ các nhóm thực phẩm.", "vegetables", "fruits", "groups"),
            ("{leaf} và {fruit} bổ sung rau với trái cây.", "vegetables", "fruits"),
            ("{protein} trong món {breakfast} cho bạn đạm, {carb} cho bạn năng lượng.", "source_protein", "source_carbohydrate", "breakfast"),
            ("Buổi sáng có {breakfast}, buổi trưa có {lunch}.", "breakfast", "lunch"),
            ("Bạn dị ứng sữa nên mọi món có sữa đã bị bỏ; bữa trưa là {lunch}.", "allergy", "lunch"),
            ("Không món nào có sữa mà bạn dị ứng, lại có {protein} là thứ bạn thích.", "allergy", "likes"),
            ("Năng lượng cả ngày cũng vừa đủ, hợp với mục tiêu của bạn.", "energy", "goal")):
            self.assertEqual(self.verdict(text.format(**SAID), *ids), [], text)
        for text, *ids in (
            ("Canh tôm chua cay không hợp với bạn vì gia vị lẩu Thái trong món có chứa sữa, chất bạn dị ứng.", "verdict", "reason_1"),
            ("Bạn có thể đổi sang canh chua măng hoặc canh cua khổ qua, cũng là canh và hợp với bạn.", "instead")):
            self.assertEqual(self.verdict(text, *ids, brief=Cases.soup), [], text)

    def test_true_sentences_once_rejected_now_pass(self):
        """Lấy từ các bản nháp thật bị trả lại oan ở lần chạy thử 20/12."""
        for text, *ids in (
            ("{fiber} thêm chất xơ hỗ trợ tiêu hóa, còn {leaf} cùng {fruit} bổ sung rau củ, trái cây cho thực đơn.", "source_fiber", "vegetables", "fruits"),
            ("Chất xơ đến từ {fiber}, còn rau củ và trái cây có {leaf}, {fruit}.", "source_fiber", "vegetables", "fruits"),
            ("{protein} cho bạn đủ đạm. {carb} cung cấp phần lớn bột đường.", "source_protein", "source_carbohydrate", "goal"),
            ("{fiber} có nhiều chất xơ, hỗ trợ tiêu hóa; thực đơn cũng có {fruit}.", "source_fiber", "fruits"),
            ("Buổi sáng có {breakfast}; trưa có {lunch}, còn tối có {dinner}.", "breakfast", "lunch", "dinner"),
            ("Bạn có đủ các nhóm thực phẩm: sáng là {breakfast}; trưa gồm {lunch}; tối là {dinner}.", "groups", "breakfast", "lunch", "dinner")):
            self.assertEqual(self.verdict(text.format(**SAID), *ids), [], text)

    def test_foods_in_a_dish_name_prove_nothing_about_nutrients(self):
        """Món tên 'Đậu lăng, khoai tây và cà rốt' không có nghĩa là cà rốt cho nhiều đạm."""
        dish = next(d["id"] for d in ADVISOR.kb.items("dish") if d["name"] == "Đậu lăng, khoai tây và cà rốt")
        brief = dish_brief(Cases.consultations["vegan_active"], dish)
        self.assertEqual(self.verdict("Đậu lăng, khoai tây và cà rốt hợp với bạn; đậu lăng cho nhiều đạm.", "verdict", "source_protein", brief=brief), [])
        self.assertIn("cà rốt", " ".join(self.verdict("Cà rốt bổ sung thêm đạm.", "verdict", "source_protein", brief=brief)))

    def test_invented_or_twisted_sentences_are_caught(self):
        for says, text, *ids in (
            ("con số 2", "Thực đơn này cho bạn khoảng 2.700 kcal.", "energy"),
            ("con số 5", "Bạn có đủ cả 5 nhóm thực phẩm.", "groups"),
            (SAID["fruit"], "{fruit} cho bạn phần lớn đạm.", "source_protein", "fruits"),
            (SAID["leaf"], "{leaf} lo phần năng lượng, {carb} cho chất xơ.", "source_carbohydrate", "source_fiber", "vegetables"),
            (SAID["leaf"], "{leaf} và {protein} cho bạn nhiều đạm.", "source_protein", "vegetables"),
            (SAID["breakfast"].lower(), "Bữa trưa có {breakfast}, bữa sáng có {lunch}.", "breakfast", "lunch"),
            ("thịt bò", "Thịt bò cho bạn đạm.", "source_protein"),
            ("chất xơ", "Thực đơn giàu chất xơ.", "groups"),
            ("cao hơn", "Lượng đạm cao hơn mức bạn cần.", "goal"),
            ("thấp hơn", "Thực đơn còn thiếu năng lượng.", "energy"),
            ("không có sữa", "Các món có sữa nên dễ ăn.", "allergy"),
            ("ngoài phạm vi", "Thực đơn này tốt cho tim mạch.", "groups"),
            ("ngoài phạm vi", "{protein} bổ sung vitamin cho bạn.", "source_protein"),
            ("ngoài phạm vi", "Bạn ăn gấp đôi lượng đạm cần thiết.", "goal"),
            ("mã nội bộ", "Theo luật R15, bạn đã đủ năng lượng.", "energy"),
            ("không tồn tại", "Năng lượng cả ngày vừa đủ.", "nang_luong"),
            ("không ghi", "Năng lượng cả ngày vừa đủ.")):
            self.assertIn(says, " ".join(self.verdict(text.format(**SAID), *ids)), text)
        for says, text, *ids in (
            ("lại nói không có", "Món này không chứa sữa.", "reason_1"),
            ("nói ngược", "Canh tôm chua cay hợp với bạn.", "verdict")):
            self.assertIn(says, " ".join(self.verdict(text, *ids, brief=Cases.soup)), text)

    def test_giving_a_food_to_the_wrong_nutrient_is_caught(self):
        """Đổi thực phẩm đứng đầu của chất này cho chất kia, trên mọi thực đơn mẫu."""
        swapped = 0
        for brief in [b for menus in Cases.menus.values() for b in menus]:
            facts = {f.id: f for f in brief.facts}
            for key, word in (("protein", "đạm"), ("carbohydrate", "bột đường"), ("fiber", "chất xơ")):
                for other in ("protein", "carbohydrate", "fiber", ):
                    food, fact = first_food(brief, f"source_{other}"), facts[f"source_{key}"]
                    if re.search(rf"(?<!\w){re.escape(food)}(?!\w)", fact.full.lower()):
                        continue
                    swapped += 1
                    line = Line(f"{food} cho bạn {word}.", (f"source_{key}", f"source_{other}"))
                    self.assertTrue(line_problems(line, brief), line.text)
        self.assertGreater(swapped, 15)

    def test_missing_bad_news_is_reported(self):
        report = check([Line("Thực đơn này đủ cả 5 nhóm thực phẩm.", ("groups",))], Cases.poor)
        self.assertFalse(report.ok)
        self.assertTrue(any("Bữa sáng không có món chính" in m for m in report.messages()))


class Request(unittest.TestCase):
    def test_body_follows_the_responses_api(self):
        with FakeOpenAI(message(GOOD)) as api:
            api.client().ask(request(Cases.milk), schema(Cases.milk))
            body, (path, headers) = api.requests[0], api.headers[0]
        self.assertEqual((path, headers["Authorization"]), ("/v1/responses", "Bearer sk-bi-mat"))
        self.assertEqual((body["model"], body["reasoning"], body["store"]), ("gpt-6-luna", {"effort": "none"}, False))
        form = body["text"]["format"]
        self.assertEqual((form["type"], form["strict"]), ("json_schema", True))
        self.assertEqual(form["schema"]["properties"]["sentences"]["items"]["properties"]["facts"]["items"]["enum"],
                         [f.id for f in Cases.milk.facts])

    def test_name_and_body_measurements_are_never_sent(self):
        consultation = ADVISOR.consult({**PROFILES["gym"], "name": "Nguyễn Thị Bí Mật", "weight_kg": 73.5, "height_cm": 181})
        plan = consultation.plan()["plans"][0]
        sent = json.dumps(request(dish_brief(consultation, SOUP)) + request(menu_brief(consultation, plan)), ensure_ascii=False)
        for private in ("Bí Mật", "73", "181", "kcal cần"):
            self.assertNotIn(private, sent)

    def test_settings_come_from_the_environment_then_the_env_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ".env"
            path.write_text('\ufeff# ghi chú\r\nexport OPENAI_API_KEY="sk-tep"\r\nOPENAI_MODEL = gpt-khac \r\n', encoding="utf-8")
            self.assertEqual(read_env(path), {"OPENAI_API_KEY": "sk-tep", "OPENAI_MODEL": "gpt-khac"})
            with mock.patch.object(client_module, "ENV_FILE", path), mock.patch.dict(os.environ, clear=True):
                made = Client.from_env()
                self.assertEqual((made.key, made.model, made.reasoning), ("sk-tep", "gpt-khac", "none"))
                self.assertNotIn("sk-tep", repr(made))
                os.environ["OPENAI_API_KEY"] = "sk-moi-truong"
                self.assertEqual(Client.from_env().key, "sk-moi-truong")

    def test_missing_or_misspelt_key_is_explained(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, clear=True):
            path = Path(folder) / ".env"
            with mock.patch.object(client_module, "ENV_FILE", path):
                self.assertIn("chưa có OPENAI_API_KEY", narrate(Cases.soup).reason)
                path.write_text("OPEN_API_KEY=sk-bi-mat", encoding="utf-8")
                self.assertEqual(narrate(Cases.soup).reason, "trong .env có OPEN_API_KEY, tên đúng là OPENAI_API_KEY")


class Narrate(unittest.TestCase):
    def run_with(self, *steps, brief=None, delay=0.0, **settings):
        with FakeOpenAI(*steps, delay=delay) as api:
            return narrate(brief or Cases.milk, api.client(**settings)), api.requests

    def test_good_answer_is_used_at_once(self):
        told, sent = self.run_with(message(GOOD))
        self.assertEqual((told.source, told.attempts, len(sent), told.tokens), (AI, 1, 1, (900, 150)))
        self.assertIn(SAID["protein"], told.text)
        self.assertGreater(told.report.names, 2)
        self.assertEqual(told.reason, "")

    def test_wrong_answer_is_sent_back_with_the_reasons(self):
        told, sent = self.run_with(message(BAD), message(GOOD))
        self.assertEqual((told.source, told.attempts, told.tokens), (AI, 2, (1800, 300)))
        self.assertIn("con số 700", " ".join(told.rejected))
        self.assertIn("2.700", told.drafts[0])
        self.assertNotIn("tim mạch", told.text)
        self.assertIn("con số 700", sent[1]["input"][-1]["content"])

    def test_two_wrong_answers_fall_back_to_the_template(self):
        told, sent = self.run_with(message(BAD))
        self.assertEqual((told.source, len(sent)), (TEMPLATE, 2))
        self.assertIn("không khớp", told.reason)
        self.assertEqual(told.text, template(Cases.milk).text)

    def test_empty_or_endless_answers_are_not_accepted(self):
        for answer in (lines(), lines(*[("Có đủ các nhóm thực phẩm.", ["groups"])] * 9)):
            self.assertEqual(self.run_with(message(answer), brief=Cases.milk)[0].source, TEMPLATE)
        optional = replace(Cases.milk, facts=tuple(replace(f, must=False) for f in Cases.milk.facts))
        self.assertEqual(self.run_with(message(lines()), brief=optional)[0].source, TEMPLATE)

    def test_every_failure_has_a_reason_and_still_explains(self):
        for says, step in (
            ("API key không đúng", error(401, "invalid_api_key")), ("hết tiền", error(429, "insufficient_quota")),
            ("gọi quá nhanh", error(429, "rate_limit_exceeded")), ("không dùng được model gpt-6-luna", error(404, "model_not_found")),
            ("OPENAI_REASONING", error(400, "unsupported_value", "reasoning.effort")), ("mã 400, la", error(400, "la")),
            ("máy chủ OpenAI đang lỗi", (503, b"<html>")), ("ngắt giữa chừng", (200, b"{khong phai json")),
            ("từ chối trả lời", message("Xin lỗi", kind="refusal")), ("bị cắt", message(GOOD, status="incomplete")),
            ("sai định dạng", message("khong phai json")), ("sai định dạng", message({"cau": []}))):
            with self.subTest(says):
                told, _ = self.run_with(step)
                self.assertEqual((told.source, told.text), (TEMPLATE, template(Cases.milk).text))
                self.assertIn(says, told.reason)
                self.assertNotIn("sk-bi-mat", repr(told))

    def test_slow_or_unreachable_server(self):
        self.assertIn("không trả lời sau 0.2 giây", self.run_with(message(GOOD), delay=1.0, timeout=0.2)[0].reason)
        with FakeOpenAI(message(GOOD)) as api:
            closed = api.client()
        self.assertIn("không kết nối được", narrate(Cases.milk, closed).reason)

    def test_errors_do_not_escape(self):
        with self.assertRaises(LLMError), FakeOpenAI(error(500, "x")) as api:
            api.client().ask([], {})


class CommandLine(unittest.TestCase):
    def run_cli(self, api, *args):
        env = {**os.environ, "OPENAI_API_KEY": "sk-bi-mat", "OPENAI_BASE_URL": api.url, "PYTHONIOENCODING": "utf-8"}
        return subprocess.run([sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")

    def test_consult_tells_the_story(self):
        with FakeOpenAI(retell) as api:
            done = self.run_cli(api, "src/consult.py", "examples/profiles/milk_allergy.json", "--explain", SOUP, "--ai")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Do AI viết, lần 1", done.stdout)
        with FakeOpenAI(error(401, "invalid_api_key")) as api:
            done = self.run_cli(api, "src/consult.py", "examples/profiles/milk_allergy.json", "--explain", SOUP, "--ai", "--json")
        self.assertEqual(json.loads(done.stdout)["story"]["source"], TEMPLATE)
        self.assertNotIn("sk-bi-mat", done.stdout + done.stderr)

    def test_trial_tool_stops_at_once_when_the_key_is_wrong(self):
        with FakeOpenAI(error(401, "invalid_api_key")) as api:
            done = self.run_cli(api, "tools/try_llm.py", "--only", "undeclared_allergy")
            self.assertEqual((done.returncode, len(api.requests)), (1, 1), done.stderr)
        self.assertIn("API key không đúng", done.stdout)


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "cần pip install -r requirements-ui.txt")
class Page(unittest.TestCase):
    """Nút Nhờ AI giải thích trên trang thực đơn."""

    def open(self, api, **session):
        from streamlit.testing.v1 import AppTest

        from ui import state
        patch = mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-bi-mat", "OPENAI_BASE_URL": api.url})
        patch.start()
        self.addCleanup(patch.stop)
        app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60)
        start = {"answers": state.from_profile(PROFILES["milk_allergy"]), "step": 3, "nudge": [], "logic": False, **session}
        for key, value in start.items():
            app.session_state[key] = value
        return self.ok(app.run())

    def ok(self, app):
        self.assertFalse(app.exception, [e.value for e in app.exception])
        return app

    def press(self, app, label):
        next(b for b in app.button if b.label == label).click()
        return self.ok(app.run())

    @staticmethod
    def html(app):
        return "\n".join(x.proto.body for x in app.get("html"))

    def test_nothing_is_sent_until_the_user_agrees(self):
        with FakeOpenAI(message(GOOD)) as api:
            app = self.open(api)
            self.assertEqual(api.requests, [])
            self.assertIn("sẽ được gửi tới OpenAI. Tên và số đo của bạn thì không", self.html(app))
            app = self.press(app, "Nhờ AI giải thích")
            self.assertEqual(len(api.requests), 1)
            self.assertIn("không món nào có sữa", self.html(app))
            app.toggle(key="logic").set_value(True).run()
            self.assertIn("<code>R01</code>", self.html(self.ok(app)))
            self.assertEqual(len(api.requests), 1)            # đã có lời rồi thì không gọi lại
            app = self.press(app, "Tắt AI")
            self.assertNotIn("không món nào có sữa", self.html(app))
            self.assertEqual(len(api.requests), 1)

    def test_list_stays_when_ai_fails_and_can_be_retried(self):
        answer = lines(*[(f.text, [f.id]) for f in Cases.menus["milk_allergy"][1].facts if f.id in ("energy", "lunch", "dinner")])
        with FakeOpenAI(error(429, "insufficient_quota"), message(answer)) as api:
            app = self.open(api, ai=True)
            self.assertIn("hết hạn mức", self.html(app))
            self.assertIn("Thực đơn này cho bạn gì</h3><ul", self.html(app))
            app.toggle(key="logic").set_value(True).run()
            self.assertEqual(len(api.requests), 1)            # hỏng rồi thì không tự gọi lại sau mỗi cú bấm
            app.pills[0].set_value("menu_plan_2").run()
            self.assertIn('class="told"', self.html(self.ok(app)))
            app.pills[0].set_value("menu_plan_1").run()
            self.press(app, "Thử lại với AI")
            self.assertEqual(len(api.requests), 4)            # lần thử lại gồm hai bản nháp cho thực đơn 1


if __name__ == "__main__":
    unittest.main()
