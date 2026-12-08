#!/usr/bin/env python3
"""DOP-C02 命令列刷題工具。

讀取 practice/domain-XX.md 中的題目，隨機出題、計分，並記錄錯題。
只使用標準函式庫。

用法：
    python tools/quiz.py                 # 全部題目隨機
    python tools/quiz.py --domain 1      # 只練 Domain 1（可重複：--domain 1 --domain 3）
    python tools/quiz.py --count 20      # 隨機 20 題
    python tools/quiz.py --wrong         # 只複習先前答錯的題目
    python tools/quiz.py --list          # 列出各領域題數
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRACTICE_DIR = ROOT / "practice"
WRONG_FILE = ROOT / ".quiz-wrong.json"

QUESTION_SPLIT = re.compile(r"^### Q(\d+)\s*$", re.MULTILINE)
OPTION_RE = re.compile(r"^- ([A-F])\. (.+)$", re.MULTILINE)
ANSWER_RE = re.compile(r"\*\*答案：([A-F](?:\s*,\s*[A-F])*)\*\*")
DETAILS_RE = re.compile(r"<details>.*?</details>", re.DOTALL)


@dataclass
class Question:
    domain: int
    number: int
    stem: str
    options: dict[str, str]
    answer: set[str]
    explanation: str

    @property
    def qid(self) -> str:
        return f"D{self.domain}-Q{self.number}"


def parse_file(path: Path) -> list[Question]:
    domain = int(re.search(r"domain-(\d+)", path.name).group(1))
    text = path.read_text(encoding="utf-8")
    parts = QUESTION_SPLIT.split(text)
    questions: list[Question] = []
    # parts = [前言, 編號, 內容, 編號, 內容, ...]
    for i in range(1, len(parts), 2):
        number, body = int(parts[i]), parts[i + 1]
        details = DETAILS_RE.search(body)
        answer = ANSWER_RE.search(body)
        if not details or not answer:
            print(f"[警告] {path.name} Q{number} 格式不完整，已略過", file=sys.stderr)
            continue
        before = body[: details.start()]
        options = dict(OPTION_RE.findall(before))
        first_opt = OPTION_RE.search(before)
        stem = before[: first_opt.start()].strip() if first_opt else before.strip()
        explanation = body[answer.end() : body.rfind("</details>")].strip()
        questions.append(
            Question(
                domain=domain,
                number=number,
                stem=stem,
                options=options,
                answer={a.strip() for a in answer.group(1).split(",")},
                explanation=explanation,
            )
        )
    return questions


def load_all() -> list[Question]:
    questions: list[Question] = []
    for path in sorted(PRACTICE_DIR.glob("domain-*.md")):
        questions.extend(parse_file(path))
    return questions


def load_wrong() -> set[str]:
    if WRONG_FILE.exists():
        return set(json.loads(WRONG_FILE.read_text(encoding="utf-8")))
    return set()


def save_wrong(wrong: set[str]) -> None:
    WRONG_FILE.write_text(json.dumps(sorted(wrong), ensure_ascii=False, indent=2), encoding="utf-8")


def ask(q: Question, idx: int, total: int) -> bool:
    print("=" * 70)
    print(f"[{idx}/{total}] {q.qid}")
    print(q.stem)
    print()
    for key, text in q.options.items():
        print(f"  {key}. {text}")
    hint = f"（選 {len(q.answer)} 項，以逗號或空白分隔）" if len(q.answer) > 1 else ""
    while True:
        raw = input(f"\n你的答案{hint}（q 離開）：").strip().upper()
        if raw == "Q":
            raise KeyboardInterrupt
        picked = set(re.findall(r"[A-F]", raw))
        if picked and picked <= set(q.options):
            break
        print("請輸入有效的選項。")
    correct = picked == q.answer
    print("\n✅ 正確！" if correct else f"\n❌ 錯誤，正確答案：{', '.join(sorted(q.answer))}")
    print(f"\n{q.explanation}\n")
    return correct


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="DOP-C02 刷題工具")
    parser.add_argument("--domain", type=int, action="append", help="只出指定領域（1-6），可重複")
    parser.add_argument("--count", type=int, help="出題數量")
    parser.add_argument("--wrong", action="store_true", help="只複習答錯的題目")
    parser.add_argument("--list", action="store_true", help="列出各領域題數")
    parser.add_argument("--seed", type=int, help="亂數種子（重現出題順序）")
    args = parser.parse_args()

    questions = load_all()
    if args.list:
        counts: dict[int, int] = {}
        for q in questions:
            counts[q.domain] = counts.get(q.domain, 0) + 1
        for d in sorted(counts):
            print(f"Domain {d}: {counts[d]} 題")
        print(f"合計: {len(questions)} 題，錯題紀錄: {len(load_wrong())} 題")
        return

    wrong = load_wrong()
    if args.domain:
        questions = [q for q in questions if q.domain in args.domain]
    if args.wrong:
        questions = [q for q in questions if q.qid in wrong]
    if not questions:
        print("沒有符合條件的題目。")
        return

    rng = random.Random(args.seed)
    rng.shuffle(questions)
    if args.count:
        questions = questions[: args.count]

    score = answered = 0
    try:
        for i, q in enumerate(questions, 1):
            ok = ask(q, i, len(questions))
            answered += 1
            if ok:
                score += 1
                wrong.discard(q.qid)
            else:
                wrong.add(q.qid)
    except (KeyboardInterrupt, EOFError):
        print("\n\n中途離開。")
    finally:
        save_wrong(wrong)

    if answered:
        pct = score / answered * 100
        print("=" * 70)
        print(f"成績：{score}/{answered}（{pct:.0f}%）｜錯題紀錄剩 {len(wrong)} 題")
        print("目標：正式考試前穩定 ≥ 80%")


if __name__ == "__main__":
    main()
