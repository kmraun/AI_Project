# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Optional open-source observability alternative to LangSmith (spec Section 7:
"Phoenix as an open-source observability alternative"). Arize Phoenix is a
heavier optional dependency (not in requirements.txt by default) — install it
with:

    pip install arize-phoenix openinference-instrumentation-langchain

Then call `start_phoenix()` once at app startup (e.g. from streamlit_app.py)
to launch a local Phoenix UI (default http://localhost:6006) and auto-trace
all LangChain/LangGraph calls made by this agent.

Known environment limitation (documented rather than silently hidden): on
Python 3.14, `pip install arize-phoenix` currently pulls a source-only
distribution of one of its transitive dependencies (`sqlean-py`, needed for
Phoenix's local SQLite trace store) that fails to compile on Windows because
of a missing header in that package's own sdist — this is an upstream
packaging gap (no Python 3.14 wheel published yet as of this writing), not
something fixable from this file. It installs and works normally on
Python 3.12/3.13. `start_phoenix()` below catches this (and any other
install/import failure) and no-ops rather than crashing the app.
"""

_session = None
_last_error: str | None = None


def start_phoenix():
    global _session, _last_error
    if _session is not None:
        return _session

    try:
        import phoenix as px
        from openinference.instrumentation.langchain import LangChainInstrumentor
    except ImportError:
        print(
            "Phoenix not installed — skipping local tracing UI. "
            "Run `pip install arize-phoenix openinference-instrumentation-langchain` to enable it."
        )
        return None
    except Exception as e:
        # Covers a broken/partial install (e.g. the sqlean-py Python 3.14
        # packaging gap described above) — fail soft, never take the app down.
        _last_error = str(e)
        print(f"Phoenix installed but failed to import/initialize ({e}) — skipping local tracing UI.")
        return None

    try:
        _session = px.launch_app()
        LangChainInstrumentor().instrument()
        print(f"Phoenix tracing UI running at {_session.url}")
        return _session
    except Exception as e:
        _last_error = str(e)
        print(f"Phoenix failed to launch ({e}) — skipping local tracing UI.")
        return None


def phoenix_status() -> str:
    if _session is not None:
        return f"Phoenix tracing ENABLED at {_session.url}"
    if _last_error:
        return f"Phoenix tracing unavailable ({_last_error})"
    return "Phoenix tracing not started (call start_phoenix() to enable; requires `pip install arize-phoenix`)"


if __name__ == "__main__":
    start_phoenix()
