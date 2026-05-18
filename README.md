# Homework 5: Monitoring

This repository contains a small trivia quiz agent for AI Engineering Buildcamp Homework 5. It uses PydanticAI as the agent framework, OpenAI `gpt-4o-mini` as the model, Logfire for monitoring, and the Open Trivia Database API for live trivia categories and questions.

The homework answers should be computed from the script outputs and Logfire traces. Do not hard-code the answers in the repo.

## Setup

1. Install dependencies with uv:

   ```bash
   uv sync
   ```

2. Create a local `.env` file:

   ```bash
   cp .env.example .env
   ```

3. Fill in the environment variables:

   ```bash
   OPENAI_API_KEY=
   LOGFIRE_TOKEN=
   LOGFIRE_READ_TOKEN=
   ```

`OPENAI_API_KEY` is used by PydanticAI for the OpenAI model. `LOGFIRE_TOKEN` sends traces to Logfire. `LOGFIRE_READ_TOKEN` lets `analyze_traces.py` query recent Logfire records for trace IDs and token cost estimates.

## Commands

Print Open Trivia DB categories directly from the tools file:

```bash
uv run python trivia_tools.py
```

Print categories through the agent CLI and count how many were returned:

```bash
uv run python trivia_agent.py categories
```

Run one non-interactive prompt and print message history/tool calls:

```bash
uv run python trivia_agent.py once
```

Run a 5-question interactive Science & Nature session without a grouped span:

```bash
uv run python trivia_agent.py session
```

Run the same 5-question session inside `logfire.span("trivia_session")`:

```bash
uv run python trivia_agent.py grouped
```

Run the grouped session, ask for feedback, and log a `user_feedback` event:

```bash
uv run python trivia_agent.py feedback
```

Query recent Logfire traces and estimate cost ranges:

```bash
uv run python analyze_traces.py
```

## Submission Notes

Use `once` to inspect the agent output, message history, and tool calls for Q1. Use `session` and `grouped` to compare regular agent traces with a grouped `trivia_session` trace for Q3 and Q4. Use `analyze_traces.py` and the Logfire UI to compute the trace ID for Q5 and the approximate cost range for Q6.
