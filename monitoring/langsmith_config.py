# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Opt-in LangSmith tracing (spec Section 7 "Monitoring: LangSmith for traces,
latency, token usage, and debugging"). LangSmith is configured purely via
environment variables that LangChain reads automatically — this module just
validates them and reports whether tracing is active, so app startup can log
a clear status instead of silently no-op'ing.

To enable: set in .env
    LANGCHAIN_TRACING_V2=true
    LANGCHAIN_API_KEY=ls__...
    LANGCHAIN_PROJECT=credit-card-rewards-agent   (optional, defaults to "default")
"""

import os

from dotenv import load_dotenv

load_dotenv()


def is_langsmith_enabled() -> bool:
    return os.environ.get("LANGCHAIN_TRACING_V2", "").lower() == "true" and bool(
        os.environ.get("LANGCHAIN_API_KEY")
    )


def langsmith_status() -> str:
    if is_langsmith_enabled():
        project = os.environ.get("LANGCHAIN_PROJECT", "default")
        return f"LangSmith tracing ENABLED (project: {project})"
    return "LangSmith tracing disabled (set LANGCHAIN_TRACING_V2=true and LANGCHAIN_API_KEY in .env to enable)"


if __name__ == "__main__":
    print(langsmith_status())
