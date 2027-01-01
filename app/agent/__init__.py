"""Shared helpers for the breeze agents.

Required by the brief: llm_call, load_json, save_json, append_row, log_status,
channel_dir, db_connect.
Small extras that keep the agents short: utc_now, find_route, parse_llm_json,
finish, run_standalone.
"""

import argparse
import json
import os
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone

from app import costs, env
from app.supervision import ClosingConnection
from app.untrusted import DATA_RULE

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCHEMAS_DIR = os.path.join(BASE_DIR, "app", "schemas")
INSTANCE_DIR = os.path.join(BASE_DIR, "app", "instance")
ROWS_PATH = os.path.join(SCHEMAS_DIR, "rows.json")
REPORTS_PATH = os.path.join(SCHEMAS_DIR, "reports.json")
DB_PATH = os.path.join(INSTANCE_DIR, "breeze.db")

# The orchestrator sets this before calling agents; standalone runs keep "standalone".
RUN_ID = "standalone"

CHANNEL_ID_PATTERN = re.compile(r"^breeze_\([a-z_]+\)$")

env.load()                         # .env, but never for a test (app/env.py)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path):
    """Return the parsed file, or {} if it does not exist."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    """Write JSON atomically (temp file + rename) so a crash never leaves half a file."""
    env.guard(path)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def append_row(row):
    """Append one row to app/schemas/rows.json. Agents call this; they never read the file."""
    rows = load_json(ROWS_PATH) or []
    rows.append(row)
    save_json(ROWS_PATH, rows)


def log_status(run_id, agent, status, error=None, channel=None):
    """Record one agent status in app/schemas/reports.json. Only agent000 calls this."""
    reports = load_json(REPORTS_PATH) or []
    entry = next((r for r in reports if r["run_id"] == run_id and r["channel"] == channel), None)
    if entry is None:
        entry = {"run_id": run_id, "timestamp": utc_now(), "channel": channel,
                 "agents": {}, "duration_sec": 0, "errors": []}
        reports.append(entry)
    entry["agents"][agent] = status
    if error:
        entry["errors"].append(f"{agent}: {error}")
    save_json(REPORTS_PATH, reports)


def channel_dir(channel_id):
    """Return app/instance/{channel_id}, creating it if needed. Rejects anything that is not breeze_(xxx)."""
    if not CHANNEL_ID_PATTERN.match(channel_id or ""):
        raise ValueError(f"invalid channel_id: {channel_id!r}")
    path = os.path.join(INSTANCE_DIR, channel_id)
    os.makedirs(path, exist_ok=True)
    return path


def db_connect():
    """Open app/instance/breeze.db and create the 4 flat tables if missing."""
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, factory=ClosingConnection)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT, channel TEXT, started_at TEXT, finished_at TEXT,
            duration_sec REAL, overall_status TEXT, topic TEXT, revisions INTEGER,
            PRIMARY KEY (run_id, channel));
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, channel TEXT,
            agent TEXT, status TEXT, duration_sec REAL, error TEXT, timestamp TEXT);
        CREATE TABLE IF NOT EXISTS rows (
            id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, channel TEXT,
            agent TEXT, stage TEXT, data TEXT, timestamp TEXT, status TEXT);
        CREATE TABLE IF NOT EXISTS channels (
            channel_id TEXT PRIMARY KEY, name TEXT, domain TEXT, schedule_cron TEXT,
            enabled INTEGER, last_run_id TEXT, last_run_at TEXT, overall_status TEXT,
            last_topic TEXT, last_video_url TEXT);
    """)
    return conn


def require_env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"missing environment variable {name}")
    return value


def current_env(name):
    """FRESH_KEYS (2026-11-30): the value in .env NOW, else the process environment. The site runs for days; it
    kept the YouTube tokens of its start, so a publication approved after a renewal went up with the old token
    and Google refused it. Credentials that can be renewed are read with this."""
    try:
        from dotenv import dotenv_values
        value = dotenv_values(os.path.join(BASE_DIR, ".env")).get(name) if env.may_read(os.path.join(BASE_DIR, ".env")) else None
    except (ImportError, OSError):
        value = None
    value = value or os.environ.get(name)
    if not value:
        raise RuntimeError(f"missing environment variable {name}")
    return value


# Reasoning models (deepseek, gemini) spend part of this budget thinking before they answer:
# agent004's storyboard prompt (22 component types, 6 scenes) can think for over 16000 tokens.
# 64000 is accepted by deepseek-flash (checked with a real call); a model with a lower output
# limit rejects the call with a 400 error, so lower this for it.
MAX_OUTPUT_TOKENS = 64000


THINK_LESS = "\n\nKeep your reasoning short: decide quickly, do not check every detail, and write the complete answer."


class EmptyAnswer(RuntimeError):
    """The model answered nothing: its whole budget went into thinking."""


def checked_answer(response, provider):
    """Text of an OpenAI-style answer.
    Cut off (finish_reason "length") with some text: a warning on stderr, and the partial text is
    returned; the agents validate their JSON, so a truncated answer fails there (agent004 then sends
    the errors back to the LLM and retries). Empty: raises EmptyAnswer, there is nothing to return (an empty
    answer looks like "no JSON" to the agents); llm_call asks deepseek once more."""
    choice = response.choices[0]
    content = choice.message.content or ""
    if not content.strip():
        raise EmptyAnswer(f"{provider} returned an empty answer (finish_reason={choice.finish_reason}): "
                           f"it may have spent all max_tokens={MAX_OUTPUT_TOKENS} thinking")
    if choice.finish_reason == "length":
        print(f"WARNING: {provider} answer cut off at max_tokens={MAX_OUTPUT_TOKENS} after {len(content)} chars: "
              "its JSON may be truncated (raise MAX_OUTPUT_TOKENS in app/agent/__init__.py if this repeats)",
              file=sys.stderr, flush=True)
    return content


def tracked(response, provider, model):
    """Record what a call used (app/costs.py) and give the response back. OpenAI-style usage
    (prompt_tokens, completion_tokens; deepseek's prompt_cache_hit_tokens) or Anthropic's
    (input_tokens, output_tokens, cache_read_input_tokens); a response without usage records zeros."""
    usage = getattr(response, "usage", None)
    if usage is not None and hasattr(usage, "prompt_tokens"):
        cached = getattr(usage, "prompt_cache_hit_tokens", None)
        if cached is None:
            details = getattr(usage, "prompt_tokens_details", None)
            cached = getattr(details, "cached_tokens", 0) if details is not None else 0
        costs.record_llm(provider, model, usage.prompt_tokens, usage.completion_tokens, cached or 0)
    elif usage is not None:
        cached = getattr(usage, "cache_read_input_tokens", 0) or 0
        costs.record_llm(provider, model, (usage.input_tokens or 0) + cached, usage.output_tokens, cached)
    else:
        costs.record_llm(provider, model, 0, 0)
    return response


HARD_CASE_REVISION = 2      # the second refusal of the review: the redo goes to settings "llm_hard_cases"


def chosen_model(agent, settings, difficult=False):
    """(provider, model) of an agent's calls: settings "llm_by_agent" ("neon:gemini-3-8-flash"), the stronger model of
    "llm_hard_cases" for an agent redone after a second refusal (or that says its case is `difficult`), else llm_provider / llm_model. Neon stops at
    "neon_ceiling_per_video" dollars for the channel's run: the rest of that video goes to the usual provider."""
    usual = settings.get("llm_provider"), settings.get("llm_model")
    wanted = (settings.get("llm_by_agent") or {}).get(agent or "")
    if not wanted:
        return usual
    hard = settings.get("llm_hard_cases") or {}
    try:
        asked = json.loads(os.environ.get("LBREEZE_QA_FEEDBACK") or "null") or {}
        revision = int(asked.get("tries") or asked.get("revision") or 0)      # tries: how often THIS scene was refused, not the whole video
    except (ValueError, TypeError, AttributeError):
        revision = 0
    if hard.get("model") and agent in (hard.get("agents") or []) and (difficult or revision >= hard.get("from_revision", HARD_CASE_REVISION)):
        wanted = hard["model"]
    provider, _, model = wanted.partition(":")
    if provider == "neon":
        spent, ceiling = costs.neon_spent(), settings.get("neon_ceiling_per_video", 2)
        if spent >= ceiling:
            print(f"WARNING: {agent}: {spent:.2f} $ of Neon credits used for this video (ceiling {ceiling} $): {usual[0]} goes on",
                  file=sys.stderr, flush=True)
            return usual
    return provider, model


def calling_agent():
    """"agent003" when llm_call is called from app/agent/agent003_*.py, else None (app/series.py: the usual model)."""
    frame = sys._getframe(2)
    while frame.f_back and frame.f_globals.get("__file__") == __file__:      # through ask_json: the agent is behind it (it all went to the usual model, 2026-12-23)
        frame = frame.f_back
    found = re.match(r"(agent\d{3})_", os.path.basename(frame.f_globals.get("__file__") or ""))
    return found.group(1) if found else None


def llm_call(prompt: str, model: str | None = None, difficult: bool = False) -> str:
    """Send one prompt to the calling agent's model (chosen_model). Raises RuntimeError on any failure; a failure of
    Neon (credit used up, model down, empty answer) is not one: the usual provider answers instead."""
    settings = load_json(os.path.join(SCHEMAS_DIR, "settings.json"))
    usual = settings.get("llm_provider"), model or settings.get("llm_model")
    provider, chosen = usual if model else chosen_model(calling_agent(), settings, difficult)
    try:
        return ask_provider(provider, chosen, prompt, settings)
    except RuntimeError as exc:
        if provider != "neon" or usual[0] == "neon":
            raise
        print(f"WARNING: {chosen} (Neon) did not answer, {usual[0]} does: {str(exc)[:300]}", file=sys.stderr, flush=True)
        return ask_provider(*usual, prompt, settings)


def mantle(timeout=600):
    """The OpenAI client of Amazon Bedrock's open models (its Mantle address)."""
    import openai
    region = os.environ.get("AWS_DEFAULT_REGION") or "eu-north-1"
    return openai.OpenAI(base_url=f"https://bedrock-mantle.{region}.api.aws/v1", api_key=require_env("AWS_BEDROCK_ACCESS_KEY_ID"), timeout=timeout, max_retries=3)


def oracle(timeout=300):
    """The OpenAI client of Oracle's Generative AI. A key works in its own region only (ORACLE_REGION); Gemini 2.5 answers there."""
    import openai
    region = os.environ.get("ORACLE_REGION") or "eu-paris-1"
    return openai.OpenAI(base_url=f"https://inference.generativeai.{region}.oci.oraclecloud.com/openai/v1", api_key=require_env("ORACLE_API_KEY"), timeout=timeout, max_retries=4)


ORACLE_WAITS = (20, 40, 60, 60, 60, 60, 90, 90)      # seconds; a new account is refused « throttled for tenant » after some minutes of work, and answers again soon after (3 trials of 4 lost on it, 2026-12-26)


def ask_oracle(timeout=300, **asked):
    """One answer of Oracle, waited for when it says « too many requests »: its client gives up after a few seconds."""
    import time

    import openai
    for pause in (*ORACLE_WAITS, None):
        try:
            return with_thinking(oracle(timeout).chat.completions.create(**asked))
        except openai.RateLimitError:
            if pause is None:
                raise
            print(f"--- oracle: too many requests, asked again in {pause} s", file=sys.stderr, flush=True)
            time.sleep(pause)


def with_thinking(response):
    """Oracle leaves Gemini's thinking out of completion_tokens (122 written, 1 437 used): the total says it."""
    usage = getattr(response, "usage", None)
    if usage is not None:                  # an answer that is all thinking has no completion_tokens at all: the trial « credit » crashed on the sum (2026-12-26)
        usage.prompt_tokens = usage.prompt_tokens or 0
        usage.completion_tokens = max(usage.completion_tokens or 0, (usage.total_tokens or 0) - usage.prompt_tokens)
    return response


def ask_provider(provider, model, prompt, settings) -> str:
    prompt = prompt + "\n" + DATA_RULE.strip()      # DATA_NOT_ORDERS: every prompt goes through here, a second asking too
    messages = [{"role": "user", "content": prompt}]
    try:
        if provider == "openai":
            require_env("OPENAI_API_KEY")
            import openai
            response = tracked(openai.OpenAI().chat.completions.create(model=model, messages=messages), provider, model)
            return response.choices[0].message.content
        if provider == "ollama":
            # Local model through Ollama's OpenAI-compatible API. No key needed: the client
            # requires one, Ollama ignores it.
            import openai
            client = openai.OpenAI(base_url=settings.get("ollama_base_url", "http://localhost:11434/v1"),
                                   api_key="ollama")
            response = tracked(client.chat.completions.create(model=settings.get("ollama_model"), messages=messages),
                               provider, settings.get("ollama_model"))
            return response.choices[0].message.content
        if provider == "deepseek":
            api_key = require_env("DEEPSEEK_API_KEY")
            import openai

            client = openai.OpenAI(
                api_key=api_key,
                base_url="https://api.deepseek.com",
            )
            ask = lambda asked: checked_answer(tracked(client.chat.completions.create(
                model=model,
                messages=asked,
                max_tokens=MAX_OUTPUT_TOKENS,
                temperature=0.3,
            ), provider, model), provider)
            try:
                return ask(messages)
            except EmptyAnswer as exc:              # asked once more, told to think less (the Riemann storyboard of 2026-12-15)
                print(f"WARNING: {exc}; asked once more", file=sys.stderr, flush=True)
                return ask([{"role": "user", "content": prompt + THINK_LESS}])
        if provider == "neon":                 # Neon's AI Gateway (prepaid credits): Gemini, GPT and Claude behind one address
            import openai
            client = openai.OpenAI(base_url=require_env("NEON_AI_GATEWAY_BASE_URL").rstrip("/") + "/v1",
                                   api_key=require_env("NEON_AI_GATEWAY_TOKEN"), timeout=300, max_retries=1)
            response = tracked(client.chat.completions.create(model=model, messages=messages, max_tokens=32000), provider, model)
            message = response.choices[0].message
            if isinstance(message.content, list):          # Claude answers in blocks
                message.content = "".join(b.get("text", "") for b in message.content if b.get("type") == "text")
            return checked_answer(response, provider)
        if provider == "mantle":               # Amazon Bedrock's open models (AWS credits): what the trials run on (app/trial.py)
            response = tracked(mantle().chat.completions.create(model=model, messages=messages, max_tokens=32000, temperature=0.3), provider, model)
            return checked_answer(response, provider)
        if provider == "oracle":               # Oracle's credits: the trials only (app/trial.py --writer oracle)
            ask = lambda asked: checked_answer(tracked(ask_oracle(model=model, messages=asked, max_tokens=32000, temperature=0.3), provider, model), provider)
            try:
                return ask(messages)
            except EmptyAnswer as exc:
                print(f"WARNING: {exc}; asked once more", file=sys.stderr, flush=True)
                return ask([{"role": "user", "content": prompt + THINK_LESS}])
        if provider == "anthropic":
            require_env("ANTHROPIC_API_KEY")
            import anthropic
            client = anthropic.Anthropic()
            model = model.removeprefix("anthropic.")  # Bedrock-style id -> Claude API id
        if provider == "gemini":
            require_env("GEMINI_API_KEY")
            import openai
            client = openai.OpenAI(
                api_key=require_env("GEMINI_API_KEY"),
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            )
            response = tracked(client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=MAX_OUTPUT_TOKENS,
                temperature=0.3,
            ), provider, model)
            return checked_answer(response, provider)
        if provider == "openrouter":
            api_key = require_env("OPENROUTER_API_KEY")
            import openai

            client = openai.OpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1",
            )
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=4000,
                temperature=0.3,
                extra_headers={
                    "HTTP-Referer": "http://localhost",
                    "X-OpenRouter-Title": "Breeze Pipeline",
                },
            )
            tracked(response, provider, model)
            return response.choices[0].message.content
        elif provider == "bedrock":
            require_env("AWS_ACCESS_KEY_ID")
            require_env("AWS_SECRET_ACCESS_KEY")
            region = require_env("AWS_DEFAULT_REGION")
            import anthropic
            client = anthropic.AnthropicBedrock(aws_region=region)
        if provider in ("anthropic", "bedrock"):
            response = tracked(client.messages.create(model=model, max_tokens=16000, messages=messages), provider, model)
            return "".join(block.text for block in response.content if block.type == "text")
        raise RuntimeError(f"unknown llm_provider: {provider!r}")
    except RuntimeError:
        raise
    except Exception as exc:  # import errors, network errors, API errors...
        raise RuntimeError(f"{provider} call failed: {exc}") from exc


def parse_llm_json(text):
    """Parse JSON from an LLM answer, tolerating ```json fences around it."""
    match = re.search(r"\{.*\}|\[.*\]", text, re.DOTALL)
    if not match:
        raise ValueError("no JSON object in LLM answer")
    try:
        return json.loads(match.group(0), strict=False)      # a line break left as it is inside a text
    except ValueError:
        return json.loads(mended(match.group(0)), strict=False)


def mended(text, depth=0):
    """An answer whose only faults are a comma left out between two values, one too many before a closing bracket, or a quotation mark not escaped inside a text: said twice in a row by
    the writer, they stopped a real video (2026-12-27). Anything else is left as it is, and refused."""
    for _ in range(60):
        try:
            json.loads(text, strict=False)
            return text
        except json.JSONDecodeError as exc:
            at = exc.pos
            before = text[:at].rstrip()
            if exc.msg.startswith("Expecting ',' delimiter") and text[at:at + 1] in ("}", "]") and depth < 9:      # an object closed by « ] », or not closed (the scene that stopped a real video, incident 19)
                right = "}" if text[at] == "]" else "]"
                for tried in (before + right + text[at:], before + right + text[at + 1:]):
                    tried = mended(tried, depth + 1)
                    try:
                        json.loads(tried, strict=False)
                        return tried
                    except json.JSONDecodeError:
                        pass
                return text
            if exc.msg.startswith("Expecting ',' delimiter") and at < len(text):
                if text[at] in '"{[' and before[-1:] in '"}]' and (text[at] != '"' or "\n" in text[len(before):at] or before[-1:] != '"'):
                    text = before + "," + text[len(before):]
                elif before.endswith('"') and text[at] not in "}]":
                    text = before[:-1] + '\\"' + text[len(before):]
                else:
                    return text
            elif exc.msg.startswith("Expecting property name") and before.endswith('",') and text[at:at + 1] not in ('"', "}", ""):
                text = before[:-2] + '\\",' + text[len(before):]      # « dite "c", tient »
            elif text[at:at + 1] in ("}", "]") and before.endswith(","):
                text = before[:-1] + text[at:]
            elif before.endswith(",") is False and text[at:at + 1] == "," and text[at + 1:].lstrip()[:1] in ("}", "]"):
                text = text[:at] + text[at + 1:]
            else:
                return text
    return text


def keep_bad(text, exc):
    """What an answer that cannot be read said, kept to find why: only its error was left."""
    folder = os.path.join(INSTANCE_DIR, "bad_answers")
    try:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, utc_now().replace(":", "-") + ".txt"), "w", encoding="utf-8") as f:
            f.write(f"{exc}\n\n{text}")
    except OSError:
        pass


def ask_json(call, prompt, **how):
    """call(prompt)'s JSON, asked once more when it is badly formed: one missing comma stopped a whole run (2026-12-23)."""
    text = call(prompt, **how)
    try:
        return parse_llm_json(text)
    except ValueError as exc:
        print(f"--- badly formed answer ({str(exc)[:120]}): asked once more", file=sys.stderr, flush=True)
        keep_bad(text, exc)
        text = call(f"{prompt}\n\nYour previous answer was not valid JSON ({str(exc)[:120]}). Answer again, whole, with valid JSON only: inside a text, « » for quotation marks, never \".", **how)
    try:
        return parse_llm_json(text)
    except ValueError as exc:                          # written well, badly closed: only its form is asked for
        keep_bad(text, exc)
        print(f"--- badly formed again ({str(exc)[:120]}): its form alone is repaired", file=sys.stderr, flush=True)
        return parse_llm_json(call(f"This text should be valid JSON and is not ({str(exc)[:120]}). Give it back whole, the same words, only its form repaired, valid JSON only:\n{text}", **how))


def find_route(routes, channel_id):
    """Return the routes.json entry for channel_id, or None."""
    return next((r for r in routes if r.get("channel_id") == channel_id), None)


def skill_active(skill_id, db_path=None):
    """Whether the user has made this skill active on the Supervision page (breeze.db, read only). A new
    capability works only once approved there (the user's rule: a skill stays "proposed" until then)."""
    import sqlite3
    try:
        with closing(sqlite3.connect(f"file:{db_path or DB_PATH}?mode=ro", uri=True)) as conn:
            return conn.execute("SELECT 1 FROM skills WHERE skill_id=? AND status='active'", (skill_id,)).fetchone() is not None
    except sqlite3.Error:
        return False


def finish(channel_id, agent, stage, status, output_path, data=None, error=None):
    """Append this agent's row to rows.json and build the contract return dict."""
    data = dict(data or {})
    if error:
        data["error"] = error
    spent = costs.settle(channel_id, agent)      # what this agent's LLM calls and voice-overs cost
    if spent:
        data["cost"] = spent
    append_row({"run_id": RUN_ID, "channel": channel_id, "agent": agent, "stage": stage,
                "data": data, "timestamp": utc_now(), "status": status})
    return {"status": status, "output_path": output_path, "error": error}


def run_standalone(run_fn):
    """CLI shared by every agent: python agentNNN.py --channel "breeze_(math)" [--run-id X].
    --run-id sets LBREEZE_RUN_ID, the run the agent's files are recorded under (app/provenance.py);
    without it, the agent continues the run in the channel's manifest.json."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", default="global", help='e.g. "breeze_(math)" (quote it in the shell)')
    parser.add_argument("--run-id", help="provenance run id (default: $LBREEZE_RUN_ID, else the channel's current run)")
    args = parser.parse_args()
    if args.run_id:
        os.environ["LBREEZE_RUN_ID"] = args.run_id     # app.provenance.RUN_ID_ENV
    settings = load_json(os.path.join(SCHEMAS_DIR, "settings.json"))
    routes = load_json(os.path.join(SCHEMAS_DIR, "routes.json")) or []
    costs.working_on(args.channel)
    try:
        result = run_fn(args.channel, settings, routes)
    except ValueError as exc:  # e.g. a mistyped channel_id
        raise SystemExit(f"error: {exc}")
    print(json.dumps(result, indent=2, ensure_ascii=False))
