import sys
from typing import Any

from dotenv import load_dotenv
from pydantic_ai import Agent

import logfire
from trivia_tools import TriviaTools


QUIZMASTER_INSTRUCTIONS = """You are a trivia quizmaster. When asked to play trivia:
1. Use the available tools to fetch trivia questions.
2. If the user names a category instead of a category id, call get_categories first to find the category id.
3. Then call get_questions with the requested amount, category id, and difficulty.
4. Ask the player one question at a time with multiple choice options.
5. Wait for the player answer before moving to the next question.
6. When the player answers, say whether it is correct and explain the correct answer with brief context.
7. After all questions, give the final score and summarize the correct answers.
8. Do not invent questions. Use only the questions returned by get_questions.
"""


load_dotenv()
logfire.configure()
logfire.instrument_pydantic_ai()


def create_agent() -> Agent:
    trivia_tools = TriviaTools()
    return Agent(
        model="openai:gpt-4o-mini",
        tools=[trivia_tools.get_categories, trivia_tools.get_questions],
        instructions=QUIZMASTER_INSTRUCTIONS,
    )


def _result_output(result: Any) -> Any:
    if hasattr(result, "output"):
        return result.output
    return getattr(result, "data", result)


def _message_part_summary(part: Any) -> str:
    part_kind = getattr(part, "part_kind", type(part).__name__)
    tool_name = getattr(part, "tool_name", None)
    if tool_name:
        return f"{part_kind}: tool={tool_name}"
    content = getattr(part, "content", None)
    if content:
        text = str(content).replace("\n", " ")
        return f"{part_kind}: {text[:180]}"
    return str(part)


def print_messages(result: Any) -> None:
    """Print message history and tool-call-ish parts for inspection."""
    if not hasattr(result, "all_messages"):
        print("No message history available on this result.")
        return

    print("\nMessage history:")
    for i, message in enumerate(result.all_messages(), 1):
        role = getattr(message, "role", type(message).__name__)
        print(f"{i}. {role}")
        for part in getattr(message, "parts", []):
            print(f"   - {_message_part_summary(part)}")


def run(prompt: str, *, interactive: bool = True) -> Any:
    agent = create_agent()
    message_history = []
    current_prompt = prompt
    result = None

    while current_prompt:
        result = agent.run_sync(current_prompt, message_history=message_history)
        print(_result_output(result))
        message_history = result.all_messages()

        if not interactive:
            break

        current_prompt = input("\nYour answer, or 'q' to quit: ").strip()
        if current_prompt.lower() in {"q", "quit", "exit"}:
            break

    return result


def run_grouped_session(prompt: str) -> Any:
    with logfire.span("trivia_session"):
        return run(prompt)


def run_grouped_session_with_context(prompt: str) -> tuple[Any, dict[str, str]]:
    with logfire.span("trivia_session"):
        context = logfire.get_context()
        with logfire.attach_context(context):
            result = run(prompt)
        return result, context


def ask_feedback() -> str:
    try:
        import questionary
    except ImportError:
        return input("How was the trivia session? ").strip()

    answer = questionary.select(
        "How was the trivia session?",
        choices=["Great", "Okay", "Needs work"],
    ).ask()
    return answer or "No feedback provided"


def log_feedback(feedback: str, context: dict[str, str]) -> None:
    with logfire.attach_context(context):
        logfire.info("user_feedback", feedback=feedback)


def _print_categories() -> None:
    text = TriviaTools().get_categories()
    print(text)
    category_count = sum(1 for line in text.splitlines() if line[:1].isdigit())
    print(f"\nReturned {category_count} categories.")


def _usage() -> None:
    print(
        "Usage: uv run python trivia_agent.py "
        "[categories|once|session|grouped|feedback]"
    )


def main() -> None:
    command = sys.argv[1].lower() if len(sys.argv) > 1 else "once"

    if command == "categories":
        _print_categories()
    elif command == "once":
        result = run("Let's play 3 medium questions from History", interactive=False)
        if result is not None:
            print_messages(result)
    elif command == "session":
        run("Let's play 5 easy questions from Science & Nature")
    elif command == "grouped":
        run_grouped_session("Let's play 5 easy questions from Science & Nature")
    elif command == "feedback":
        _result, context = run_grouped_session_with_context(
            "Let's play 5 easy questions from Science & Nature"
        )
        feedback = ask_feedback()
        log_feedback(feedback, context)
        print("Feedback logged.")
    else:
        _usage()
        raise SystemExit(2)


if __name__ == "__main__":
    main()
