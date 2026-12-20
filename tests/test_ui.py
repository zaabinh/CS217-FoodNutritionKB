"""Kiểm thử giao diện: đổi câu trả lời thành hồ sơ, hình vẽ món, và đi hết luồng bằng AppTest của Streamlit."""
import importlib.util
import json
import logging
import re
import unittest
import xml.etree.ElementTree as ET
from urllib.parse import unquote

from case_runner import ROOT

from services.advisor import Advisor
from ui import blocks, state
from wording import num, plain, plain_letters, portion, short
from ui.plate import BY_GROUP, FORMS, glass_svg, look_of, plate_svg

ADVISOR = Advisor()
SAMPLES = sorted((ROOT / "examples" / "profiles").glob("*.json"))
HAS_STREAMLIT = importlib.util.find_spec("streamlit") is not None
# Streamlit nhắc "missing ScriptRunContext" mỗi khi giao diện được gọi ngoài `streamlit run`; trong test thì vô hại
logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").disabled = True


def answers(**changes):
    done = {"age": 20, "sex": "male", "activity": "high", "diet": "diet_ordinary", "allergy": [state.NONE], "avoid_mode": "none"}
    return {**state.EMPTY, **done, **changes}


class Answers(unittest.TestCase):
    def test_not_sure_is_different_from_no_allergy(self):
        self.assertEqual(state.to_profile(answers())["allergies"], [])
        self.assertIsNone(state.to_profile(answers(allergy=[state.UNSURE]))["allergies"])
        self.assertIsNone(state.to_profile(answers(allergy=[]))["allergies"])
        other = state.to_profile(answers(allergy=["allergen_milk", state.OTHER], other_allergies=" kiwi "))
        self.assertEqual((other["allergies"], other["other_allergies"]), (["allergen_milk"], "kiwi"))

    def test_no_allergy_and_not_sure_exclude_everything_else(self):
        self.assertEqual(state.exclusive(["allergen_milk"], ["allergen_milk", state.NONE]), [state.NONE])
        self.assertEqual(state.exclusive([state.NONE], [state.NONE, "allergen_egg"]), ["allergen_egg"])
        self.assertEqual(state.exclusive(["allergen_egg"], ["allergen_egg", state.UNSURE]), [state.UNSURE])
        self.assertEqual(state.exclusive([state.NONE], []), [])

    def test_unanswered_questions_stop_each_step(self):
        self.assertEqual(state.missing(state.EMPTY, 0), ["tuổi", "giới tính", "mức vận động"])
        self.assertEqual(state.missing(state.EMPTY, 1), ["kiểu ăn", "dị ứng", "món cần tránh"])
        self.assertEqual(state.missing(answers(goal="lose_weight"), 2), ["cân nặng", "chiều cao"])
        self.assertEqual([state.missing(answers(), i) for i in range(3)], [[], [], []])
        self.assertEqual(state.missing(answers(allergy=[state.OTHER]), 1), ["tên chất dị ứng khác"])

    def test_samples_keep_their_meaning_through_the_form(self):
        for path in SAMPLES:
            data = json.loads(path.read_text(encoding="utf-8"))
            direct, through = ADVISOR.consult(data), ADVISOR.consult(state.to_profile(state.from_profile(data)))
            with self.subTest(path.stem):
                for dish in ADVISOR.kb.items("dish"):
                    self.assertEqual(through.result.status(dish["id"]), direct.result.status(dish["id"]))
                self.assertEqual(through.result.user_values, direct.result.user_values)
                self.assertEqual([x["id"] for x in through.recommend()["items"]], [x["id"] for x in direct.recommend()["items"]])


class Plates(unittest.TestCase):
    def ingredients(self, dish):
        kb = ADVISOR.kb
        return [(kb.name(e["object_id"]), kb.group_of(e["object_id"]), e["attributes"]["amount_g"])
                for e in kb.objects("uses_ingredient", dish)]

    def test_every_dish_has_a_stable_valid_drawing(self):
        for dish in ADVISOR.kb.items("dish"):
            items = self.ingredients(dish["id"])
            svg = plate_svg(items, dish["id"])
            self.assertEqual(svg, plate_svg(items, dish["id"]))
            plain = len(items) == 1 and look_of(items[0][0], items[0][1]).form in ("pool", "milk")       # chỉ là một hũ sữa
            self.assertGreater(len(list(ET.fromstring(svg).iter())), 8 if plain else 20, dish["id"])

    def test_vegetables_are_not_drawn_as_meat_or_rice(self):
        """Tên rau chứa chữ của món khác: rau diếp cá, cải bó xôi, bắp chuối."""
        kb = ADVISOR.kb
        for food in kb.items("food"):
            if kb.group_of(food["id"]) == "group_vegetables":
                self.assertNotIn(look_of(food["name"], "group_vegetables").form, ("slice", "grain", "shrimp", "egg", "crumb"), food["name"])

    def test_soup_is_drawn_in_a_bowl(self):
        items = [("Tôm", "group_protein", 50), ("Bí đỏ", "group_vegetables", 80)]
        bowl, plate = plate_svg(items, "x", liquid="#F9DFA0"), plate_svg(items, "x")
        self.assertIn("#F9DFA0", bowl)
        self.assertNotEqual(bowl, plate)
        ET.fromstring(bowl)

    def test_new_food_falls_back_to_its_group(self):
        for group, look in BY_GROUP.items():
            self.assertEqual(look_of("Nguyên liệu chưa từng có", group), look)
            ET.fromstring(plate_svg([("Nguyên liệu chưa từng có", group, 80)], "x"))
        self.assertIn(look_of("Món lạ", "nhóm lạ").form, FORMS)

    def test_similar_names_are_not_confused(self):
        protein = {name: look_of(name, "group_protein").main for name in ("Đậu hũ", "Đậu phộng rang", "Đậu lăng", "Bò xay", "Ức gà", "Tôm")}
        self.assertEqual(len(set(protein.values())), len(protein))
        self.assertNotEqual(look_of("Sữa chua", "group_dairy").form, look_of("Sữa nguyên kem", "group_dairy").form)
        self.assertEqual(look_of("Bơ sữa không muối", "group_fats_oils").form, "drop")


class Wording(unittest.TestCase):
    def test_numbers_and_names(self):
        self.assertEqual((num(2876.8), num(184.07, 1), num(None)), ("2.877", "184,1", "chưa có số liệu"))
        self.assertEqual((portion(1.5), portion(2)), ("1,5 phần", "2 phần"))
        self.assertEqual((portion(1.5, "Cơm trắng"), portion(1, "Khoai lang luộc")), ("1,5 chén", "1 phần"))
        self.assertEqual(sorted(["Ớt", "Đậu", "Cá", "Dưa"], key=plain_letters), ["Cá", "Dưa", "Đậu", "Ớt"])
        self.assertEqual(short("Sữa nguyên kem 3,25%, bổ sung vitamin D"), "Sữa nguyên kem 3,25%")
        self.assertEqual(plain("ít hơn 3.2 g Protein"), "ít hơn 3,2 g đạm")

    def test_text_from_data_is_escaped(self):
        html = blocks.table_panel([{"name": '"><script>', "ok": True, "svg": ""}], {"<b>": 1})
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;b&gt;", html)

    def test_ingredients_are_shown_per_serving(self):
        kb, dish = ADVISOR.kb, "dish_ga_ram_gung"                             # 300 g gà cho 4 người
        self.assertEqual(kb.attr(dish, "servings"), 4)
        self.assertIn("<span>Thịt gà</span>", blocks.ingredients(kb, dish, set()))
        self.assertIn("<b>75 g</b>", blocks.ingredients(kb, dish, set()))

    def test_recipe_link_and_note(self):
        html = blocks.recipe(ADVISOR.kb, "dish_ga_ram_gung")
        self.assertIn('href="https://monngonmoingay.com/', html)
        self.assertIn("hệ thống tự ước lượng", html)
        self.assertEqual(blocks.recipe(ADVISOR.kb, "dish_rice_chicken"), "")
        table = next(d["id"] for d in ADVISOR.kb.items("dish") if d["name"] == "Phở gà")
        self.assertIn("Xem bảng thành phần ở Viện Dinh dưỡng", blocks.recipe(ADVISOR.kb, table))

    def test_drinks_are_drawn_in_a_glass(self):
        ET.fromstring(glass_svg([("Trái bơ", "group_fruits", 80), ("Nước cốt dừa", "group_fats_oils", 10)]))
        self.assertNotEqual(glass_svg([("Xoài chín", "group_fruits", 100)]), glass_svg([("Dưa hấu", "group_fruits", 100)]))
        ET.fromstring(glass_svg([("Nước mía", "group_condiments", 300)]))

    def test_dish_picture_has_a_name_for_screen_readers(self):
        html = blocks.dish_plate(ADVISOR.kb, "dish_rice_chicken")
        self.assertIn('alt="Cơm, ức gà và bông cải"', html)
        self.assertTrue(unquote(re.search(r'src="data:image/svg\+xml,([^"]+)"', html)[1]).startswith("<svg"))


@unittest.skipUnless(HAS_STREAMLIT, "cần pip install -r requirements-ui.txt")
class Flow(unittest.TestCase):
    def open(self, **session):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=60)
        for key, value in session.items():
            app.session_state[key] = value
        return self.ok(app.run())

    def ok(self, app):
        self.assertFalse(app.exception, [e.value for e in app.exception])
        return app

    def results(self, **changes):
        return self.open(answers=answers(**changes), step=3, nudge=[], logic=True)

    @staticmethod
    def html(app):
        return "\n".join(x.proto.body for x in app.get("html"))

    @staticmethod
    def press(app, label):
        next(b for b in app.button if b.label == label).click()
        return app.run()

    def test_three_steps_lead_to_a_menu(self):
        app = self.press(self.open(), "Tiếp tục")
        self.assertIn("Còn thiếu: tuổi, giới tính, mức vận động", self.html(app))
        app.number_input(key="w_age").set_value(20)
        app.pills(key="w_sex").set_value("male")
        app.pills(key="w_activity").set_value("high").run()
        self.assertIn("2.940", self.html(app))
        app = self.ok(self.press(app, "Tiếp tục"))
        app.pills(key="w_diet").set_value("diet_ordinary")
        app.pills(key="w_allergy").set_value(["allergen_milk"])
        app.pills(key="w_avoid_mode").set_value("none").run()
        total = ADVISOR.kb.items("dish")
        free = ADVISOR.consult({"age": 20, "sex": "male", "activity": "high", "diet": "ordinary", "allergies": ["milk"], "avoid": []})
        left = sum(free.result.status(d["id"]) == "eligible_in_model" for d in total)
        self.assertIn(f"Còn {left} trong {len(total)} món", self.html(app))
        app = self.ok(self.press(app, "Tiếp tục"))
        app.pills(key="w_goal").set_value("build_muscle").run()
        self.assertIn("Nhiều đạm nhất", self.html(app))
        app = self.ok(self.press(app, "Lập thực đơn"))
        self.assertIn("Bữa sáng", self.html(app))
        names = {ADVISOR.kb.name(d["id"]) for d in ADVISOR.kb.items("dish")}
        consultation = ADVISOR.consult(state.to_profile(app.session_state["answers"]))
        shown = {b.label for b in app.button} & names
        self.assertTrue(shown)
        self.assertFalse(shown & {x["name"] for x in consultation.recommend("dish")["excluded"]})

    def test_answers_survive_going_back(self):
        app = self.ok(self.press(self.results(name="Lan", likes=["food_beef_cooked"]), "Sửa hồ sơ"))
        self.assertEqual((app.text_input(key="w_name").value, app.number_input(key="w_age").value), ("Lan", 20))
        self.assertTrue(app.session_state["logic"])

    def test_every_sample_profile_opens(self):
        for path in SAMPLES:
            loaded = state.from_profile(json.loads(path.read_text(encoding="utf-8")))
            for view in ("menu", "dishes"):
                with self.subTest(path.stem, view=view):
                    self.assertIn("ăn gì?", self.html(self.open(answers=loaded, step=3, nudge=[], logic=True, view=view)))

    def test_undeclared_allergy_is_asked_before_any_menu(self):
        app = self.results(allergy=[state.UNSURE])
        self.assertIn("Bạn có dị ứng chất nào không?", self.html(app))
        self.assertIn("R05", self.html(app))                                     # đang bật xem suy luận
        self.assertNotIn("Bữa sáng</h3>", self.html(app))
        self.assertTrue(app.button(key="reply").disabled)
        app.pills(key="q_allergies").set_value([state.NONE]).run()
        app.pills(key="q_allergies").set_value([state.NONE, "allergen_milk"]).run()
        app = self.ok(app.button(key="reply").click().run())
        self.assertEqual(app.session_state["answers"]["allergy"], ["allergen_milk"])
        self.assertIn("Bữa sáng</h3>", self.html(app))

    def test_unsure_user_sees_what_each_dish_contains(self):
        app = self.open(answers=answers(allergy=[state.UNSURE]), step=3, nudge=[], logic=False, view="dishes")
        self.assertEqual([o for o in app.pills(key="dish_group").options], ["Dùng được (0)", f"Chờ khai dị ứng ({len(ADVISOR.kb.items('dish'))})", "Bị loại (0)"])
        self.assertIn("Có sữa", self.html(app))
        self.assertIn("Không ghi nhận dị nguyên thường gặp", self.html(app))

    def test_questions_follow_each_other_until_settled(self):
        app = self.results(sex="unspecified", goal="lose_weight", weight_kg=72.0, height_cm=158.0, avoid_mode=None)
        self.assertIn("Giới tính của bạn là gì?", self.html(app))
        app.pills(key="q_sex").set_value("female").run()
        app = self.ok(app.button(key="reply").click().run())
        self.assertIn("cần tránh vì lý do khác không?", self.html(app))
        app = self.ok(app.button(key="reply").click().run())                     # để trống nghĩa là không có
        self.assertEqual(app.session_state["answers"]["avoid_mode"], "none")
        self.assertIn("Bữa sáng</h3>", self.html(app))

    def test_suggestion_button_updates_the_profile(self):
        app = self.results(sex="male", activity="high", weight_kg=90.0, height_cm=195.0, diet="diet_vegan", goal="prefer_fiber",
                           allergy=["allergen_soy", "allergen_peanut"], avoid_mode="some", avoid=["food_vn_1001"])
        app = self.ok(self.press(app, "Bỏ khỏi danh sách tránh"))
        self.assertEqual((app.session_state["answers"]["avoid"], app.session_state["answers"]["avoid_mode"]), ([], "none"))
        self.assertIn("nằm trong mức đủ", self.html(app))

    def test_page_says_whose_measurements_were_used(self):
        model = self.results()
        self.assertIn("người mẫu của Bộ Y tế: nam 20–29 tuổi, 61,1 kg", self.html(model))
        app = self.ok(self.press(model, "Nhập cân nặng và chiều cao để tính riêng"))
        self.assertEqual(app.session_state["step"], 0)
        own = self.html(self.results(weight_kg=71.0, height_cm=175.0))
        self.assertIn("Tính theo số đo của bạn: 71 kg, 175 cm", own)
        self.assertNotIn("người mẫu", own)

    def test_goal_blocked_by_bmi_offers_another_goal(self):
        for goal, weight in (("lose_weight", 60.0), ("gain_weight", 80.0)):
            app = self.results(goal=goal, weight_kg=weight, height_cm=170.0)
            self.assertIn("Chưa lập được thực đơn: BMI", self.html(app))
            self.assertEqual(self.ok(self.press(app, "Chọn mục tiêu khác")).session_state["step"], 2)

    def test_every_goal_opens(self):
        goals = [x["id"] for x in ADVISOR.options()["goal"] if x["id"] not in state.REPLACED]
        self.assertEqual(len(goals), 7)
        for goal in goals:
            for step in (2, 3):
                with self.subTest(goal, step=step):
                    self.open(answers=answers(goal=goal, weight_kg=60.0, height_cm=170.0), step=step, nudge=[], logic=True)

    def test_reasoning_is_shown_only_when_asked(self):
        app = self.results()
        self.assertIn("R16", self.html(app))
        app.toggle(key="logic").set_value(False).run()
        self.assertNotIn("R16", self.html(self.ok(app)))

    def test_name_is_not_treated_as_html(self):
        self.assertNotIn("<script>", self.html(self.results(name="<script>x")))


if __name__ == "__main__":
    unittest.main()
