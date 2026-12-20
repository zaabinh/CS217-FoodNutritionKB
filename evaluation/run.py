"""Cho ba cách lập thực đơn chạy trên cùng các hồ sơ và lưu nguyên văn câu trả lời vào evaluation/results/.

  python evaluation/run.py a b                     # không cần mạng, khoảng 10 phút
  python evaluation/run.py c                       # AI tự lập cho 30 ca, cần OPENAI_API_KEY
  python evaluation/run.py c --model gpt-6-sol     # thử model khác, lưu thành tệp riêng
  python evaluation/report.py                      # chấm và viết bảng, biểu đồ

A và B chạy trên 30 ca cố định và 300 hồ sơ ngẫu nhiên, C chỉ chạy trên 30 ca cố định. Tệp kết quả chỉ giữ
câu trả lời; việc chấm nằm ở report.py, nên đổi cách chấm thì không phải gọi lại AI.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

from explanations import check
from judge import Judge
from methods import Advisor, Answer, Client, LLMError, OnlyLLM, ReadyMade, System
from profiles import RANDOM_PROFILES, SEED, fixed_cases, random_profiles

RESULTS = Path(__file__).resolve().parent / "results"
PARALLEL = 3                    # số lượt gọi AI cùng lúc

def save(name: str, meta: dict, answers: dict) -> Path:
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{name}.json"
    rows = ",\n".join(f"  {json.dumps(k)}: {json.dumps({x: v for x, v in asdict(a).items() if v}, ensure_ascii=False)}" for k, a in answers.items())
    head = json.dumps({"date": date.today().isoformat(), "python": platform.python_version(), **meta}, ensure_ascii=False)
    path.write_text(f'{{\n "meta": {head},\n "answers": {{\n{rows}\n }}\n}}\n', encoding="utf-8", newline="\n")
    return path


def run_local(method, profiles: dict, judge: Judge) -> dict:
    answers = {}
    for i, (name, profile) in enumerate(profiles.items(), 1):
        answer = answers[name] = method.answer(profile)
        answer.seconds = round(answer.seconds, 3)
        if isinstance(method, System):
            answer.explained = check(judge, *method.last, profile)
        if i % 30 == 0 or i == len(profiles):
            print(f"  {method.name}: {i}/{len(profiles)}", flush=True)
    return answers


def saved_answers(name: str) -> dict:
    """Câu trả lời tốt của lần chạy trước, để lần này chỉ gọi những ca còn lỗi."""
    path = RESULTS / f"{name}.json"
    old = json.loads(path.read_text(encoding="utf-8"))["answers"] if path.exists() else {}
    return {name: Answer(**a) for name, a in old.items() if not a.get("error")}


def run_llm(method: OnlyLLM, profiles: dict, answers: dict) -> dict:
    if not (waiting := [name for name in profiles if name not in answers]):
        return answers
    first, *rest = waiting                              # gọi một lượt trước để OpenAI lưu sẵn danh sách món, các lượt sau rẻ hơn
    answers[first] = method.answer(profiles[first])
    if answers[first].error:
        raise LLMError(answers[first].error)
    with ThreadPoolExecutor(PARALLEL) as pool:
        for name, answer in zip(rest, pool.map(lambda n: method.answer(profiles[n]), rest)):
            answers[name] = answer
            print(f"  C: {len(answers)}/{len(profiles)} {name} {answer.error or f'{answer.seconds:.0f} giây'}", flush=True)
    return {name: answers[name] for name in profiles}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chạy ba cách lập thực đơn trên cùng các hồ sơ.")
    parser.add_argument("methods", nargs="+", choices=["a", "b", "c"])
    parser.add_argument("--random", type=int, default=RANDOM_PROFILES, metavar="N", help="số hồ sơ ngẫu nhiên cho A và B")
    parser.add_argument("--model", help="model cho C, mặc định lấy trong .env")
    parser.add_argument("--reasoning", default="medium", help="mức suy nghĩ của model ở C: none, low, medium, high")
    args = parser.parse_args(argv)

    advisor, judge, fixed = Advisor(), Judge(), fixed_cases()
    everyone = {**fixed, **random_profiles(judge.choices, args.random)}
    for kind in (System, ReadyMade):
        if kind.name.lower() in args.methods:
            answers = run_local(kind(advisor), everyone, judge)
            print("Đã lưu", save(kind.name.lower(), {"method": kind.name, "seed": SEED, "machine": platform.machine()}, answers).name)
    if "c" in args.methods:
        names = {x["id"]: x["name"] for concept in ("allergen", "diet_pattern") for x in advisor.kb.items(concept)}
        try:
            client = replace(Client.from_env(), reasoning=args.reasoning)
            client = replace(client, model=args.model) if args.model else client
            name = f"c_{client.model}_{client.reasoning}"
            answers = run_llm(OnlyLLM(judge, names, client), fixed, saved_answers(name))
        except LLMError as exc:
            print(f"Chưa gọi được AI: {exc}.")
            return 1
        path = save(name, {"method": "C", "model": client.model, "reasoning": client.reasoning}, answers)
        tokens = [sum(a.tokens[i] for a in answers.values()) for i in (0, 1)]
        failed = [n for n, a in answers.items() if a.error]
        print(f"Đã lưu {path.name}: {tokens[0]:,} token vào, {tokens[1]:,} token ra")
        if failed:
            print(f"{len(failed)} ca lỗi khi gọi ({', '.join(failed)}), không tính vào kết quả. Chạy lại lệnh này, máy chỉ gọi những ca đó.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
