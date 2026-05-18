import html

import requests


class TriviaTools:
    def get_categories(self) -> str:
        """Get all available trivia categories with their IDs."""
        url = "https://opentdb.com/api_category.php"
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            return f"Error fetching trivia categories: {exc}"
        except ValueError as exc:
            return f"Error decoding trivia categories response: {exc}"

        categories = data.get("trivia_categories", [])
        if not categories:
            return "No trivia categories were returned by the API."

        lines = []
        for cat in categories:
            lines.append(f"{cat['id']}: {cat['name']}")

        return "\n".join(lines)

    def get_questions(self, amount: int, category: int, difficulty: str) -> str:
        """Fetch trivia questions.

        Args:
            amount: Number of questions (1-10)
            category: Category ID (use get_categories to see options)
            difficulty: easy, medium, or hard
        """
        amount = max(1, min(int(amount), 10))
        difficulty = difficulty.lower().strip()
        if difficulty not in {"easy", "medium", "hard"}:
            return "Error: difficulty must be easy, medium, or hard."

        params = {
            "amount": amount,
            "category": category,
            "difficulty": difficulty,
            "type": "multiple",
        }
        url = "https://opentdb.com/api.php"
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            return f"Error fetching trivia questions: {exc}"
        except ValueError as exc:
            return f"Error decoding trivia questions response: {exc}"

        if data.get("response_code") != 0:
            return (
                "No trivia questions were returned. Try a different amount, "
                "category, or difficulty."
            )

        results = data.get("results", [])
        if not results:
            return "No trivia questions were returned by the API."

        lines = []
        for i, q in enumerate(results, 1):
            question = html.unescape(q["question"])
            correct = html.unescape(q["correct_answer"])
            wrong = [html.unescape(a) for a in q["incorrect_answers"]]
            lines.append(f"Question {i}: {question}")
            lines.append(f"  Correct answer: {correct}")
            lines.append(f"  Wrong answers: {', '.join(wrong)}")
            lines.append("")

        return "\n".join(lines)


if __name__ == "__main__":
    print(TriviaTools().get_categories())
