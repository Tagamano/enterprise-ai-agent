import argparse
import sys

from .ollama_client import OllamaError, generate


def main() -> int:
    parser = argparse.ArgumentParser(description="向本機 Ollama 詢問 IT 維運問題")
    parser.add_argument("question", nargs="?", help="問題內容")
    question = parser.parse_args().question
    if question is None:
        try:
            question = input("請輸入問題：")
        except EOFError:
            question = ""
    if not question.strip():
        parser.error("問題不可為空白")

    try:
        print(generate(question.strip()))
    except OllamaError as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
