import json
import os
from collections import defaultdict
from decimal import Decimal
from typing import Any

from dotenv import load_dotenv
from logfire.query_client import LogfireQueryClient


INPUT_COST_PER_1M = Decimal("0.15")
OUTPUT_COST_PER_1M = Decimal("0.60")


def estimate_cost(input_tokens: int | None, output_tokens: int | None) -> Decimal:
    input_total = Decimal(input_tokens or 0) * INPUT_COST_PER_1M / Decimal(1_000_000)
    output_total = Decimal(output_tokens or 0) * OUTPUT_COST_PER_1M / Decimal(1_000_000)
    return input_total + output_total


def _load_attributes(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return {}
    return value or {}


def _walk_values(value: Any):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key), item
            yield from _walk_values(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_values(item)


def _extract_tokens(row: dict[str, Any]) -> tuple[int | None, int | None]:
    input_tokens = row.get("input_tokens") or row.get("prompt_tokens")
    output_tokens = row.get("output_tokens") or row.get("completion_tokens")

    attrs = _load_attributes(row.get("attributes"))
    for key, value in _walk_values(attrs):
        normalized = key.lower().replace(".", "_")
        if input_tokens is None and normalized.endswith(("input_tokens", "prompt_tokens")):
            input_tokens = value
        if output_tokens is None and normalized.endswith(
            ("output_tokens", "completion_tokens")
        ):
            output_tokens = value

    return _to_int(input_tokens), _to_int(output_tokens)


def _to_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _normalize_row(row: Any) -> dict[str, Any]:
    if isinstance(row, dict):
        return row
    if isinstance(row, str):
        parsed = json.loads(row)
        if isinstance(parsed, dict):
            return parsed
        return {"value": parsed}
    if hasattr(row, "model_dump"):
        return row.model_dump()
    if hasattr(row, "_asdict"):
        return row._asdict()
    return dict(row)


def _query_rows(client: LogfireQueryClient, sql: str) -> list[dict[str, Any]]:
    response = client.query_json_rows(sql=sql)
    rows = response.get("rows", response) if isinstance(response, dict) else response
    return [_normalize_row(row) for row in rows]


def find_recent_trivia_sessions(limit: int = 10) -> list[dict[str, Any]]:
    query = f"""
    SELECT trace_id, span_name, start_timestamp, attributes
    FROM records
    WHERE span_name = 'trivia_session' OR span_name = 'agent run'
    ORDER BY start_timestamp DESC
    LIMIT {int(limit)}
    """

    with _client() as client:
        try:
            rows = _query_rows(client, query)
        except Exception as exc:
            print(f"Primary query failed: {exc}")
            print("Trying a simpler recent-records query.")
            rows = _query_rows(
                client,
                f"""
                SELECT trace_id, span_name, start_timestamp, attributes
                FROM records
                ORDER BY start_timestamp DESC
                LIMIT {int(limit)}
                """,
            )

    for row in rows:
        input_tokens, output_tokens = _extract_tokens(row)
        row["input_tokens"] = input_tokens
        row["output_tokens"] = output_tokens
    return rows


def _client() -> LogfireQueryClient:
    read_token = os.getenv("LOGFIRE_READ_TOKEN")
    if not read_token:
        raise RuntimeError("LOGFIRE_READ_TOKEN is missing. Add it to .env first.")
    return LogfireQueryClient(read_token=read_token)


def _tokens_for_traces(trace_ids: list[str]) -> dict[str, tuple[int, int]]:
    if not trace_ids:
        return {}

    quoted_ids = ", ".join("'" + trace_id.replace("'", "''") + "'" for trace_id in trace_ids)
    query = f"""
    SELECT trace_id, span_name, start_timestamp, attributes
    FROM records
    WHERE trace_id IN ({quoted_ids})
    ORDER BY start_timestamp DESC
    LIMIT 500
    """
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    with _client() as client:
        try:
            rows = _query_rows(client, query)
        except Exception as exc:
            print(f"Trace detail query failed: {exc}")
            return {}

    for row in rows:
        input_tokens, output_tokens = _extract_tokens(row)
        totals[str(row.get("trace_id"))][0] += input_tokens or 0
        totals[str(row.get("trace_id"))][1] += output_tokens or 0

    return {
        trace_id: (token_totals[0], token_totals[1])
        for trace_id, token_totals in totals.items()
    }


def main() -> None:
    load_dotenv()
    rows = find_recent_trivia_sessions(limit=10)
    if not rows:
        print("No recent trivia_session or agent run records found.")
        return

    print("Recent candidate records:")
    for row in rows:
        print(
            "trace_id={trace_id} | span_name={span_name} | "
            "start_timestamp={start_timestamp} | input_tokens={input_tokens} | "
            "output_tokens={output_tokens}".format(**row)
        )

    trace_ids = sorted({str(row.get("trace_id")) for row in rows if row.get("trace_id")})
    totals = _tokens_for_traces(trace_ids)
    if not totals:
        print("\nNo token totals found on candidate traces.")
        return

    print("\nApproximate candidate trace costs:")
    for trace_id, (input_tokens, output_tokens) in totals.items():
        cost = estimate_cost(input_tokens, output_tokens)
        print(
            f"trace_id={trace_id} | input_tokens={input_tokens} | "
            f"output_tokens={output_tokens} | approx_cost=${cost:.6f}"
        )


if __name__ == "__main__":
    main()
