"""Minimal Discord bot adapter for jarvis-core intake pipeline.

Scope (this step):
- Accept text commands: /task <내용>, /status <task-id>, /report
- Reuse existing intake pipeline:
  intake_parser -> task_draft_builder -> task_file_writer
- Read existing task markdown for status lookup

Out of scope:
- GitHub execution/report automation/DB/web UI
"""

from __future__ import annotations

import argparse
import asyncio
import functools
from datetime import UTC, datetime
import hashlib
import json
import unicodedata
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

try:
    import discord
except ModuleNotFoundError:
    discord = None  # type: ignore[assignment]


THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent.parent
CODEBASE_ROOT = THIS_DIR.parent.parent
INTAKE_DIR = REPO_ROOT / "orchestrator" / "discord-intake"
if str(INTAKE_DIR) not in sys.path:
    sys.path.insert(0, str(INTAKE_DIR))

NL_INTENT_DIR = REPO_ROOT / "orchestrator" / "discord-nl-intent"
if str(NL_INTENT_DIR) not in sys.path:
    sys.path.insert(0, str(NL_INTENT_DIR))

# task-0052. The directory name has a hyphen, so it can never be a Python package -
# absolute imports off sys.path, the same convention the two directories above use.
AUDIT_CHAIN_DIR = REPO_ROOT / "orchestrator" / "audit-chain"
if str(AUDIT_CHAIN_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_CHAIN_DIR))

from intake_parser import parse_intake
from task_draft_builder import build_task_draft
from task_file_writer import (
    TASK_ALLOWED_STATUSES,
    TASK_GOAL_FIELDS,
    TASK_STATUS_TRANSITIONS,
    _transition_metadata as _canonical_task_metadata,
    preview_task_file_write,
    record_task_execution_result,
    transition_task_file_status,
    write_task_file,
)
from intent_router import resolve_intent, resolve_llm_fallback
from audit_entry import AuditChainError
from audit_store import (
    record_execution_result,
    record_owner_approval,
    resolve_audit_chain_paths,
)
from audit_verifier import verify_audit_chain

# task-0142 (Jarvis v0.2). The Claude Worker pipeline lives beside the other
# orchestrator modules and is imported the same way.
WORKER_DIR = REPO_ROOT / "orchestrator" / "worker"
if str(WORKER_DIR) not in sys.path:
    sys.path.insert(0, str(WORKER_DIR))
import claude_worker  # noqa: E402
import claude_lead  # noqa: E402
import goal_plan  # noqa: E402  (task-0229: approve reads a plan file back through its parser)
import goal_budget  # noqa: E402  (task-0243: the goal budget ledger, outside the repository)
import policy_gate  # noqa: E402
import threading  # noqa: E402

# task-0248: Core daemon S1, the read-only event stream (SOP section 10.1, "S1 이벤트 리스너"). The
# directory has a hyphen, so it is imported off sys.path like the ones above. A module that cannot load
# leaves the bot without the stream, never without the bot.
CORE_DAEMON_DIR = REPO_ROOT / "orchestrator" / "core-daemon"
if str(CORE_DAEMON_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DAEMON_DIR))
try:
    import event_stream  # noqa: E402
except Exception as _event_stream_error:  # noqa: BLE001 - the stream is optional, the bot is not
    print(f"[events] event stream unavailable ({type(_event_stream_error).__name__})")
    event_stream = None

TASK_ID_PATTERN = re.compile(r"^task-\d{4}-[a-z0-9]+(?:-[a-z0-9]+)*$")
TASK_META_LINE_PATTERN = re.compile(r"^- ([a-z_]+): `(.*)`$")
TASK_STATUS_REQUIRED_FIELDS = ("id", "title", "status", "updated_at", "summary")
TASK_EXECUTION_REVIEW_FIELDS = (
    # task-0053: only fields the canonical schema in task_file_writer already knows.
    # error / mode / reason / message / execution_status used to live here too, but
    # each was a duplicate, a constant or derivable from these, and none of them is
    # part of the canonical vocabulary. They are now derived when the file is read
    # (see _derive_execution_metadata) so /status and /review-task output is
    # unchanged while the file itself stays inside the schema.
    "execution_candidate",
    "execution_request",
    "execution_result",
    "executed",
    "success",
    "dry_run",
    "execution_updated_at",
    "execution_summary",
)
TASK_EXECUTION_STATUS_FIELDS = TASK_EXECUTION_REVIEW_FIELDS
# Values _derive_execution_metadata() reconstructs on read. They are not stored in
# the task file and are not canonical fields; they exist so /status keeps printing
# exactly what it printed before task-0053 removed them from disk.
TASK_EXECUTION_DERIVED_FIELDS = ("error", "mode", "reason", "message", "execution_status")
# task-0174: every official status, ON_HOLD right after BLOCKED. A status missing here was
# counted in total but in no line, so the self-check compares this to TASK_ALLOWED_STATUSES.
# task-0180: CLOSED (closed by the Owner without the completion conditions) goes last.
REPORT_STATUS_ORDER = ("TODO", "DOING", "BLOCKED", "ON_HOLD", "DONE", "FAILED", "NEEDS_APPROVAL", "CLOSED")
ALLOWED_STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "TODO": ("DOING",),
    # DOING -> FAILED was missing here while the code performed it all along:
    # _apply_execution_result() moves a task to FAILED whenever the execution
    # returns unsuccessfully. task-0053 worked around the gap by keying
    # DURABLE_STATUS_TRANSITIONS off task_file_writer's table instead of this one;
    # that indirection stays, and this entry makes the two agree rather than
    # merely overlap.
    # task-0220: NEEDS_APPROVAL is where a Worker run waits for the Owner's final approval.
    "DOING": ("DONE", "FAILED", "NEEDS_APPROVAL"),
    "FAILED": ("TODO",),
    "NEEDS_APPROVAL": ("DOING", "FAILED"),
}
CONTRACT_APPROVE_STATES = frozenset({"NEEDS_APPROVAL", "DOING", "FAILED"})
CONTRACT_APPROVE_TRANSITIONS = frozenset(
    {
        ("NEEDS_APPROVAL", "DOING"),
        ("NEEDS_APPROVAL", "FAILED"),
    }
)
PLAN_ALWAYS_FILES = ("docs/codex-workflow.md",)
REVIEW_ALWAYS_FILES = ("docs/codex-workflow.md",)
PLAN_KEYWORD_FILE_MAP: dict[str, tuple[str, ...]] = {
    "approve": ("docs/approve-file-writer-contract.md", "adapters/discord/bot_minimal.py"),
    "task": ("docs/command-to-task.md", "adapters/discord/bot_minimal.py"),
    "status": ("docs/status-report-contract.md", "docs/status-report-flow.md", "adapters/discord/bot_minimal.py"),
    "report": ("docs/status-report-contract.md", "docs/status-report-flow.md", "adapters/discord/bot_minimal.py"),
    "intake": ("docs/discord-command-intake.md", "orchestrator/discord-intake/intake_parser.py"),
    "parser": ("orchestrator/discord-intake/intake_parser.py", "docs/discord-command-intake.md"),
}
REVIEW_KEYWORD_FILE_MAP: dict[str, tuple[str, ...]] = {
    "approve": ("docs/approve-file-writer-contract.md", "adapters/discord/bot_minimal.py"),
    "status": ("docs/status-report-contract.md", "docs/status-report-flow.md", "adapters/discord/bot_minimal.py"),
    "report": ("docs/status-report-contract.md", "docs/status-report-flow.md", "adapters/discord/bot_minimal.py"),
    "task": ("docs/command-to-task.md", "adapters/discord/bot_minimal.py"),
    "intake": ("docs/discord-command-intake.md", "orchestrator/discord-intake/intake_parser.py"),
    "parser": ("orchestrator/discord-intake/intake_parser.py", "docs/discord-command-intake.md"),
}
PLAN_DIRECTIONAL_KEYWORDS = ("architecture", "workflow", "north-star", "long-term", "execution")
EXECUTION_SCRIPT_WHITELIST: dict[tuple[str, str], tuple[str, ...]] = {
    (
        "plan_script_execution",
        "discord_intake_smoke_tests",
    ): ("python", "orchestrator/discord-intake/run_smoke_tests.py"),
}
EXECUTION_TIMEOUT_SECONDS = 10
EXECUTION_OUTPUT_MAX_CHARS = 220

# Commands that change task state or reach _run_execution_flow() (which spawns
# a whitelisted subprocess). Only an Owner may run these. Read-only commands
# (/status, /report, /help, /plan, /review-task, /retro) stay open to everyone
# and are deliberately absent from this set. /run and /retry are retired
# (task-0179) and change nothing; they stay here so the permission check is unchanged.
PRIVILEGED_COMMANDS = frozenset({"/approve", "/run", "/retry", "/task", "/work", "/go", "/goal"})
# task-0142: one Claude Worker run at a time.
_WORKER_LOCK = threading.Lock()
# Name of the env var holding the Owner allowlist. The NAME is safe to log;
# the VALUE never is (see _load_owner_ids).
OWNER_IDS_ENV = "JARVIS_OWNER_DISCORD_USER_IDS"

# Outbound-only Buzz notification publisher (P2-5). Deliberately a separate
# constant from EXECUTION_SCRIPT_WHITELIST: publishing a notification is not
# task execution and must never become reachable from the execution flow.
NOTIFICATION_PUBLISHER_COMMAND = ("node", "orchestrator/buzz-bridge/publish_notification.js")
# A cold publish is connect + NIP-42 auth + channel lookup + publish, each
# with its own 10s relay timeout, plus channel creation on first use.
NOTIFICATION_PUBLISH_TIMEOUT_SECONDS = 60


# ---------------------------------------------------------------------------
# Common / shared helpers
# ---------------------------------------------------------------------------
def _load_env_file(env_path: Path) -> None:
    """Very small .env loader to avoid extra dependencies."""
    if not env_path.exists() or not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _error_payload(reason: str) -> dict[str, Any]:
    return {"result_type": "error", "reason": reason}


# ---------------------------------------------------------------------------
# Owner authorization (P2-4)
#
# The approval boundary lives in exactly one place: the single gate in
# on_message() just before _run_command(). The approval pipeline itself
# (_run_approve_parse and everything under it) is deliberately left unchanged
# and unaware of identity -- adding a second gate inside it would create two
# boundaries that can drift apart.
# ---------------------------------------------------------------------------
def _load_owner_ids() -> frozenset[str]:
    """Parse the Owner allowlist from the environment. Never logs its value.

    Missing, empty, or fully malformed configuration yields an EMPTY set, and
    every caller treats an empty set as "deny every privileged command" -- an
    unset variable must never read as "allow everyone".
    """

    raw = os.getenv(OWNER_IDS_ENV, "")
    # Discord user IDs are numeric snowflakes. A non-numeric entry is a typo,
    # not an identity: dropping it here means a malformed allowlist fails
    # closed at startup instead of silently matching nobody at runtime.
    return frozenset(part.strip() for part in raw.split(",") if part.strip().isdigit())


def _command_name(command_text: str) -> str:
    parts = command_text.strip().split()
    return parts[0] if parts else ""


def _is_privileged_command(command_text: str) -> bool:
    name = _command_name(command_text)
    if name in PRIVILEGED_COMMANDS:
        return True
    # _run_command() routes with str.startswith(), so a first token that merely
    # STARTS WITH a privileged name (e.g. "/approvex") still reaches that
    # handler. Classify those as privileged too rather than relying on each
    # handler's own exact-name recheck to catch them.
    return any(name.startswith(privileged) for privileged in PRIVILEGED_COMMANDS)


def _authorize_command(command_text: str, author_id: str) -> tuple[bool, str | None]:
    """Decide whether `author_id` may run `command_text`.

    Returns (True, None) to allow, (False, "unauthorized") to deny. Any
    unexpected error denies -- there is no path through this function that
    falls back to allow. The denial reason is deliberately generic: it never
    reveals who the Owner is, or whether an allowlist is configured at all.
    """

    try:
        if not _is_privileged_command(command_text):
            return True, None
        owner_ids = _load_owner_ids()
        if not owner_ids:
            return False, "unauthorized"
        if not isinstance(author_id, str):
            # Exact string identity only. An int id (discord.py's native type)
            # must be converted by the caller, never coerced here, so that
            # 123 can never be mistaken for "123".
            return False, "unauthorized"
        if author_id not in owner_ids:
            return False, "unauthorized"
        return True, None
    except Exception:  # noqa: BLE001 - fail closed on any unexpected error
        return False, "unauthorized"


# ---------------------------------------------------------------------------
# Buzz task-status notification (P2-5, outbound only)
#
# Jarvis owns the approval decision; Buzz is a notification surface and
# nothing else. Everything below runs AFTER the approval is already
# committed to disk and already reported to the Owner, so it can only ever
# report a fact - it can never influence, delay, or reverse one. A failure
# here is a failed notification, never a failed approval.
# ---------------------------------------------------------------------------
def _notification_payload_for_result(result: dict[str, Any]) -> dict[str, Any] | None:
    """Return the payload to publish, or None when nothing may be published.

    Only a CONFIRMED approve/reject qualifies: the one result shape that
    means a task file was actually transitioned. Usage errors, holds,
    applied=False, and every non-approve command return None.
    """

    if not isinstance(result, dict):
        return None
    if result.get("result_type") != "approve_file_write_result":
        return None
    if result.get("applied") is not True:
        return None

    applied_transition = result.get("applied_transition")
    if not isinstance(applied_transition, dict):
        return None
    transition_from = applied_transition.get("from")
    transition_to = applied_transition.get("to")
    task_id = result.get("task_id")
    if not isinstance(task_id, str) or not task_id:
        return None
    if not isinstance(transition_from, str) or not isinstance(transition_to, str):
        return None
    if not transition_from or not transition_to:
        return None

    # Status transition FACT only. The decision verb (approve/reject) stays
    # on the Jarvis side of the boundary; Buzz is told what changed, never
    # what it means or what to do about it.
    return {
        "task_id": task_id,
        "from": transition_from,
        "to": transition_to,
        "execution_status_transition_applied": bool(result.get("execution_status_transition_applied")),
        "ts": _utc_now_minutes(),
    }


def _utc_now_minutes() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _run_notification_publisher(payload: dict[str, Any]) -> dict[str, Any]:
    """Run the outbound publisher. Returns a structured outcome, never raises.

    Mirrors the repo's existing python->node subprocess pattern: fixed
    argument list (no shell), explicit utf-8, bounded timeout, check=False,
    and every exception mapped to a structured result. This is deliberately
    NOT routed through EXECUTION_SCRIPT_WHITELIST - notification is not task
    execution, and must not become reachable from the execution flow.
    """

    try:
        completed = subprocess.run(
            list(NOTIFICATION_PUBLISHER_COMMAND),
            cwd=str(CODEBASE_ROOT),
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=NOTIFICATION_PUBLISH_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "reason": "notification_publish_timeout"}
    except OSError:
        return {"ok": False, "reason": "notification_publisher_start_failed"}

    if completed.returncode != 0:
        detail = _summarize_execution_output(completed.stdout or "", completed.stderr or "")
        return {"ok": False, "reason": f"notification_publish_failed:exit_code:{completed.returncode}", "detail": detail}
    return {"ok": True, "reason": "", "detail": _summarize_execution_output(completed.stdout or "", "")}


def _publish_approval_notification(result: dict[str, Any]) -> dict[str, Any] | None:
    """Best-effort publish. Returns None when nothing was eligible.

    Never mutates `result`, never raises, and its return value is never fed
    back into the approval result. The caller may use it only to tell the
    Owner that the NOTIFICATION failed - never that the approval did.
    """

    try:
        payload = _notification_payload_for_result(result)
        if payload is None:
            return None
        return _run_notification_publisher(payload)
    except Exception as exc:  # noqa: BLE001 - a notification must never escalate
        return {"ok": False, "reason": "notification_unexpected_error", "detail": type(exc).__name__}


# ---------------------------------------------------------------------------
# Audit hash chain (task-0052)
#
# Read this next to _publish_approval_notification() above: the two look alike and
# are opposites. A notification is best-effort and its failure must never look like
# a failed approval (P2-2/P2-5). An audit append is the reverse - task-0044 section
# 6.1 forbids fire-and-forget, so its failure DOES fail the approval.
#
# Ordering is decision 1 (ii-b): the transition is applied first, the append second,
# and a failed append is NOT rolled back. The approval then answers as a failure
# with the task left in DOING and no record - a visible, stuck state that cannot be
# retried (status_mismatch blocks it), which is what prevents a double execution.
#
# This adds no second identity boundary. The approval pipeline stays unaware of who
# the caller is, exactly as the P2-4 note above requires, and the payload schema
# rejects owner identity outright (FORBIDDEN_PAYLOAD_KEYS).
# ---------------------------------------------------------------------------
AUDIT_APPEND_FAILED = "audit_append_failed"
# task-0066. One stable code for anything that stops us from reading the chain at
# all, so the user-facing surface never has to show a path or an OS error.
AUDIT_CHAIN_UNAVAILABLE = "audit_chain_unavailable"
# Byte literals the self-check uses to build a torn write and a tampered
# entry, kept here so the test body carries no escape sequences.
_SELF_CHECK_EOL_BYTES = bytes([13, 10])
_SELF_CHECK_DECISION_APPROVE = b'"decision":"approve"'
_SELF_CHECK_DECISION_REJECT = b'"decision":"reject"'


def _audit_chain_state() -> dict[str, Any]:
    """Read the chain's current state. Creates nothing, changes nothing.

    Read-only by construction: resolve_audit_chain_paths() only resolves and
    validates a location, and verify_audit_chain() only reads. Neither creates the
    audit directory - that stays the append path's job. A bot that has never
    approved anything must leave no audit trace behind it, because manufacturing
    history is exactly what task-0044 section 9 forbids.

    The shape mirrors verify_audit_chain's own contract so there is one vocabulary,
    not two: {valid, length, head_hash} when the chain reads cleanly, {valid,
    reason} when it does not. Only the stable code travels; first_bad_seq, paths
    and OS errors go to stderr for local diagnosis (task-0044 decision 5).
    """

    try:
        paths = resolve_audit_chain_paths()
    except AuditChainError as exc:
        print(f"[audit] chain location unavailable: {exc.code} detail={exc.detail}", file=sys.stderr)
        return {"valid": False, "reason": exc.code}
    except Exception as exc:  # noqa: BLE001 - reading the chain must never crash the bot
        print(f"[audit] chain location unavailable: unexpected {type(exc).__name__}", file=sys.stderr)
        return {"valid": False, "reason": AUDIT_CHAIN_UNAVAILABLE}

    try:
        result = verify_audit_chain(paths.chain_file)
    except Exception as exc:  # noqa: BLE001 - same
        print(f"[audit] chain read failed: unexpected {type(exc).__name__}", file=sys.stderr)
        return {"valid": False, "reason": AUDIT_CHAIN_UNAVAILABLE}

    if not result.get("valid"):
        print(
            f"[audit] chain verification failed: {result.get('reason')} "
            f"first_bad_seq={result.get('first_bad_seq')} detail={result.get('detail')}",
            file=sys.stderr,
        )
        return {"valid": False, "reason": str(result.get("reason") or AUDIT_CHAIN_UNAVAILABLE)}

    # length 0 covers three different situations - never written, written then
    # emptied, written then deleted - and verify_audit_chain cannot tell them
    # apart (task-0065). Report the number as it is rather than calling it "first
    # boot", which would assert something this function cannot know.
    return {
        "valid": True,
        "length": int(result.get("length") or 0),
        "head_hash": result.get("head_hash"),
    }


def _report_audit_chain_at_startup() -> dict[str, Any]:
    """Owner decision (task-0066): warn, never refuse to start.

    Audit corruption must not hold the bot hostage - task-0044 decision 6 settled
    that shape when it refused a fail-closed retention cap, and refusing to boot is
    a stronger hostage than that. The read-only commands P2-4 deliberately left
    open to everyone would die with it, and they are the ones an Owner needs while
    diagnosing. The approval path protects itself independently: append still fails
    closed on a corrupt chain, so a damaged chain can never let an unaudited
    approval through quietly.
    """

    state = _audit_chain_state()
    if state.get("valid"):
        length = state.get("length", 0)
        if length:
            print(f"[audit] chain ok: length={length}")
        else:
            print("[audit] chain ok: empty (no audit entries recorded yet)")
    else:
        print(
            f"[audit] WARNING: chain verification failed ({state.get('reason')}). "
            "The bot will start and read-only commands keep working; approvals "
            "still fail closed. Check /status for the current chain state."
        )
    return state


def _record_audit_event(record_fn: Any, **fields: Any) -> str | None:
    """Append one audit entry. Returns None on success, a stable code on failure.

    Decision 7: only the stable code leaves this function. The detail - paths,
    hashes, OS errors - goes to stderr for local diagnosis and never into a reply.
    """

    try:
        record_fn(**fields)
        return None
    except AuditChainError as exc:
        print(f"[audit] append failed: {exc.code} detail={exc.detail}", file=sys.stderr)
        return exc.code
    except Exception as exc:  # noqa: BLE001 - an audit failure must never crash the bot
        print(f"[audit] append failed: unexpected {type(exc).__name__}", file=sys.stderr)
        return AUDIT_APPEND_FAILED


def _audit_owner_approval(
    *,
    command: str,
    decision: str,
    transition_from: str,
    transition_to: str,
    applied: bool,
    reason: str,
) -> str | None:
    """Record one /approve decision, applied or refused (decision 3)."""

    return _record_audit_event(
        record_owner_approval,
        task_id=_audit_task_id(command),
        command=command,
        decision=decision,
        transition_from=transition_from,
        transition_to=transition_to,
        applied=applied,
        reason=reason,
    )


def _audit_task_id(command: str) -> str:
    parts = command.strip().split()
    return parts[1].strip().lower() if len(parts) > 1 else ""


def _audit_execution_result(
    *,
    task_id: str,
    source: str,
    execution_result: dict[str, Any] | None,
    applied: bool,
    reason: str,
) -> str | None:
    """Record one execution outcome (decision 4).

    result_kind stays on the existing {success, failure} values and the finer
    distinction rides the existing reason vocabulary - "policy refused it" already
    arrives as execution_not_executed. No new vocabulary is invented here.
    """

    executed = bool((execution_result or {}).get("executed", False))
    succeeded = bool((execution_result or {}).get("success", False))
    return _record_audit_event(
        record_execution_result,
        task_id=task_id,
        source=source,
        execution_status_transition_applied=applied,
        # Strip any value the reason carries: task-0044 decision 5 keeps codes free
        # of values, and the payload is a record, not a diagnostic channel.
        execution_status_transition_reason=str(reason or "").split(":", 1)[0],
        result_kind="success" if (executed and succeeded) else "failure",
    )


# ---------------------------------------------------------------------------
# Task intake + status/report metadata helpers
# ---------------------------------------------------------------------------
def _run_task_pipeline(command_text: str) -> dict[str, Any]:
    parser_result = parse_intake(command_text).to_dict()
    if parser_result.get("error_reason"):
        error_reason = str(parser_result.get("error_reason"))
        if error_reason == "missing_required_arg:request":
            return _error_payload("usage:/task <request>")
        return _error_payload(error_reason)

    if parser_result.get("hold_reason"):
        return {"result_type": "hold", "reason": str(parser_result.get("hold_reason"))}

    draft_result = build_task_draft(parser_result).to_dict()
    if draft_result.get("result_type") != "task_draft":
        hold = draft_result.get("hold") or {}
        return {"result_type": "hold", "reason": str(hold.get("reason") or "draft_not_created")}

    task_draft = draft_result.get("task_draft") or {}
    file_result = write_task_file(task_draft).to_dict()

    if file_result.get("result_type") == "created":
        file_path = str(file_result.get("file_path") or "")
        return {
            "result_type": "success",
            "task_id": str(file_result.get("task_id") or ""),
            "file_name": Path(file_path).name,
            "file_path": file_path,
        }

    if file_result.get("result_type") == "hold":
        return {"result_type": "hold", "reason": str(file_result.get("reason") or "unknown_hold")}

    return _error_payload(str(file_result.get("reason") or "task_file_writer_failed"))


def _run_status_lookup(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 2:
        return _error_payload("usage:/status <task-id>")

    task_id = parts[1].strip().lower()
    if not task_id:
        return _error_payload("usage:/status <task-id>")
    if not TASK_ID_PATTERN.fullmatch(task_id):
        return _error_payload("invalid_task_id_format")

    task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
    if not task_file.exists() or not task_file.is_file():
        return {"result_type": "not_found", "task_id": task_id}

    try:
        metadata = _read_task_metadata(task_file)
        if metadata is None:
            return _error_payload("task_file_missing_fields:id,title,status,updated_at,summary")
        execution_metadata = _read_execution_status_metadata(task_file)
    except OSError:
        return _error_payload("task_file_read_failed")

    payload: dict[str, Any] = {
        "result_type": "status",
        "id": metadata["id"],
        "title": metadata["title"],
        "status": metadata["status"],
        "updated_at": metadata["updated_at"],
        "summary": metadata["summary"],
    }
    for key in TASK_EXECUTION_STATUS_FIELDS + TASK_EXECUTION_DERIVED_FIELDS:
        value = execution_metadata.get(key)
        if value:
            payload[key] = value
    # task-0066 (B). Nested on purpose: the chain is global while everything above
    # is about one task, and a nested key cannot collide with a task field now or
    # when a new one is added. Read-only - /status never repairs or rewrites.
    payload["audit_chain"] = _audit_chain_state()
    return payload


def _read_task_metadata(task_file: Path) -> dict[str, str] | None:
    metadata: dict[str, str] = {}
    for raw_line in task_file.read_text(encoding="utf-8").splitlines():
        matched = TASK_META_LINE_PATTERN.match(raw_line.strip())
        if not matched:
            continue
        key, value = matched.groups()
        if key in TASK_STATUS_REQUIRED_FIELDS:
            metadata[key] = value.strip()

    missing_fields = [field for field in TASK_STATUS_REQUIRED_FIELDS if not metadata.get(field)]
    if missing_fields:
        return None
    if not TASK_ID_PATTERN.fullmatch(metadata["id"]):
        return None

    return metadata


def _read_execution_review_metadata(task_file: Path) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for raw_line in task_file.read_text(encoding="utf-8").splitlines():
        matched = TASK_META_LINE_PATTERN.match(raw_line.strip())
        if not matched:
            continue
        key, value = matched.groups()
        if key in TASK_EXECUTION_REVIEW_FIELDS:
            metadata[key] = value.strip()
    return _derive_execution_metadata(metadata)


def _read_execution_status_metadata(task_file: Path) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for raw_line in task_file.read_text(encoding="utf-8").splitlines():
        matched = TASK_META_LINE_PATTERN.match(raw_line.strip())
        if not matched:
            continue
        key, value = matched.groups()
        if key in TASK_EXECUTION_STATUS_FIELDS:
            metadata[key] = value.strip()
    return _derive_execution_metadata(metadata)


def _build_report_payload(parsed_tasks: list[dict[str, str]]) -> dict[str, Any]:
    if not parsed_tasks:
        return {"result_type": "report_empty", "total": 0, "counts": {status: 0 for status in REPORT_STATUS_ORDER}, "recent": []}

    counts = {status: 0 for status in REPORT_STATUS_ORDER}
    for task in parsed_tasks:
        task_status = task["status"]
        if task_status in counts:
            counts[task_status] += 1

    def _sort_key(task: dict[str, str]) -> tuple[int, str]:
        updated_at = task["updated_at"]
        try:
            parsed = datetime.strptime(updated_at, "%Y-%m-%d %H:%M UTC")
            return int(parsed.timestamp()), updated_at
        except ValueError:
            return 0, updated_at

    recent = sorted(parsed_tasks, key=_sort_key, reverse=True)[:5]
    return {"result_type": "report", "total": len(parsed_tasks), "counts": counts, "recent": recent}


def _status_count_lines(counts: dict[str, Any]) -> str:
    """task-0174: one `- <STATUS>: <n>` line per REPORT_STATUS_ORDER entry, for every report reply."""

    return "\n".join(f"- {status}: {counts.get(status, 0)}" for status in REPORT_STATUS_ORDER)


def _empty_report_payload() -> dict[str, Any]:
    return {"result_type": "report_empty", "total": 0, "counts": {status: 0 for status in REPORT_STATUS_ORDER}, "recent": []}


def _run_report(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 1:
        return _error_payload("usage:/report")

    tasks_dir = REPO_ROOT / "memory" / "tasks"
    if not tasks_dir.exists() or not tasks_dir.is_dir():
        return _empty_report_payload()

    parsed_tasks: list[dict[str, str]] = []
    for task_file in sorted(tasks_dir.glob("*.md")):
        metadata = _read_task_metadata(task_file)
        if metadata is None:
            continue
        parsed_tasks.append(metadata)

    return _build_report_payload(parsed_tasks)


def _run_report_today(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 2 or parts[0] != "/report" or parts[1] != "today":
        return _error_payload("usage:/report today")

    tasks_dir = REPO_ROOT / "memory" / "tasks"
    if not tasks_dir.exists() or not tasks_dir.is_dir():
        return _empty_report_payload()

    # NOTE: `/report today` uses UTC date 기준 (task `updated_at` 포맷과 동일).
    today_ymd = datetime.now(UTC).strftime("%Y-%m-%d")
    parsed_tasks: list[dict[str, str]] = []
    for task_file in sorted(tasks_dir.glob("*.md")):
        metadata = _read_task_metadata(task_file)
        if metadata is None:
            continue
        updated_date = metadata["updated_at"].split(" ", 1)[0]
        if updated_date == today_ymd:
            parsed_tasks.append(metadata)

    return _build_report_payload(parsed_tasks)


def _run_retro_today(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 2 or parts[0] != "/retro" or parts[1] != "today":
        return _error_payload("usage:/retro today")

    tasks_dir = REPO_ROOT / "memory" / "tasks"
    today_ymd = datetime.now(UTC).strftime("%Y-%m-%d")
    counts = {status: 0 for status in REPORT_STATUS_ORDER}
    total = 0
    completed_titles: list[str] = []
    follow_up_titles: list[str] = []

    if tasks_dir.exists() and tasks_dir.is_dir():
        for task_file in sorted(tasks_dir.glob("*.md")):
            metadata = _read_task_metadata(task_file)
            if metadata is None:
                continue
            updated_date = metadata["updated_at"].split(" ", 1)[0]
            if updated_date != today_ymd:
                continue

            total += 1
            task_status = metadata["status"]
            if task_status in counts:
                counts[task_status] += 1
            title = metadata["title"]
            if task_status == "DONE":
                completed_titles.append(title)
            if task_status in {"FAILED", "BLOCKED"}:
                follow_up_titles.append(title)

    blocked_or_failed = counts["FAILED"] + counts["BLOCKED"]
    if total == 0:
        summary_line = "no task updates found today"
    elif blocked_or_failed > 0:
        summary_line = "today had blocked/failed items that may need follow-up"
    else:
        summary_line = f"today moved forward on {total} tasks"

    return {
        "result_type": "retro_today",
        "total": total,
        "counts": counts,
        "completed_titles": completed_titles,
        "follow_up_titles": follow_up_titles,
        "summary_line": summary_line,
    }


def _run_help(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 1 or parts[0] != "/help":
        return _error_payload("usage:/help")

    return {
        "result_type": "help",
        "lines": [
            "/task <request> - task 생성",
            "/plan <request> - 작업 계획 초안 생성",
            "/review-task <task-id> - task 상세 검토",
            "/approve <task-id> approve|reject - 승인/반려",
            "/run, /retry - 폐기됨 (task-0179). 승인 실행은 `/approve`, Worker 작업은 `/go`, 상태 변경은 Jarvis Console",
            "/status <task-id> - 단건 상태 확인",
            "/report - 전체 task 집계",
            "/report today - 오늘 업데이트 task 집계",
            "/retro today - 오늘 회고 요약",
            "/work <요청> - Studyroom 콘텐츠 또는 Daily AI Radar 작업 준비. 작업 종류가 없는 요청은 팀장이 읽기 전용으로 계획 (Owner)",
            "자비스, <요청> (또는 봇 멘션 뒤 요청) - `/work <요청>`과 같음 (Owner)",
            "/goal <목표> - 팀장이 목표를 하위 작업으로 나누고 작업마다 정책 판정(auto/needs_owner/forbidden)을 보임. 계획만, task 생성·실행 없음 (Owner)",
            "/goal <goal-id> budget <USD> - 목표 예산 처음 지정 또는 증액(총액, $0.01~$100.00, 낮추기 없음). 예산 장부에만 기록, 실행 없음 (Owner)",
            "/goal <goal-id> approve - 목표 계획 승인: 예산이 있어야 함. auto 판정이고 등록된 작업 종류인 하위 작업만 TODO task로 만듦. 실행은 task마다 /go (Owner)",
            "/goal <goal-id> status - 목표 진행 상황: 하위 작업마다 판정, 연결된 task와 그 상태, 목표 사용량(API 환산 추정), 다음 명령 하나. 읽기만 함, task 생성·상태 변경·실행 없음 (Owner)",
            "/go <task-id> - 작업 승인 및 Claude Worker 실행 (Owner)",
            "/go <task-id> resume - 실패한 시도의 변경을 현재 main 위에서 이어서 검증 (Owner)",
            "/go <task-id> accept - 최종 승인: 확인 대기 중인 candidate를 QA 재확인 뒤 main에 반영 (Owner)",
            "/go <task-id> reject - 최종 거절: 확인 대기 중인 candidate를 반영하지 않음, main 불변 (Owner)",
            "/go <task-id> revise <지시> - 수정 요청: 대기 중인 candidate를 Worker가 고치고 Reviewer·QA 뒤 다시 대기 (Owner)",
            "/go <task-id> recheck - 재검토: Worker 없이 대기 중인 candidate에 Reviewer·QA만 다시 실행, Reviewer 지적이 나오면 대기가 끝나고 FAILED (Owner)",
            "/go <task-id> recover - 실행 중인 Worker 없이 멈춘 DOING을 FAILED로만 전환, 재실행 없음 (Owner)",
        ],
    }


def _run_plan_draft(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split(maxsplit=1)
    if len(parts) != 2 or not parts[1].strip():
        return _error_payload("usage:/plan <request>")

    request = parts[1].strip()
    lowered_request = request.lower()
    files_to_check: list[str] = list(PLAN_ALWAYS_FILES)

    for keyword, mapped_files in PLAN_KEYWORD_FILE_MAP.items():
        if keyword in lowered_request:
            for path in mapped_files:
                if path not in files_to_check:
                    files_to_check.append(path)

    if any(keyword in lowered_request for keyword in PLAN_DIRECTIONAL_KEYWORDS):
        if "docs/project-north-star.md" not in files_to_check:
            files_to_check.append("docs/project-north-star.md")

    return {
        "result_type": "plan_draft",
        "goal": request,
        "files_to_check": files_to_check,
        "scope_summary": "Discord /plan 최소 버전에서 계획 초안 생성까지만 수행",
        "out_of_scope": [
            "파일 저장/승인/실행 레이어 확장 금지",
            "memory/tasks 반영 금지",
            "기존 /task /status /report /approve 동작 변경 금지",
        ],
        "codex_prompt": f"다음 요청의 최소 계획 초안을 작성하라: {request}. codex-workflow 규칙을 준수하고 범위 밖 확장을 금지하라.",
    }


def _build_review_notes(status: str) -> str:
    if status == "TODO":
        return "아직 구현 전 또는 계획 단계일 수 있음"
    if status == "DOING":
        return "진행 중 작업으로 보임"
    if status == "DONE":
        return "완료 상태로 보임"
    if status == "FAILED":
        return "실패 원인/재시도 계획 점검 필요"
    if status == "NEEDS_APPROVAL":
        return "승인 대기 상태로 보임"
    if status == "BLOCKED":
        return "차단 원인과 해소 조건 점검 필요"
    if status == "ON_HOLD":
        # task-0174: a deliberate pause by the Owner (task-model 2), not a blocker or a failure.
        return "의도적으로 보류된 상태로 보임(Owner 재우선순위 대기)"
    if status == "CLOSED":
        # task-0180: final; the Owner ended it without the completion conditions (task-model 2).
        return "Owner가 완료 조건 없이 종료한 상태(다시 열지 않음)"
    return "상태 정보 점검 필요"


def _build_recommended_next_steps(status: str) -> list[str]:
    if status == "TODO":
        return ["요구사항과 범위를 다시 확인한다", "작업 착수 조건을 정리한다"]
    if status == "DOING":
        return ["진행 중 산출물을 점검한다", "남은 작업을 우선순위로 정리한다"]
    if status == "DONE":
        return ["검증 근거와 결과를 최종 점검한다"]
    if status == "FAILED":
        return ["실패 원인을 명시한다", "재시도 조건과 계획을 정리한다"]
    if status == "NEEDS_APPROVAL":
        return ["승인 요청 항목과 사유를 점검한다", "승인 후 즉시 수행할 다음 작업을 정리한다"]
    if status == "BLOCKED":
        return ["차단 원인을 summary에 명확히 기록한다", "의존 주체와 재시도 조건을 확인한다"]
    if status == "ON_HOLD":
        return [
            "summary의 보류 사유와 재개 조건을 확인한다",
            "재개는 Owner 결정 뒤 Jarvis Console Resume으로 보류 전 상태(hold_from)로 되돌린다",
        ]
    if status == "CLOSED":
        return [
            "closed_reason의 종료 사유를 확인한다",
            "같은 작업을 다시 하려면 새 task를 만든다",
        ]
    return ["task 메타데이터를 점검한다"]


def _build_related_files(metadata: dict[str, str]) -> list[str]:
    related_files: list[str] = list(REVIEW_ALWAYS_FILES)
    searchable_text = f"{metadata.get('id', '')} {metadata.get('title', '')} {metadata.get('summary', '')}".lower()
    for keyword, mapped_files in REVIEW_KEYWORD_FILE_MAP.items():
        if keyword in searchable_text:
            for path in mapped_files:
                if path not in related_files:
                    related_files.append(path)
    return related_files


def _run_review_task(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 2:
        return _error_payload("usage:/review-task <task-id>")

    task_id = parts[1].strip()
    if not task_id:
        return _error_payload("usage:/review-task <task-id>")
    if not TASK_ID_PATTERN.fullmatch(task_id):
        return _error_payload("invalid_task_id_format")

    task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
    if not task_file.exists() or not task_file.is_file():
        return {"result_type": "not_found", "task_id": task_id}

    metadata = _read_task_metadata(task_file)
    if metadata is None:
        return _error_payload("task_file_missing_fields:id,title,status,updated_at,summary")
    execution_metadata = _read_execution_review_metadata(task_file)

    status = metadata["status"]
    return {
        "result_type": "review_task_result",
        "task_id": metadata["id"],
        "title": metadata["title"],
        "status": status,
        "updated_at": metadata["updated_at"],
        "summary": metadata["summary"],
        "execution_status": execution_metadata.get("execution_status", ""),
        "execution_updated_at": execution_metadata.get("execution_updated_at", ""),
        "execution_summary": execution_metadata.get("execution_summary", ""),
        "review_notes": _build_review_notes(status),
        "recommended_next_steps": _build_recommended_next_steps(status),
        "related_files": _build_related_files(metadata),
    }


# ---------------------------------------------------------------------------
# Approve transition helpers
# ---------------------------------------------------------------------------
def _build_approve_draft(parse_result: dict[str, Any]) -> dict[str, Any]:
    if parse_result.get("result_type") != "approve_parse":
        return _error_payload("approve_parse_required")

    decision = str(parse_result.get("decision") or "")
    task_id = str(parse_result.get("task_id") or "")
    if decision == "approve":
        transition_to = "DOING"
    elif decision == "reject":
        transition_to = "FAILED"
    else:
        return _error_payload("usage:/approve <task-id> approve|reject")

    return {
        "result_type": "approve_draft",
        "draft_type": "approve_status_transition_draft",
        "task_id": task_id,
        # task-0052: owner_approval requires both of these, and decision 5-b needs
        # `decision` to keep a rejection out of the execution flow. One wiring, two
        # uses - which is why 5-b is cheap to include here.
        "command": str(parse_result.get("command") or ""),
        "decision": decision,
        "proposed_transition": {"from": "NEEDS_APPROVAL", "to": transition_to},
        "apply_ready": True,
        "hold_reason": None,
    }


def _build_approve_writer_input(approve_draft: dict[str, Any]) -> dict[str, Any]:
    if approve_draft.get("result_type") != "approve_draft":
        return _error_payload("approve_draft_required")

    return {
        "result_type": "approve_writer_input",
        "draft_type": str(approve_draft.get("draft_type") or ""),
        "task_id": str(approve_draft.get("task_id") or ""),
        "command": str(approve_draft.get("command") or ""),
        "decision": str(approve_draft.get("decision") or ""),
        "proposed_transition": approve_draft.get("proposed_transition") or {},
        "apply_ready": bool(approve_draft.get("apply_ready", False)),
        "hold_reason": approve_draft.get("hold_reason"),
    }


def _approve_writer_result_fail(*, task_id: str, reason: str, kind: str) -> dict[str, Any]:
    return {
        "result_type": "approve_file_write_result",
        "task_id": task_id,
        "applied": False,
        "error": kind == "error",
        "reason": reason,
        "kind": kind,
    }


def _allowed_transition_targets(transition_from: str) -> tuple[str, ...]:
    return ALLOWED_STATUS_TRANSITIONS.get(transition_from, ())


def _is_allowed_status_transition(transition_from: str, transition_to: str) -> bool:
    return transition_to in _allowed_transition_targets(transition_from)


def _validate_status_transition(transition_from: str, transition_to: str) -> tuple[bool, str]:
    if not _is_allowed_status_transition(transition_from, transition_to):
        return False, "invalid_transition"
    return True, ""


def _validate_approve_transition(transition_from: str, transition_to: str) -> tuple[bool, str]:
    return _validate_status_transition(transition_from, transition_to)


def _validate_approve_transition_contract_sync() -> tuple[bool, list[str]]:
    reasons: list[str] = []

    code_approve_transitions = frozenset(
        ("NEEDS_APPROVAL", target)
        for target in _allowed_transition_targets("NEEDS_APPROVAL")
    )
    code_approve_states = frozenset({"NEEDS_APPROVAL", *(target for _, target in code_approve_transitions)})

    if code_approve_states != CONTRACT_APPROVE_STATES:
        reasons.append("approve_contract_state_set_mismatch")
    if code_approve_transitions != CONTRACT_APPROVE_TRANSITIONS:
        reasons.append("approve_contract_transition_set_mismatch")
    if not _is_allowed_status_transition("NEEDS_APPROVAL", "DOING") or not _is_allowed_status_transition(
        "NEEDS_APPROVAL", "FAILED"
    ):
        reasons.append("approve_contract_required_transition_missing")

    # task-0052. Until now this check compared only this module's own tables, so
    # task_file_writer's transition set could drift from what this path performs
    # and nobody would notice until a transition was refused at runtime - which is
    # exactly how the missing FAILED->TODO pair was found. Assert the writer's set
    # stays a superset of every transition this module can perform.
    local_transitions = frozenset(
        (source, target)
        for source, targets in ALLOWED_STATUS_TRANSITIONS.items()
        for target in targets
    )
    if not local_transitions.issubset(TASK_STATUS_TRANSITIONS):
        reasons.append("approve_contract_writer_transition_missing")

    return not reasons, reasons


# task-0052 decision 2, narrowed by section 10.3. Only these two transitions go
# through task_file_writer's durable writer. The rest run *after*
# _write_execution_review_metadata() has added execution fields that the writer's
# metadata validator rejects by design, and that validator is deliberately not
# being loosened - so those transitions keep the inline path below. This split is
# a known residual risk, recorded in the design document rather than hidden here.
# task-0053 decision A, unit U1: every transition this module performs now goes
# through the durable writer, not just the approval pair. Before this, /run wrote
# twice and /retry four times, all of them a bare write_text() with no fsync, no
# atomic replace and no concurrency check. The execution fields the task file
# carries are canonical now (decision 2) and sit inside the header block
# (decision C), so the writer accepts these files.
#
# This is U1 - each individual write is atomic - not U2. The execution metadata
# write and the execution-result transition remain two separate replaces, so the
# window between them stays open and is reported rather than repaired, exactly as
# task-0052 settled. Closing that window is a separate Owner decision.
#
# The set is task_file_writer's own table rather than ALLOWED_STATUS_TRANSITIONS,
# because the two are not the same: _apply_execution_result_status_transition()
# performs DOING -> FAILED on an execution failure, and that pair is absent from
# ALLOWED_STATUS_TRANSITIONS even though the code has always performed it. Keying
# off the writer's table routes every pair the writer accepts, this one included.
DURABLE_STATUS_TRANSITIONS = TASK_STATUS_TRANSITIONS


def _apply_task_status_transition(task_id: str, transition_from: str, transition_to: str) -> tuple[bool, str]:
    """Apply one task status transition, durably where that is possible.

    The (bool, reason) contract and its vocabulary are unchanged, so no caller has
    to know about the split: "task_not_found", "status_mismatch" and "write_failed"
    mean exactly what they meant before.
    """

    if (transition_from, transition_to) in DURABLE_STATUS_TRANSITIONS:
        return _apply_task_status_transition_durable(task_id, transition_from, transition_to)
    return _apply_task_status_transition_inline(task_id, transition_from, transition_to)


def _apply_task_status_transition_durable(task_id: str, transition_from: str, transition_to: str) -> tuple[bool, str]:
    """Approval transition via task_file_writer.transition_task_file_status().

    This is the transition the audit chain is laid over, so it is the one that has
    to be atomic: fsync, os.replace and an expected_digest concurrency check, none
    of which the inline path has. A chain over a write that can tear cannot tell
    corruption from tampering (task-0044 section 6.3).
    """

    tasks_dir = REPO_ROOT / "memory" / "tasks"
    task_file = tasks_dir / f"{task_id}.md"
    if not task_file.exists() or not task_file.is_file():
        return False, "task_not_found"

    try:
        original = task_file.read_bytes()
    except OSError:
        return False, "write_failed"

    # Pre-check the current status so the familiar "status_mismatch" still fires for
    # the ordinary case; a "stale" result from the writer then means a genuine
    # concurrent modification between our read and its write.
    current_status = ""
    for line in original.decode("utf-8", errors="replace").splitlines():
        matched = TASK_META_LINE_PATTERN.match(line.strip())
        if matched and matched.group(1) == "status":
            current_status = matched.group(2).strip()
    if current_status != transition_from:
        return False, "status_mismatch"

    result = transition_task_file_status(
        tasks_dir=tasks_dir,
        task_id=task_id,
        expected_digest=hashlib.sha256(original).hexdigest(),
        current_status=transition_from,
        target_status=transition_to,
        planned_updated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
    )

    if result.result_type == "updated":
        return True, ""
    if result.result_type == "stale":
        # Reuse the existing code rather than invent vocabulary (decision 4). The
        # writer's own reason is investigation detail and stays out of the return.
        return False, "status_mismatch"
    return False, "write_failed"


def _apply_task_status_transition_inline(task_id: str, transition_from: str, transition_to: str) -> tuple[bool, str]:
    task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
    if not task_file.exists() or not task_file.is_file():
        return False, "task_not_found"

    task_text = task_file.read_text(encoding="utf-8")
    has_trailing_newline = task_text.endswith("\n")
    lines = task_text.splitlines()
    status_line_index: int | None = None
    current_status = ""
    for idx, line in enumerate(lines):
        matched = TASK_META_LINE_PATTERN.match(line.strip())
        if not matched:
            continue
        key, value = matched.groups()
        if key == "status":
            status_line_index = idx
            current_status = value.strip()

    if status_line_index is None:
        return False, "write_failed"
    if current_status != transition_from:
        return False, "status_mismatch"

    lines[status_line_index] = f"- status: `{transition_to}`"
    updated_line_index: int | None = None
    for idx, line in enumerate(lines):
        matched = TASK_META_LINE_PATTERN.match(line.strip())
        if not matched:
            continue
        key, _ = matched.groups()
        if key == "updated_at":
            updated_line_index = idx
    if updated_line_index is not None:
        lines[updated_line_index] = f"- updated_at: `{datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}`"

    new_text = "\n".join(lines)
    if has_trailing_newline:
        new_text += "\n"
    try:
        task_file.write_text(new_text, encoding="utf-8")
    except OSError:
        return False, "write_failed"
    return True, ""


def _metadata_json(value: dict[str, Any] | None) -> str:
    if not isinstance(value, dict):
        return ""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _metadata_bool(value: bool) -> str:
    return "true" if value else "false"


def _execution_metadata_values(
    execution_result: dict[str, Any],
    execution_candidate: dict[str, Any] | None,
    execution_request: dict[str, Any] | None,
) -> dict[str, str]:
    """Build the canonical execution fields written to a task file.

    task-0053 decision 2 and 6. Only fields the canonical schema knows, and the
    duplicates are gone: error and reason both carried execution_result's
    error_reason, message carried its output_summary, mode was the constant "real"
    and execution_status was derivable from executed and success. output_summary is
    also dropped from the execution_result JSON, since execution_summary already
    holds it - that duplication was what pushed the line to 485 of its 500
    character budget. Nothing is lost: _derive_execution_metadata() reconstructs
    every removed value on read.
    """

    executed = bool(execution_result.get("executed", False))
    success = bool(execution_result.get("success", False))
    reason = str(execution_result.get("error_reason") or "")
    message = str(execution_result.get("output_summary") or "")

    stored_result = {k: v for k, v in execution_result.items() if k != "output_summary"}

    return {
        # The canonical schema types this as a boolean - "was there a candidate" -
        # not as the candidate itself, which is why it never fitted before.
        "execution_candidate": _metadata_bool(execution_candidate is not None),
        "execution_request": _metadata_json(execution_request),
        "execution_result": _metadata_json(stored_result),
        "executed": _metadata_bool(executed),
        "success": _metadata_bool(success),
        "dry_run": "false",
        "execution_updated_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "execution_summary": message or reason,
    }


def _derive_execution_metadata(metadata: dict[str, str]) -> dict[str, str]:
    """Re-create the fields task-0053 stopped storing, so output never changed.

    Decision 5 keeps /status and /review-task identical, and decision 2 forbids new
    canonical fields, so the five removed values are computed here instead. Each is
    exact rather than approximate:

    - error and reason are execution_result's error_reason, which is still stored.
    - message is execution_summary whenever the run actually executed. That holds
      because _build_execution_result_real() always produces a non-empty
      output_summary when executed is true ("no_output" at minimum) and an empty one
      when it is false, and execution_summary is "message or reason".
    - mode is the constant this write path has always used.
    - execution_status is the same three-way split the writer used to compute.
    """

    if not metadata:
        return metadata

    derived = dict(metadata)
    executed = metadata.get("executed") == "true"
    success = metadata.get("success") == "true"

    reason = ""
    raw_result = metadata.get("execution_result") or ""
    if raw_result:
        try:
            parsed = json.loads(raw_result)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, dict):
            reason = str(parsed.get("error_reason") or "")

    derived["error"] = reason
    derived["reason"] = reason
    derived["message"] = metadata.get("execution_summary", "") if executed else ""
    derived["mode"] = "real"
    if executed and success:
        derived["execution_status"] = "success"
    elif executed:
        derived["execution_status"] = "failed"
    else:
        derived["execution_status"] = "not_executed"
    return derived


def _header_block_end(lines: list[str]) -> int:
    """Index just past the metadata header block, using task-0054's boundary.

    Execution fields are written inside the block rather than appended at the end of
    the file. Before this, placement depended on the document's shape: in a
    metadata-only file the appended fields landed inside the header and blocked the
    durable writer, while in a file with a body they landed outside it and were
    never validated at all - visible to /status, invisible to the writer. Same file,
    same fields, opposite treatment.
    """

    started = False
    end = len(lines)
    for index, line in enumerate(lines):
        if line[:1].isspace():
            continue
        if not started:
            if not line.startswith("- "):
                continue
            started = True
        elif not line.startswith("- "):
            end = index
            break
        end = index + 1
    return end


def _build_execution_candidate(task_id: str) -> dict[str, Any] | None:
    task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
    if not task_file.exists() or not task_file.is_file():
        return None

    metadata = _read_task_metadata(task_file)
    if metadata is None:
        return None

    title_summary = f"{metadata.get('title', '')} {metadata.get('summary', '')}".lower()
    if any(keyword in title_summary for keyword in ("script", "run", "demo")):
        script_target = "unknown_script_target"
        if any(keyword in title_summary for keyword in ("smoke", "demo")):
            script_target = "discord_intake_smoke_tests"
        return {
            "result_type": "execution_candidate",
            "task_id": task_id,
            "execution_type": "script",
            "action": "plan_script_execution",
            "target": script_target,
            "reason": "summary_or_title_contains_script_run_demo",
        }
    if "test" in title_summary or "검증" in f"{metadata.get('title', '')} {metadata.get('summary', '')}":
        return {
            "result_type": "execution_candidate",
            "task_id": task_id,
            "execution_type": "test",
            "action": "plan_test_execution",
            "reason": "summary_or_title_contains_test_or_검증",
        }
    return None


def _build_execution_request(execution_candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "result_type": "execution_request",
        "task_id": str(execution_candidate.get("task_id") or ""),
        "execution_type": str(execution_candidate.get("execution_type") or ""),
        "action": str(execution_candidate.get("action") or ""),
        "target": str(execution_candidate.get("target") or ""),
        "requested_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "source": "approve_file_write_result",
    }


def _run_execution_flow(task_id: str, source: str) -> dict[str, Any]:
    execution_candidate = _build_execution_candidate(task_id)
    execution_request = None
    execution_result_dry_run = None
    execution_result = None
    execution_status_transition_applied = False
    execution_status_transition_reason = "execution_result_missing"
    if isinstance(execution_candidate, dict):
        execution_request = _build_execution_request(execution_candidate)
        execution_request["source"] = source
        execution_result_dry_run = _build_execution_result_dry_run(execution_request)
        execution_result = _build_execution_result_real(execution_request)
        # task-0055 (U2): metadata and the resulting transition are one atomic write.
        execution_status_transition_applied, execution_status_transition_reason = _apply_execution_result(
            task_id, execution_result, execution_candidate, execution_request
        )
    # task-0052 E2. One hook, inside the flow - NOT at the call sites. /approve is the
    # only caller since task-0179 retired /run and /retry; a caller added later is covered
    # automatically, where per-call-site hooks would let it slip out of the audit silently.
    #
    # Unlike the approval hook, a failure here cannot fail the work: the subprocess has
    # already run and nothing can un-run it (design section 9.1). So it is reported
    # loudly and carried out to the caller instead of being swallowed.
    audit_error = _audit_execution_result(
        task_id=task_id,
        source=source,
        execution_result=execution_result,
        applied=execution_status_transition_applied,
        reason=execution_status_transition_reason,
    )

    return {
        "execution_candidate": execution_candidate,
        "execution_request": execution_request,
        "execution_result_dry_run": execution_result_dry_run,
        "execution_result": execution_result,
        "execution_status_transition_applied": execution_status_transition_applied,
        "execution_status_transition_reason": execution_status_transition_reason,
        "audit_error": audit_error,
    }


# task-0179: /run and /retry are retired. They ran the whitelisted execution flow for
# any task whose title or summary matched a keyword, manual SOP tasks included, and wrote
# DONE or FAILED with no Owner review (task-0178 design, section 2). Once manual tasks are
# refused no legitimate target is left, so both now answer with a notice only: they read
# no task file, run nothing and change nothing. The execution flow stays with /approve.
RETIRED_COMMANDS = ("/retry", "/run")


def _run_retired(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    return {
        "result_type": "command_retired",
        "command": parts[0] if parts else "",
        "reason": "command_retired",
    }


def _build_execution_result_dry_run(execution_request: dict[str, Any]) -> dict[str, Any]:
    execution_type = str(execution_request.get("execution_type") or "")
    output_summary = "dry-run: execution planned"
    if execution_type == "script":
        output_summary = "dry-run: script execution planned"
    elif execution_type == "test":
        output_summary = "dry-run: test execution planned"

    return {
        "result_type": "execution_result",
        "task_id": str(execution_request.get("task_id") or ""),
        "execution_type": execution_type,
        "action": str(execution_request.get("action") or ""),
        "executed": False,
        "success": False,
        "output_summary": output_summary,
        "error_reason": "dry_run_not_executed",
    }


def _summarize_execution_output(stdout: str, stderr: str) -> str:
    merged = []
    if stdout.strip():
        merged.append(f"stdout={stdout.strip()}")
    if stderr.strip():
        merged.append(f"stderr={stderr.strip()}")
    if not merged:
        return "no_output"
    joined = " | ".join(merged)
    # task-0053 decision 7: normalise every control character here, where the
    # summary is built, instead of loosening the canonical validator that rejects
    # them. Newline and carriage return were already handled; a tab survived and
    # made the whole task file fail validation. Each control character becomes one
    # space and nothing else changes - collapsing runs of spaces here would alter
    # the summary text itself, which decision 5 keeps identical.
    normalized = "".join(
        " " if unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"} else character
        for character in joined
    )

    if len(normalized) <= EXECUTION_OUTPUT_MAX_CHARS:
        return normalized
    return f"{normalized[:EXECUTION_OUTPUT_MAX_CHARS]}..."


def _build_execution_result_real(execution_request: dict[str, Any]) -> dict[str, Any]:
    task_id = str(execution_request.get("task_id") or "")
    execution_type = str(execution_request.get("execution_type") or "")
    action = str(execution_request.get("action") or "")
    target = str(execution_request.get("target") or "")
    base_payload = {
        "result_type": "execution_result",
        "task_id": task_id,
        "execution_type": execution_type,
        "action": action,
    }

    if execution_type != "script":
        return {
            **base_payload,
            "executed": False,
            "success": False,
            "output_summary": "",
            "error_reason": "execution_type_not_allowed",
        }

    command = EXECUTION_SCRIPT_WHITELIST.get((action, target))
    if command is None:
        return {
            **base_payload,
            "executed": False,
            "success": False,
            "output_summary": "",
            "error_reason": "script_action_target_not_whitelisted",
        }

    try:
        # task-0158: decode like claude_worker._run. Without an explicit encoding the locale
        # (cp949 on the desktop) decoded the output, and a decode failure left stdout None.
        completed = subprocess.run(
            list(command),
            cwd=str(CODEBASE_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            # task-0163: a piped child Python writes in the locale (cp949), so ask it for UTF-8.
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            timeout=EXECUTION_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        summary = _summarize_execution_output(exc.stdout or "", exc.stderr or "")
        return {
            **base_payload,
            "executed": True,
            "success": False,
            "output_summary": summary,
            "error_reason": "execution_timeout",
        }
    except OSError:
        return {
            **base_payload,
            "executed": False,
            "success": False,
            "output_summary": "",
            "error_reason": "execution_start_failed",
        }

    success = completed.returncode == 0
    return {
        **base_payload,
        "executed": True,
        "success": success,
        "output_summary": _summarize_execution_output(completed.stdout or "", completed.stderr or ""),
        "error_reason": "" if success else f"execution_failed:exit_code:{completed.returncode}",
    }


def _apply_execution_result(
    task_id: str,
    execution_result: dict[str, Any],
    execution_candidate: dict[str, Any] | None,
    execution_request: dict[str, Any] | None,
    transition_override: tuple[str, str] | None = None,
) -> tuple[bool, str]:
    """Record the execution metadata and its status transition in one atomic write.

    task-0055 (U2). These were two writes - a bare write_text() for the metadata and
    a durable transition after it - and being interrupted between them left the file
    claiming a finished execution on an unfinished task: execution_status "success"
    with the task still DOING, which a completed flow cannot produce and which
    nothing detects, because such a file validates fine. One replace, or nothing.
    task-0220: the one exception is a Worker accept in progress, where "success" is the
    Reviewer and QA result of the waiting candidate, not a change on main.

    Returns the (applied, reason) pair the caller already expected, where applied
    refers to the status transition. Writing metadata without a transition is a
    success here, not a failure: an execution that never ran has nothing to
    transition to, and its metadata still has to be recorded.
    """

    if not isinstance(execution_result, dict):
        return False, "execution_result_missing"

    executed = execution_result.get("executed")
    success = execution_result.get("success")

    transition: tuple[str, str] | None = None
    reason = ""
    if not isinstance(executed, bool):
        reason = "execution_executed_not_boolean"
    elif not executed:
        reason = "execution_not_executed"
    elif not isinstance(success, bool):
        reason = "execution_success_not_boolean"
    else:
        # task-0220: a run waiting for the Owner, and the Owner's rejection, name their own pair.
        transition = transition_override or ("DOING", "DONE" if success else "FAILED")

    tasks_dir = REPO_ROOT / "memory" / "tasks"
    task_file = tasks_dir / f"{task_id}.md"
    if not task_file.exists() or not task_file.is_file():
        return False, "task_not_found"
    try:
        original = task_file.read_bytes()
    except OSError:
        return False, "write_failed"

    result = record_task_execution_result(
        tasks_dir=tasks_dir,
        task_id=task_id,
        expected_digest=hashlib.sha256(original).hexdigest(),
        execution_fields=_execution_metadata_values(
            execution_result, execution_candidate, execution_request
        ),
        planned_updated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        current_status=transition[0] if transition else None,
        target_status=transition[1] if transition else None,
    )

    if result.result_type != "recorded":
        # The write is atomic, so nothing was written. Report against the existing
        # vocabulary; the writer's own reason is investigation detail.
        if transition is None:
            return False, reason or "execution_result_missing"
        return False, f"transition_not_applied:{'status_mismatch' if result.result_type == 'stale' else 'write_failed'}"

    if transition is None:
        return False, reason
    return True, ""


def _build_approve_writer_result(approve_writer_input: dict[str, Any]) -> dict[str, Any]:
    task_id = str(approve_writer_input.get("task_id") or "")
    proposed_transition = approve_writer_input.get("proposed_transition")
    apply_ready = bool(approve_writer_input.get("apply_ready", False))
    contract_ok, contract_reasons = _validate_approve_transition_contract_sync()
    if not contract_ok:
        return _approve_writer_result_fail(
            task_id=task_id,
            reason=f"approve_contract_mismatch:{','.join(contract_reasons)}",
            kind="error",
        )

    if approve_writer_input.get("result_type") != "approve_writer_input":
        return _approve_writer_result_fail(
            task_id=task_id,
            reason="invalid_writer_input",
            kind="error",
        )

    draft_type = str(approve_writer_input.get("draft_type") or "")
    if draft_type != "approve_status_transition_draft":
        return _approve_writer_result_fail(
            task_id=task_id,
            reason="invalid_writer_input",
            kind="error",
        )

    if not task_id:
        return _approve_writer_result_fail(
            task_id=task_id,
            reason="invalid_writer_input",
            kind="error",
        )

    if not isinstance(proposed_transition, dict):
        return _approve_writer_result_fail(
            task_id=task_id,
            reason="invalid_writer_input",
            kind="error",
        )

    transition_from = str(proposed_transition.get("from") or "")
    transition_to = str(proposed_transition.get("to") or "")
    if not transition_from or not transition_to:
        return _approve_writer_result_fail(
            task_id=task_id,
            reason="invalid_writer_input",
            kind="error",
        )

    transition_ok, transition_reason = _validate_approve_transition(transition_from, transition_to)
    if not transition_ok:
        return _approve_writer_result_fail(
            task_id=task_id,
            reason=transition_reason,
            kind="error",
        )

    command = str(approve_writer_input.get("command") or "")
    decision = str(approve_writer_input.get("decision") or "")

    if not apply_ready:
        # Decision 3: a refused attempt is evidence too. The transition pair is
        # already valid here, so the payload can be built.
        audit_error = _audit_owner_approval(
            command=command,
            decision=decision,
            transition_from=transition_from,
            transition_to=transition_to,
            applied=False,
            reason="apply_not_ready",
        )
        result = _approve_writer_result_fail(task_id=task_id, reason="apply_not_ready", kind="hold")
        result["audit_error"] = audit_error
        return result

    # Decision 1 (ii-b): transition first, audit second, and no rollback.
    applied, reason = _apply_task_status_transition(task_id, transition_from, transition_to)
    audit_error = _audit_owner_approval(
        command=command,
        decision=decision,
        transition_from=transition_from,
        transition_to=transition_to,
        applied=applied,
        reason=reason,
    )

    if not applied:
        reason_kind = "hold" if reason in ("task_not_found", "status_mismatch") else "error"
        result = _approve_writer_result_fail(task_id=task_id, reason=reason, kind=reason_kind)
        result["audit_error"] = audit_error
        return result

    if audit_error is not None:
        # The file already moved and is deliberately not rolled back, so say exactly
        # that instead of reporting a clean failure the Owner would misread. This is
        # the stuck state section 10.1 describes; recovery is a manual edit.
        result = _approve_writer_result_fail(task_id=task_id, reason=audit_error, kind="error")
        result["audit_error"] = audit_error
        result["applied_transition"] = {"from": transition_from, "to": transition_to}
        result["transition_applied_without_audit"] = True
        return result

    if decision == "reject":
        # Decision 5-b. A rejection must not reach _run_execution_flow(): it used to,
        # and a whitelisted target would then run a subprocess for a task the Owner
        # had just refused, after which the DOING-based transition failed silently as
        # status_mismatch. This is a semantics fix, separate from the audit wiring.
        return {
            "result_type": "approve_file_write_result",
            "task_id": task_id,
            "applied": True,
            "error": False,
            "reason": "",
            "applied_transition": {"from": transition_from, "to": transition_to},
            "execution_candidate": None,
            "execution_request": None,
            "execution_result_dry_run": None,
            "execution_result": None,
            "execution_status_transition_applied": False,
            "execution_status_transition_reason": "execution_skipped_on_reject",
            "audit_error": None,
        }

    execution_flow = _run_execution_flow(task_id, "approve_file_write_result")
    return {
        "result_type": "approve_file_write_result",
        "task_id": task_id,
        "applied": True,
        "error": False,
        "reason": "",
        "applied_transition": {"from": transition_from, "to": transition_to},
        "execution_candidate": execution_flow.get("execution_candidate"),
        "execution_request": execution_flow.get("execution_request"),
        "execution_result_dry_run": execution_flow.get("execution_result_dry_run"),
        "execution_result": execution_flow.get("execution_result"),
        "execution_status_transition_applied": execution_flow.get("execution_status_transition_applied"),
        "execution_status_transition_reason": execution_flow.get("execution_status_transition_reason"),
        "audit_error": execution_flow.get("audit_error"),
    }


def _run_approve_parse(command_text: str) -> dict[str, Any]:
    parts = command_text.strip().split()
    if len(parts) != 3:
        return _error_payload("usage:/approve <task-id> approve|reject")
    if parts[0] != "/approve":
        return _error_payload("usage:/approve <task-id> approve|reject")

    task_id = parts[1].strip()
    decision = parts[2].strip()
    if not task_id:
        return _error_payload("usage:/approve <task-id> approve|reject")
    if decision not in ("approve", "reject"):
        return _error_payload("usage:/approve <task-id> approve|reject")
    # task-0220: a Worker run waiting for final approval is decided by /go accept or reject only.
    # /approve would start the old execution path and leave the candidate behind.
    if TASK_ID_PATTERN.fullmatch(task_id.lower()):
        waiting_file = REPO_ROOT / "memory" / "tasks" / f"{task_id.lower()}.md"
        # task-0233: so is one waiting on a qa_unverified_owner_review record.
        if waiting_file.is_file() and (
            _final_review_record(waiting_file) is not None or _owner_review_waiting_record(waiting_file) is not None
        ):
            return _error_payload("approve_not_for_final_review")

    parse_result = {
        "result_type": "approve_parse",
        "task_id": task_id,
        "decision": decision,
        "command": command_text.strip(),
    }
    approve_draft = _build_approve_draft(parse_result)
    if approve_draft.get("result_type") != "approve_draft":
        return approve_draft

    approve_writer_input = _build_approve_writer_input(approve_draft)
    if approve_writer_input.get("result_type") != "approve_writer_input":
        return approve_writer_input

    return _build_approve_writer_result(approve_writer_input)


# ---------------------------------------------------------------------------
# task-0142 Jarvis v0.2: /work + /go -> Claude Worker pipeline
# ---------------------------------------------------------------------------
_BACKGROUND_TASKS: set[Any] = set()
# task-0164: the markers of each Worker kind come from the registry in claude_worker.
WORK_KIND_MARKERS = {kind.name: kind.markers for kind in claude_worker.WORK_KINDS}
# task-0164: the Worker lock held across processes, alongside _WORKER_LOCK. Set only while held.
_WORKER_PROCESS_LOCK: int | None = None


def _acquire_worker_locks() -> bool:
    """Take the in-process and the cross-process Worker lock, or neither (task-0164)."""

    global _WORKER_PROCESS_LOCK
    if not _WORKER_LOCK.acquire(blocking=False):
        return False
    try:
        handle = claude_worker.acquire_process_lock()
    except Exception:
        _WORKER_LOCK.release()
        raise
    if handle is None:
        # Another bot process is running a Worker.
        _WORKER_LOCK.release()
        return False
    _WORKER_PROCESS_LOCK = handle
    return True


def _release_worker_locks() -> None:
    global _WORKER_PROCESS_LOCK
    handle, _WORKER_PROCESS_LOCK = _WORKER_PROCESS_LOCK, None
    try:
        claude_worker.release_process_lock(handle)
    finally:
        _WORKER_LOCK.release()


def _worker_running() -> bool:
    """A Worker runs here or in another process. Never takes the lock for longer than a probe."""

    return _WORKER_LOCK.locked() or claude_worker.process_lock_held()


def _go_work_kind(request: str) -> str:
    """task-0164: the kind /go runs for a task title. Without any marker it stays Studyroom."""

    return (claude_worker.select_work_kind(request) or claude_worker.DEFAULT_WORK_KIND).name


# task-0183: a task the lead created keeps the Owner's /work text in its summary, so the Worker
# and the Reviewer get the Owner's own words, never the lead's. The lead's plan is shown only.
LEAD_SUMMARY_PREFIX = "Owner 요청: "


def _worker_request_for(title: str, summary: str) -> str:
    """The request the Worker and the Reviewer get: the Owner's /work text. For a task the lead made
    that text is in the summary (the title is the lead's); for any other task it is the title."""

    if summary.startswith(LEAD_SUMMARY_PREFIX) and claude_worker.select_work_kind(title) is not None:
        owner_text = summary[len(LEAD_SUMMARY_PREFIX):].strip()
        if owner_text:
            return owner_text
    return title


def _run_lead_job(request: str) -> dict[str, Any]:
    """task-0183: ask the read-only lead once and, for a registered kind, create the TODO task.

    Nothing runs: the Owner still starts the Worker with /go. A failed or malformed answer and a
    plan with no kind create nothing.
    """

    summary = LEAD_SUMMARY_PREFIX + " ".join(request.split())
    if len(summary) > 500:
        # The Owner's words must fit the summary unchanged, or the Reviewer could not see them.
        return {"result_type": "lead_result", "request": request, "ok": False, "reason": "lead_request_too_long"}
    lead = claude_lead.run_lead(request)
    result = _lead_job_result(request, summary, lead)
    # task-0242: the lead call goes into the usage log with the task it made ("" when none). A /work
    # task is not linked to a goal, so this line never counts toward a goal.
    claude_worker.record_usage(lead.usage, task_id=str(result.get("task_id") or ""))
    return result


def _lead_job_result(request: str, summary: str, lead: Any) -> dict[str, Any]:
    """task-0183: the lead job's result for one lead answer, creating the TODO task for a registered
    kind. task-0242: moved out of _run_lead_job unchanged so the job can record the lead's usage."""

    result: dict[str, Any] = {"result_type": "lead_result", "request": request, "ok": lead.ok, "reason": lead.reason}
    if not lead.ok or lead.plan is None:
        # task-0183 repair 2: only the reason code; the model's answer text never reaches Discord.
        return result
    plan = lead.plan
    result["plan"] = {
        "kind": plan.kind,
        "title": plan.title,
        "steps": list(plan.steps),
        "risk": plan.risk,
        "owner_decision": plan.owner_decision,
        "worker_request": plan.worker_request,
        "allowed_path": (claude_worker.work_kind_by_name(plan.kind).allowed_prefix if plan.kind else None),
    }
    title = claude_lead.task_title_for(plan)
    if title is None:
        result["task_id"] = None
        if plan.kind is not None:
            # The title names another kind's marker, so /go would settle a different kind.
            result["ok"] = False
            result["reason"] = "lead_task_kind_conflict"
        return result
    draft = {
        "title": title,
        "status": "TODO",
        "repo": "jarvis-core",
        "summary": summary,
        "source_command": "/task",
    }
    created = write_task_file(draft).to_dict()
    if created.get("result_type") != "created":
        result["ok"] = False
        result["reason"] = f"lead_task_not_created:{created.get('reason') or created.get('result_type')}"
        return result
    result["task_id"] = str(created.get("task_id") or "")
    return result


# task-0225: the goal text goes into the lead's prompt and the plan file, so it is bounded.
GOAL_MAX_CHARS = 1500
# task-0225: where a goal plan's review file goes, outside the repository like the run reports.
GOAL_PLAN_DIR = Path(os.environ.get("JARVIS_GOAL_PLAN_DIR") or claude_worker.REPORT_DIR.parent / "goal-plans")
# task-0243: one append-only budget ledger per goal, outside the repository like the plan files.
GOAL_BUDGET_DIR = Path(os.environ.get("JARVIS_GOAL_BUDGET_DIR") or claude_worker.REPORT_DIR.parent / "goal-budgets")
# task-0226: Korean wording for a failed goal plan's reason code. The code itself is still shown.
GOAL_FAILURE_LABELS = {
    "lead_busy": "팀장이 다른 계획을 세우는 중입니다. 끝난 뒤 다시 보내 주세요",
    "lead_timeout": "팀장이 제한 시간 안에 답하지 않았습니다",
    "lead_failed:worktree": "팀장용 임시 worktree를 만들지 못했습니다",
    "lead_failed:exit": "팀장 실행이 오류로 끝났습니다",
}
GOAL_MALFORMED_LABELS = {
    # task-0226 repair 1: each wording covers every case in goal_plan that returns the code.
    "json": "JSON으로 읽을 수 없습니다",
    "fields": "계획이 JSON 객체가 아니거나 항목 이름이 정해진 것과 다릅니다",
    "text": "목표 요약이나 진행 흐름이 문자열이 아니거나, 비었거나, 너무 깁니다",
    "tasks": "하위 작업 목록이 목록이 아니거나 1~8개가 아닙니다",
    "task_fields": "어느 하위 작업이 객체가 아니거나 항목 이름이 정해진 것과 다릅니다",
    "task_id": "하위 작업 id가 문자열이 아니거나 T1~T99 형식이 아닙니다",
    "task_text": "{id}의 제목·목적·지시·사유 중 문자열이 아니거나, 비었거나, 너무 긴 칸이 있거나 제목에 백틱이 있습니다",
    "task_kind": "{id}의 작업 종류가 등록된 이름도 none도 아닙니다",
    "task_mode": "{id}의 방식이 edit나 read_only가 아닙니다",
    "task_risk": "{id}의 위험도가 low, medium, high가 아닙니다",
    "task_paths": "{id}의 경로 목록이 목록이 아니거나, 10개를 넘거나, 문자열이 아니거나 비었거나 공백이 있거나 너무 긴 경로, 또는 같은 경로가 있습니다",
    "task_depends_on": "{id}의 선행 작업 목록이 문자열 목록이 아니거나, 같은 id가 되풀이되거나, 없는 id나 자기 자신을 가리킵니다",
    "task_acceptance": "{id}의 완료 조건이 목록이 아니거나, 1~5개가 아니거나, 문자열이 아니거나 비었거나 너무 긴 조건이 있습니다",
    "duplicate": "id {id}가 두 번 나옵니다",
    "cycle": "선행 작업이 순환합니다",
    "order": "order가 모든 id를 한 번씩 담지 않습니다",
    "order_dependency": "order에서 선행 작업이 뒤에 옵니다",
    "unreadable": "답을 읽지 못했습니다",
}
# task-0230: the kind of a JSON failure (goal_plan.JSON_FAILURE_KINDS), shown after the json wording.
GOAL_JSON_FAILURE_LABELS = {
    "text_outside": "JSON 앞이나 뒤에 다른 글이 있습니다",
    "fence": "코드 블록 표시가 한 쌍이 아닙니다(코드 블록이 여러 개이거나 닫히지 않았습니다)",
    "decode": "JSON 문법이 맞지 않습니다",
}


def _goal_failure_label(reason: str) -> str:
    """task-0226: the Korean wording for a failed goal plan's reason code, or "" for an unknown code."""

    if reason in GOAL_FAILURE_LABELS:
        return GOAL_FAILURE_LABELS[reason]
    if reason.startswith("lead_failed:"):
        # Any other lead failure (a stage failure or an exception name) shares one wording.
        return "팀장 실행이 실패했습니다"
    prefix = "goal_answer_malformed:"
    if not reason.startswith(prefix):
        return ""
    code, _, task_id = reason[len(prefix):].partition(":")
    template = GOAL_MALFORMED_LABELS.get(code)
    if template is None:
        return ""
    if code == "json" and task_id in GOAL_JSON_FAILURE_LABELS:
        template += " (" + GOAL_JSON_FAILURE_LABELS[task_id] + ")"
    return "팀장 답이 계획 형식에 맞지 않습니다: " + template.replace("{id}", _discord_safe(task_id) or "어느 작업")


def _run_goal(command_text: str) -> dict[str, Any]:
    """task-0225: `/goal <목표>` starts a read-only goal plan in the background (on_message). Nothing is
    created or run here."""

    parts = command_text.strip().split(maxsplit=1)
    goal = " ".join(parts[1].split()) if len(parts) == 2 else ""
    if parts[:1] != ["/goal"] or not goal:
        return _error_payload("usage:/goal <목표>")
    words = goal.split()
    if GOAL_ID_PATTERN.fullmatch(words[0]):
        # task-0229: a goal id is never planned as a goal text; the sub-commands are approve and
        # task-0241 status. The usage reason stays the task-0229 code.
        if words[1:] == ["status"]:
            return _run_goal_status(words[0])
        if words[1:2] == ["budget"]:
            # task-0243: the Owner's budget for this goal, a total in USD (set once, then only raised).
            if len(words) != 3:
                return _error_payload("usage:/goal <goal-id> budget <USD>")
            return _run_goal_budget(words[0], words[2])
        if words[1:] != ["approve"]:
            return _error_payload("usage:/goal <goal-id> approve")
        return _run_goal_approve(words[0])
    if len(goal) > GOAL_MAX_CHARS:
        return _error_payload(f"goal_too_long:max_{GOAL_MAX_CHARS}")
    return {"result_type": "goal_started", "goal": goal}


def _write_goal_plan_file(record: dict[str, Any]) -> str | None:
    """task-0225: the whole checked plan and its verdicts as JSON, for review and for later stages to
    read; task-0226: or a failed plan's record (reason and usage, never the answer text). Outside the
    repository only; a failed write changes nothing but the missing path."""

    try:
        claude_worker._ensure_outside_repo(GOAL_PLAN_DIR, REPO_ROOT)
        GOAL_PLAN_DIR.mkdir(parents=True, exist_ok=True)
        target = GOAL_PLAN_DIR / f"{record['goal_id']}.json"
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return str(target)
    except (OSError, claude_worker.StageFailure) as exc:
        print(f"[goal-plan] file not written ({type(exc).__name__}); the plan is still shown")
        return None


# ---------------------------------------------------------------------------
# task-0229: plan approval -> linked TODO tasks, and the brief a goal task runs with
# ---------------------------------------------------------------------------
GOAL_ID_PATTERN = re.compile(r"goal-\d{8}-\d{6}-\d{3}")
GOAL_PLAN_FILE_MAX_BYTES = 1_000_000
# task-0229: the title suffix that makes /go settle a read-only run (it is one of READ_ONLY_MARKERS).
GOAL_READ_ONLY_TITLE_SUFFIX = " (읽기 전용)"
GOAL_TASK_TITLE_MAX_CHARS = 120
GOAL_TASK_SUMMARY_MAX_CHARS = 500
# task-0229: Korean wording for why approve left a sub-task out. A code not listed is shown as it is.
GOAL_SKIP_LABELS = {
    "needs_owner": "판정 needs_owner",
    "forbidden": "판정 forbidden",
    "unjudged": "판정 없음",
    "no_registered_kind": "등록된 작업 종류 밖",
    "title_kind_conflict": "제목이 다른 작업 종류를 고르게 됨",
    "title_mode_conflict": "제목의 읽기 전용 문구가 계획의 방식과 다름",
    "depends_on_skipped": "선행 작업이 task로 만들어지지 않음",
    "task_draft_invalid": "task 기록으로 쓸 수 없는 제목이나 요약",
}


def _goal_skip_label(reason: str) -> str:
    code, _, detail = reason.partition(":")
    label = GOAL_SKIP_LABELS.get(code, code)
    return f"{label} ({detail})" if detail else label


def _load_goal_plan(goal_id: str) -> tuple[dict[str, Any] | None, Any, str]:
    """task-0229: (record, plan, "") for a plan file that still holds the plan its own hash names,
    or (None, None, reason). The plan is checked again in full, as a lead answer is, and the Owner's
    goal text must be there. Reads one file outside the repository; writes nothing."""

    try:
        claude_worker._ensure_outside_repo(GOAL_PLAN_DIR, REPO_ROOT)
        path = GOAL_PLAN_DIR / f"{goal_id}.json"
        if not path.is_file():
            return None, None, "goal_plan_not_found"
        if path.stat().st_size > GOAL_PLAN_FILE_MAX_BYTES:
            return None, None, "goal_plan_file_malformed"
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError, claude_worker.StageFailure):
        return None, None, "goal_plan_unreadable"
    if not isinstance(record, dict) or record.get("goal_id") != goal_id:
        return None, None, "goal_plan_file_malformed"
    if record.get("ok") is False or "plan" not in record:
        # A failed plan's record (task-0226) has nothing to approve.
        return None, None, "goal_plan_failed_record"
    goal = record.get("goal")
    if not isinstance(goal, str) or not goal.strip() or len(goal) > GOAL_MAX_CHARS or goal != " ".join(goal.split()):
        return None, None, "goal_plan_file_malformed"
    plan, reason = goal_plan.plan_from_record(record.get("plan"))
    if plan is None:
        return None, None, reason
    if goal_plan.plan_digest(plan) != record.get("plan_sha256"):
        return None, None, "goal_plan_hash_mismatch"
    return record, plan, ""


def _read_goal_fields(task_file: Path) -> tuple[dict[str, str], str]:
    """task-0229: the goal link fields of a task record, read with the canonical parser.
    ({}, "") for a task that was not made from a goal plan; ({}, reason) for an unreadable record."""

    try:
        raw = task_file.read_bytes()
    except OSError:
        return {}, "goal_task_record_unreadable"
    if b"- goal_" not in raw:
        # No goal field line at all: not a goal task, whatever else the record holds.
        return {}, ""
    metadata, error = _canonical_task_metadata(raw, task_file.name)
    if metadata is None:
        return {}, f"goal_task_record_unreadable:{error}"
    return {name: metadata[name] for name in TASK_GOAL_FIELDS if name in metadata}, ""


def _goal_task_ids(goal_id: str) -> dict[str, str]:
    """task-0229: sub-task id -> task id for every task record already made from this goal. A record
    that cannot be read counts under "?" so an approval is refused rather than repeated."""

    found: dict[str, str] = {}
    tasks_dir = REPO_ROOT / "memory" / "tasks"
    for path in sorted(tasks_dir.glob("task-*.md")):
        try:
            if goal_id.encode("ascii") not in path.read_bytes():
                continue
        except OSError:
            found["?"] = path.stem
            continue
        fields, error = _read_goal_fields(path)
        if error:
            found["?"] = path.stem
        elif fields.get("goal_id") == goal_id:
            found[fields["goal_task"]] = path.stem
    return found


def _goal_task_title(task: Any) -> tuple[str | None, str]:
    """task-0229: the TODO title of a sub-task, or (None, reason). /go settles the kind and the
    read-only mode from the title, so the title must settle exactly the plan's kind and mode."""

    kind = claude_worker.work_kind_by_name(task.kind) if task.kind else None
    if kind is None:
        return None, "no_registered_kind"
    read_only = task.mode == "read_only"
    prefix = f"{kind.markers[0]}: "
    suffix = GOAL_READ_ONLY_TITLE_SUFFIX if read_only else ""
    room = GOAL_TASK_TITLE_MAX_CHARS - len(prefix) - len(suffix)
    title = prefix + task.title[:room].rstrip() + suffix
    if claude_worker.select_work_kind(title) is not kind:
        return None, "title_kind_conflict"
    if claude_worker.is_read_only_request(title) != read_only:
        return None, "title_mode_conflict"
    return title, ""


# task-0229: the section a goal task's record carries under its header. The approval copies the
# Owner's goal text and the lead's brief for the sub-task into it, so /go reads the record and never
# the plan file. The values are bounded as in goal_plan.
GOAL_BRIEF_HEADING = "## 목표 지시 묶음 (task-0229)"
GOAL_BRIEF_NOTE = (
    "`/goal <goal-id> approve`가 승인한 계획에서 옮겨 쓴 실행 입력이다. `/go`가 이 블록을 읽어 Worker와 "
    "Reviewer에게 전달하므로 손으로 고치지 않는다. 고치면 `brief_sha256`이 맞지 않아 실행을 거절한다."
)
GOAL_BRIEF_TEXT_LIMITS = {"goal": 1500, "title": 100, "purpose": 300, "worker_request": 300}
GOAL_BRIEF_KEYS = frozenset({"goal_id", "goal_task", "plan_sha256", "approval_command", "goal", "title",
                             "purpose", "worker_request", "acceptance", "paths", "brief_sha256"})


def _goal_brief_digest(bundle: dict[str, Any]) -> str:
    """sha256 of the bundle in a fixed JSON form, without its own digest."""

    body = {key: value for key, value in bundle.items() if key != "brief_sha256"}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _goal_brief_bundle(goal: str, goal_id: str, digest: str, sub: Any) -> dict[str, Any]:
    bundle: dict[str, Any] = {
        "goal_id": goal_id,
        "goal_task": sub.id,
        "plan_sha256": digest,
        "approval_command": f"/goal {goal_id} approve",
        "goal": goal,
        "title": sub.title,
        "purpose": sub.purpose,
        "worker_request": sub.worker_request,
        "acceptance": list(sub.acceptance),
        "paths": list(sub.paths),
    }
    bundle["brief_sha256"] = _goal_brief_digest(bundle)
    return bundle


def _goal_brief_body(bundle: dict[str, Any]) -> str:
    return "\n".join([
        GOAL_BRIEF_HEADING,
        "",
        GOAL_BRIEF_NOTE,
        "",
        "```json",
        json.dumps(bundle, ensure_ascii=False, indent=2),
        "```",
        "",
    ])


def _one_line(value: object, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit and "\n" not in value and "\r" not in value


def _parse_goal_brief(text: str) -> tuple[dict[str, Any] | None, str]:
    """task-0229: the bundle in a goal task record, or (None, reason). The section must appear once,
    hold exactly the known keys in their bounded forms, and match its own digest."""

    lines = text.replace("\r\n", "\n").split("\n")
    if lines.count(GOAL_BRIEF_HEADING) != 1:
        return None, "goal_brief_missing"
    rest = lines[lines.index(GOAL_BRIEF_HEADING) + 1:]
    if "```json" not in rest:
        return None, "goal_brief_malformed"
    block = rest[rest.index("```json") + 1:]
    if "```" not in block:
        return None, "goal_brief_malformed"
    try:
        bundle = json.loads("\n".join(block[:block.index("```")]))
    except (ValueError, RecursionError):
        return None, "goal_brief_malformed"
    if not isinstance(bundle, dict) or set(bundle) != GOAL_BRIEF_KEYS:
        return None, "goal_brief_malformed"
    acceptance, paths = bundle["acceptance"], bundle["paths"]
    if (
        not all(_one_line(bundle[key], limit) for key, limit in GOAL_BRIEF_TEXT_LIMITS.items())
        or not all(_one_line(bundle[key], 100) for key in ("goal_id", "goal_task", "plan_sha256", "approval_command", "brief_sha256"))
        or not isinstance(acceptance, list) or not 1 <= len(acceptance) <= 5 or not all(_one_line(item, 200) for item in acceptance)
        or not isinstance(paths, list) or len(paths) > 10 or not all(_one_line(item, 200) for item in paths)
    ):
        return None, "goal_brief_malformed"
    if _goal_brief_digest(bundle) != bundle["brief_sha256"]:
        return None, "goal_brief_mismatch"
    return bundle, ""


def _goal_task_draft(goal: str, goal_id: str, digest: str, sub: Any, title: str) -> dict[str, Any]:
    """task-0229: the TODO draft of one sub-task, without its prerequisite tasks (their ids exist only
    once they are written). The body is the brief section /go reads."""

    return {
        "goal_body": _goal_brief_body(_goal_brief_bundle(goal, goal_id, digest, sub)),
        "title": title,
        "status": "TODO",
        "repo": "jarvis-core",
        "summary": f"목표 {goal_id} {sub.id}: {sub.purpose}".replace("`", "'")[:GOAL_TASK_SUMMARY_MAX_CHARS],
        "source_command": "/task",
        "goal_id": goal_id,
        "goal_task": sub.id,
        "goal_plan_sha256": digest,
    }


def _run_goal_budget(goal_id: str, amount_text: str) -> dict[str, Any]:
    """task-0243: `/goal <goal-id> budget <USD>`, the Owner's budget for one goal: set when the goal has
    none, raised when the new total is larger, never lowered. The amount is a total in USD with at most
    two decimals ($0.01..$100.00), kept as integer cents in the goal's ledger outside the repository.
    Runs nothing, creates no task and changes no status."""

    command = f"/goal {goal_id} budget {amount_text}"
    cents, amount_reason = goal_budget.parse_amount(amount_text)
    if cents is None:
        return dict(_error_payload(amount_reason), goal_id=goal_id)
    _record, plan, plan_reason = _load_goal_plan(goal_id)
    if plan is None and not _goal_task_ids(goal_id):
        # Only a goal with a plan to approve, or one already approved, takes a budget.
        return dict(_error_payload(plan_reason), goal_id=goal_id)
    outcome = goal_budget.set_budget(GOAL_BUDGET_DIR, goal_id, REPO_ROOT, cents, command)
    if not outcome.get("ok"):
        return dict(_error_payload(str(outcome.get("reason") or "goal_budget_ledger_write_failed")), goal_id=goal_id,
                    **{key: outcome[key] for key in ("current_cents", "ledger_reason") if key in outcome})
    return {
        "result_type": "goal_budget",
        "goal_id": goal_id,
        "command": command,
        "event": outcome["event"],
        "previous_cents": outcome["previous_cents"],
        "amount_cents": outcome["amount_cents"],
        "seq": outcome["seq"],
    }


def _format_goal_budget_reply(result: dict[str, Any]) -> str:
    """task-0243: what `/goal <goal-id> budget <USD>` recorded."""

    amount = goal_budget.format_cents(int(result.get("amount_cents") or 0))
    if result.get("event") == "budget_raise":
        what = f"증액 {goal_budget.format_cents(int(result.get('previous_cents') or 0))} → {amount}"
    else:
        what = f"지정 {amount}"
    return "\n".join([
        f"💰 목표 예산 `{result.get('goal_id')}` {what} (예산 장부 {result.get('seq')}번째 줄)",
        "- 금액은 API 환산 추정 기준의 총액입니다. 낮출 수 없고 더 큰 총액으로만 올릴 수 있습니다.",
        # task-0254: per-call control applies since task-0244 and the run check since task-0252.
        "- 목표 task의 실행은 `/go` 전에, AI 호출은 호출마다 이 예산으로 검사합니다. "
        "지정만으로는 실행, task 생성, 상태 변경을 하지 않았습니다.",
    ])


# task-0243: Korean wording for the goal budget refusals. The code itself is still shown.
GOAL_BUDGET_REASON_LABELS = {
    "goal_budget_required": "예산이 없어 승인하지 않았습니다. 먼저 `/goal {goal_id} budget <USD>`로 정하세요",
    "goal_budget_ledger_invalid": "예산 장부를 읽을 수 없어(없음이 아닌 손상·읽기 불가) 처리하지 않았습니다. 자동으로 고치지 않습니다 · Owner 판단 필요",
    # task-0243 repair 3: a line whose write could not be confirmed may still be in the ledger.
    "goal_budget_ledger_write_failed": ("예산 장부 기록을 확인하지 못했습니다. 줄이 써졌을 수 있습니다. `/goal {goal_id} status`로 "
                                        "예산과 승인 기록을 확인하세요(승인이면 task를 하나도 만들지 않았습니다)"),
    "goal_budget_busy": "이 목표의 예산 장부를 다른 명령이 쓰는 중입니다. 끝난 뒤 다시 보내 주세요",
    "goal_budget_amount_invalid": "금액은 USD로 소수 둘째 자리까지 적습니다(예: `5`, `$5.00`, `12.5`)",
    "goal_budget_amount_out_of_range": "금액은 $0.01 이상 $100.00 이하입니다",
    "goal_budget_not_increased": "예산은 낮추거나 같은 금액으로 다시 정할 수 없습니다. 지금보다 큰 총액만 받습니다",
    "goal_approval_record_mismatch": "예산 장부의 승인 기록과 지금 승인 조건(계획 hash·판정 버전·만들 하위 작업·예산·경고)이 달라 승인하지 않았습니다 · Owner 판단 필요",
    "goal_approval_record_multiple": "예산 장부에 승인 기록이 둘 이상 있어 승인하지 않았습니다 · Owner 판단 필요",
}


# task-0244: why a goal task's AI call did not start, as the run's failure reply says it.
GOAL_CALL_STOP_LABELS = {
    "goal_budget_exhausted": ("목표 예산이 이번 호출의 예약액보다 적게 남아 다음 AI 호출을 하지 않았습니다. 이미 끝난 호출의 결과는 남아 있습니다. "
                              "`/goal {goal_id} budget <지금보다 큰 총액>`으로 올린 뒤 아래 명령으로 이어가세요(자동으로 다시 시작하지 않습니다)"),
    "goal_budget_busy": "예산 장부를 다른 명령이 5초 넘게 쓰고 있어 AI 호출을 하지 않았습니다. 잠시 뒤 아래 명령으로 다시 보내세요",
    "goal_budget_required": "이 목표에 예산이 없어 AI 호출을 하지 않았습니다. `/goal {goal_id} budget <USD>`로 정한 뒤 아래 명령으로 다시 보내세요",
    "goal_budget_ledger_invalid": "예산 장부를 읽을 수 없어 AI 호출을 하지 않았습니다. 자동으로 고치지 않습니다 · Owner 판단 필요",
    "goal_budget_ledger_write_failed": "예산 장부에 호출 예약을 기록하지 못해 AI 호출을 하지 않았습니다 · Owner 판단 필요",
    "goal_budget_usage_log_failed": "앞선 AI 호출의 사용량 기록이 실패해 이 목표의 AI 호출을 막았습니다. 새 실행과 봇 재시작 뒤에도 막힙니다 · 자동 복구 없음 · Owner 판단 필요",
    "goal_budget_unsettled_call": "정산되지 않은 호출 예약이 남아 이 목표의 AI 호출을 막았습니다(그 예약액은 사용액에 들어갑니다) · 자동 복구 없음 · Owner 판단 필요",
    "goal_budget_usage_unverified": "사용량 기록과 예산 장부가 맞는지 확인할 수 없어 이 목표의 AI 호출을 막았습니다 · 자동 복구 없음 · Owner 판단 필요",
    "goal_budget_stage_unknown": "예약액이 정해지지 않은 단계의 호출이라 하지 않았습니다 · Owner 판단 필요",
}
# task-0244: the stops that wait for the Owner, with no command that makes an AI call offered. Four are
# read back from the ledger or the usage log and hold for every new run (ledger_invalid,
# usage_log_failed, unsettled_call, usage_unverified); a reserve whose write could not be confirmed
# (ledger_write_failed) holds too when its line landed (an open reserve), and stage_unknown is a code-side check.
GOAL_CALL_BLOCKS = frozenset({"goal_budget_ledger_invalid", "goal_budget_ledger_write_failed",
                              "goal_budget_usage_log_failed", "goal_budget_unsettled_call",
                              "goal_budget_usage_unverified", "goal_budget_stage_unknown"})

# task-0252 (stage 3): why /go did not start a goal task's run, before anything was locked or moved.
# The stage 2 blocks keep their GOAL_CALL_STOP_LABELS text; only the new short-budget reason has its own.
GO_BUDGET_RUN_SHORT_LABEL = ("남은 목표 예산이 이 실행이 첫 리뷰 결과까지 가는 데 필요한 예약액보다 적어 시작하지 않았습니다. "
                             "`/goal {goal_id} budget <지금보다 큰 총액>`으로 올린 뒤 아래 명령을 다시 보내세요(자동으로 다시 시작하지 않습니다)")
GO_RUN_KIND_LABELS = {"modify": "실행", "revise": "수정 요청(revise)", "resume": "이어가기(resume)",
                      "recheck": "재검토(recheck)", "report": "읽기 전용 확인"}


def _go_run_kind(mode: str, read_only: bool, resume: bool) -> str:
    """task-0252: the kind of run a /go starts, settled in the same order _run_worker_job runs them
    (mode, then read-only, then resume, then a plain run). accept, reject and recover make no AI call
    and are never asked about."""

    if mode in ("revise", "recheck"):
        return mode
    if read_only:
        return "report"
    return "resume" if resume else "modify"


def _go_budget_refusal(goal_brief: Any, task_id: str, run_kind: str, suffix: str) -> dict[str, Any] | None:
    """task-0252 (stage 3): None when a goal task's run may start as far as its budget goes, else the
    refusal /go returns. Only a task with a goal brief is checked; /work and other tasks never are.
    Reads only (goal_budget.run_check): nothing is locked, moved, written or audited, and no event is
    published, so the task, its wait, the Worker lock, worktrees and the ledger stay as they are."""

    if goal_brief is None:
        return None
    goal_id = str(goal_brief.goal_id)
    check = goal_budget.run_check(GOAL_BUDGET_DIR, goal_id, REPO_ROOT, claude_worker.USAGE_LOG, run_kind)
    if not check.get("reason"):
        return None
    return {
        **_error_payload(str(check["reason"])),
        "budget_precheck": True,
        "task_id": task_id,
        "goal_id": goal_id,
        "run_kind": run_kind,
        "suffix": suffix,
        "need_cents": int(check.get("need_cents") or 0),
        "left_cents": int(check.get("left_cents") or 0),
        "detail": str(check.get("detail") or ""),
    }


def _format_go_budget_refusal(result: dict[str, Any]) -> str:
    """task-0252: the reply to a /go the budget check refused. It says nothing changed, and offers the
    same command again only after a budget or a raise; a stage 2 block offers no AI call command."""

    reason = str(result.get("reason") or "")
    task_id = str(result.get("task_id") or "<task-id>")
    goal_id = str(result.get("goal_id") or "<goal-id>")
    run_kind = str(result.get("run_kind") or "")
    suffix = str(result.get("suffix") or "")
    command = f"`/go {task_id}" + (" revise <지시>" if suffix == "revise" else (f" {suffix}" if suffix else "")) + "`"
    lines = [f"⛔ 실행 전 예산 검사로 시작하지 않음: {task_id} ({GO_RUN_KIND_LABELS.get(run_kind, run_kind)}) — 사유 `{reason}`"]
    label = GO_BUDGET_RUN_SHORT_LABEL if reason == goal_budget.RUN_SHORT else GOAL_CALL_STOP_LABELS.get(reason, "")
    if label:
        lines.append("- " + label.replace("{goal_id}", goal_id))
    if reason == goal_budget.RUN_SHORT:
        stages = " + ".join(f"{'Worker' if stage == 'worker' else 'Reviewer'} {goal_budget.format_cents(goal_budget.RESERVE_CENTS[stage])}"
                            for stage in goal_budget.RUN_STAGES.get(run_kind, ()))
        lines.append(f"- 남은 예산 {goal_budget.format_cents(int(result.get('left_cents') or 0))} · 이 실행에 필요 "
                     f"{goal_budget.format_cents(int(result.get('need_cents') or 0))} ({stages})")
    elif result.get("detail"):
        lines.append(f"- 상세: `{_discord_safe(str(result['detail'])[:200])}`")
    lines.append("- task 상태와 기록, Worker 잠금, worktree, 예산 장부는 바꾸지 않았고 AI 호출도 하지 않았습니다.")
    if run_kind in ("revise", "recheck"):
        lines.append(f"- 최종 승인 대기(NEEDS_APPROVAL)는 그대로이며 `/go {task_id} accept`·`/go {task_id} reject`는 이 거절 전과 같이 보낼 수 있습니다.")
    if reason in (goal_budget.RUN_SHORT, "goal_budget_required"):
        what = "올린" if reason == goal_budget.RUN_SHORT else "정한"
        lines.append(f"다음 선택지: 예산을 {what} 뒤 {command} 다시 보내기 · `/goal {goal_id} status` 확인 · `/status {task_id}` 상태 확인")
    else:
        lines.append(f"다음 선택지: 없음 (자동 복구 없음 · Owner 판단 필요) · `/goal {goal_id} status` 확인 · `/status {task_id}` 상태 확인")
    return "\n".join(lines)


def _format_goal_budget_error(result: dict[str, Any]) -> str:
    reason = str(result.get("reason") or "")
    lines = [f"❌ error: `{reason}`",
             "- " + GOAL_BUDGET_REASON_LABELS[reason].replace("{goal_id}", str(result.get("goal_id") or "<goal-id>"))]
    if result.get("current_cents") is not None:
        lines.append(f"- 지금 예산: {goal_budget.format_cents(int(result['current_cents']))}")
    if result.get("ledger_reason"):
        lines.append(f"- 장부 상태: `{_discord_safe(str(result['ledger_reason']))}`")
    return "\n".join(lines)


def _run_goal_approve(goal_id: str) -> dict[str, Any]:
    """task-0229: `/goal <goal-id> approve`, the Owner's approval of one goal plan.

    Reads the plan file, checks it against its own hash, judges it again with the current Policy
    Gate and writes one TODO task for each sub-task that has a registered kind and an auto verdict.
    Each task record gets the Owner's goal text and the lead's brief for its sub-task, so this is
    the only time a run-path command reads the plan file (task-0241: the read-only status command
    also reads it, and writes nothing). Every other sub-task is listed and left out. Nothing runs:
    each task still starts with /go and reaches main only through accept. A goal that already has
    a task is refused.

    task-0243: a goal without a budget is refused, and so is one whose ledger cannot be read or
    written. A first ledger read without the lock refuses a missing or unreadable budget without
    writing anything; then the approval takes the goal's ledger lock (never a Worker lock), checks
    the linked tasks and the ledger again under it and holds it to the last task, recording what it
    approves in the ledger before the first task is written.
    """

    command = f"/goal {goal_id} approve"
    record, plan, reason = _load_goal_plan(goal_id)
    if plan is None or record is None:
        return _error_payload(reason)
    if _goal_task_ids(goal_id):
        return _error_payload("goal_already_approved")
    # Read first without the lock, so a goal without a budget is refused without writing anything.
    refusal = _goal_budget_refusal(goal_budget.read_ledger(GOAL_BUDGET_DIR, goal_id, REPO_ROOT), goal_id)
    if refusal:
        return refusal
    lock, lock_reason = goal_budget.take_lock(GOAL_BUDGET_DIR, goal_id, REPO_ROOT)
    if lock is None:
        return dict(_error_payload(lock_reason), goal_id=goal_id)
    try:
        return _approve_goal_plan(goal_id, command, record, plan, lock)
    finally:
        lock.release()


def _goal_budget_refusal(ledger: Any, goal_id: str) -> dict[str, Any] | None:
    """task-0243: the refusal of an approval for a goal whose ledger gives no budget, or None."""

    if ledger.state == "ok":
        return None
    if ledger.state == "missing":
        return dict(_error_payload("goal_budget_required"), goal_id=goal_id)
    return dict(_error_payload("goal_budget_ledger_invalid"), goal_id=goal_id,
                ledger_reason=f"{ledger.state}:{ledger.reason}")


def _approve_goal_plan(goal_id: str, command: str, record: dict[str, Any], plan: Any, lock: Any) -> dict[str, Any]:
    """task-0229 approval body, run under the goal's ledger lock (task-0243)."""

    if _goal_task_ids(goal_id):
        return _error_payload("goal_already_approved")
    ledger = lock.read()
    refusal = _goal_budget_refusal(ledger, goal_id)
    if refusal:
        return refusal
    goal = str(record["goal"])
    digest = goal_plan.plan_digest(plan)
    verdict = policy_gate.judge_plan(plan, goal)
    eligible: dict[str, str] = {}
    skipped: list[dict[str, str]] = []
    for sub in plan.tasks:
        judged = verdict.of(sub.id)
        if judged is None or judged.verdict != policy_gate.AUTO:
            skipped.append({"id": sub.id, "title": sub.title, "reason": judged.verdict if judged else "unjudged"})
            continue
        title, title_reason = _goal_task_title(sub)
        if title is None:
            skipped.append({"id": sub.id, "title": sub.title, "reason": title_reason})
            continue
        missing = [dep for dep in sub.depends_on if dep not in eligible]
        if missing:
            skipped.append({"id": sub.id, "title": sub.title, "reason": f"depends_on_skipped:{missing[0]}"})
            continue
        # Every draft is checked before the first task is written, so a text the task record cannot
        # hold leaves that sub-task out instead of stopping the approval half way.
        preview = preview_task_file_write(
            _goal_task_draft(goal, goal_id, digest, sub, title), tasks_dir=REPO_ROOT / "memory" / "tasks"
        ).to_dict()
        if preview.get("result_type") != "would_create":
            skipped.append({"id": sub.id, "title": sub.title, "reason": "task_draft_invalid"})
            continue
        eligible[sub.id] = title
    result: dict[str, Any] = {
        "result_type": "goal_approved",
        "goal_id": goal_id,
        "goal": goal,
        "command": command,
        "digest": digest,
        "policy_version": verdict.policy_version,
        "ok": False,
        "reason": "",
        "created": [],
        "skipped": skipped,
        "budget_cents": ledger.budget_cents,
    }
    if not eligible:
        # Nothing is approved, so nothing is recorded.
        result["reason"] = "goal_no_task_to_create"
        return result
    # task-0243: the record of this approval goes to the ledger before the first task. A record left by
    # an earlier approval that wrote no task is reused only when all five fields are the same.
    approval = goal_budget.approval_record(digest, verdict.policy_version, list(eligible), ledger.budget_cents)
    result.update(warning=approval["warning"],
                  warning_cents=len(eligible) * goal_budget.WARNING_CENTS_PER_TASK)
    decision = goal_budget.approval_decision(ledger, approval)
    if decision == "mismatch":
        return dict(_error_payload("goal_approval_record_mismatch"), goal_id=goal_id)
    if decision == "multiple":
        return dict(_error_payload("goal_approval_record_multiple"), goal_id=goal_id)
    if decision == "write":
        written_ok, written_reason, _after = lock.append("approval_recorded", approval, command)
        if not written_ok:
            return dict(_error_payload(written_reason), goal_id=goal_id)
    result["approval_record"] = "reused" if decision == "reuse" else "written"
    created: dict[str, str] = {}
    for sub in plan.tasks:
        if sub.id not in eligible:
            continue
        draft = _goal_task_draft(goal, goal_id, digest, sub, eligible[sub.id])
        if sub.depends_on:
            draft["goal_depends_on"] = ",".join(created[dep] for dep in sub.depends_on)
        written = write_task_file(draft).to_dict()
        if written.get("result_type") != "created":
            # The tasks already written stay; the goal now counts as approved, so the Owner sees which.
            result["reason"] = f"goal_task_not_created:{sub.id}:{written.get('reason') or written.get('result_type')}"
            return result
        created[sub.id] = str(written.get("task_id") or "")
        result["created"].append({
            "id": sub.id,
            "task_id": created[sub.id],
            "title": eligible[sub.id],
            "depends_on": [created[dep] for dep in sub.depends_on],
            "read_only": sub.mode == "read_only",
        })
    result["ok"] = True
    return result


def _goal_brief_for(task_file: Path) -> tuple[Any, str, str]:
    """task-0229: (brief, Owner goal text, "") for a task made from a goal plan, (None, "", "") for
    any other task, or (None, "", reason) when the record's brief cannot be used: the record is
    unreadable, the brief section is missing or malformed, it does not match its own digest, or it
    names another goal, sub-task or plan than the record's link fields. Reads only the task record;
    the plan file is not needed after the approval."""

    fields, error = _read_goal_fields(task_file)
    if error:
        return None, "", error
    if not fields:
        return None, "", ""
    try:
        text = task_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None, "", "goal_task_record_unreadable"
    bundle, reason = _parse_goal_brief(text)
    if bundle is None:
        return None, "", reason
    if (
        bundle["goal_id"] != fields["goal_id"]
        or bundle["goal_task"] != fields["goal_task"]
        or bundle["plan_sha256"] != fields["goal_plan_sha256"]
        or bundle["approval_command"] != f"/goal {fields['goal_id']} approve"
    ):
        return None, "", "goal_brief_mismatch"
    brief = claude_worker.GoalBrief(
        goal_id=bundle["goal_id"],
        goal_task=bundle["goal_task"],
        plan_sha256=bundle["plan_sha256"],
        approval_command=bundle["approval_command"],
        title=bundle["title"],
        purpose=bundle["purpose"],
        worker_request=bundle["worker_request"],
        acceptance=tuple(bundle["acceptance"]),
        paths=tuple(bundle["paths"]),
    )
    return brief, bundle["goal"], ""


def _goal_dependency_error(task_file: Path) -> str:
    """task-0229: "" when every task this goal task depends on is DONE, else the reason naming the
    first one that is not. A task without the goal link has no dependency."""

    fields, error = _read_goal_fields(task_file)
    if error:
        return error
    for dep in filter(None, (fields.get("goal_depends_on") or "").split(",")):
        dep_file = REPO_ROOT / "memory" / "tasks" / f"{dep}.md"
        status = (_read_task_metadata(dep_file) or {}).get("status", "") if dep_file.is_file() else ""
        if status != "DONE":
            return f"goal_dependency_not_done:{dep}:{status or 'missing'}"
    return ""


def _format_goal_approve_reply(result: dict[str, Any]) -> str:
    """task-0229: what `/goal <goal-id> approve` made and what it left out."""

    created = result.get("created") or []
    skipped = result.get("skipped") or []
    lines = [
        f"🗂️ 목표 계획 승인 `{result.get('goal_id')}` (계획 hash `{str(result.get('digest'))[:12]}`, "
        f"판정 `{result.get('policy_version')}`)",
        f"- 목표: {_discord_safe(str(result.get('goal') or ''))[:200]}",
    ]
    if result.get("budget_cents") is not None:
        # task-0243: the budget this approval was recorded with.
        record_note = {"written": " · 승인 기록을 예산 장부에 남김", "reused": " · 예산 장부의 같은 승인 기록을 다시 씀"}.get(
            str(result.get("approval_record") or ""), "")
        lines.append(f"- 예산: {goal_budget.format_cents(int(result['budget_cents']))}{record_note}")
        if result.get("warning"):
            lines.append(
                f"⚠️ 예산이 만들 task {int(result.get('warning_cents') or 0) // goal_budget.WARNING_CENTS_PER_TASK}개 × $2.50 = "
                f"{goal_budget.format_cents(int(result.get('warning_cents') or 0))}보다 작습니다. 경고만 하고 승인했습니다."
            )
    if created:
        lines.append(f"- 만든 TODO task {len(created)}개 (실행하지 않았습니다):")
        for item in created:
            deps = ", ".join(item.get("depends_on") or []) or "없음"
            mode = " · 읽기 전용" if item.get("read_only") else ""
            lines.append(f"  · {item.get('id')} → `{item.get('task_id')}`{mode} · 선행: {deps}")
    if skipped:
        lines.append(f"- task로 만들지 않은 하위 작업 {len(skipped)}개:")
        for item in skipped:
            lines.append(
                f"  · {item.get('id')} {_discord_safe(str(item.get('title') or ''))[:60]}"
                f" ({_goal_skip_label(_discord_safe(str(item.get('reason') or '')))})"
            )
    if not result.get("ok"):
        lines.append(f"⚠️ reason: `{_discord_safe(str(result.get('reason') or ''))}`")
    if created:
        lines.append(
            "▶️ 실행은 task마다 `/go <task-id>`입니다. 선행 task가 DONE이 아니면 `/go`를 거절하고, "
            "main 반영은 지금처럼 `/go <task-id> accept`로만 합니다."
        )
    return _fit_message("\n".join(lines))


# ---------------------------------------------------------------------------
# task-0241: read-only progress of one goal
# ---------------------------------------------------------------------------
GOAL_STATUS_TITLE_CHARS = 50


def _goal_task_read_only(task_id: str) -> bool:
    """task-0254: whether /go would run this task read-only, from its title as /go reads it
    (claude_worker.is_read_only_request). An unreadable record counts as not read-only."""

    task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
    try:
        title = (_read_task_metadata(task_file) or {}).get("title", "") if task_file.is_file() else ""
    except (OSError, UnicodeDecodeError):
        return False
    return claude_worker.is_read_only_request(title)


def _goal_next_command(goal_id: str, rows: list[dict[str, str]], approved: bool) -> str:
    """task-0241: the one Owner command that comes next in plan order, or what is waited on. Only
    names a command; nothing is run or changed here."""

    if not approved:
        # task-0241 repair 1: approve makes a task only for an auto sub-task with a registered kind.
        if any(row.get("verdict") == policy_gate.AUTO and row.get("kind_registered") for row in rows):
            return (f"`/goal {goal_id} approve` (승인 전입니다. auto 판정이고 등록된 작업 종류인 하위 작업만 "
                    "TODO task가 됩니다)")
        return ("auto 판정이고 등록된 작업 종류인 하위 작업이 없어 승인으로 만들 task가 없습니다. "
                "하위 작업은 Owner가 따로 지시합니다")
    linked = [row for row in rows if row.get("task_id")]
    for row in linked:
        task_id, status = row["task_id"], row.get("status", "")
        if status == "NEEDS_APPROVAL":
            return f"`/go {task_id} accept` 또는 `/go {task_id} reject` (최종 확인 대기)"
        if status == "DOING":
            return f"`{task_id}` 실행 중(DOING)입니다. 결과를 기다립니다. Worker 없이 멈췄으면 `/go {task_id} recover`"
        if status == "FAILED":
            # task-0254 (D3-10): /go refuses resume for a read-only task (resume_not_for_read_only).
            if _goal_task_read_only(task_id):
                return f"`/go {task_id}` (다시 실행 · 읽기 전용 task는 resume이 없습니다)"
            return f"`/go {task_id}` (다시 실행) 또는 `/go {task_id} resume` (실패한 변경을 이어서)"
        if status == "TODO" and not _goal_dependency_error(REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"):
            return f"`/go {task_id}`"
    if linked and all(row.get("status") == "DONE" for row in linked):
        return "연결된 task가 모두 DONE입니다"
    return "바로 보낼 명령이 없습니다 (선행 task가 DONE이 아니거나 다른 상태입니다)"


def _run_goal_status(goal_id: str) -> dict[str, Any]:
    """task-0241: `/goal <goal-id> status`, the progress of one goal. Reads the plan file (judged
    again with the current Policy Gate, as approve does) and the task records linked to the goal.
    Writes nothing: no task, no status change, no lock, no lead or Worker call. After an approval the
    plan file is not needed, so the linked tasks are still shown when it is gone."""

    record, plan, plan_reason = _load_goal_plan(goal_id)
    linked = _goal_task_ids(goal_id)
    unreadable = linked.pop("?", "")
    all_linked = dict(linked)
    if plan is None and not linked and not unreadable:
        payload = _error_payload(plan_reason)
        if plan_reason == "goal_plan_failed_record":
            # task-0242: a failed plan still cost its lead call; the refusal shows that usage.
            payload.update(goal_id=goal_id, goal_usage=_goal_usage(goal_id, set()))
        return payload
    tasks_dir = REPO_ROOT / "memory" / "tasks"

    def task_meta(task_id: str) -> dict[str, str]:
        path = tasks_dir / f"{task_id}.md"
        return (_read_task_metadata(path) or {}) if path.is_file() else {}

    rows: list[dict[str, str]] = []
    result: dict[str, Any] = {"result_type": "goal_status", "goal_id": goal_id, "plan_reason": plan_reason}
    if plan is not None and record is not None:
        verdict = policy_gate.judge_plan(plan, str(record["goal"]))
        result.update(goal=str(record["goal"]), digest=goal_plan.plan_digest(plan), policy_version=verdict.policy_version)
        for sub_id in plan.order:
            sub = plan.task(sub_id)
            judged = verdict.of(sub_id)
            task_id = linked.pop(sub_id, "")
            rows.append({
                "id": sub_id,
                "title": sub.title,
                "verdict": judged.verdict if judged else "unjudged",
                "kind_registered": bool(sub.kind and claude_worker.work_kind_by_name(sub.kind)),
                "task_id": task_id,
                "status": (task_meta(task_id).get("status") or "unknown") if task_id else "",
            })
    for sub_id, task_id in sorted(linked.items()):
        # A linked task the plan does not name (or every linked task when the plan file is gone).
        meta = task_meta(task_id)
        rows.append({"id": sub_id, "title": meta.get("title", ""), "verdict": "", "task_id": task_id,
                     "status": meta.get("status") or "unknown"})
    approved = any(row.get("task_id") for row in rows) or bool(unreadable)
    result.update(rows=rows, approved=approved, unreadable=unreadable,
                  next=_goal_next_command(goal_id, rows, approved),
                  usage=_goal_usage(goal_id, {str(row["task_id"]) for row in rows if row.get("task_id")}))
    # task-0243: the budget ledger and how its approval record stands against the task records. Reads
    # only: no lock, no write, nothing repaired.
    ledger = goal_budget.read_ledger(GOAL_BUDGET_DIR, goal_id, REPO_ROOT)
    approval = goal_budget.approval_state(ledger, all_linked, unreadable, str(result.get("digest") or ""),
                                          str(result.get("policy_version") or ""))
    result["budget"] = {
        "state": ledger.state,
        "reason": ledger.reason,
        "budget_cents": ledger.budget_cents,
        "changes": len(ledger.budget_events),
        "history": [{key: entry.get(key) for key in ("at", "event", "amount_cents", "previous_cents")}
                    for entry in ledger.budget_events[-GOAL_BUDGET_HISTORY_LINES:]],
        "approval": approval,
    }
    if ledger.state == "ok":
        # task-0244: what the goal's AI calls spent, and whether a new call would be blocked.
        block, block_detail = goal_budget.call_block(ledger, claude_worker.USAGE_LOG)
        result["budget"].update(spend=goal_budget.spend_summary(ledger), block=block, block_detail=block_detail)
    plain_next = str(result["next"])
    result["next"] = _goal_budget_next(goal_id, plain_next, approved, ledger.state, approval,
                                       str(result["budget"].get("block") or ""))
    if ledger.state == "ok" and not result["budget"].get("block") and result["next"] == plain_next:
        # task-0252 (Owner decision D3-7 A): the /go the status names is judged by the same check /go runs.
        result["next"] = _goal_run_check_next(goal_id, rows, approved, plain_next)
    return result


def _goal_run_check_next(goal_id: str, rows: list[dict[str, Any]], approved: bool, next_command: str) -> str:
    """task-0252: the next command once the run check of /go (goal_budget.run_check) is applied to the
    task _goal_next_command named. A TODO task or a FAILED one whose run the budget left cannot cover
    gets the raise first; a FAILED task that can only resume gets resume alone. Reads only.

    A FAILED read-only task is judged on its plain /go alone; _goal_next_command names no resume for it
    (task-0254, D3-10)."""

    if not approved:
        return next_command
    for row in (row for row in rows if row.get("task_id")):
        task_id, status = str(row["task_id"]), row.get("status", "")
        if status in ("NEEDS_APPROVAL", "DOING"):
            return next_command  # accept, reject, waiting and recover make no AI call
        task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
        if status == "TODO" and _goal_dependency_error(task_file):
            continue
        if status not in ("TODO", "FAILED"):
            continue
        try:
            title = (_read_task_metadata(task_file) or {}).get("title", "") if task_file.is_file() else ""
        except (OSError, UnicodeDecodeError):
            return next_command
        read_only = claude_worker.is_read_only_request(title)

        def check(kind: str) -> dict[str, Any]:
            return goal_budget.run_check(GOAL_BUDGET_DIR, goal_id, REPO_ROOT, claude_worker.USAGE_LOG, kind)

        plain = check(_go_run_kind("", read_only, False))
        cents = goal_budget.format_cents
        if status == "FAILED" and not read_only:
            if plain["reason"] != goal_budget.RUN_SHORT:
                return next_command
            resumed = check("resume")
            if not resumed["reason"]:
                return (f"`/go {task_id} resume` (실패한 변경을 이어서) · 다시 실행(`/go {task_id}`)은 "
                        f"{cents(plain['need_cents'])}가 필요하고 남은 예산은 {cents(plain['left_cents'])}입니다")
            if resumed["reason"] != goal_budget.RUN_SHORT:
                return next_command
            return (f"`/goal {goal_id} budget <지금보다 큰 총액>` (남은 예산 {cents(plain['left_cents'])}로는 "
                    f"`/go {task_id}`({cents(plain['need_cents'])})도 `/go {task_id} resume`"
                    f"({cents(resumed['need_cents'])})도 시작하지 않습니다. 올린 뒤 {next_command})")
        if plain["reason"] == goal_budget.RUN_SHORT:
            return (f"`/goal {goal_id} budget <지금보다 큰 총액>` (남은 예산 {cents(plain['left_cents'])}로는 "
                    f"`/go {task_id}`({cents(plain['need_cents'])})를 시작하지 않습니다. 올린 뒤 {next_command})")
        return next_command
    return next_command


# task-0243: how many budget changes /goal <goal-id> status shows, newest last.
GOAL_BUDGET_HISTORY_LINES = 5
GOAL_APPROVAL_CHANGE_LABELS = {"budget_cents": "예산", "plan_sha256": "계획 hash", "policy_version": "판정 버전"}


def _goal_budget_next(goal_id: str, next_command: str, approved: bool, ledger_state: str, approval: dict[str, Any],
                      block: str = "") -> str:
    """task-0243: the next command once the budget is taken into account. A partial or mismatched
    approval, or an approval record whose conditions changed, leaves no command: the Owner decides.
    task-0244: so does a block of the goal's AI calls, for a command that would make one (accept and
    reject make none and are still offered). A ledger that cannot be read is such a block; an approved
    goal without a ledger is pointed to the budget command first, since its calls need one."""

    makes_call = next_command.startswith("`/go ") and "accept" not in next_command
    if makes_call and ledger_state in ("corrupt", "unreadable"):
        block = block or "goal_budget_ledger_invalid"
    if makes_call and ledger_state == "missing" and approved:
        return (f"`/goal {goal_id} budget <USD>` (이 목표에 예산이 없어 AI 호출이 막힙니다. 정한 뒤 "
                f"{next_command})")
    if block and makes_call:
        return "바로 보낼 명령이 없습니다 (이 목표의 AI 호출이 막혀 있습니다 · 자동 복구 없음 · Owner 판단 필요)"
    state = approval.get("state")
    if state in ("partial", "mismatch"):
        return "바로 보낼 명령이 없습니다 (승인 기록과 task 기록이 어긋납니다 · Owner 판단 필요, 자동으로 다시 만들지 않습니다)"
    if state == "recorded_only" and approval.get("conditions_changed"):
        return "바로 보낼 명령이 없습니다 (승인 기록과 지금 조건이 달라 다시 승인하면 거절됩니다 · Owner 판단 필요)"
    if not approved and next_command.startswith(f"`/goal {goal_id} approve`"):
        if ledger_state == "missing":
            return f"`/goal {goal_id} budget <USD>` (예산이 없으면 승인할 수 없습니다. 정한 뒤 `/goal {goal_id} approve`)"
        if ledger_state != "ok":
            return "바로 보낼 명령이 없습니다 (예산 장부를 읽을 수 없어 승인할 수 없습니다 · Owner 판단 필요)"
    return next_command


def _goal_budget_lines(result: dict[str, Any]) -> list[str]:
    """task-0243: the budget and approval record lines of `/goal <goal-id> status`."""

    budget = result.get("budget") or {}
    if not budget:
        return []
    goal_id = result.get("goal_id")
    lines: list[str] = []
    state = budget.get("state")
    if state == "ok":
        spend = budget.get("spend") or {}
        cents = goal_budget.format_cents
        over = f" · 예약액 초과 {cents(int(spend['over_reserve_cents']))}" if spend.get("over_reserve_cents") else ""
        lines.append(f"- 예산: {cents(int(budget['budget_cents']))} (지정·증액 {budget.get('changes')}회) · "
                     f"사용 {cents(int(spend.get('spent_cents', 0)))}(정산 {spend.get('settled_calls', 0)}회 "
                     f"{cents(int(spend.get('settled_cents', 0)))}, 미확정 {spend.get('unsettled_calls', 0)}회 "
                     f"{cents(int(spend.get('unsettled_cents', 0)))}){over} · 남음 {cents(max(0, int(spend.get('left_cents', 0))))} · "
                     "팀장 계획 비용은 예산에서 제외")
        if budget.get("block"):
            lines.append(f"⚠️ AI 호출 차단: `{_discord_safe(str(budget['block']))}`"
                         + (f" ({_discord_safe(str(budget.get('block_detail') or ''))})" if budget.get("block_detail") else "")
                         + " · 자동 복구 없음 · Owner 판단 필요")
        parts = []
        for entry in budget.get("history") or []:
            at = str(entry.get("at") or "").replace("T", " ")[:16]
            if entry.get("event") == "budget_raise":
                parts.append(f"{at} 증액 {goal_budget.format_cents(int(entry['previous_cents']))}→"
                             f"{goal_budget.format_cents(int(entry['amount_cents']))}")
            else:
                parts.append(f"{at} 지정 {goal_budget.format_cents(int(entry['amount_cents']))}")
        if parts:
            lines.append("- 예산 이력(UTC): " + " · ".join(parts))
    elif state == "missing":
        if result.get("approved"):
            lines.append(f"- 예산: 없음 (예산 기능 전에 승인된 목표입니다. `/goal {goal_id} budget <USD>`로 처음 정할 수 있습니다) · "
                         "팀장 계획 비용은 예산에서 제외")
        else:
            lines.append(f"- 예산: 없음. `/goal {goal_id} budget <USD>`로 정해야 승인할 수 있습니다 · 팀장 계획 비용은 예산에서 제외")
    else:
        lines.append(f"⚠️ 예산 장부를 읽을 수 없습니다(`{_discord_safe(str(state))}:{_discord_safe(str(budget.get('reason') or ''))}`). "
                     "승인할 수 없고 자동으로 고치지 않습니다 · Owner 판단 필요 · 팀장 계획 비용은 예산에서 제외")
    approval = budget.get("approval") or {}
    status_of = {str(row.get("task_id")): str(row.get("status") or "") for row in result.get("rows") or [] if row.get("task_id")}
    eligible = list(approval.get("eligible") or [])
    whole = f"하위 작업 {len(eligible)}개({', '.join(eligible)})"
    created = [f"{sub} → `{task}` {status_of.get(task, 'unknown')}" for sub, task in approval.get("created") or []]
    kind = approval.get("state")
    if kind == "legacy":
        lines.append("- 승인 기록: 없음 (예산 기능 전에 승인된 목표)")
    elif kind == "consistent":
        lines.append(f"- 승인 기록: 일치 · {whole} 모두 task가 있습니다")
    elif kind == "recorded_only":
        changed = [GOAL_APPROVAL_CHANGE_LABELS.get(name, name) for name in approval.get("conditions_changed") or []]
        tail = (f" · 승인 기록 뒤 바뀜: {', '.join(changed)} → 다시 승인하면 거절됩니다 · Owner 판단 필요" if changed
                else f" · 같은 조건이면 `/goal {goal_id} approve`로 다시 승인할 수 있습니다")
        lines.append(f"- 승인 기록: 기록만 있고 task 없음 · {whole}{tail}")
    elif kind in ("partial", "mismatch"):
        lines.append(f"- 승인 기록: {'일부 생성' if kind == 'partial' else '불일치'} · Owner 판단 필요 (자동으로 다시 만들지 않습니다)")
        if approval.get("records", 0) > 1:
            lines.append(f"  · 예산 장부의 승인 기록이 {approval['records']}개입니다")
        else:
            lines.append(f"  · 승인 기록의 {whole}")
            lines.append("  · 생성됨: " + (", ".join(created) if created else "없음"))
            lines.append("  · 생성되지 않음: " + (", ".join(approval.get("missing") or []) or "없음"))
        for sub, task in approval.get("extra") or []:
            lines.append(f"  · 승인 기록 밖 task: {sub} → `{task}`")
        if approval.get("unreadable"):
            lines.append(f"  · 읽을 수 없는 task 기록: `{_discord_safe(str(approval['unreadable']))}`")
    return lines


# task-0242: /goal <goal-id> status reads the usage log; a log larger than this is not read.
GOAL_USAGE_LOG_MAX_BYTES = 20_000_000
GOAL_USAGE_STAGE_LABELS = (("lead_goal", "팀장"), ("worker", "Worker"), ("reviewer", "Reviewer"))


def _usage_cost(entry: dict[str, Any]) -> float | None:
    cost = entry.get("cost_usd")
    return float(cost) if isinstance(cost, (int, float)) and not isinstance(cost, bool) else None


def _goal_plan_file_usage(goal_id: str) -> dict[str, Any]:
    """task-0242: the lead usage a plan file (or a failed plan's record) holds, {} when there is none
    or the file cannot be read. Same checks as _load_goal_plan for the file itself; writes nothing."""

    try:
        claude_worker._ensure_outside_repo(GOAL_PLAN_DIR, REPO_ROOT)
        path = GOAL_PLAN_DIR / f"{goal_id}.json"
        if not path.is_file() or path.stat().st_size > GOAL_PLAN_FILE_MAX_BYTES:
            return {}
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError, claude_worker.StageFailure):
        return {}
    if not isinstance(record, dict) or record.get("goal_id") != goal_id:
        return {}
    usage = record.get("usage")
    return dict(usage, stage="lead_goal") if isinstance(usage, dict) and usage else {}


def _goal_usage(goal_id: str, task_ids: set[str]) -> dict[str, Any]:
    """task-0242: the usage of one goal, read from the usage log. A line counts when it carries this
    goal_id, or when it carries no goal_id and its task is linked to the goal (lines written before
    task-0242). Each line counts once. The lead's plan call comes from the log, or from the plan file
    when the log has no lead_goal line for the goal (plans made before task-0242). A call without a
    cost is counted apart, never as 0. A missing or unreadable log gives available False. Reads only."""

    log = claude_worker.USAGE_LOG
    try:
        if not log.is_file():
            return {"available": False, "reason": "usage_log_missing"}
        if log.stat().st_size > GOAL_USAGE_LOG_MAX_BYTES:
            return {"available": False, "reason": "usage_log_too_large"}
        text = log.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {"available": False, "reason": "usage_log_unreadable"}
    entries: list[dict[str, Any]] = []
    bad_lines = 0
    for raw in text.splitlines():
        if not raw.strip():
            continue
        try:
            line = json.loads(raw)
        except (ValueError, RecursionError):
            bad_lines += 1
            continue
        if not isinstance(line, dict):
            bad_lines += 1
            continue
        line_goal, line_task = line.get("goal_id"), line.get("task_id")
        if not isinstance(line_goal, (str, type(None))) or not isinstance(line_task, (str, type(None))):
            # task-0242 repair 1: a goal_id or task_id that is not text is an unreadable line, never an error.
            bad_lines += 1
            continue
        if line_goal == goal_id or (not line_goal and line_task in task_ids):
            entries.append(line)
    if not any(entry.get("stage") == "lead_goal" for entry in entries):
        planned = _goal_plan_file_usage(goal_id)
        if planned:
            entries.append(planned)
    stages: dict[str, dict[str, Any]] = {}
    by_task: dict[str, dict[str, Any]] = {}
    for entry in entries:
        cost = _usage_cost(entry)
        buckets = [stages.setdefault(str(entry.get("stage") or "?"), {"calls": 0, "cost": 0.0, "unknown": 0})]
        task_id = entry.get("task_id")
        if isinstance(task_id, str) and task_id in task_ids:
            buckets.append(by_task.setdefault(str(task_id), {"calls": 0, "cost": 0.0, "unknown": 0}))
        for bucket in buckets:
            bucket["calls"] += 1
            if cost is None:
                bucket["unknown"] += 1
            else:
                bucket["cost"] += cost
    return {
        "available": True,
        "calls": len(entries),
        "total": sum(bucket["cost"] for bucket in stages.values()),
        "unknown": sum(bucket["unknown"] for bucket in stages.values()),
        "stages": stages,
        "by_task": by_task,
        "unreadable_lines": bad_lines,
    }


def _goal_usage_lines(usage: dict[str, Any]) -> list[str]:
    """task-0242: the usage lines of a goal for Discord: the total and each stage, the calls without a
    cost apart, and unreadable log lines as a warning."""

    if not usage:
        return []
    if not usage.get("available"):
        return [f"- 사용량: 확인 불가(`{_discord_safe(str(usage.get('reason') or ''))}`). 0으로 보지 않습니다."]
    if not usage.get("calls"):
        lines = ["- 사용량(API 환산 추정): 기록된 호출 없음"]
    else:
        stages = usage.get("stages") or {}
        labels = dict(GOAL_USAGE_STAGE_LABELS)
        order = [name for name, _ in GOAL_USAGE_STAGE_LABELS if name in stages] + sorted(
            name for name in stages if name not in labels)
        parts = [f"{_discord_safe(labels.get(name, name))} {stages[name]['calls']}회 ${stages[name]['cost']:.2f}"
                 for name in order]
        line = f"- 사용량(API 환산 추정): 합계 ${usage.get('total', 0.0):.2f} · " + " · ".join(parts)
        if usage.get("unknown"):
            line += f" · 비용 정보 없음 {usage['unknown']}건(합계에 넣지 않음)"
        lines = [line]
    if usage.get("unreadable_lines"):
        lines.append(f"⚠️ 사용량 기록에서 읽지 못한 줄 {usage['unreadable_lines']}개는 합계에 넣지 않았습니다.")
    return lines


def _format_goal_status_reply(result: dict[str, Any]) -> str:
    """task-0241: one message of at most 2000 characters for `/goal <goal-id> status`."""

    rows = result.get("rows") or []
    if result.get("digest"):
        head = (f"📋 목표 진행 상황 `{result.get('goal_id')}` (계획 hash `{str(result.get('digest'))[:12]}`, "
                f"판정 `{result.get('policy_version')}`)")
    else:
        head = f"📋 목표 진행 상황 `{result.get('goal_id')}`"
    lines = [head]
    if result.get("goal"):
        lines.append(f"- 목표: {_discord_safe(str(result.get('goal')))[:200]}")
    linked_count = sum(1 for row in rows if row.get("task_id"))
    lines.append(f"- 승인: {'승인됨, 연결된 task ' + str(linked_count) + '개' if result.get('approved') else '승인 전'}")
    lines.append(f"- 하위 작업 {len(rows)}개:")
    for row in rows:
        title = _discord_safe(str(row.get("title") or ""))[:GOAL_STATUS_TITLE_CHARS]
        verdict = f" [{row['verdict']}]" if row.get("verdict") else ""
        task = f" → `{row['task_id']}` {row.get('status')}" if row.get("task_id") else " → task 없음"
        spent = ((result.get("usage") or {}).get("by_task") or {}).get(str(row.get("task_id") or ""))
        if spent:
            # task-0242: what the linked task's calls cost so far.
            task += f" · ${spent['cost']:.2f}" + (f", 비용 정보 없음 {spent['unknown']}건" if spent["unknown"] else "")
        elif row.get("task_id") and (result.get("usage") or {}).get("available"):
            # task-0242 self-review: a linked task without a recorded call says so, instead of showing nothing.
            task += " · 기록된 호출 없음"
        lines.append(f"  · {row.get('id')} {title}{verdict}{task}")
    if result.get("plan_reason"):
        lines.append(f"⚠️ 계획 파일을 읽지 못했습니다(`{_discord_safe(str(result.get('plan_reason')))}`). "
                     "task 기록에서 찾은 task만 보입니다.")
    if result.get("unreadable"):
        lines.append(f"⚠️ 읽을 수 없는 task 기록이 있습니다: `{_discord_safe(str(result.get('unreadable')))}`")
    tail = [
        *_goal_budget_lines(result),
        *_goal_usage_lines(result.get("usage") or {}),
        f"▶️ 다음: {result.get('next')}",
        "ℹ️ 읽기만 했습니다. task 생성, 상태 변경, 실행은 하지 않았습니다.",
    ]
    return _fit_head_tail(lines, tail)


def _run_goal_job(goal: str) -> dict[str, Any]:
    """task-0225: ask the read-only lead for a goal plan and judge it with the Policy Gate. A dry run:
    no task file is written, no Worker is called and nothing is queued. The only write is the plan
    file, or for a failed plan its failure record (task-0226), outside the repository."""

    created_at = datetime.now(UTC)
    goal_id = "goal-" + created_at.strftime("%Y%m%d-%H%M%S-%f")[:-3]
    planned = claude_lead.run_goal_plan(goal)
    # task-0242: the plan call, a failed one included, goes into the usage log under this goal id.
    claude_worker.record_usage(planned.call_usage, goal_id=goal_id)
    result: dict[str, Any] = {
        "result_type": "goal_result",
        "goal_id": goal_id,
        "goal": goal,
        "ok": planned.ok,
        "reason": planned.reason,
        "usage": planned.usage,
    }
    if not planned.ok or planned.plan is None or planned.verdict is None:
        # As for /work: only the reason code, never the model's answer text. task-0226: a failure
        # record without the answer text is kept next to the plan files, so a failure can be traced.
        result["failure_path"] = _write_goal_plan_file({
            "goal_id": goal_id,
            "created_at": created_at.strftime("%Y-%m-%d %H:%M UTC"),
            "goal": goal,
            "dry_run": True,
            "executed": False,
            "ok": False,
            "reason": planned.reason,
            "usage": planned.usage,
        })
        return result
    plan = planned.plan
    result["plan"] = plan.to_dict()
    result["stages"] = plan.stages()
    result["verdict"] = planned.verdict.to_dict()
    result["digest"] = planned.digest
    result["allowed_paths"] = {
        task.id: (claude_worker.work_kind_by_name(task.kind).allowed_prefix if task.kind else None)
        for task in plan.tasks
    }
    record = {
        "goal_id": goal_id,
        "created_at": created_at.strftime("%Y-%m-%d %H:%M UTC"),
        "goal": goal,
        "dry_run": True,
        "executed": False,
        "plan_version": plan.version,
        "plan_sha256": planned.digest,
        "plan": result["plan"],
        "stages": result["stages"],
        "verdict": result["verdict"],
        "usage": planned.usage,
    }
    result["plan_path"] = _write_goal_plan_file(record)
    return result


def _run_work(command_text: str) -> dict[str, Any]:
    """Prepare one task of a registered Worker kind. Creates a TODO task; nothing runs yet."""

    request = command_text.strip()[len("/work"):].strip()
    if not request:
        return _error_payload("usage:/work <요청>")
    if claude_worker.is_read_only_request(request):
        # task-0201: a read-only check needs no kind and no lead plan. The plan reply is judged from
        # the created title, the same text /go judges, so both always agree.
        created = _run_task_pipeline(f"/task {request}")
        if created.get("result_type") != "success":
            return created
        task_id = created["task_id"]
        title = (_read_task_metadata(REPO_ROOT / "memory" / "tasks" / f"{task_id}.md") or {}).get("title", "")
        if not claude_worker.is_read_only_request(title):
            # Not expected (the title is the /work text). No plan is shown, but the TODO task just made
            # stays and a /go on it would run as an edit, so the reason names it for the Owner.
            return {"result_type": "error", "reason": f"read_only_title_mismatch:{task_id}", "task_id": task_id}
        return {"result_type": "work_planned", "task_id": task_id, "request": request, "read_only": True}
    kind = claude_worker.select_work_kind(request)
    if kind is None:
        # task-0183: no kind marker, so the read-only lead plans it in the background (on_message).
        return {"result_type": "lead_started", "request": request}
    created = _run_task_pipeline(f"/task {request}")
    if created.get("result_type") != "success":
        return created
    return {
        "result_type": "work_planned",
        "task_id": created["task_id"],
        "request": request,
        "work_kind": kind.name,
        "allowed_paths": kind.allowed_prefix,
        "test_command": " ".join(kind.test_command[1:]),
    }


def _run_go(command_text: str) -> dict[str, Any]:
    """Owner approval for one prepared task: TODO (or FAILED, as a retry) -> DOING.

    task-0144: `/go <task-id> resume` (FAILED only) carries the latest failed attempt's
    changes onto a new attempt from the current main instead of starting over.

    task-0151: `/go <task-id> accept` (FAILED at qa_unverified_owner_review, or task-0220
    NEEDS_APPROVAL at the final approval) takes the recorded candidate after the Owner has
    checked it. Here it only checks the record and takes the lock; the status stays as it is
    until the job has re-run QA.
    """

    parts = command_text.strip().split()
    # task-0220: everything after `revise` is the Owner's instruction, verbatim.
    instruction = ""
    if len(parts) >= 3 and parts[2] == "revise":
        pieces = command_text.strip().split(None, 3)
        instruction = pieces[3].strip() if len(pieces) == 4 else ""
        if not instruction:
            return _error_payload("usage:/go <task-id> revise <지시>")
        if len(instruction) > REVISE_INSTRUCTION_MAX_CHARS:
            return _error_payload("revise_instruction_too_long")
        parts = parts[:3]
    if (
        len(parts) not in (2, 3)
        or parts[0] != "/go"
        or not TASK_ID_PATTERN.fullmatch(parts[1].strip().lower())
        or (len(parts) == 3 and parts[2] not in ("resume", "accept", "reject", "revise", "recheck", "recover"))
    ):
        return _error_payload("usage:/go <task-id> [resume|accept|reject|revise <지시>|recheck|recover]")
    resume = len(parts) == 3 and parts[2] == "resume"
    task_id = parts[1].strip().lower()
    task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
    if not task_file.is_file():
        return {"result_type": "not_found", "task_id": task_id}
    metadata = _read_task_metadata(task_file) or {}
    status = metadata.get("status", "")
    request = metadata.get("title", "")
    # task-0164: the kind is settled from the title before anything is locked or written.
    work_kind = _go_work_kind(request)
    # task-0201: so is a read-only check, from the same title.
    read_only = claude_worker.is_read_only_request(request)
    # task-0229: a task made from a goal plan runs with the Owner's /goal text and the lead's brief
    # for its sub-task, both read from its own record. goal_error stops a run that would need them;
    # accept, reject and recover do not.
    goal_brief, goal_text, goal_error = _goal_brief_for(task_file)
    owner_request = goal_text if goal_brief is not None else _worker_request_for(request, metadata.get("summary", ""))
    goal_extra = {"goal_brief": goal_brief} if goal_brief is not None else {}
    if len(parts) == 3 and parts[2] == "accept":
        # task-0220: NEEDS_APPROVAL is the normal final approval; FAILED stays for a stop that left
        # entries QA could not verify. A second accept finds DONE and is refused here; two at once
        # are refused by the locks below, which are re-checked against the record in the job.
        if status not in ("FAILED", "NEEDS_APPROVAL"):
            return _error_payload(f"accept_requires_failed:{status or 'unknown'}")
        # task-0182: the same Worker-path rule as a plain /go, before the record is read.
        if _task_source_command(task_file) != "/task":
            return _error_payload("go_requires_worker_path")
        if _accept_record(task_file, status) is None:
            return _error_payload("accept_record_invalid")
        if not _acquire_worker_locks():
            return _error_payload("worker_busy")
        # The locks stay held until _run_worker_job finishes.
        return {
            "result_type": "work_started",
            "task_id": task_id,
            "request": owner_request,
            "command": command_text.strip(),
            "retry": False,
            "resume": False,
            "accept": True,
            "work_kind": work_kind,
            "audit_error": None,
        }
    if len(parts) == 3 and parts[2] in ("revise", "recheck"):
        # task-0220: only a waiting Worker candidate. Nothing is written here; the job re-reads the record.
        mode = parts[2]
        if status != "NEEDS_APPROVAL":
            return _error_payload(f"{mode}_requires_final_review:{status or 'unknown'}")
        if _task_source_command(task_file) != "/task":
            return _error_payload(f"{mode}_not_worker_path")
        if _final_review_record(task_file) is None:
            return _error_payload(f"{mode}_record_invalid")
        if goal_error:
            return _error_payload(goal_error)
        # task-0252 (stage 3, check point B): before the lock, a goal task's budget. A refusal leaves
        # NEEDS_APPROVAL, accept and reject, the record, the lock and the worktree as they are.
        budget_refusal = _go_budget_refusal(goal_brief, task_id, _go_run_kind(mode, read_only, False), mode)
        if budget_refusal is not None:
            return budget_refusal
        if not _acquire_worker_locks():
            return _error_payload("worker_busy")
        # The locks stay held until _run_worker_job finishes.
        return {
            "result_type": "work_started",
            "task_id": task_id,
            "request": owner_request,
            "command": command_text.strip(),
            "retry": False,
            "resume": False,
            "accept": False,
            "mode": mode,
            "instruction": instruction,
            "work_kind": work_kind,
            "audit_error": None,
            **goal_extra,
        }
    if len(parts) == 3 and parts[2] == "reject":
        return _run_reject(task_id, task_file, status, command_text.strip(), work_kind)
    if len(parts) == 3 and parts[2] == "recover":
        return _run_recover(task_id, task_file, status, command_text.strip(), work_kind)
    if status == "DOING":
        # task-0164: tell a running Worker from a DOING task nothing is running for. Display only:
        # the status and the record are left as they are, and nothing is recovered here.
        if _task_source_command(task_file) == "/task":
            # task-0167: a Worker-path task is judged by whether its Worker runs, not by the
            # record, which a retry leaves from the earlier attempt.
            state, _ = _worker_task_state(task_id)
            if state == "running":
                return _error_payload("worker_busy" if _worker_running() else "doing_worker_process_alive")
            return {
                "result_type": "error",
                "reason": "stalled_doing",
                "task_id": task_id,
                "previous": _previous_record(task_file),
            }
        if _worker_running():
            return _error_payload("worker_busy")
        if _read_execution_review_metadata(task_file).get("executed") is None:
            return _error_payload("doing_without_execution_record")
    if status not in ("TODO", "FAILED"):
        return _error_payload(f"status_not_startable:{status or 'unknown'}")
    if resume and status != "FAILED":
        return _error_payload(f"resume_requires_failed:{status}")
    if resume and read_only:
        # task-0201: a read-only attempt leaves no changes to carry over; a plain /go runs it again.
        return _error_payload("resume_not_for_read_only")
    # task-0182: only a task /work made (source_command /task) runs as a Worker job. A manual
    # SOP task never does, so it stays out of the Worker pipeline and Close (task-0180) never
    # meets one mid-run. Nothing is locked or written before this refusal.
    if _task_source_command(task_file) != "/task":
        return _error_payload("go_requires_worker_path")
    # task-0229: a goal task starts only with its brief intact and every prerequisite task DONE.
    if goal_error:
        return _error_payload(goal_error)
    dependency_error = _goal_dependency_error(task_file)
    if dependency_error:
        return _error_payload(dependency_error)
    # task-0252 (stage 3, check point A): before the lock, the status change and the worktree.
    budget_refusal = _go_budget_refusal(goal_brief, task_id, _go_run_kind("", read_only, resume),
                                        "resume" if resume else "")
    if budget_refusal is not None:
        return budget_refusal
    if not _acquire_worker_locks():
        return _error_payload("worker_busy")
    try:
        if status == "FAILED":
            applied, reason = _apply_task_status_transition(task_id, "FAILED", "TODO")
            if not applied:
                _release_worker_locks()
                return _error_payload(f"transition_failed:{reason}")
        applied, reason = _apply_task_status_transition(task_id, "TODO", "DOING")
        audit_error = _audit_owner_approval(
            command=command_text.strip(),
            decision="approve",
            transition_from="TODO",
            transition_to="DOING",
            applied=applied,
            reason=reason,
        )
        if not applied:
            _release_worker_locks()
            return _error_payload(f"transition_failed:{reason}")
    except Exception:
        _release_worker_locks()
        raise
    # The locks stay held until _run_worker_job finishes.
    return {
        "result_type": "work_started",
        "task_id": task_id,
        # task-0183: for a task the lead made, the Owner's /work text; the kind stays the title's.
        # task-0229: for a task made from a goal plan, the Owner's /goal text.
        "request": owner_request,
        "command": command_text.strip(),
        "retry": status == "FAILED",
        "resume": resume,
        "work_kind": work_kind,
        "read_only": read_only,
        "audit_error": audit_error,
        **goal_extra,
    }


RECOVER_SUMMARY = "recover:stalled_doing"
# task-0220: the Owner's revision instruction goes verbatim into a commit message and the Reviewer call.
REVISE_INSTRUCTION_MAX_CHARS = 1000


def _run_recover(task_id: str, task_file: Path, status: str, command: str, work_kind: str) -> dict[str, Any]:
    """task-0167: `/go <id> recover`, the Owner's explicit recovery of a stalled Worker-path task.

    Only DOING -> FAILED, written with a failure record in one atomic write and audited like
    any /go approval and run result. Nothing is re-run. It refuses unless the Worker locks can
    be taken and the latest attempt's marker names only processes that have ended (the run's
    bot and its Worker; repair 1): a missing, unreadable or incomplete marker, a process that
    cannot be identified, or one still running, refuses it (fail closed).
    """

    if status != "DOING":
        return _error_payload(f"recover_requires_doing:{status or 'unknown'}")
    if _task_source_command(task_file) != "/task":
        return _error_payload("recover_not_worker_path")
    if not _acquire_worker_locks():
        return _error_payload("worker_busy")
    try:
        state, marker = claude_worker.worker_marker_state(task_id, repo_root=REPO_ROOT)
        if state != "gone":
            return _error_payload({"alive": "recover_worker_alive", "missing": "recover_worker_marker_missing"}.get(
                state, "recover_worker_marker_invalid"))
        previous = _previous_record(task_file)
        candidate_info = {
            "result_type": "execution_candidate",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "target": work_kind,
        }
        execution_request = _build_execution_request(candidate_info)
        execution_request["source"] = "/go"
        execution_result = {
            "result_type": "execution_result",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "executed": True,
            "success": False,
            "output_summary": RECOVER_SUMMARY,
            "error_reason": RECOVER_SUMMARY,
        }
        applied, reason = _apply_execution_result(task_id, execution_result, candidate_info, execution_request)
        audit_error = _audit_owner_approval(
            command=command,
            decision="approve",
            transition_from="DOING",
            transition_to="FAILED",
            applied=applied,
            reason=reason,
        )
        execution_audit_error = _audit_execution_result(
            task_id=task_id, source="go", execution_result=execution_result, applied=applied, reason=reason
        )
    finally:
        _release_worker_locks()
    if not applied:
        return _error_payload(f"recover_transition_failed:{reason}")
    return {
        "result_type": "recover_result",
        "task_id": task_id,
        "previous": previous,
        "marker": marker,
        "audit_error": audit_error or execution_audit_error,
    }


def _run_reject(task_id: str, task_file: Path, status: str, command: str, work_kind: str) -> dict[str, Any]:
    """task-0220: `/go <id> reject`, the Owner's refusal of a candidate waiting for final approval.

    Only NEEDS_APPROVAL -> FAILED, written with a rejection record in one atomic write and audited.
    main is not touched and the attempt's branch and worktree stay. The rejected record is not an
    accept record, so a rejected candidate cannot be accepted afterwards.

    task-0233: a task waiting in NEEDS_APPROVAL on a qa_unverified_owner_review record is rejected
    the same way; from FAILED the Owner then retries or resumes with /go as before.
    """

    if status != "NEEDS_APPROVAL":
        return _error_payload(f"reject_requires_final_review:{status or 'unknown'}")
    if _task_source_command(task_file) != "/task":
        return _error_payload("reject_not_worker_path")
    if not _acquire_worker_locks():
        return _error_payload("worker_busy")
    try:
        record = _final_review_record(task_file)
        parsed = claude_worker.parse_final_review_record(record or "")
        if parsed is None:
            parsed = claude_worker.parse_owner_review_record(_owner_review_waiting_record(task_file) or "")
        if parsed is None:
            return _error_payload("reject_record_invalid")
        rejected = claude_worker.owner_rejected_record(*parsed)
        candidate_info = {
            "result_type": "execution_candidate",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "target": work_kind,
        }
        execution_request = _build_execution_request(candidate_info)
        execution_request["source"] = "/go"
        execution_result = {
            "result_type": "execution_result",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "executed": True,
            "success": False,
            "output_summary": rejected,
            "error_reason": rejected,
        }
        applied, reason = _apply_execution_result(
            task_id, execution_result, candidate_info, execution_request,
            transition_override=("NEEDS_APPROVAL", "FAILED"),
        )
        audit_error = _audit_owner_approval(
            command=command,
            decision="reject",
            transition_from="NEEDS_APPROVAL",
            transition_to="FAILED",
            applied=applied,
            reason=reason,
        )
        execution_audit_error = _audit_execution_result(
            task_id=task_id, source="go", execution_result=execution_result, applied=applied, reason=reason
        )
    finally:
        _release_worker_locks()
    if not applied:
        return _error_payload(f"reject_transition_failed:{reason}")
    return {
        "result_type": "reject_result",
        "task_id": task_id,
        "candidate": parsed[0],
        "audit_error": audit_error or execution_audit_error,
    }


def _final_review_record(task_file: Path) -> str | None:
    """task-0220: the final-review record of a NEEDS_APPROVAL Worker task, when it is exactly one.

    Read from the task file alone, so it survives a bot restart like the candidate's branch does.
    """

    metadata = _read_task_metadata(task_file) or {}
    execution = _read_execution_review_metadata(task_file)
    record = execution.get("execution_summary", "")
    if (
        metadata.get("status") != "NEEDS_APPROVAL"
        or execution.get("executed") != "true"
        or execution.get("success") != "true"
        or claude_worker.parse_final_review_record(record) is None
    ):
        return None
    return record


def _owner_review_waiting_record(task_file: Path) -> str | None:
    """task-0233: the qa_unverified_owner_review record of a Worker task waiting in NEEDS_APPROVAL.

    Since task-0233 that stop waits in NEEDS_APPROVAL like the final approval (task-0220); a task
    stopped there earlier keeps its FAILED status and _owner_review_record alone still finds it.
    """

    metadata = _read_task_metadata(task_file) or {}
    if metadata.get("status") != "NEEDS_APPROVAL":
        return None
    return _owner_review_record(task_file)


def _accept_record(task_file: Path, status: str) -> str | None:
    """task-0220: the record accept takes for this status, or None.

    task-0233: a NEEDS_APPROVAL task may wait on either record; FAILED keeps the owner-review one.
    """

    if status == "NEEDS_APPROVAL":
        return _final_review_record(task_file) or _owner_review_waiting_record(task_file)
    return _owner_review_record(task_file)


def _owner_review_record(task_file: Path) -> str | None:
    """task-0151: the task's qa_unverified_owner_review failure record, when it is exactly one.

    The stored summary and the stored error reason must be the same string, the run must have
    executed and failed, and the string must parse as the record run_pipeline writes.
    """

    execution = _read_execution_review_metadata(task_file)
    record = execution.get("execution_summary", "")
    if (
        execution.get("executed") != "true"
        or execution.get("success") != "false"
        or record != execution.get("reason", "")
        or claude_worker.parse_owner_review_record(record) is None
    ):
        return None
    return record


def _run_worker_job(
    task_id: str,
    request: str,
    command: str,
    resume: bool = False,
    accept: bool = False,
    progress: Callable[[str], None] | None = None,
    work_kind: str | None = None,
    read_only: bool = False,
    mode: str = "",
    instruction: str = "",
    goal_brief: Any = None,
) -> dict[str, Any]:
    """Run the pipeline once and record the outcome on the task. Releases the lock.

    task-0229: goal_brief is the brief /go read for a task made from a goal plan; it goes to the
    Worker and the Reviewer unchanged. accept calls neither, so it takes none.

    task-0220: mode "revise" or "recheck" continues a candidate waiting for final approval.

    task-0201: with read_only (settled by /go from the task title), run claude_worker.run_report.

    task-0151: with accept, run claude_worker.accept_candidate instead. The Owner approval
    transition and its audit happen inside it, only after the QA checks passed again.

    task-0165: progress goes to the pipeline unchanged; it is called as each stage starts.
    """

    # task-0164: the same kind _run_go settled from the task title. task-0183: /go passes it in,
    # because a task the lead made hands the Worker the Owner's text, which may name no kind.
    if work_kind is None or claude_worker.work_kind_by_name(work_kind) is None:
        work_kind = _go_work_kind(request)
    candidate_info = {
        "result_type": "execution_candidate",
        "task_id": task_id,
        "execution_type": "claude_worker",
        "action": "claude_worker_pipeline",
        "target": work_kind,
    }

    def record(success: bool, summary: str) -> tuple[bool, str]:
        execution_request = _build_execution_request(candidate_info)
        execution_request["source"] = "/go"
        execution_result = {
            "result_type": "execution_result",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "executed": True,
            "success": success,
            "output_summary": summary,
            "error_reason": "" if success else summary,
        }
        # task-0233: a qa_unverified_owner_review stop waits for the Owner like the final approval,
        # so it is DOING -> NEEDS_APPROVAL in the same atomic write; the record itself is unchanged.
        waits = not success and claude_worker.parse_owner_review_record(summary) is not None
        applied, reason = _apply_execution_result(
            task_id, execution_result, candidate_info, execution_request,
            transition_override=("DOING", "NEEDS_APPROVAL") if waits else None,
        )
        _audit_execution_result(
            task_id=task_id, source="go", execution_result=execution_result, applied=applied, reason=reason
        )
        return applied, reason

    def record_awaiting(final_record: str) -> tuple[bool, str]:
        # task-0220: the run's record and DOING -> NEEDS_APPROVAL in one atomic write.
        execution_request = _build_execution_request(candidate_info)
        execution_request["source"] = "/go"
        execution_result = {
            "result_type": "execution_result",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "executed": True,
            "success": True,
            "output_summary": final_record,
            "error_reason": "",
        }
        applied, reason = _apply_execution_result(
            task_id, execution_result, candidate_info, execution_request,
            transition_override=("DOING", "NEEDS_APPROVAL"),
        )
        _audit_execution_result(
            task_id=task_id, source="go", execution_result=execution_result, applied=applied, reason=reason
        )
        return applied, reason

    def record_recheck_failure(summary: str) -> tuple[bool, str]:
        # task-0220: a recheck that found something ends the wait in one atomic write.
        execution_request = _build_execution_request(candidate_info)
        execution_request["source"] = "/go"
        execution_result = {
            "result_type": "execution_result",
            "task_id": task_id,
            "execution_type": "claude_worker",
            "action": "claude_worker_pipeline",
            "executed": True,
            "success": False,
            "output_summary": summary,
            "error_reason": summary,
        }
        applied, reason = _apply_execution_result(
            task_id, execution_result, candidate_info, execution_request,
            transition_override=("NEEDS_APPROVAL", "FAILED"),
        )
        _audit_execution_result(
            task_id=task_id, source="go", execution_result=execution_result, applied=applied, reason=reason
        )
        return applied, reason

    audit_errors: list[str | None] = []
    # task-0220: settled once, under the locks, from the task file.
    accept_status = ""
    # task-0233: whether a NEEDS_APPROVAL accept starts from a qa_unverified_owner_review record,
    # so its replies offer that wait's choices and not the final approval's revise and recheck.
    accept_owner_review = False
    if accept or mode:
        accept_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
        try:
            accept_status = (_read_task_metadata(accept_file) or {}).get("status", "") if accept_file.is_file() else ""
            accept_owner_review = (
                accept_status == "NEEDS_APPROVAL" and _owner_review_waiting_record(accept_file) is not None
            )
        except (OSError, UnicodeDecodeError):
            # The locks must still be released below; no status means no record, so accept refuses.
            accept_status = ""
            accept_owner_review = False

    def approve() -> tuple[bool, str]:
        # The same approval audit as /go; the transition depends on where accept started.
        if accept_status == "NEEDS_APPROVAL":
            # task-0220: the Owner's final approval of a waiting candidate.
            transition_from = "NEEDS_APPROVAL"
        else:
            transition_from = "TODO"
            applied, reason = _apply_task_status_transition(task_id, "FAILED", "TODO")
            if not applied:
                return False, reason
        applied, reason = _apply_task_status_transition(task_id, transition_from, "DOING")
        audit_errors.append(
            _audit_owner_approval(
                # task-0220: the instruction is in the commit; the audit keeps the bounded command.
                command=f"/go {task_id} revise" if mode == "revise" else command,
                decision="approve",
                transition_from=transition_from,
                transition_to="DOING",
                applied=applied,
                reason=reason,
            )
        )
        return applied, reason

    # task-0244: a goal task's AI calls go through its budget ledger; accept makes no call and a task
    # without a goal brief (/work) runs as before.
    call_gate = (
        goal_budget.RunGate(GOAL_BUDGET_DIR, goal_brief.goal_id, task_id, REPO_ROOT, claude_worker.USAGE_LOG)
        if goal_brief is not None and not accept else None
    )
    gate_kwargs = {"call_gate": call_gate} if call_gate is not None else {}
    try:
        if accept:
            task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
            outcome = claude_worker.accept_candidate(
                task_id=task_id,
                record=(_accept_record(task_file, accept_status) if task_file.is_file() else None) or "",
                approve=approve,
                repo_root=REPO_ROOT,
                record_result=record,
                work_kind=work_kind,
                progress=progress,
            )
        elif mode == "revise":
            task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
            outcome = claude_worker.revise_candidate(
                task_id=task_id,
                record=(_accept_record(task_file, accept_status) if accept_status == "NEEDS_APPROVAL" else None) or "",
                request=request,
                instruction=instruction,
                approve=approve,
                approval_command=command,
                repo_root=REPO_ROOT,
                record_result=record,
                record_awaiting=record_awaiting,
                work_kind=work_kind,
                progress=progress,
                goal_brief=goal_brief,
                **gate_kwargs,
            )
        elif mode == "recheck":
            task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
            outcome = claude_worker.recheck_candidate(
                task_id=task_id,
                record=(_accept_record(task_file, accept_status) if accept_status == "NEEDS_APPROVAL" else None) or "",
                request=request,
                approval_command=command,
                repo_root=REPO_ROOT,
                record_failure=record_recheck_failure,
                work_kind=work_kind,
                progress=progress,
                goal_brief=goal_brief,
                **gate_kwargs,
            )
        elif read_only:
            outcome = claude_worker.run_report(
                task_id=task_id,
                request=request,
                repo_root=REPO_ROOT,
                record_result=record,
                progress=progress,
                goal_brief=goal_brief,
                **gate_kwargs,
            )
        else:
            outcome = claude_worker.run_pipeline(
                task_id=task_id,
                request=request,
                approval_command=command,
                repo_root=REPO_ROOT,
                record_result=record,
                record_awaiting=record_awaiting,
                resume=resume,
                work_kind=work_kind,
                progress=progress,
                goal_brief=goal_brief,
                **gate_kwargs,
            )
    finally:
        _release_worker_locks()
    payload = {"result_type": "work_result", **outcome.to_dict()}
    if goal_brief is not None:
        # task-0244: the goal of a goal task, for the budget lines of the reply.
        payload["goal_id"] = goal_brief.goal_id
    if accept or mode:
        payload["audit_error"] = audit_errors[-1] if audit_errors else None
        payload["final_review"] = accept_status == "NEEDS_APPROVAL" and not accept_owner_review
        payload["owner_review_waiting"] = accept_owner_review
    if outcome.reason == "qa_unverified_owner_review":
        # task-0233: a stop recorded above (a run, a resume or a revise) waits in NEEDS_APPROVAL
        # when its record applied; a recheck's stop ends the wait in FAILED as before.
        task_file = REPO_ROOT / "memory" / "tasks" / f"{task_id}.md"
        waiting = task_file.is_file() and _owner_review_waiting_record(task_file) is not None
        payload["owner_review_waiting"] = waiting
        if waiting:
            payload["final_review"] = False
    return payload


# ---------------------------------------------------------------------------
# task-0165: progress reports, Owner escalation and the start-up check
# ---------------------------------------------------------------------------
PROGRESS_SEND_TIMEOUT_SECONDS = 15.0
# Stops that wait for an Owner decision rather than a plain retry. A repair budget that ran
# out and an accept refusal that kept the record are recognised in _needs_owner_decision.
OWNER_DECISION_REASONS = frozenset({"qa_unverified_owner_review", "reviewer_findings_not_repairable"})
STARTUP_CHECK_LISTED_MAX = 10
_STARTUP_CHECK_DONE = False


def _discord_safe(text: str) -> str:
    """task-0183: model-written text shown in Discord never pings anyone."""

    return str(text).replace("@", "@\u200b")


def _progress_line(task_id: str, stage: str, repairs: int, detail: str | None = None) -> str | None:
    """One short line for a stage the run has entered. No mention: progress is not an escalation."""

    if stage == "review" and detail:
        # task-0183: the Reviewer's verdict and, for a finding, the excerpt the run already kept.
        verdict, _, excerpt = detail.partition(": ")
        if verdict == "PASS":
            return f"✅ {task_id}: Reviewer 판정 PASS" + (f" (repair {repairs}회 뒤 재검토)" if repairs else "")
        line = f"🗣️ {task_id}: Reviewer 판정 {_discord_safe(verdict)}"
        return line + (f"\n- 지적 요지: {_discord_safe(excerpt)}" if excerpt else "")
    if stage == "repaired" and detail:
        files, _, tests = detail.partition(" | tests: ")
        return (
            f"🔁 {task_id}: Worker가 repair {repairs}회차 수정을 마침\n- 변경 파일: {_discord_safe(files)}"
            + (f"\n- 테스트: {_discord_safe(tests)}" if tests else "")
        )
    if stage == "worker":
        return f"🔧 {task_id}: Worker 실행 중"
    if stage == "resume":
        return f"🔧 {task_id}: 이전 시도의 변경을 새 시도로 옮기는 중 (resume)"
    if stage == "reviewer":
        return f"🔍 {task_id}: Reviewer 검토 중" + (f" (repair {repairs}회 뒤 재검토)" if repairs else "")
    if stage == "repair":
        return f"🛠️ {task_id}: Reviewer 지적에 따라 repair {repairs}회차 진행 중"
    if stage == "qa":
        return f"🧪 {task_id}: QA 검사 중 ({len(claude_worker.QA_CHECKS)}개)"
    if stage == "integrate":
        return f"📦 {task_id}: main 반영과 완료 기록 중"
    return None


# task-0248: the one event buffer of this process. The listener on it starts in main() only, so a
# self-check or a --self-check command opens no port.
_EVENTS: Any = event_stream.EventBuffer() if event_stream is not None else None
_EVENT_LISTENER: Any = None


def _publish_event(kind: str, task_id: Any, build: Callable[[], dict[str, Any]]) -> None:
    """task-0248: publish one job event built by `build` (an allow-list payload of event_stream).

    Never raises and never waits on a client: a lost event is logged with its exception type only,
    and the Discord lines, the result reply and the run are unchanged.
    """

    try:
        if _EVENTS is None:
            return
        _EVENTS.publish(kind, task_id, build())
    except Exception as exc:  # noqa: BLE001 - a lost event never reaches the run
        print(f"[events] {kind} not published ({type(exc).__name__})")


def _start_event_listener(port: int | None = None) -> Any:
    """task-0248: start the 127.0.0.1 listener on _EVENTS. None when it cannot start (the bot goes on)."""

    try:
        if event_stream is None or _EVENTS is None:
            return None
        return event_stream.start_listener(_EVENTS, port=event_stream.PORT if port is None else port)
    except Exception as exc:  # noqa: BLE001 - a listener that cannot start never stops the bot
        print(f"[events] listener not started ({type(exc).__name__})")
        return None


def _make_progress(task_id: str, send: Callable[[str], None]) -> Callable[..., None]:
    """The progress callback for one run: a line per stage entered, handed to `send`.

    A send that fails is logged with its exception type only, and the run goes on; the
    final result reply still says how the run ended.

    task-0248: each line is also a job.progress event (B-5 fields only, never the detail), published
    before the send so a slow send does not hold it back.
    """

    repairs = 0

    def progress(stage: str, detail: str | None = None) -> None:
        nonlocal repairs
        if stage == "repair":
            repairs += 1
        line = _progress_line(task_id, stage, repairs, detail)
        if line is None:
            return
        # Only whether a review verdict is PASS crosses to the event side, never the detail itself.
        review_pass = detail.partition(":")[0].strip() == "PASS" if stage == "review" and detail else None
        _publish_event("job.progress", task_id, lambda: event_stream.progress_payload(stage, repairs, review_pass))
        try:
            send(line)
        except Exception as exc:  # noqa: BLE001 - a lost progress line never stops the run
            print(f"[progress] {task_id} {stage}: report failed ({type(exc).__name__})")

    return progress


# task-0184: how a plain Discord message calls Jarvis: the name (Korean or English) followed by a comma
# or a colon, at the very start. Ordinary chat, and the name anywhere else, does not.
LEAD_CALL_PATTERN = re.compile(r"^\s*(?:자비스|jarvis)\s*[,:，：]\s*(?P<body>.*)$", re.IGNORECASE | re.DOTALL)


def _lead_call_body(text: str, bot_user_id: int | None = None) -> str | None:
    """task-0184: the request in a message that calls Jarvis, or None for any other message.

    A call is the name followed by a comma or colon, or a mention of this bot, at the start. The rest
    of the message, trimmed at both ends exactly as a typed /work is, is returned as the Owner's words; an empty request
    returns "" (the /work usage reply follows). Nothing here runs or authorizes anything.
    """

    if not isinstance(text, str):
        return None
    stripped = text.strip()
    if bot_user_id is not None:
        for mention in (f"<@{bot_user_id}>", f"<@!{bot_user_id}>"):
            if stripped.startswith(mention):
                rest = stripped[len(mention):].lstrip(" ,:，：")
                return rest.strip()
    matched = LEAD_CALL_PATTERN.match(stripped)
    if matched is None:
        return None
    return matched.group("body").strip()


async def _task_thread(message: Any, name: str) -> Any:
    """task-0183: the Discord thread a task's messages go to. A message already in a thread stays in it;
    otherwise a thread is opened on the message. If that fails, the message's own channel is used, so
    a thread problem never stops or changes the run."""

    channel = message.channel
    thread_type = getattr(discord, "Thread", None) if discord is not None else None
    if thread_type is not None and isinstance(channel, thread_type):
        return channel
    try:
        return await message.create_thread(name=name[:100])
    except Exception as exc:  # noqa: BLE001 - a missing thread falls back to the channel
        print(f"[thread] create failed ({type(exc).__name__}); using the channel")
        return channel


def _result_channel(message: Any) -> Any:
    """task-0191: where a /go run's final result goes: the channel, not the task thread. A /go sent in
    a thread reports to that thread's parent channel; if the parent cannot be read, to the thread."""

    channel = message.channel
    thread_type = getattr(discord, "Thread", None) if discord is not None else None
    if thread_type is not None and isinstance(channel, thread_type):
        try:
            parent = channel.parent
        except Exception:  # noqa: BLE001 - an unreadable parent keeps the thread
            parent = None
        return parent if parent is not None else channel
    return channel


def _line_sender(loop: Any, primary: Any, fallback: Any) -> Callable[[str], None]:
    """task-0183: the send callback for progress lines, called from the Worker thread. A line goes to the
    task thread; if that fails it goes to the channel; if that fails too, the error reaches
    _make_progress, which drops the line and lets the run go on."""

    def send(line: str) -> None:
        targets = (primary, fallback) if fallback is not primary else (primary,)
        for index, target in enumerate(targets):
            future = asyncio.run_coroutine_threadsafe(target.send(line), loop)
            try:
                future.result(timeout=PROGRESS_SEND_TIMEOUT_SECONDS)
                return
            except BaseException:
                future.cancel()
                if index == len(targets) - 1:
                    raise

    return send


async def _send_safely(primary: Any, fallback: Any, text: str) -> bool:
    """task-0183: send to the thread, else to the channel. Never raises; the run's result is already
    recorded, so a lost message changes nothing but the message."""

    for target in (primary, fallback) if fallback is not primary else (primary,):
        try:
            await target.send(text)
            return True
        except Exception as exc:  # noqa: BLE001 - delivery is best effort
            print(f"[send] failed ({type(exc).__name__})")
    return False


def _owner_mention() -> str:
    """Mentions for the configured Owner IDs (the same allowlist as the command gate)."""

    return " ".join(f"<@{owner_id}>" for owner_id in sorted(_load_owner_ids()))


def _needs_owner_decision(result: dict[str, Any]) -> bool:
    return (
        result.get("reason") in OWNER_DECISION_REASONS
        or (result.get("reason") == "reviewer_findings" and "exhausted" in str(result.get("detail") or ""))
        or bool(result.get("accept_retryable"))
        or bool(result.get("accept_blocked"))
    )


def _task_source_command(task_file: Path) -> str:
    for raw_line in task_file.read_text(encoding="utf-8").splitlines():
        matched = TASK_META_LINE_PATTERN.match(raw_line.strip())
        if matched and matched.group(1) == "source_command":
            return matched.group(2).strip()
    return ""


def _worker_task_state(task_id: str) -> tuple[str, str]:
    """task-0167: whether a Worker-path task's Worker may still be running.

    "running" when this process or another bot holds a Worker lock, or a marker of one of
    the task's attempts names a live process (a Worker that outlived its bot). Otherwise the
    marker state: "gone", "missing" or "invalid" (see claude_worker.worker_marker_state).
    """

    if _worker_running():
        return "running", "worker_lock"
    state, detail = claude_worker.worker_marker_state(task_id, repo_root=REPO_ROOT)
    return ("running", detail) if state == "alive" else (state, detail)


def _previous_record(task_file: Path) -> str:
    """The last execution record of a task, shown for reference only (task-0167)."""

    execution = _read_execution_review_metadata(task_file)
    summary = str(execution.get("execution_summary") or "")
    if execution.get("executed") is None or not summary:
        return ""
    return f"{summary[:120]} ({execution.get('execution_updated_at', '')})"


def _stalled_doing_scan(tasks_dir: Path | None = None) -> dict[str, Any]:
    """task-0165: the stalled Worker-path DOING tasks, read only. Nothing is written.

    A Worker-path task is one `/work` created (source_command `/task`), the only tasks a
    Worker run starts from. task-0167: such a task is stalled when it is DOING and no Worker
    of it is running, whatever execution record an earlier attempt left (a retry keeps the
    old record, so the record cannot tell). A pipeline run always leaves DOING together with
    its record, so a Worker-path task never rests in DOING with nothing running. A task whose
    Worker process outlived its bot is listed apart. Other DOING tasks are only counted.
    Nothing is reclassified. While a Worker holds the lock, nothing is called stalled.
    """

    tasks_dir = tasks_dir or REPO_ROOT / "memory" / "tasks"
    if _worker_running():
        return {"worker_running": True, "stalled": [], "orphaned": [], "other_doing": 0}
    stalled: list[dict[str, str]] = []
    orphaned: list[dict[str, str]] = []
    other = 0
    for task_file in sorted(tasks_dir.glob("task-*.md")):
        try:
            metadata = _read_task_metadata(task_file)
            if not metadata or metadata.get("status") != "DOING":
                continue
            if _task_source_command(task_file) != "/task":
                other += 1
                continue
            item = {key: metadata[key] for key in ("id", "title", "updated_at")}
            item["previous"] = _previous_record(task_file)
            state, _ = _worker_task_state(metadata["id"])
            (orphaned if state == "running" else stalled).append(item)
        except (OSError, UnicodeDecodeError):
            continue
    return {"worker_running": False, "stalled": stalled, "orphaned": orphaned, "other_doing": other}


def _format_startup_report(scan: dict[str, Any]) -> str | None:
    """The DM text for the Owner, or None when no Worker-path task is stalled or orphaned."""

    stalled = scan.get("stalled") or []
    orphaned = scan.get("orphaned") or []
    if scan.get("worker_running") or not (stalled or orphaned):
        return None
    lines = ["🩺 Jarvis 봇 시작 점검 (읽기 전용)"]

    def listed(items: list[dict[str, str]]) -> None:
        for item in items[:STARTUP_CHECK_LISTED_MAX]:
            lines.append(f"  - {item['id']} ({item['updated_at']}) {item['title'][:80]}")
            if item.get("previous"):
                lines.append(f"    이전 실행 기록(참고, 이번 시도와 무관할 수 있음): {item['previous']}")
        if len(items) > STARTUP_CHECK_LISTED_MAX:
            lines.append(f"  - 외 {len(items) - STARTUP_CHECK_LISTED_MAX}건")

    if stalled:
        lines.append(f"- Worker 경로에서 실행 중인 Worker 없이 DOING인 task {len(stalled)}건:")
        listed(stalled)
    if orphaned:
        lines.append(f"- Worker 프로세스가 봇 없이 아직 실행 중인 DOING task {len(orphaned)}건(끝날 때까지 복구 불가):")
        listed(orphaned)
    if scan.get("other_doing"):
        lines.append(f"- 그 밖의 DOING {scan['other_doing']}건은 Worker 경로의 task가 아니어서 이 점검에서 제외했습니다.")
    lines.append(
        "- 상태와 기록은 바꾸지 않았고 다시 실행하지도 않았습니다. `/status <task-id>`로 확인한 뒤, "
        "복구하려면 `/go <task-id> recover`(FAILED로만 전환)를 보내세요."
    )
    return "\n".join(lines)


async def _startup_check_once(send_dm: Callable[[str, str], Any], tasks_dir: Path | None = None) -> dict[str, Any]:
    """task-0165: run the start-up check once per process and DM each configured Owner.

    on_ready can fire again after a reconnect; the module flag keeps it to one report per
    process. A failed DM is logged with its exception type only. Owner IDs are never printed.
    """

    global _STARTUP_CHECK_DONE
    if _STARTUP_CHECK_DONE:
        return {"skipped": True}
    _STARTUP_CHECK_DONE = True
    scan = await asyncio.to_thread(_stalled_doing_scan, tasks_dir)
    text = _format_startup_report(scan)
    print(
        f"[startup-check] worker_running={scan['worker_running']} stalled={len(scan['stalled'])} "
        f"orphaned={len(scan['orphaned'])} other_doing={scan['other_doing']}"
    )
    sent, failed = 0, []
    if text:
        for owner_id in sorted(_load_owner_ids()):
            try:
                await send_dm(owner_id, text)
                sent += 1
            except Exception as exc:  # noqa: BLE001 - a failed DM leaves only its reason on the console
                failed.append(type(exc).__name__)
                print(f"[startup-check] DM to an Owner failed ({type(exc).__name__})")
    return {"skipped": False, "scan": scan, "text": text, "sent": sent, "failed": failed}


# task-0150: bounds for the pending unverified entries in a qa_unverified_owner_review reply.
UNVERIFIED_SHOWN_MAX = 5
UNVERIFIED_ENTRY_CHARS = 200
UNVERIFIED_ENTRY_MIN_CHARS = 40
DISCORD_MESSAGE_CHARS = 2000


def _format_lead_reply(result: dict[str, Any]) -> str:
    """task-0183: the lead's start notice and its plan."""

    if result.get("result_type") == "lead_started":
        return f"🧭 팀장 검토 시작: {result.get('request')}\n- 읽기 전용으로 저장소를 살펴 계획을 세웁니다. 끝나면 이 메시지에 여는 스레드에 올립니다(스레드를 열 수 없으면 이 채널)."
    plan = result.get("plan") or {}
    if not result.get("ok") and not plan:
        return (
            "⚠️ 팀장 계획 실패: 아무 task도 만들지 않았습니다.\n"
            f"- reason: `{_discord_safe(result.get('reason') or '')}`"
        )
    plan = {key: (_discord_safe(value) if isinstance(value, str) else value) for key, value in plan.items()}
    plan["steps"] = [_discord_safe(step) for step in plan.get("steps") or []]
    steps = "\n".join(f"  {index}. {step}" for index, step in enumerate(plan.get("steps") or [], start=1))
    lines = [
        f"🧭 팀장 계획: {plan.get('title')}",
        f"- 작업 종류: {plan.get('kind') or '없음 (등록된 작업 종류 밖)'}",
        *([f"- 수정 허용 경로: {plan.get('allowed_path')}"] if plan.get("allowed_path") else []),
        f"- 위험도: {plan.get('risk')}",
        f"- 단계:\n{steps}",
        f"- 팀장 제안 지시: {plan.get('worker_request')} (참고용, Worker는 Owner 요청 원문을 받음)",
    ]
    if plan.get("owner_decision"):
        lines.append(f"- Owner 결정 필요: {plan.get('owner_decision')}")
    if not result.get("ok"):
        lines.append(f"⚠️ task를 만들지 못했습니다: `{result.get('reason')}`")
    elif result.get("task_id"):
        lines.append(f"🗂️ task 준비됨: {result.get('task_id')} — 실행하려면 `/go {result.get('task_id')}`")
        lines.append("- 이 스레드에서 `/go`를 보내면 진행, Reviewer 판정과 지적, 수정, 결과가 여기에 모입니다.")
    else:
        lines.append("- 지금 Worker가 할 수 있는 작업 종류가 아니라 task를 만들지 않았습니다. 새 작업 종류가 필요하면 Owner가 정합니다.")
    return "\n".join(lines)


GOAL_VERDICT_MARKS = {"auto": "✅ auto", "needs_owner": "🟡 needs_owner", "forbidden": "⛔ forbidden"}
GOAL_MODE_LABELS = {"edit": "수정", "read_only": "읽기 전용"}


# task-0225 repair 2: a verdict-reasons line longer than this goes to its own messages, uncut.
GOAL_INLINE_REASONS_CHARS = 1000


def _fit_message(text: str, limit: int = DISCORD_MESSAGE_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[: max(limit - 1, 0)] + "…"


def _fit_head_tail(head: list[str], tail: list[str]) -> str:
    """task-0225 repair 1: one message of at most 2000 characters whose tail lines stay whole; only the
    head's free text is cut. Callers keep the tail short (the overview's notice, plan file, hash and
    usage; a task's reasons line only up to GOAL_INLINE_REASONS_CHARS)."""

    tail_text = "\n".join(tail)
    head_text = _fit_message("\n".join(head), DISCORD_MESSAGE_CHARS - len(tail_text) - 1)
    return f"{head_text}\n{tail_text}" if tail_text else head_text


def _reason_messages(task_id: str, labels: list[str]) -> list[str]:
    """task-0225 repair 2: every verdict reason, uncut, in as many messages as it takes."""

    messages: list[str] = []
    current = f"**{task_id}** 판정 근거 (이어서):"
    for label in labels:
        piece = f"\n- {label}"
        if len(current) + len(piece) > DISCORD_MESSAGE_CHARS:
            messages.append(current)
            current = f"**{task_id}** 판정 근거 (이어서):"
        current += piece
    messages.append(current)
    return messages


def _goal_task_block(task: dict[str, Any], verdict: dict[str, Any], allowed_path: str | None) -> list[str]:
    """One sub-task as one message, or, when its verdict reasons are long, the block and then every
    reason in further messages. A reason is never cut."""

    safe = {key: (_discord_safe(value) if isinstance(value, str) else value) for key, value in task.items()}
    kind = safe.get("kind") or "없음 (등록된 작업 종류 밖)"
    if allowed_path:
        kind += f" (수정 허용 {allowed_path})"
    deps = ", ".join(safe.get("depends_on") or []) or "없음"
    paths = ", ".join(_discord_safe(path) for path in safe.get("paths") or []) or "없음"
    criteria = "\n".join(f"  · {_discord_safe(item)}" for item in safe.get("acceptance") or [])
    labels = [policy_gate.reason_label(_discord_safe(r)) for r in verdict.get("reasons") or []]
    reasons = ", ".join(labels) or "없음"
    lines = [
        f"**{safe.get('id')}** [{GOAL_VERDICT_MARKS.get(verdict.get('verdict'), verdict.get('verdict'))}] {safe.get('title')}",
        f"- 종류: {kind} · 방식: {GOAL_MODE_LABELS.get(safe.get('mode'), safe.get('mode'))} · 팀장 위험도: {safe.get('risk')}",
        f"- 목적: {safe.get('purpose')}",
        f"- 선행 작업: {deps}",
        f"- 경로: {paths}",
        f"- 완료 조건:\n{criteria}",
        f"- Worker 지시(제안): {safe.get('worker_request')}",
    ]
    if safe.get("owner_decision"):
        lines.append(f"- 팀장이 본 Owner 결정 필요: {safe.get('owner_decision')}")
    reasons_line = f"- 판정 근거: {reasons}"
    if len(reasons_line) <= GOAL_INLINE_REASONS_CHARS:
        return [_fit_head_tail(lines, [reasons_line])]
    return [_fit_head_tail(lines, [f"- 판정 근거: {len(labels)}개, 다음 메시지에 모두"]),
            *_reason_messages(str(safe.get("id")), labels)]


def _goal_reply_messages(result: dict[str, Any]) -> list[str]:
    """task-0225: the /goal start notice, or the whole plan as Discord messages of at most 2000
    characters each: an overview with the stages, then one block per sub-task in the lead's order."""

    goal = _discord_safe(str(result.get("goal") or ""))
    if result.get("result_type") == "goal_started":
        return [_fit_message(
            f"🗺️ 목표 계획 시작 (dry-run): {goal[:300]}\n"
            "- 팀장이 읽기 전용으로 저장소를 살펴 하위 작업으로 나누고, 작업마다 정책 판정을 붙입니다.\n"
            "- task 생성과 실행은 하지 않습니다. 끝나면 이 메시지에 여는 스레드에 올립니다(스레드를 열 수 없으면 이 채널)."
        )]
    usage = result.get("usage") or {}
    cost = usage.get("cost_usd") if isinstance(usage, dict) else None
    usage_text = f"- 팀장 사용량 추정: ${cost:.2f}" if isinstance(cost, (int, float)) else ""
    plan = result.get("plan") or {}
    verdict = result.get("verdict") or {}
    if not result.get("ok") or not plan or not verdict:
        reason = str(result.get("reason") or "")
        lines = [
            "⚠️ 목표 계획 실패: task를 만들거나 실행하지 않았습니다.",
            f"- reason: `{_discord_safe(reason)}`",
        ]
        label = _goal_failure_label(reason)
        if label:
            lines.append(f"- 이유: {label}")
        if usage_text:
            lines.append(usage_text)
        if result.get("failure_path"):
            lines.append(f"- 실패 기록(팀장 답 원문 없음): {result['failure_path']}")
        return [_fit_message("\n".join(lines))]
    tasks = {task.get("id"): task for task in plan.get("tasks") or []}
    verdicts = {item.get("task_id"): item for item in verdict.get("tasks") or []}
    counts = verdict.get("counts") or {}
    stage_lines = []
    for index, stage in enumerate(result.get("stages") or [], start=1):
        entries = ", ".join(
            f"{task_id} [{(verdicts.get(task_id) or {}).get('verdict')}] {_discord_safe(str((tasks.get(task_id) or {}).get('title') or ''))}"
            for task_id in stage
        )
        stage_lines.append(f"  {index}단계: {entries}")
    overview = [
        f"🗺️ 목표 계획 (dry-run) `{result.get('goal_id')}`",
        f"- 목표 요약: {_discord_safe(str(plan.get('goal_summary') or ''))}",
        f"- 하위 작업 {len(tasks)}개 · 판정: auto {counts.get('auto', 0)} · needs_owner {counts.get('needs_owner', 0)}"
        f" · forbidden {counts.get('forbidden', 0)} (`{verdict.get('policy_version')}`, Owner 승인 전 제안 기준)",
        "- 실행 순서 (같은 단계는 서로 의존하지 않음):",
        *stage_lines,
        f"- 진행 흐름: {_discord_safe(str(plan.get('flow') or ''))}",
    ]
    tail = []
    signals = verdict.get("goal_signals") or []
    if signals:
        tail.append("- 목표 문장의 주의 신호: " + ", ".join(policy_gate.reason_label(f"signal:{s}") for s in signals))
    tail.append(f"- 계획 파일: {result.get('plan_path') or '쓰지 못함 (계획은 이 메시지에만 있음)'}")
    if result.get("digest"):
        tail.append(f"- 계획 hash: `{str(result.get('digest'))[:12]}`")
    if usage_text:
        tail.append(usage_text)
    # task-0229: how to approve this plan. The closing notice stays the last line.
    tail.append(
        f"- 승인: `/goal {result.get('goal_id')} approve`는 auto 판정이고 등록된 작업 종류인 하위 작업만 "
        "TODO task로 만듭니다 (실행은 task마다 `/go`)."
    )
    tail.append("⏸️ 실행하지 않았습니다. task도 만들지 않았습니다. auto 판정도 실행 권한이 아닙니다.")
    messages = [_fit_head_tail(overview, tail)]
    allowed = result.get("allowed_paths") or {}
    current = ""
    for task_id in plan.get("order") or []:
        for block in _goal_task_block(tasks.get(task_id) or {}, verdicts.get(task_id) or {}, allowed.get(task_id)):
            if current and len(current) + 2 + len(block) > DISCORD_MESSAGE_CHARS:
                messages.append(current)
                current = block
            else:
                current = f"{current}\n\n{block}" if current else block
    if current:
        messages.append(current)
    return messages


def _usage_line(result: dict[str, Any]) -> str:
    """task-0199: one line on what the run's Worker and Reviewer calls reported, or "" when none ran."""

    usage = [u for u in result.get("usage") or [] if isinstance(u, dict)]
    if not usage:
        return ""
    parts = []
    for stage, label in (("worker", "Worker"), ("reviewer", "Reviewer")):
        calls = [u for u in usage if u.get("stage") == stage]
        if calls:
            costs = [u.get("cost_usd") for u in calls if isinstance(u.get("cost_usd"), (int, float))]
            cost = f" ${sum(costs):.2f}" if costs else " 비용 정보 없음"
            parts.append(f"{label} {len(calls)}회{cost}")
    durations = [u.get("duration_ms") for u in usage if isinstance(u.get("duration_ms"), (int, float))]
    # No duration at all is unknown time, not zero seconds.
    total = f"합계 {sum(durations) / 1000:.0f}초" if durations else "합계 시간 정보 없음"
    return f"- 사용량(API 환산 추정): {', '.join(parts)}, {total}"


def _format_work_reply(result: dict[str, Any]) -> str:
    result_type = result.get("result_type")
    task_id = result.get("task_id", "")
    if result_type == "work_planned" and result.get("read_only"):
        return (
            f"🗂️ 작업 준비됨 (읽기 전용): {task_id}\n"
            f"- 요청: {result.get('request')}\n"
            "- 작업 종류: 읽기 전용 확인·보고\n"
            "- Worker: Claude Code 1개, 읽기 도구만(Read·Grep·Glob), 임시 worktree, 파일 수정 없음\n"
            "- 성공 시: 답을 이 채널에 보고(검증 안 된 Worker 답, Reviewer·QA 없음) → task 기록만 checkpoint commit (push 없음)\n"
            f"승인하려면 `/go {task_id}`"
        )
    if result_type == "work_planned":
        return (
            f"🗂️ 작업 준비됨: {task_id}\n"
            f"- 요청: {result.get('request')}\n"
            f"- 작업 종류: {result.get('work_kind')}\n"
            "- Worker: Claude Code 1개, 격리된 worktree, 명령 실행 없음\n"
            f"- 수정 허용: {result.get('allowed_paths')}\n"
            f"- 테스트: {result.get('test_command')}\n"
            f"- 성공 시: Reviewer → QA → Owner 최종 승인 대기 (`/go {task_id} accept` 뒤에만 main 반영, push 없음)\n"
            f"실행을 승인하려면 `/go {task_id}`"
        )
    if result_type == "work_started":
        if result.get("mode") == "revise":
            return f"▶️ 수정 요청 시작: {task_id} → Worker 수정, Reviewer, QA 뒤 다시 최종 승인을 기다립니다. main은 바뀌지 않습니다."
        if result.get("mode") == "recheck":
            return f"▶️ 재검토 시작: {task_id} → Worker 없이 Reviewer와 QA만 다시 돌립니다. main은 바뀌지 않습니다. Reviewer 지적이 나오면 대기가 끝나고 FAILED가 되어 accept할 수 없습니다."
        if result.get("accept"):
            return (
                f"▶️ 승인됨 (accept): {task_id} → 보존된 candidate의 QA를 다시 확인한 뒤 반영합니다. "
                "끝나면 이 채널에 보고합니다."
            )
        retry = " (resume)" if result.get("resume") else (" (재시도)" if result.get("retry") else "")
        if result.get("read_only"):
            return f"▶️ 승인됨{retry}: {task_id} → 읽기 전용 확인 시작. 끝나면 이 채널에 보고합니다."
        return f"▶️ 승인됨{retry}: {task_id} → Claude Worker 시작. 끝나면 이 채널에 보고합니다."
    if result.get("awaiting_owner"):
        return _final_review_reply(result)
    if result.get("ok") and result.get("read_only"):
        return _report_reply(result)
    if result.get("ok"):
        files = ", ".join(result.get("changed_files") or [])
        reviewer = "재호출 없음 (Owner accept)" if result.get("accepted") else result.get("reviewer_verdict")
        tests = result.get("test_summary")
        # task-0188: accept has no Worker-stage test summary; its QA reran the smoke test.
        if not tests and result.get("accepted") and (result.get("qa_checks") or {}).get("tests_rerun") is True:
            tests = "QA에서 다시 실행해 통과 (Owner accept, Worker 단계 요약 없음)"
        return (
            f"✅ 완료: {task_id}\n"
            f"- 변경 파일: {files}\n"
            f"- 테스트: {tests}\n"
            f"- Reviewer: {reviewer}\n"
            f"- QA: PASS ({len(result.get('qa_checks') or {})}개 검사)\n"
            f"- 자동 repair: {result.get('repairs', 0)}회"
            + (f" / resume: {result.get('resumed_from')}" if result.get("resumed_from") else "")
            + "\n"
            f"- candidate: {str(result.get('candidate'))[:7]} / checkpoint: {str(result.get('checkpoint'))[:7]}\n"
            + (f"{_usage_line(result)}\n" if _usage_line(result) else "")
            + "- push: 하지 않음"
        )
    pending_at = -1
    # task-0165: every failure reply mentions the Owner, and a stop that waits for an Owner
    # decision is told apart from a plain failure on its first line.
    mention = _owner_mention()
    heading = "🟡 Owner 판단 필요" if _needs_owner_decision(result) else "❌ 실패"
    lines = [f"{mention + ' ' if mention else ''}{heading}: {task_id} — 단계 `{result.get('stage')}`, 사유 `{result.get('reason')}`"]
    detail = str(result.get("detail") or "")[:300]
    if detail:
        lines.append(f"- 상세: {detail}")
    stop = str(result.get("reason") or "")
    if stop in GOAL_CALL_STOP_LABELS:
        # task-0244: a goal task's AI call stopped by its budget ledger, before the call started.
        lines.append("- " + GOAL_CALL_STOP_LABELS[stop].replace("{goal_id}", str(result.get("goal_id") or "<goal-id>")))
    if result.get("candidate"):
        shown = ", ".join(str(c)[:7] for c in (result.get("candidates") or [result.get("candidate")]))
        lines.append(f"- candidate: {shown} (브랜치 {result.get('branch')} 보존, 자동 repair {result.get('repairs', 0)}회)")
    if "exhausted" in str(result.get("detail") or ""):
        lines.append("- repair 예산을 모두 썼습니다. Owner 결정이 필요합니다.")
    if result.get("reason") == "reviewer_findings_not_repairable":
        lines.append("- Reviewer 지적이 변경 파일과 무관해 Worker가 고칠 수 없습니다. Owner 결정이 필요합니다.")
    if result.get("reason") == "qa_unverified_owner_review":
        pending_at = len(lines)
        # task-0237: the whole entries, the Reviewer report, QA and the diff, outside the repository.
        review_path = str(result.get("review_path") or "")
        lines.append(
            f"- 확인 항목 전체·Reviewer 보고·QA·diff: {review_path}"
            if review_path
            else "- 확인 항목 파일을 저장하지 못했습니다. candidate 브랜치에서 확인하세요."
        )
    if result.get("stage") == "checkpoint" and result.get("read_only"):
        lines.append("- 기록 단계에서 실패했습니다. 확인이 필요합니다. 반영할 변경은 없고 push도 없습니다.")
    elif result.get("stage") == "checkpoint":
        lines.append("- main 반영 뒤 기록 단계에서 실패했습니다. 확인이 필요합니다. push는 없습니다.")
    else:
        lines.append("- main은 변경되지 않았고 push도 없습니다.")
    if _usage_line(result):
        lines.append(_usage_line(result))
    # task-0151: while the task still holds the record accept needs, the accept choice is always
    # offered, unless Reviewer findings block it (task-0220). It is placed before the owner review lines are sized (repair 1), so those lines
    # narrow or collapse to make room for it, never the other way round.
    accept = (
        f"`/go {task_id} accept` 확인을 마친 candidate 반영 · "
        if result.get("reason") == "qa_unverified_owner_review" or result.get("accept_retryable")
        else ""
    )
    if result.get("final_review") and result.get("accept_blocked"):
        # task-0220: the wait is still recorded, but Reviewer findings keep this candidate from main.
        lines.append("- Reviewer 지적이 남아 있어 이 candidate는 accept할 수 없습니다.")
        lines.append(
            f"다음 선택지: `/go {task_id} recheck` 재검토 · `/go {task_id} revise <지시>` 수정 요청 · `/go {task_id} reject` 거절 · `/status {task_id}` 상태 확인"
        )
    elif result.get("final_review") and result.get("reason") == "accept_transition_failed":
        lines.append(
            f"다음 선택지: `/status {task_id}`로 상태를 확인한 뒤 `/go {task_id} accept` 또는 `/go {task_id} reject`"
        )
    elif result.get("final_review") and result.get("accept_retryable"):
        # task-0220: the task still waits in NEEDS_APPROVAL with its candidate.
        lines.append(
            f"다음 선택지: `/go {task_id} accept` 최종 승인 · `/go {task_id} recheck` 재검토 · `/go {task_id} revise <지시>` 수정 요청 · `/go {task_id} reject` 거절 "
            f"(main이 움직였으면 거절한 뒤 `/go {task_id} resume`: Reviewer·QA·최종 승인을 다시 거치는 새 실행) · `/status {task_id}` 상태 확인"
        )
    elif result.get("owner_review_waiting") and result.get("reason") == "accept_transition_failed":
        lines.append(
            f"다음 선택지: `/status {task_id}`로 상태를 확인한 뒤 `/go {task_id} accept` 또는 `/go {task_id} reject`"
        )
    elif result.get("owner_review_waiting") and accept:
        # task-0233: the task waits in NEEDS_APPROVAL, where /go and resume are refused until the
        # Owner rejects it; reject is the existing NEEDS_APPROVAL -> FAILED.
        lines.append(
            f"다음 선택지: {accept}`/go {task_id} reject` 거절 (거절 뒤 `/go {task_id}` 처음부터 재시도 또는 "
            f"`/go {task_id} resume` 이 시도에서 이어가기) · `/status {task_id}` 상태 확인 · 직접 개입(worktree {result.get('worktree')})"
        )
    elif result.get("read_only"):
        # task-0201: nothing to resume or accept; the worktree is kept only when files changed.
        kept = f" · 직접 확인(worktree {result.get('worktree')})" if result.get("reason") == "report_changed_files" else ""
        lines.append(f"다음 선택지: `/go {task_id}` 다시 실행 · `/status {task_id}` 상태 확인{kept}")
    else:
        lines.append(
            f"다음 선택지: `/go {task_id}` 처음부터 재시도 · "
            + ("" if result.get("reason") == "revise_empty_change_set" else f"`/go {task_id} resume` 이 시도에서 이어가기 · ")
            + f"{accept}`/status {task_id}` 상태 확인 · 직접 개입(worktree {result.get('worktree')})"
        )
    if stop in GOAL_CALL_BLOCKS and lines[-1].startswith("다음 선택지:"):
        # task-0244: these stops need the Owner, so no command that makes an AI call is offered;
        # recovery is the Owner's separate decision. A task still waiting for its final approval
        # (a blocked recheck) keeps accept and reject, which make no AI call.
        if result.get("final_review") and not result.get("accept_blocked"):
            lines[-1] = (f"다음 선택지: AI 호출이 없는 `/go {task_id} accept` 최종 승인 · `/go {task_id} reject` 거절만 "
                         f"보냅니다(recheck·revise는 막힘, 자동 복구 없음 · Owner 판단 필요) · `/status {task_id}` 상태 확인")
        elif result.get("final_review"):
            lines[-1] = (f"다음 선택지: `/go {task_id} reject` 거절만 보냅니다(recheck·revise는 막힘, 자동 복구 없음 · "
                         f"Owner 판단 필요) · `/status {task_id}` 상태 확인")
        else:
            lines[-1] = f"다음 선택지: 없음 (자동 복구 없음 · Owner 판단 필요) · `/status {task_id}` 상태 확인"
    if pending_at >= 0:
        # task-0150: the same pending rule the pipeline stopped on, never a copy of it.
        pending = claude_worker.unverified_pending(list(result.get("reviewer_unverified") or []))
        lines[pending_at:pending_at] = _owner_review_lines(
            len(result.get("qa_checks") or {}), pending, len("\n".join(lines))
        )
    return "\n".join(lines)


def _final_review_reply(result: dict[str, Any]) -> str:
    """task-0220: what the Owner decides from: files, diff, Reviewer and QA results, and the two commands."""

    task_id = result.get("task_id", "")
    mention = _owner_mention()
    qa = result.get("qa_checks") or {}
    passed = sum(1 for value in qa.values() if value)
    verdict = _discord_safe(str(result.get("reviewer_verdict") or ""))
    # The whole list is in the review file; the commands at the end must always fit.
    changed = list(result.get("changed_files") or [])
    files = ", ".join(changed)
    if len(files) > 400:
        files = f"{files[:400]}… (총 {len(changed)}개)"
    note = "재검토 통과, " if result.get("rechecked") else ("수정 요청 반영, " if result.get("revised") else "")
    head = [
        f"{mention + ' ' if mention else ''}🟡 Owner 최종 승인 대기: {task_id}",
        *([f"- {note.rstrip(', ')}"] if note else []),
        f"- main에는 아직 반영하지 않았습니다. candidate: {str(result.get('candidate'))[:7]} (브랜치 {result.get('branch')} 보존)",
        f"- 변경 파일: {_discord_safe(files)}",
        f"- Reviewer: {verdict}, 자동 repair {result.get('repairs', 0)}회",
        f"- QA: {passed}/{len(qa)} 통과 ({', '.join(qa)})",
        f"- 테스트: {_discord_safe(str(result.get('test_summary') or ''))[:200]}",
    ]
    review_path = str(result.get("review_path") or "")
    tail = [
        f"- 전체 diff·Reviewer 보고·QA: {review_path}" if review_path else "- 전체 검토 파일을 저장하지 못했습니다. candidate 브랜치에서 확인하세요.",
        *([_usage_line(result)] if _usage_line(result) else []),
        f"최종 승인 `/go {task_id} accept` · 거절 `/go {task_id} reject` · 수정 요청 `/go {task_id} revise <지시>` · 재검토 `/go {task_id} recheck` (승인 전까지 main 불변)",
    ]
    excerpt = _discord_safe(str(result.get("diff_excerpt") or "")).replace("```", "\'\'\'")
    fixed = "\n".join([*head, *tail])
    room = DISCORD_MESSAGE_CHARS - len(fixed) - len("\n- 변경 내용(앞부분):\n```diff\n\n```\n")
    if excerpt and room > 80:
        head.append(f"- 변경 내용(앞부분):\n```diff\n{excerpt[:room]}\n```")
    return "\n".join([*head, *tail])


REPORT_CUT_NOTE = "\n…(Discord 길이 제한으로 잘림)"


def _report_reply(result: dict[str, Any]) -> str:
    """task-0201: a read-only run's answer, made safe and cut to fit one message with its lines."""

    task_id = result.get("task_id", "")
    answer = _discord_safe(str(result.get("report") or ""))
    head = f"📝 보고 (읽기 전용, 파일 변경 없음): {task_id}"
    path = str(result.get("report_path") or "")
    tail = ["- 검증 안 된 Worker 답입니다(Reviewer·QA 없음).", *([] if path else ["- 전문 파일을 저장하지 못했습니다."])]
    room = DISCORD_MESSAGE_CHARS - len(head) - 1
    usage = _usage_line(result)
    closing = [*([usage] if usage else []), f"- checkpoint: {str(result.get('checkpoint'))[:7]} / push: 하지 않음"]
    full = "\n".join([head, answer, *tail, *closing])
    if len(full) <= DISCORD_MESSAGE_CHARS:
        return full
    if path:
        tail.append(f"- 전문: {path}")
    room -= sum(len(line) + 1 for line in (*tail, *closing)) + len(REPORT_CUT_NOTE)
    return "\n".join([head, answer[:max(0, room)] + REPORT_CUT_NOTE, *tail, *closing])


def _owner_review_lines(qa_count: int, pending: list[str], rest: int) -> list[str]:
    """task-0150: the owner review lines that fit one Discord message beside `rest` characters.

    Only these lines give way, never the other reply lines: the entries narrow down to
    UNVERIFIED_ENTRY_MIN_CHARS, then collapse into one count line (repair 1), and when even
    that does not fit none are added, so they never push a reply over the limit.
    """

    notice = (
        f"- QA {qa_count}개 검사는 모두 통과했지만, Reviewer가 확인하지 못했고 "
        "QA 검사로도 확인되지 않은 항목이 있어 main에 반영하지 않았습니다. Owner 확인이 필요합니다."
    )
    counted = f"- 확인 대기 {len(pending)}건: Discord 메시지 길이 제한으로 항목 내용을 생략했습니다"
    candidates = [[notice, *_unverified_entry_lines(pending, width)]
                  for width in range(UNVERIFIED_ENTRY_CHARS, UNVERIFIED_ENTRY_MIN_CHARS - 1, -10)]
    for block in (*candidates, [notice, counted]):
        if rest + sum(len(line) + 1 for line in block) <= DISCORD_MESSAGE_CHARS:
            return block
    return []


def _unverified_entry_lines(pending: list[str], width: int) -> list[str]:
    """task-0150: at most UNVERIFIED_SHOWN_MAX pending entries of at most `width` characters."""

    entries = []
    for number, entry in enumerate(pending[:UNVERIFIED_SHOWN_MAX], start=1):
        if entry == claude_worker.UNVERIFIED_UNREADABLE:
            entry = "Reviewer 보고의 unverified 필드가 없거나 형식이 맞지 않아 항목을 읽을 수 없습니다"
        if len(entry) > width:
            entry = entry[: width - 1] + "…"
        entries.append(f"- 확인 대기 {number}/{len(pending)}: {entry}")
    if len(pending) > UNVERIFIED_SHOWN_MAX:
        entries.append(f"- 외 {len(pending) - UNVERIFIED_SHOWN_MAX}건")
    return entries


# ---------------------------------------------------------------------------
# Command routing / reply formatting
# ---------------------------------------------------------------------------
def _run_command(command_text: str) -> dict[str, Any]:
    content = command_text.strip()
    if content.startswith("/help"):
        return _run_help(content)
    if content.startswith("/review-task"):
        return _run_review_task(content)
    if content.startswith("/retro"):
        return _run_retro_today(content)
    if content.startswith("/plan"):
        return _run_plan_draft(content)
    if content.startswith("/task"):
        return _run_task_pipeline(content)
    if content.startswith("/status"):
        return _run_status_lookup(content)
    if (content.split() or [""])[0] in RETIRED_COMMANDS:
        return _run_retired(content)
    if content.startswith("/approve"):
        return _run_approve_parse(content)
    if content.startswith("/work"):
        return _run_work(content)
    if _command_name(content) == "/goal":
        # task-0225: before /go, which /goal also starts with.
        return _run_goal(content)
    if content.startswith("/go"):
        return _run_go(content)
    if content == "/report today" or content.startswith("/report today "):
        return _run_report_today(content)
    if content.startswith("/report"):
        return _run_report(content)
    return _error_payload("unsupported_command")


def _format_reply(pipeline_result: dict[str, Any]) -> str:
    result_type = pipeline_result.get("result_type")
    if result_type == "error" and pipeline_result.get("budget_precheck"):
        # task-0252: a /go the stage 3 budget check refused before anything was locked or moved.
        return _format_go_budget_refusal(pipeline_result)
    if result_type in ("work_planned", "work_started", "work_result"):
        return _format_work_reply(pipeline_result)
    if result_type in ("lead_started", "lead_result"):
        return _format_lead_reply(pipeline_result)
    if result_type in ("goal_started", "goal_result"):
        return "\n\n".join(_goal_reply_messages(pipeline_result))
    if result_type == "goal_approved":
        return _format_goal_approve_reply(pipeline_result)
    if result_type == "goal_budget":
        return _format_goal_budget_reply(pipeline_result)
    if result_type == "goal_status":
        return _format_goal_status_reply(pipeline_result)
    if result_type == "help":
        lines = pipeline_result.get("lines") or []
        body = "\n".join(f"- {line}" for line in lines) if lines else "- (없음)"
        return f"📘 help\n{body}"
    if result_type == "retro_today":
        counts = pipeline_result.get("counts") or {}
        completed = pipeline_result.get("completed_titles") or []
        follow_up = pipeline_result.get("follow_up_titles") or []
        completed_text = "\n".join(f"- {item}" for item in completed) if completed else "- (없음)"
        follow_up_text = "\n".join(f"- {item}" for item in follow_up) if follow_up else "- (없음)"
        return (
            "📋 retro today\n"
            f"- total: {pipeline_result.get('total', 0)}\n\n"
            "status summary:\n"
            f"{_status_count_lines(counts)}\n\n"
            f"completed today:\n{completed_text}\n\n"
            f"needs follow-up:\n{follow_up_text}\n\n"
            "summary:\n"
            f"- {pipeline_result.get('summary_line', '')}"
        )
    if result_type == "review_task_result":
        recommended = pipeline_result.get("recommended_next_steps") or []
        related_files = pipeline_result.get("related_files") or []
        execution_status = str(pipeline_result.get("execution_status") or "")
        execution_updated_at = str(pipeline_result.get("execution_updated_at") or "")
        execution_summary = str(pipeline_result.get("execution_summary") or "")
        recommended_text = "\n".join(f"- {item}" for item in recommended) if recommended else "- (없음)"
        related_text = "\n".join(f"- {path}" for path in related_files) if related_files else "- (없음)"
        return (
            "🧪 review task 결과\n"
            f"- task_id: `{pipeline_result.get('task_id')}`\n"
            f"- title: `{pipeline_result.get('title')}`\n"
            f"- status: `{pipeline_result.get('status')}`\n"
            f"- updated_at: `{pipeline_result.get('updated_at')}`\n"
            f"- summary: `{pipeline_result.get('summary')}`\n"
            f"- execution_status: `{execution_status or '(없음)'}`\n"
            f"- execution_updated_at: `{execution_updated_at or '(없음)'}`\n"
            f"- execution_summary: `{execution_summary or '(없음)'}`\n"
            f"- review_notes: `{pipeline_result.get('review_notes')}`\n\n"
            f"recommended_next_steps:\n{recommended_text}\n\n"
            f"related_files:\n{related_text}"
        )
    if result_type == "plan_draft":
        files_to_check = pipeline_result.get("files_to_check") or []
        out_of_scope = pipeline_result.get("out_of_scope") or []
        files_text = "\n".join(f"- {path}" for path in files_to_check) if files_to_check else "- (없음)"
        out_scope_text = "\n".join(f"- {item}" for item in out_of_scope) if out_of_scope else "- (없음)"
        return (
            "🧭 plan draft 생성 완료\n"
            f"- goal: `{pipeline_result.get('goal')}`\n"
            f"- scope_summary: `{pipeline_result.get('scope_summary')}`\n"
            f"- codex_prompt: `{pipeline_result.get('codex_prompt')}`\n\n"
            f"files_to_check:\n{files_text}\n\n"
            f"out_of_scope:\n{out_scope_text}"
        )
    if result_type == "success":
        return (
            "✅ task 생성 완료\n"
            f"- task_id: `{pipeline_result.get('task_id')}`\n"
            f"- file: `{pipeline_result.get('file_name')}`"
        )
    if result_type == "hold":
        return f"⏸️ hold\n- reason: `{pipeline_result.get('reason')}`"
    if result_type == "status":
        execution_lines: list[str] = []
        for key in ("executed", "success", "dry_run", "mode", "reason", "error", "message"):
            if key in pipeline_result and str(pipeline_result.get(key)).strip():
                execution_lines.append(f"- {key}: `{pipeline_result.get(key)}`")
        if "execution_status" in pipeline_result and str(pipeline_result.get("execution_status")).strip():
            execution_lines.append(f"- execution_status: `{pipeline_result.get('execution_status')}`")
        if "execution_updated_at" in pipeline_result and str(pipeline_result.get("execution_updated_at")).strip():
            execution_lines.append(f"- execution_updated_at: `{pipeline_result.get('execution_updated_at')}`")
        if "execution_summary" in pipeline_result and str(pipeline_result.get("execution_summary")).strip():
            execution_lines.append(f"- execution_summary: `{pipeline_result.get('execution_summary')}`")
        execution_text = "\n".join(execution_lines)
        reply = (
            "📄 task 정보\n"
            f"- id: `{pipeline_result.get('id')}`\n"
            f"- title: `{pipeline_result.get('title')}`\n"
            f"- status: `{pipeline_result.get('status')}`\n"
            f"- note: `{_build_review_notes(str(pipeline_result.get('status') or ''))}`\n"
            f"- updated_at: `{pipeline_result.get('updated_at')}`\n"
            f"\nsummary:\n`{pipeline_result.get('summary')}`"
        )
        if execution_text:
            reply += f"\n\nexecution:\n{execution_text}"
        chain = pipeline_result.get("audit_chain")
        if isinstance(chain, dict):
            if chain.get("valid"):
                head = str(chain.get("head_hash") or "")
                reply += "\n\naudit chain:\n- valid: `true`"
                reply += f"\n- length: `{chain.get('length', 0)}`"
                # An empty chain is a normal state, not a failure - say so rather
                # than leaving the reader to guess what length 0 means.
                reply += f"\n- head_hash: `{head}`" if head else "\n- note: `empty`"
            else:
                reply += "\n\naudit chain:\n- valid: `false`"
                reply += f"\n- reason: `{chain.get('reason')}`"
        return reply
    if result_type == "not_found":
        return f"⚠️ not found: `{pipeline_result.get('task_id')}`"
    if result_type == "approve_draft":
        proposed_transition = pipeline_result.get("proposed_transition") or {}
        return (
            "🧾 approve draft 생성 완료\n"
            f"- task_id: `{pipeline_result.get('task_id')}`\n"
            f"- draft_type: `{pipeline_result.get('draft_type')}`\n"
            f"- proposed_transition: `{proposed_transition.get('from')} -> {proposed_transition.get('to')}`\n"
            f"- apply_ready: `{pipeline_result.get('apply_ready')}`"
        )
    if result_type == "approve_writer_input":
        proposed_transition = pipeline_result.get("proposed_transition") or {}
        return (
            "🧾 approve writer input 생성 완료\n"
            f"- draft_type: `{pipeline_result.get('draft_type')}`\n"
            f"- task_id: `{pipeline_result.get('task_id')}`\n"
            f"- proposed_transition: `{proposed_transition.get('from')} -> {proposed_transition.get('to')}`\n"
            f"- apply_ready: `{pipeline_result.get('apply_ready')}`"
        )
    if result_type == "approve_file_write_result":
        if pipeline_result.get("applied") is True:
            applied_transition = pipeline_result.get("applied_transition") or {}
            execution_candidate = pipeline_result.get("execution_candidate")
            execution_result_dry_run = pipeline_result.get("execution_result_dry_run")
            execution_result = pipeline_result.get("execution_result")
            execution_status_transition_applied = pipeline_result.get("execution_status_transition_applied")
            execution_status_transition_reason = pipeline_result.get("execution_status_transition_reason")
            execution_line = ""
            if isinstance(execution_candidate, dict):
                execution_line = (
                    f"\n🚀 execution candidate 생성됨\n"
                    f"- execution_type: `{execution_candidate.get('execution_type')}`\n"
                    f"- action: `{execution_candidate.get('action')}`\n"
                    f"- target: `{execution_candidate.get('target')}`"
                )
            dry_run_line = ""
            if isinstance(execution_result_dry_run, dict):
                dry_run_line = (
                    f"\n🧪 dry-run execution result\n"
                    f"- executed: `{execution_result_dry_run.get('executed')}`\n"
                    f"- success: `{execution_result_dry_run.get('success')}`\n"
                    f"- output_summary: `{execution_result_dry_run.get('output_summary')}`\n"
                    f"- error_reason: `{execution_result_dry_run.get('error_reason')}`"
                )
            execution_result_line = ""
            if isinstance(execution_result, dict):
                execution_result_line = (
                    f"\n⚙️ execution result\n"
                    f"- executed: `{execution_result.get('executed')}`\n"
                    f"- success: `{execution_result.get('success')}`\n"
                    f"- output_summary: `{execution_result.get('output_summary')}`\n"
                    f"- error_reason: `{execution_result.get('error_reason')}`"
                )
            return (
                "🧾 approve file write result 생성 완료\n"
                f"- task_id: `{pipeline_result.get('task_id')}`\n"
                f"- applied: `{pipeline_result.get('applied')}`\n"
                f"- applied_transition: `{applied_transition.get('from')} -> {applied_transition.get('to')}`\n"
                f"- execution_status_transition_applied: `{execution_status_transition_applied}`\n"
                f"- execution_status_transition_reason: `{execution_status_transition_reason}`"
                f"{execution_line}"
                f"{dry_run_line}"
                f"{execution_result_line}"
            )
        return (
            "🧾 approve file write result 생성 완료\n"
            f"- task_id: `{pipeline_result.get('task_id')}`\n"
            f"- applied: `{pipeline_result.get('applied')}`\n"
            f"- kind: `{pipeline_result.get('kind')}`\n"
            f"- reason: `{pipeline_result.get('reason')}`"
        )
    if result_type == "command_retired":
        return (
            f"⛔ `{pipeline_result.get('command') or '/run, /retry'}`은 폐기된 명령입니다 (task-0179). 아무것도 실행하거나 바꾸지 않았습니다.\n"
            "- 승인된 task 실행: `/approve <task-id> approve`\n"
            "- Worker 작업: `/go <task-id>`\n"
            "- 상태 변경: Jarvis Console"
        )
    if result_type == "reject_result":
        task_id = pipeline_result.get("task_id")
        lines = [
            f"🚫 최종 거절: {task_id} — candidate {str(pipeline_result.get('candidate'))[:7]}를 반영하지 않았습니다.",
            "- main은 변경되지 않았고, 시도의 브랜치와 worktree는 보존했습니다.",
            f"- 다음 선택지: `/go {task_id}` 처음부터 다시 · `/go {task_id} resume` 이 변경을 현재 main 위에서 다시 검증 · Console Close로 종결",
        ]
        if pipeline_result.get("audit_error"):
            lines.append(f"- 감사 기록 경고: `{pipeline_result.get('audit_error')}`")
        return "\n".join(lines)
    if result_type == "recover_result":
        task_id = pipeline_result.get("task_id")
        lines = [f"♻️ 복구됨: {task_id} → FAILED (멈춘 DOING, Owner recover). 다시 실행하지 않았습니다."]
        if pipeline_result.get("previous"):
            lines.append(f"- 이전 실행 기록(참고): {pipeline_result.get('previous')}")
        lines.append(
            f"다음 선택지: `/go {task_id}` 처음부터 재시도 · `/go {task_id} resume` 마지막 시도에서 이어가기"
            "(마지막 attempt worktree의 변경을 가져오며, 봇 없이 남아 돌던 Worker의 편집이 들어 있을 수 있습니다) · "
            f"`/status {task_id}` 상태 확인"
        )
        if pipeline_result.get("audit_error"):
            lines.append(f"- 감사 기록 실패: `{pipeline_result.get('audit_error')}` (상태 전환은 적용됨)")
        return "\n".join(lines)
    if result_type == "report_empty":
        counts = pipeline_result.get("counts") or {}
        return (
            "📊 task report\n"
            "- total: 0\n"
            f"{_status_count_lines(counts)}\n\n"
            "최근 업데이트:\n"
            "(없음)"
        )
    if result_type == "report":
        counts = pipeline_result.get("counts") or {}
        recent = pipeline_result.get("recent") or []
        recent_lines: list[str] = []
        for index, task in enumerate(recent, start=1):
            recent_lines.append(f"{index}. {task.get('id')} — {task.get('title')} — {task.get('status')} — {task.get('updated_at')}")
        recent_text = "\n".join(recent_lines) if recent_lines else "(없음)"
        return (
            "📊 task report\n"
            f"- total: {pipeline_result.get('total', 0)}\n"
            f"{_status_count_lines(counts)}\n\n"
            f"최근 업데이트:\n{recent_text}"
        )
    if pipeline_result.get("reason") == "doing_without_execution_record":
        # task-0164: a DOING task no Worker is running for. Shown only; nothing was changed.
        return (
            "⚠️ 멈춘 DOING: 실행 중인 Worker가 없고 이 task에는 실행 기록도 없습니다.\n"
            "- 상태와 기록은 바꾸지 않았습니다. 복구 방법은 Owner가 정합니다.\n"
            "- reason: `doing_without_execution_record`"
        )
    reason = str(pipeline_result.get("reason") or "")
    if reason == "go_requires_worker_path":
        # task-0182: a manual task is not run by the Worker; nothing was changed.
        return (
            "⛔ `/go`는 `/work`로 만든 task만 시작합니다. 이 task는 수동 task라 아무것도 실행하거나 바꾸지 않았습니다.\n"
            "- 수동 task의 상태 변경은 Jarvis Console을 씁니다.\n"
            "- reason: `go_requires_worker_path`"
        )
    if reason == "approve_not_for_final_review":
        return (
            "⛔ 이 task는 Worker 결과의 최종 승인 대기 중입니다. `/approve`는 받지 않습니다.\n"
            "- `/go <task-id> accept`(반영) 또는 `/go <task-id> reject`(거절)를 쓰세요. 상태와 기록은 바꾸지 않았습니다.\n"
            f"- reason: `{reason}`"
        )
    if reason == "stalled_doing":
        # task-0167: a Worker-path DOING task with no Worker running, whatever an earlier attempt recorded.
        task_id = pipeline_result.get("task_id")
        lines = ["⚠️ 멈춘 DOING: 이 task의 Worker가 실행 중이 아닙니다(봇 종료 등으로 실행이 끊김)."]
        if pipeline_result.get("previous"):
            lines.append(f"- 이전 실행 기록(참고, 이번 시도와 무관할 수 있음): {pipeline_result.get('previous')}")
        lines.append(f"- 상태와 기록은 바꾸지 않았습니다. 복구하려면 `/go {task_id} recover`(FAILED로만 전환)를 보내세요.")
        lines.append("- reason: `stalled_doing`")
        return "\n".join(lines)
    if reason == "doing_worker_process_alive" or reason == "recover_worker_alive":
        return (
            "⏳ 이 task의 Worker 프로세스가 봇 없이 아직 실행 중입니다. 끝난 뒤 다시 보내세요.\n"
            f"- 상태와 기록은 바꾸지 않았습니다.\n- reason: `{reason}`"
        )
    if reason in ("recover_worker_marker_missing", "recover_worker_marker_invalid"):
        return (
            "⛔ 복구 거절: 마지막 시도의 실행 표지가 없거나, 표지나 표지가 가리키는 프로세스를 확인할 수 없어 실행이 끝났는지 알 수 없습니다.\n"
            f"- 상태와 기록은 바꾸지 않았습니다.\n- reason: `{reason}`"
        )
    if reason in GOAL_BUDGET_REASON_LABELS:
        # task-0243: a goal budget refusal, with what to do next.
        return _format_goal_budget_error(pipeline_result)
    if reason == "goal_plan_failed_record" and pipeline_result.get("goal_usage"):
        # task-0242: `/goal <goal-id> status` on a failed plan: the refusal and what the plan call cost.
        return "\n".join([f"❌ error: `{reason}`", *_goal_usage_lines(pipeline_result["goal_usage"])])
    return f"❌ error: `{pipeline_result.get('reason')}`"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Minimal Discord /plan,/task,/status,/review-task,/report,/retro today,/approve,/work,/go bot"
    )
    parser.add_argument(
        "--env-file",
        default=str(THIS_DIR / ".env"),
        help="Optional .env file path (default: adapters/discord/.env)",
    )
    parser.add_argument(
        "--self-check",
        help="Run local command check without Discord connection. Example: --self-check '/status task-0001-bootstrap'",
    )
    parser.add_argument(
        "--self-check-suite",
        action="store_true",
        help="Run minimal regression self-check suite for approve/status core behavior.",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Self-check helpers
# ---------------------------------------------------------------------------
def _run_self_check_suite() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def _record(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    # --- P2-4 Owner authorization boundary -------------------------------
    # These cases need no repo/task fixtures, so they run before the temp repo
    # block. The env var is restored afterwards no matter what happens.
    owner_env_original = os.environ.get(OWNER_IDS_ENV)

    def _set_owner_env(value: str | None) -> None:
        if value is None:
            os.environ.pop(OWNER_IDS_ENV, None)
        else:
            os.environ[OWNER_IDS_ENV] = value

    try:
        owner_id = "111111111111111111"
        other_id = "222222222222222222"
        _set_owner_env(f"  {owner_id} , {other_id} ,, ")

        allowed, reason = _authorize_command("/approve task-0001-self-check approve", owner_id)
        _record("owner_id_allows_privileged", allowed and reason is None, f"reason={reason}")

        denied, reason = _authorize_command("/approve task-0001-self-check approve", "999999999999999999")
        _record(
            "non_owner_denies_privileged",
            (not denied) and reason == "unauthorized",
            f"reason={reason}",
        )

        readonly_results = {
            command: _authorize_command(command, "999999999999999999")
            for command in ("/status task-0001-self-check", "/report", "/report today", "/help", "/plan x", "/review-task task-0001-self-check", "/retro today")
        }
        _record(
            "non_owner_allows_readonly",
            all(ok and why is None for ok, why in readonly_results.values()),
            f"results={ {k: v[0] for k, v in readonly_results.items()} }",
        )

        empty_config_results = {}
        for empty_value in (None, "", "   ", ",,,", "not-a-snowflake"):
            _set_owner_env(empty_value)
            empty_config_results[repr(empty_value)] = {
                command: _authorize_command(command, owner_id)[0]
                for command in ("/approve task-0001-x approve", "/run task-0001-x", "/retry task-0001-x", "/task something")
            }
        _record(
            "empty_owner_config_denies_all",
            all(not allowed for per_value in empty_config_results.values() for allowed in per_value.values()),
            f"results={empty_config_results}",
        )

        _set_owner_env(owner_id)
        exact_cases = {
            "prefix_of_owner": _authorize_command("/approve task-0001-x approve", owner_id[:-1])[0],
            "owner_is_prefix_of": _authorize_command("/approve task-0001-x approve", owner_id + "9")[0],
            "int_instead_of_str": _authorize_command("/approve task-0001-x approve", int(owner_id))[0],  # type: ignore[arg-type]
            "whitespace_padded": _authorize_command("/approve task-0001-x approve", f" {owner_id} ")[0],
            "exact_match": _authorize_command("/approve task-0001-x approve", owner_id)[0],
        }
        _record(
            "owner_id_comparison_is_exact_string",
            exact_cases == {
                "prefix_of_owner": False,
                "owner_is_prefix_of": False,
                "int_instead_of_str": False,
                "whitespace_padded": False,
                "exact_match": True,
            },
            f"cases={exact_cases}",
        )

        token_original = os.environ.get("DISCORD_BOT_TOKEN")
        try:
            os.environ["DISCORD_BOT_TOKEN"] = "self-check-placeholder"
            _set_owner_env(None)
            missing_ok, missing_reason = _validate_required_env()
            _set_owner_env("   ")
            blank_ok, blank_reason = _validate_required_env()
            _set_owner_env(owner_id)
            present_ok, present_reason = _validate_required_env()
        finally:
            if token_original is None:
                os.environ.pop("DISCORD_BOT_TOKEN", None)
            else:
                os.environ["DISCORD_BOT_TOKEN"] = token_original
        _record(
            "missing_owner_env_fails_startup",
            (not missing_ok)
            and missing_reason == f"missing_env:{OWNER_IDS_ENV}"
            and (not blank_ok)
            and blank_reason == f"missing_env:{OWNER_IDS_ENV}"
            and present_ok
            and present_reason is None,
            f"missing={missing_reason} blank={blank_reason} present={present_reason}",
        )

        # The NL branch rewrites `content` into this exact shape before the
        # gate runs (see intent_dispatcher.dispatch's approve_task branch), so
        # gating that string is gating the NL path. This deliberately does not
        # invoke the NL resolver helpers here: orchestrator/discord-nl-intent/
        # run_smoke_tests.py asserts each of them has exactly one call site in
        # this file, and a second one would break that structural contract.
        _set_owner_env(owner_id)
        nl_synthesized = "/approve task-0029-research-council-live-augmentation approve"
        nl_denied, nl_reason = _authorize_command(nl_synthesized, "999999999999999999")
        nl_allowed, _ = _authorize_command(nl_synthesized, owner_id)
        _record(
            "nl_resolved_approve_is_also_gated",
            (not nl_denied) and nl_reason == "unauthorized" and nl_allowed,
            f"reason={nl_reason}",
        )

        run_command_calls = {"n": 0}
        original_run_command = globals()["_run_command"]

        def _counting_run_command(command_text: str) -> dict[str, Any]:
            run_command_calls["n"] += 1
            return original_run_command(command_text)

        globals()["_run_command"] = _counting_run_command
        try:
            # Mirror on_message()'s exact order: authorize, and only call
            # _run_command() when the gate allowed the command.
            for blocked in ("/approve task-0001-x approve", "/run task-0001-x", "/retry task-0001-x", "/task something"):
                gate_ok, _ = _authorize_command(blocked, "999999999999999999")
                if gate_ok:
                    _run_command(blocked)
        finally:
            globals()["_run_command"] = original_run_command
        _record(
            "denied_command_never_reaches_run_command",
            run_command_calls["n"] == 0,
            f"run_command_calls={run_command_calls['n']}",
        )

        privileged_denials = {
            command: _authorize_command(command, "999999999999999999")
            for command in (
                "/approve task-0001-x approve",
                "/run task-0001-x",
                "/retry task-0001-x",
                "/task 새 작업 하나",
            )
        }
        _record(
            "non_owner_denied_for_every_privileged_command",
            all((not ok) and why == "unauthorized" for ok, why in privileged_denials.values()),
            f"results={ {k: v[0] for k, v in privileged_denials.items()} }",
        )

        prefix_bypass = {
            command: _authorize_command(command, "999999999999999999")[0]
            for command in ("/approvex task-0001-x approve", "/taskfoo bar", "/runx task-0001-x", "/retryx task-0001-x")
        }
        _record(
            "privileged_prefix_bypass_is_denied",
            not any(prefix_bypass.values()),
            f"results={prefix_bypass}",
        )
    finally:
        _set_owner_env(owner_env_original)

    # --- P2-5 outbound notification boundary -----------------------------
    # Pure-function checks: no relay, no subprocess, no Discord. The real
    # publisher is stubbed where a failure needs to be observed.
    def _applied_approve_result(transition_to: str = "DOING") -> dict[str, Any]:
        return {
            "result_type": "approve_file_write_result",
            "task_id": "task-0001-self-check",
            "applied": True,
            "error": False,
            "reason": "",
            "applied_transition": {"from": "NEEDS_APPROVAL", "to": transition_to},
            "execution_status_transition_applied": True,
            "execution_status_transition_reason": "",
        }

    approve_payload = _notification_payload_for_result(_applied_approve_result("DOING"))
    reject_payload = _notification_payload_for_result(_applied_approve_result("FAILED"))
    _record(
        "notify_only_on_applied_approve",
        isinstance(approve_payload, dict)
        and approve_payload.get("task_id") == "task-0001-self-check"
        and approve_payload.get("from") == "NEEDS_APPROVAL"
        and approve_payload.get("to") == "DOING"
        and isinstance(reject_payload, dict)
        and reject_payload.get("to") == "FAILED",
        f"approve={approve_payload} reject={reject_payload}",
    )

    not_publishable = {
        "usage_error": _error_payload("usage:/approve <task-id> approve|reject"),
        "hold": _approve_writer_result_fail(task_id="task-0001-x", reason="apply_not_ready", kind="hold"),
        "error": _approve_writer_result_fail(task_id="task-0001-x", reason="task_file_write_failed", kind="error"),
        "applied_false": {**_applied_approve_result(), "applied": False},
        "missing_transition": {k: v for k, v in _applied_approve_result().items() if k != "applied_transition"},
        "blank_transition": {**_applied_approve_result(), "applied_transition": {"from": "", "to": ""}},
    }
    _record(
        "notify_skips_error_hold_and_not_applied",
        all(_notification_payload_for_result(r) is None for r in not_publishable.values()),
        f"results={ {k: _notification_payload_for_result(v) for k, v in not_publishable.items()} }",
    )

    non_approve_results = {
        "retired": {"result_type": "command_retired", "command": "/run", "reason": "command_retired"},
        "task": {"result_type": "success", "task_id": "task-0001-x", "file_name": "task-0001-x.md"},
        "status": {"result_type": "status", "id": "task-0001-x", "status": "DOING"},
        "report": {"result_type": "report", "total": 1},
        "help": {"result_type": "help", "lines": []},
        "not_a_dict": "approve_file_write_result",
    }
    _record(
        "notify_skips_non_approve_results",
        all(_notification_payload_for_result(r) is None for r in non_approve_results.values()),
        f"results={ {k: _notification_payload_for_result(v) for k, v in non_approve_results.items()} }",
    )

    payload_keys = set(approve_payload or {})
    serialized_payload = json.dumps(approve_payload, ensure_ascii=False).lower()
    _record(
        "notify_payload_has_no_p_or_run_tag",
        payload_keys == {"task_id", "from", "to", "execution_status_transition_applied", "ts"}
        and not any(k in payload_keys for k in ("p", "tags", "jarvis_run", "jarvis-run"))
        and "jarvis-run" not in serialized_payload
        and "jarvis_run" not in serialized_payload,
        f"keys={sorted(payload_keys)}",
    )

    _record(
        "notify_payload_carries_transition_not_instruction",
        approve_payload is not None
        and approve_payload.get("from") == "NEEDS_APPROVAL"
        and approve_payload.get("to") in ("DOING", "FAILED")
        and not any(word in serialized_payload for word in ("approve", "reject", "grant", "deny")),
        f"payload={approve_payload}",
    )

    original_publisher = globals()["_run_notification_publisher"]

    def _failing_publisher(_payload: dict[str, Any]) -> dict[str, Any]:
        return {"ok": False, "reason": "notification_publish_failed:exit_code:1", "detail": "stub"}

    def _raising_publisher(_payload: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("stub publisher blew up")

    approve_result_obj = _applied_approve_result()
    before_snapshot = json.dumps(approve_result_obj, sort_keys=True, ensure_ascii=False)
    globals()["_run_notification_publisher"] = _failing_publisher
    try:
        failure_outcome = _publish_approval_notification(approve_result_obj)
        globals()["_run_notification_publisher"] = _raising_publisher
        raised_outcome = _publish_approval_notification(approve_result_obj)
    finally:
        globals()["_run_notification_publisher"] = original_publisher
    after_snapshot = json.dumps(approve_result_obj, sort_keys=True, ensure_ascii=False)

    _record(
        "notify_failure_never_mutates_approve_result",
        before_snapshot == after_snapshot
        and approve_result_obj.get("applied") is True
        and approve_result_obj.get("error") is False
        and "notification" not in after_snapshot.lower(),
        f"mutated={before_snapshot != after_snapshot}",
    )

    _record(
        "notify_failure_is_reported_separately",
        isinstance(failure_outcome, dict)
        and failure_outcome.get("ok") is False
        and str(failure_outcome.get("reason", "")).startswith("notification_publish_failed")
        and isinstance(raised_outcome, dict)
        and raised_outcome.get("ok") is False
        and raised_outcome.get("reason") == "notification_unexpected_error"
        and _publish_approval_notification({"result_type": "status"}) is None,
        f"failure={failure_outcome} raised={raised_outcome}",
    )

    _record(
        "notify_uses_dedicated_constant_not_execution_whitelist",
        NOTIFICATION_PUBLISHER_COMMAND == ("node", "orchestrator/buzz-bridge/publish_notification.js")
        and all(NOTIFICATION_PUBLISHER_COMMAND != command for command in EXECUTION_SCRIPT_WHITELIST.values())
        and not any("publish_notification" in str(command) for command in EXECUTION_SCRIPT_WHITELIST.values())
        and len(EXECUTION_SCRIPT_WHITELIST) == 1
        and ("plan_script_execution", "discord_intake_smoke_tests") in EXECUTION_SCRIPT_WHITELIST,
        f"whitelist={dict(EXECUTION_SCRIPT_WHITELIST)}",
    )

    original_repo_root = REPO_ROOT
    # task-0052. The approval and execution paths now append to the audit chain, and
    # the chain resolves its own location from the environment - so without this the
    # self-check would write test entries into the Owner's real, append-only chain,
    # which cannot be undone. Point it at throwaway state for the duration.
    original_state_dir = os.environ.get("JARVIS_LOCAL_STATE_DIR")
    with tempfile.TemporaryDirectory(prefix="jarvis-self-check-") as temp_dir:
        temp_repo = Path(temp_dir)
        os.environ["JARVIS_LOCAL_STATE_DIR"] = str(temp_repo / "audit-state")
        tasks_dir = temp_repo / "memory" / "tasks"
        tasks_dir.mkdir(parents=True, exist_ok=True)

        def _write_task(
            task_id: str,
            status: str,
            updated_at: str,
            title: str = "self-check",
            summary: str = "self-check summary",
        ) -> Path:
            task_file = tasks_dir / f"{task_id}.md"
            task_file.write_text(
                "\n".join(
                    [
                        f"# {task_id}",
                        "",
                        f"- id: `{task_id}`",
                        f"- title: `{title}`",
                        f"- status: `{status}`",
                        # task-0174: a valid ON_HOLD record carries hold_from (task-model 12).
                        *(["- hold_from: `TODO`"] if status == "ON_HOLD" else []),
                        # task-0180: a valid CLOSED record carries closed_reason (task-model 13).
                        *(["- closed_reason: `self-check close`"] if status == "CLOSED" else []),
                        "- repo: `jarvis-core`",
                        "- created_at: `2026-04-01 00:00 UTC`",
                        f"- updated_at: `{updated_at}`",
                        f"- summary: `{summary}`",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            return task_file

        globals()["REPO_ROOT"] = temp_repo
        try:
            transition_ok, transition_reason = _validate_status_transition("NEEDS_APPROVAL", "DOING")
            _record("allowed_transition", transition_ok and transition_reason == "", f"reason={transition_reason}")

            # DOING -> FAILED used to be the counter-example here, which is exactly
            # how the table stayed out of step with the code: the execution path has
            # always performed that transition. A pair that is genuinely absent from
            # the table takes its place.
            invalid_ok, invalid_reason = _validate_status_transition("DONE", "DOING")
            _record(
                "invalid_transition",
                (not invalid_ok) and invalid_reason == "invalid_transition",
                f"reason={invalid_reason}",
            )

            execution_failure_ok, execution_failure_reason = _validate_status_transition(
                "DOING", "FAILED"
            )
            _record(
                "execution_failure_transition_allowed",
                execution_failure_ok and execution_failure_reason == "",
                f"reason={execution_failure_reason}",
            )
            # The workaround task-0053 introduced is kept; this asserts it now agrees
            # with the table rather than compensating for it.
            _record(
                "transition_tables_agree",
                ("DOING", "FAILED") in DURABLE_STATUS_TRANSITIONS
                and frozenset(
                    (source, target)
                    for source, targets in ALLOWED_STATUS_TRANSITIONS.items()
                    for target in targets
                ).issubset(TASK_STATUS_TRANSITIONS),
                f"durable={sorted(DURABLE_STATUS_TRANSITIONS)}",
            )

            old_updated_at = "2026-04-01 00:00 UTC"
            task_id_success = "task-0001-self-check"
            _write_task(task_id_success, "NEEDS_APPROVAL", old_updated_at, title="run demo", summary="self-check summary")
            before_status = _run_status_lookup(f"/status {task_id_success}")
            approve_result = _run_approve_parse(f"/approve {task_id_success} approve")
            after_status = _run_status_lookup(f"/status {task_id_success}")
            status_changed = before_status.get("status") == "NEEDS_APPROVAL" and after_status.get("status") == "DONE"
            updated_at_changed = before_status.get("updated_at") == old_updated_at and after_status.get("updated_at") != old_updated_at
            approve_result_ok = (
                approve_result.get("result_type") == "approve_file_write_result"
                and approve_result.get("applied") is True
                and approve_result.get("error") is False
                and approve_result.get("reason") == ""
            )
            _record("approve_applied_payload", approve_result_ok, f"result={approve_result}")
            execution_status_transition_success_ok = (
                approve_result.get("execution_status_transition_applied") is True
                and approve_result.get("execution_status_transition_reason") == ""
            )
            _record("execution_status_transition_success", execution_status_transition_success_ok, f"result={approve_result}")
            # task-0179: moved here from the retired /run and /retry checks.
            approve_metadata_ok = (
                after_status.get("execution_status") == "success"
                and after_status.get("executed") == "true"
                and after_status.get("success") == "true"
                and after_status.get("dry_run") == "false"
                and after_status.get("mode") == "real"
                and '"source":"approve_file_write_result"' in str(after_status.get("execution_request") or "")
                and str(after_status.get("execution_candidate") or "") != ""
                and str(after_status.get("execution_result") or "") != ""
                and str(after_status.get("execution_summary") or "") != ""
            )
            _record("approve_execution_metadata_persisted", approve_metadata_ok, f"status={after_status}")
            execution_candidate_ok = (
                isinstance(approve_result.get("execution_candidate"), dict)
                and approve_result["execution_candidate"].get("result_type") == "execution_candidate"
                and approve_result["execution_candidate"].get("execution_type") == "script"
                and approve_result["execution_candidate"].get("target") == "discord_intake_smoke_tests"
            )
            _record("execution_candidate_created", execution_candidate_ok, f"result={approve_result}")
            execution_result_script_ok = (
                isinstance(approve_result.get("execution_result_dry_run"), dict)
                and approve_result["execution_result_dry_run"].get("result_type") == "execution_result"
                and approve_result["execution_result_dry_run"].get("execution_type") == "script"
                and approve_result["execution_result_dry_run"].get("executed") is False
                and approve_result["execution_result_dry_run"].get("output_summary") == "dry-run: script execution planned"
            )
            _record("execution_result_dry_run_script", execution_result_script_ok, f"result={approve_result}")
            execution_result_real_whitelist_ok = (
                isinstance(approve_result.get("execution_result"), dict)
                and approve_result["execution_result"].get("result_type") == "execution_result"
                and approve_result["execution_result"].get("execution_type") == "script"
                and approve_result["execution_result"].get("executed") is True
                and approve_result["execution_result"].get("success") is True
            )
            _record("execution_result_real_whitelist_allowed", execution_result_real_whitelist_ok, f"result={approve_result}")
            review_task_after_approve = _run_review_task(f"/review-task {task_id_success}")
            review_execution_metadata_ok = (
                review_task_after_approve.get("result_type") == "review_task_result"
                and review_task_after_approve.get("execution_status") == "success"
                and str(review_task_after_approve.get("execution_summary") or "") != ""
            )
            _record("review_task_execution_metadata_visible", review_execution_metadata_ok, f"result={review_task_after_approve}")
            _record("status_reader_writer_consistency", status_changed, f"before={before_status} after={after_status}")
            _record("updated_at_reader_writer_consistency", updated_at_changed, f"before={before_status} after={after_status}")

            task_id_test_candidate = "task-0004-self-check"
            _write_task(task_id_test_candidate, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="test 검증", summary="테스트 실행")
            test_candidate_result = _run_approve_parse(f"/approve {task_id_test_candidate} approve")
            execution_result_test_ok = (
                isinstance(test_candidate_result.get("execution_result_dry_run"), dict)
                and test_candidate_result["execution_result_dry_run"].get("result_type") == "execution_result"
                and test_candidate_result["execution_result_dry_run"].get("execution_type") == "test"
                and test_candidate_result["execution_result_dry_run"].get("executed") is False
                and test_candidate_result["execution_result_dry_run"].get("output_summary") == "dry-run: test execution planned"
            )
            _record("execution_result_dry_run_test", execution_result_test_ok, f"result={test_candidate_result}")

            task_id_reject = "task-0005-self-check"
            _write_task(task_id_reject, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="run script", summary="승인 후 실행")
            reject_result = _run_approve_parse(f"/approve {task_id_reject} approve")
            execution_result_reject_ok = (
                isinstance(reject_result.get("execution_result"), dict)
                and reject_result["execution_result"].get("result_type") == "execution_result"
                and reject_result["execution_result"].get("executed") is False
                and reject_result["execution_result"].get("success") is False
                and reject_result["execution_result"].get("error_reason") == "script_action_target_not_whitelisted"
            )
            _record("execution_result_real_whitelist_rejected", execution_result_reject_ok, f"result={reject_result}")
            reject_status_after = _run_status_lookup(f"/status {task_id_reject}")
            execution_status_transition_reject_ok = (
                reject_result.get("execution_status_transition_applied") is False
                and reject_result.get("execution_status_transition_reason") == "execution_not_executed"
                and reject_status_after.get("status") == "DOING"
            )
            _record("execution_status_transition_not_executed", execution_status_transition_reject_ok, f"result={reject_result}")

            task_id_fail = "task-0006-self-check"
            _write_task(task_id_fail, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="run demo", summary="self-check summary")
            original_build_execution_result_real = _build_execution_result_real
            try:
                globals()["_build_execution_result_real"] = lambda execution_request: {
                    "result_type": "execution_result",
                    "task_id": str(execution_request.get("task_id") or ""),
                    "execution_type": str(execution_request.get("execution_type") or ""),
                    "action": str(execution_request.get("action") or ""),
                    "executed": True,
                    "success": False,
                    "output_summary": "forced_failure",
                    "error_reason": "execution_failed:exit_code:1",
                }
                fail_result = _run_approve_parse(f"/approve {task_id_fail} approve")
            finally:
                globals()["_build_execution_result_real"] = original_build_execution_result_real
            fail_status_after = _run_status_lookup(f"/status {task_id_fail}")
            execution_status_transition_failure_ok = (
                fail_result.get("result_type") == "approve_file_write_result"
                and fail_result.get("applied") is True
                and fail_result.get("execution_status_transition_applied") is True
                and fail_result.get("execution_status_transition_reason") == ""
                and fail_status_after.get("status") == "FAILED"
            )
            _record("execution_status_transition_failed", execution_status_transition_failure_ok, f"result={fail_result}")
            # task-0179: moved here from the retired /run checks.
            status_execution_error_reply = _format_reply(fail_status_after)
            _record(
                "status_execution_error_metadata_visible",
                fail_status_after.get("execution_status") == "failed"
                and fail_status_after.get("error") == "execution_failed:exit_code:1"
                and fail_status_after.get("message") == "forced_failure"
                and "- error: `execution_failed:exit_code:1`" in status_execution_error_reply
                and "- message: `forced_failure`" in status_execution_error_reply,
                f"status={fail_status_after} reply={status_execution_error_reply}",
            )

            task_id_transition_fail = "task-0007-self-check"
            _write_task(task_id_transition_fail, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="run demo", summary="self-check summary")
            # task-0055 moved this injection point. The execution-result transition no
            # longer goes through _apply_task_status_transition; it is part of the
            # single atomic write, so the failure is injected at that write's replace
            # seam instead. The assertion is unchanged: a failed execution-result
            # transition must not turn a successful approval into a failure.
            original_record_execution = record_task_execution_result

            def _failing_replace(_temp: Path, _target: Path) -> None:
                raise OSError("injected replace failure")

            try:
                globals()["record_task_execution_result"] = functools.partial(
                    original_record_execution, _replace_file=_failing_replace
                )
                transition_fail_result = _run_approve_parse(f"/approve {task_id_transition_fail} approve")
            finally:
                globals()["record_task_execution_result"] = original_record_execution
            transition_fail_status_after = _run_status_lookup(f"/status {task_id_transition_fail}")
            execution_status_transition_failure_non_blocking_ok = (
                transition_fail_result.get("result_type") == "approve_file_write_result"
                and transition_fail_result.get("applied") is True
                and transition_fail_result.get("execution_status_transition_applied") is False
                and transition_fail_result.get("execution_status_transition_reason") == "transition_not_applied:write_failed"
                and transition_fail_status_after.get("status") == "DOING"
            )
            _record(
                "execution_status_transition_failure_non_blocking",
                execution_status_transition_failure_non_blocking_ok,
                f"result={transition_fail_result}",
            )

            task_id_mismatch = "task-0002-self-check"
            _write_task(task_id_mismatch, "DOING", "2026-04-01 00:00 UTC")
            mismatch_result = _run_approve_parse(f"/approve {task_id_mismatch} approve")
            mismatch_ok = (
                mismatch_result.get("result_type") == "approve_file_write_result"
                and mismatch_result.get("applied") is False
                and mismatch_result.get("error") is False
                and mismatch_result.get("reason") == "status_mismatch"
            )
            _record("status_mismatch", mismatch_ok, f"result={mismatch_result}")

            not_found_result = _run_approve_parse("/approve task-9999-self-check approve")
            not_found_ok = (
                not_found_result.get("result_type") == "approve_file_write_result"
                and not_found_result.get("applied") is False
                and not_found_result.get("error") is False
                and not_found_result.get("reason") == "task_not_found"
            )
            _record("task_not_found", not_found_ok, f"result={not_found_result}")

            task_id_no_candidate = "task-0003-self-check"
            _write_task(task_id_no_candidate, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="문서 정리", summary="범위 확인")
            no_candidate_result = _run_approve_parse(f"/approve {task_id_no_candidate} approve")
            no_candidate_ok = (
                no_candidate_result.get("result_type") == "approve_file_write_result"
                and no_candidate_result.get("applied") is True
                and no_candidate_result.get("execution_candidate") is None
                and no_candidate_result.get("execution_result_dry_run") is None
                and no_candidate_result.get("execution_result") is None
            )
            _record("execution_candidate_not_created", no_candidate_ok, f"result={no_candidate_result}")

            status_usage_error = _run_status_lookup("/status")
            status_usage_error_ok = (
                status_usage_error.get("result_type") == "error"
                and status_usage_error.get("reason") == "usage:/status <task-id>"
            )
            _record("status_usage_error", status_usage_error_ok, f"result={status_usage_error}")

            status_not_found = _run_status_lookup("/status task-9998-self-check")
            status_not_found_ok = status_not_found.get("result_type") == "not_found"
            _record("status_not_found", status_not_found_ok, f"result={status_not_found}")

            status_execution_visible = _run_status_lookup(f"/status {task_id_success}")
            status_execution_visible_ok = (
                status_execution_visible.get("result_type") == "status"
                and status_execution_visible.get("id") == task_id_success
                and status_execution_visible.get("execution_status") == "success"
                and str(status_execution_visible.get("execution_summary") or "") != ""
            )
            _record("status_execution_metadata_visible", status_execution_visible_ok, f"result={status_execution_visible}")

            status_dry_run_only = _run_status_lookup(f"/status {task_id_reject}")
            status_dry_run_only_ok = (
                status_dry_run_only.get("result_type") == "status"
                and status_dry_run_only.get("id") == task_id_reject
                and status_dry_run_only.get("execution_status") == "not_executed"
            )
            _record("status_dry_run_only_safe", status_dry_run_only_ok, f"result={status_dry_run_only}")

            # task-0179: /run and /retry are retired. Whatever the task, its status, its
            # keywords or its source, they answer with a notice and leave every file as it was.
            # The execution flow they used is covered by the /approve checks above.
            retired_tasks = [
                _write_task("task-9179-retired-doing", "DOING", "2026-04-01 00:00 UTC", title="run demo smoke", summary="run demo smoke"),
                _write_task("task-9180-retired-failed", "FAILED", "2026-04-01 00:00 UTC", title="run demo smoke", summary="run demo smoke"),
                _write_task("task-9181-retired-approval", "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="run demo", summary="self-check summary"),
            ]
            retired_before = [path.read_bytes() for path in retired_tasks]
            retired_results = [
                _run_command(f"{command} {path.stem}") for command in RETIRED_COMMANDS for path in retired_tasks
            ] + [_run_command("/run"), _run_command("/retry"), _run_command("/run a b")]
            _record(
                "run_and_retry_retired_change_nothing",
                all(result.get("result_type") == "command_retired" for result in retired_results)
                and [path.read_bytes() for path in retired_tasks] == retired_before
                and all(result.get("command") in RETIRED_COMMANDS for result in retired_results)
                and _run_command("/runx task-9179-retired-doing").get("result_type") != "command_retired"
                and _run_command("/retryfoo").get("result_type") != "command_retired",
                f"results={retired_results}",
            )
            retired_reply = _format_reply(_run_command("/run task-9179-retired-doing"))
            _record(
                "run_and_retry_retired_reply_points_elsewhere",
                "폐기된 명령" in retired_reply and "아무것도 실행하거나 바꾸지 않았습니다" in retired_reply
                and "`/approve <task-id> approve`" in retired_reply and "`/go <task-id>`" in retired_reply
                and "Jarvis Console" in retired_reply,
                f"reply={retired_reply}",
            )

            help_result = _run_help("/help")
            help_ok = (
                help_result.get("result_type") == "help"
                and any(str(line).startswith("/approve <task-id> approve|reject - 승인/반려") for line in (help_result.get("lines") or []))
                and any(str(line).startswith("/run, /retry - 폐기됨 (task-0179)") for line in (help_result.get("lines") or []))
                and not any(str(line).startswith(("/run <task-id>", "/retry <task-id>")) for line in (help_result.get("lines") or []))
                and any(str(line).startswith("/status <task-id> - 단건 상태 확인") for line in (help_result.get("lines") or []))
            )
            _record("help_command", help_ok, f"result={help_result}")

            help_usage_error = _run_help("/help extra")
            help_usage_error_ok = (
                help_usage_error.get("result_type") == "error"
                and help_usage_error.get("reason") == "usage:/help"
            )
            _record("help_usage_error", help_usage_error_ok, f"result={help_usage_error}")

            # task-0241: the read-only goal status command is listed and refuses a goal it cannot find.
            goal_status_missing = _run_command("/goal goal-20990101-000000-000 status")
            goal_status_ok = (
                any(str(line).startswith("/goal <goal-id> status - ") for line in (help_result.get("lines") or []))
                and goal_status_missing.get("result_type") == "error"
                and goal_status_missing.get("reason") == "goal_plan_not_found"
                and _run_command("/goal goal-20990101-000000-000 status x").get("reason") == "usage:/goal <goal-id> approve"
            )
            _record("goal_status_command", goal_status_ok, f"result={goal_status_missing}")

            # task-0243: the budget command is listed, checks the amount first and refuses a goal it
            # cannot find before the ledger is touched.
            budget_missing = _run_command("/goal goal-20990101-000000-000 budget 5")
            budget_bad = _run_command("/goal goal-20990101-000000-000 budget 5.001")
            goal_budget_ok = (
                any(str(line).startswith("/goal <goal-id> budget <USD> - ") for line in (help_result.get("lines") or []))
                and budget_missing.get("reason") == "goal_plan_not_found"
                and budget_bad.get("reason") == "goal_budget_amount_invalid"
                and _run_command("/goal goal-20990101-000000-000 budget 0").get("reason") == "goal_budget_amount_out_of_range"
                and _run_command("/goal goal-20990101-000000-000 budget").get("reason") == "usage:/goal <goal-id> budget <USD>"
                and "소수 둘째 자리까지" in _format_reply(budget_bad)
                and goal_budget.parse_amount("$5.00") == goal_budget.parse_amount("5") == (500, "")
            )
            _record("goal_budget_command", goal_budget_ok, f"missing={budget_missing} bad={budget_bad}")

            # task-0252: the run check's amounts per kind, the kind order /go uses, and the reply to a
            # refused /go. Built from a payload; nothing is read from or written to a real ledger.
            short_reply = _format_reply({**_error_payload(goal_budget.RUN_SHORT), "budget_precheck": True,
                                         "task_id": "task-9252-x", "goal_id": "goal-20990101-000000-000",
                                         "run_kind": "modify", "suffix": "", "need_cents": 95, "left_cents": 60})
            blocked_reply = _format_reply({**_error_payload("goal_budget_usage_log_failed"), "budget_precheck": True,
                                           "task_id": "task-9252-x", "goal_id": "goal-20990101-000000-000",
                                           "run_kind": "recheck", "suffix": "recheck", "need_cents": 35, "left_cents": 0})
            goal_run_check_ok = (
                {kind: goal_budget.run_need_cents(kind) for kind in goal_budget.RUN_STAGES}
                == {"modify": 95, "revise": 95, "resume": 35, "recheck": 35, "report": 60}
                and [_go_run_kind("revise", True, False), _go_run_kind("recheck", False, False), _go_run_kind("", True, False),
                     _go_run_kind("", False, True), _go_run_kind("", False, False)] == ["revise", "recheck", "report", "resume", "modify"]
                and "`goal_budget_run_short`" in short_reply and "남은 예산 $0.60 · 이 실행에 필요 $0.95 (Worker $0.60 + Reviewer $0.35)" in short_reply
                and "예산을 올린 뒤 `/go task-9252-x` 다시 보내기" in short_reply
                and "바꾸지 않았고 AI 호출도 하지 않았습니다" in short_reply
                and "다음 선택지: 없음 (자동 복구 없음 · Owner 판단 필요)" in blocked_reply
                and "NEEDS_APPROVAL" in blocked_reply and "`/go task-9252-x accept`" in blocked_reply
            )
            _record("goal_run_check", goal_run_check_ok, f"short={short_reply[:300]} blocked={blocked_reply[:300]}")

            # task-0242: the goal usage lines never show an unknown cost or an unreadable log as $0.
            usage_missing = _goal_usage_lines({"available": False, "reason": "usage_log_missing"})
            usage_mixed = _goal_usage_lines({
                "available": True, "calls": 3, "total": 0.5, "unknown": 1, "unreadable_lines": 2, "by_task": {},
                "stages": {"lead_goal": {"calls": 1, "cost": 0.2, "unknown": 0},
                           "worker": {"calls": 2, "cost": 0.3, "unknown": 1}},
            })
            goal_usage_ok = (
                any("목표 사용량" in str(line) for line in (help_result.get("lines") or []) if str(line).startswith("/goal <goal-id> status - "))
                and usage_missing == ["- 사용량: 확인 불가(`usage_log_missing`). 0으로 보지 않습니다."]
                and usage_mixed[0] == "- 사용량(API 환산 추정): 합계 $0.50 · 팀장 1회 $0.20 · Worker 2회 $0.30 · 비용 정보 없음 1건(합계에 넣지 않음)"
                and usage_mixed[1].startswith("⚠️ 사용량 기록에서 읽지 못한 줄 2개")
                and _goal_usage_lines({"available": True, "calls": 0}) == ["- 사용량(API 환산 추정): 기록된 호출 없음"]
            )
            _record("goal_usage_lines", goal_usage_ok, f"missing={usage_missing} mixed={usage_mixed}")

            today_ymd = datetime.now(UTC).strftime("%Y-%m-%d")
            _write_task("task-0101-retro-done", "DONE", f"{today_ymd} 10:00 UTC", title="retro done item")
            _write_task("task-0102-retro-blocked", "BLOCKED", f"{today_ymd} 11:00 UTC", title="retro blocked item")
            retro_today_result = _run_retro_today("/retro today")
            retro_today_ok = (
                retro_today_result.get("result_type") == "retro_today"
                and int(retro_today_result.get("total") or 0) >= 2
                and int((retro_today_result.get("counts") or {}).get("DONE") or 0) >= 1
                and int((retro_today_result.get("counts") or {}).get("BLOCKED") or 0) >= 1
                and "retro done item" in (retro_today_result.get("completed_titles") or [])
                and "retro blocked item" in (retro_today_result.get("follow_up_titles") or [])
            )
            _record("retro_today_command", retro_today_ok, f"result={retro_today_result}")

            retro_usage_error = _run_retro_today("/retro")
            retro_usage_error_ok = (
                retro_usage_error.get("result_type") == "error"
                and retro_usage_error.get("reason") == "usage:/retro today"
            )
            _record("retro_usage_error", retro_usage_error_ok, f"result={retro_usage_error}")

            retro_usage_extra_error = _run_retro_today("/retro today extra")
            retro_usage_extra_error_ok = (
                retro_usage_extra_error.get("result_type") == "error"
                and retro_usage_extra_error.get("reason") == "usage:/retro today"
            )
            _record("retro_usage_extra_error", retro_usage_extra_error_ok, f"result={retro_usage_extra_error}")

            status_invalid_task_id = _run_status_lookup("/status task-0002")
            status_invalid_task_id_ok = (
                status_invalid_task_id.get("result_type") == "error"
                and status_invalid_task_id.get("reason") == "invalid_task_id_format"
            )
            _record("status_invalid_task_id_format", status_invalid_task_id_ok, f"result={status_invalid_task_id}")

            report_today_extra_error = _run_command("/report today extra")
            report_today_extra_error_ok = (
                report_today_extra_error.get("result_type") == "error"
                and report_today_extra_error.get("reason") == "usage:/report today"
            )
            _record("report_today_extra_usage", report_today_extra_error_ok, f"result={report_today_extra_error}")

            _write_task("task-0110-report-visible", "DONE", "2099-01-01 00:00 UTC", title="report visible item")
            report_result = _run_command("/report")
            report_reply = _format_reply(report_result)
            report_recent_title_visible_ok = (
                report_result.get("result_type") == "report"
                and "task-0110-report-visible" in report_reply
                and "report visible item" in report_reply
            )
            _record("report_recent_title_visible", report_recent_title_visible_ok, f"reply={report_reply}")

            # --- task-0174 ON_HOLD in /report, /report today and /retro today --------
            legacy_status_order = ("TODO", "DOING", "BLOCKED", "DONE", "FAILED", "NEEDS_APPROVAL")
            _record(
                "report_status_order_matches_vocabulary",
                set(REPORT_STATUS_ORDER) == set(TASK_ALLOWED_STATUSES)
                and len(REPORT_STATUS_ORDER) == len(set(REPORT_STATUS_ORDER)) == 8
                and REPORT_STATUS_ORDER.index("ON_HOLD") == REPORT_STATUS_ORDER.index("BLOCKED") + 1
                and REPORT_STATUS_ORDER[-1] == "CLOSED"
                and tuple(s for s in REPORT_STATUS_ORDER if s not in ("ON_HOLD", "CLOSED")) == legacy_status_order,
                f"order={REPORT_STATUS_ORDER} vocabulary={sorted(TASK_ALLOWED_STATUSES)}",
            )

            def _status_lines(reply: str) -> list[tuple[str, int]]:
                return [
                    (matched.group(1), int(matched.group(2)))
                    for matched in (re.fullmatch(r"- ([A-Z_]+): (\d+)", line) for line in reply.splitlines())
                    if matched
                ]

            def _counts_match_total(result: dict[str, Any]) -> bool:
                counts = result.get("counts") or {}
                return list(counts) == list(REPORT_STATUS_ORDER) and sum(counts.values()) == result.get("total")

            def _reply_lines_ok(result: dict[str, Any]) -> bool:
                lines = _status_lines(_format_reply(result))
                counts = result.get("counts") or {}
                return lines == [(status, counts.get(status, 0)) for status in REPORT_STATUS_ORDER]

            today_ymd_hold = datetime.now(UTC).strftime("%Y-%m-%d")
            report_before = _run_report("/report")
            today_before = _run_report_today("/report today")
            retro_before = _run_retro_today("/retro today")
            _write_task("task-0111-report-on-hold", "ON_HOLD", f"{today_ymd_hold} 12:00 UTC", title="report on hold item")
            report_after = _run_report("/report")
            today_after = _run_report_today("/report today")
            retro_after = _run_retro_today("/retro today")
            for name, before, after in (
                ("report", report_before, report_after),
                ("report_today", today_before, today_after),
                ("retro_today", retro_before, retro_after),
            ):
                _record(
                    f"{name}_counts_on_hold",
                    (after.get("counts") or {}).get("ON_HOLD") == (before.get("counts") or {}).get("ON_HOLD", 0) + 1
                    and after.get("total") == before.get("total", 0) + 1
                    and _counts_match_total(before)
                    and _counts_match_total(after),
                    f"before={before.get('counts')} after={after.get('counts')} total={after.get('total')}",
                )
                _record(f"{name}_reply_status_lines", _reply_lines_ok(after), f"reply={_format_reply(after)}")
            _record(
                "retro_today_on_hold_not_follow_up",
                retro_after.get("follow_up_titles") == retro_before.get("follow_up_titles")
                and retro_after.get("completed_titles") == retro_before.get("completed_titles")
                and retro_after.get("summary_line") == retro_before.get("summary_line")
                and "report on hold item" not in (retro_after.get("follow_up_titles") or []),
                f"before={retro_before} after={retro_after}",
            )
            _record(
                "report_empty_reply_status_lines",
                _reply_lines_ok(_empty_report_payload()) and _counts_match_total(_empty_report_payload()),
                f"reply={_format_reply(_empty_report_payload())}",
            )

            # A day with only an ON_HOLD update is not a follow-up day.
            with tempfile.TemporaryDirectory(prefix="jarvis-self-check-hold-") as hold_dir:
                hold_repo = Path(hold_dir)
                hold_tasks = hold_repo / "memory" / "tasks"
                hold_tasks.mkdir(parents=True)
                (hold_tasks / "task-0111-report-on-hold.md").write_bytes(
                    (tasks_dir / "task-0111-report-on-hold.md").read_bytes()
                )
                globals()["REPO_ROOT"] = hold_repo
                try:
                    hold_only_retro = _run_retro_today("/retro today")
                finally:
                    globals()["REPO_ROOT"] = temp_repo
            _record(
                "retro_today_on_hold_only_moves_forward",
                hold_only_retro.get("total") == 1
                and (hold_only_retro.get("counts") or {}).get("ON_HOLD") == 1
                and hold_only_retro.get("follow_up_titles") == []
                and hold_only_retro.get("summary_line") == "today moved forward on 1 tasks",
                f"result={hold_only_retro}",
            )

            review_expected = {
                "TODO": ("아직 구현 전 또는 계획 단계일 수 있음", ["요구사항과 범위를 다시 확인한다", "작업 착수 조건을 정리한다"]),
                "DOING": ("진행 중 작업으로 보임", ["진행 중 산출물을 점검한다", "남은 작업을 우선순위로 정리한다"]),
                "DONE": ("완료 상태로 보임", ["검증 근거와 결과를 최종 점검한다"]),
                "FAILED": ("실패 원인/재시도 계획 점검 필요", ["실패 원인을 명시한다", "재시도 조건과 계획을 정리한다"]),
                "NEEDS_APPROVAL": ("승인 대기 상태로 보임", ["승인 요청 항목과 사유를 점검한다", "승인 후 즉시 수행할 다음 작업을 정리한다"]),
                "BLOCKED": ("차단 원인과 해소 조건 점검 필요", ["차단 원인을 summary에 명확히 기록한다", "의존 주체와 재시도 조건을 확인한다"]),
                "ON_HOLD": (
                    "의도적으로 보류된 상태로 보임(Owner 재우선순위 대기)",
                    [
                        "summary의 보류 사유와 재개 조건을 확인한다",
                        "재개는 Owner 결정 뒤 Jarvis Console Resume으로 보류 전 상태(hold_from)로 되돌린다",
                    ],
                ),
                "CLOSED": (
                    "Owner가 완료 조건 없이 종료한 상태(다시 열지 않음)",
                    ["closed_reason의 종료 사유를 확인한다", "같은 작업을 다시 하려면 새 task를 만든다"],
                ),
            }
            review_actual = {
                status: (_build_review_notes(status), _build_recommended_next_steps(status))
                for status in REPORT_STATUS_ORDER
            }
            _record("review_task_status_guidance", review_actual == review_expected, f"actual={review_actual}")
            # The /review-task command on a real ON_HOLD record carries that guidance end to end.
            review_on_hold = _run_review_task("/review-task task-0111-report-on-hold")
            review_on_hold_reply = _format_reply(review_on_hold)
            _record(
                "review_task_on_hold_command",
                review_on_hold.get("result_type") == "review_task_result"
                and review_on_hold.get("status") == "ON_HOLD"
                and review_on_hold.get("review_notes") == review_expected["ON_HOLD"][0]
                and review_on_hold.get("recommended_next_steps") == review_expected["ON_HOLD"][1]
                and review_expected["ON_HOLD"][0] in review_on_hold_reply,
                f"result={review_on_hold} reply={review_on_hold_reply}",
            )

            # --- task-0180 CLOSED: counted, not a follow-up, and never runs again ---------
            closed_report_before = _run_report("/report")
            closed_retro_before = _run_retro_today("/retro today")
            closed_task = _write_task(
                "task-0112-report-closed", "CLOSED", f"{today_ymd_hold} 12:30 UTC", title="report closed item"
            )
            closed_report_after = _run_report("/report")
            closed_retro_after = _run_retro_today("/retro today")
            _record(
                "report_counts_closed",
                (closed_report_after.get("counts") or {}).get("CLOSED")
                == (closed_report_before.get("counts") or {}).get("CLOSED", 0) + 1
                and _counts_match_total(closed_report_after)
                and _reply_lines_ok(closed_report_after)
                and "- CLOSED: " in _format_reply(closed_report_after),
                f"before={closed_report_before.get('counts')} after={closed_report_after.get('counts')}",
            )
            _record(
                "retro_today_closed_not_follow_up",
                closed_retro_after.get("follow_up_titles") == closed_retro_before.get("follow_up_titles")
                and "report closed item" not in (closed_retro_after.get("follow_up_titles") or []),
                f"before={closed_retro_before} after={closed_retro_after}",
            )
            review_closed = _run_review_task("/review-task task-0112-report-closed")
            _record(
                "review_task_closed_command",
                review_closed.get("status") == "CLOSED"
                and review_closed.get("review_notes") == review_expected["CLOSED"][0]
                and review_closed.get("recommended_next_steps") == review_expected["CLOSED"][1],
                f"result={review_closed}",
            )
            # /go, /go accept, /go recover and /go resume refuse CLOSED with the status in the
            # reason, before any lock or write; the record stays byte for byte.
            closed_before = closed_task.read_bytes()
            closed_go = {
                suffix: _run_command(f"/go task-0112-report-closed{suffix}")
                for suffix in ("", " accept", " recover", " resume")
            }
            _record(
                "go_refuses_closed_task",
                closed_go[""].get("reason") == "status_not_startable:CLOSED"
                and closed_go[" accept"].get("reason") == "accept_requires_failed:CLOSED"
                and closed_go[" recover"].get("reason") == "recover_requires_doing:CLOSED"
                and closed_go[" resume"].get("reason") == "status_not_startable:CLOSED"
                and closed_task.read_bytes() == closed_before
                and not _worker_running(),
                f"results={closed_go}",
            )

            # --- task-0052 audit chain integration -----------------------------
            # The chain is isolated to throwaway state for this whole block, so
            # these append to a temp chain and never touch the Owner's real one.
            audit_paths = resolve_audit_chain_paths()

            def _chain_entries() -> list[dict[str, Any]]:
                if not audit_paths.chain_file.exists():
                    return []
                return [
                    json.loads(line)
                    for line in audit_paths.chain_file.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]

            task_id_audit = "task-0020-self-check"
            _write_task(task_id_audit, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="run demo", summary="self-check summary")
            audit_before = len(_chain_entries())
            audit_approve = _run_approve_parse(f"/approve {task_id_audit} approve")
            audit_entries = _chain_entries()
            approval_entry = next(
                (e for e in audit_entries if e["kind"] == "owner_approval" and e["task_id"] == task_id_audit),
                None,
            )
            execution_entry = next(
                (e for e in audit_entries if e["kind"] == "execution_result" and e["task_id"] == task_id_audit),
                None,
            )
            _record(
                "audit_owner_approval_recorded",
                approval_entry is not None
                and approval_entry["payload"]["decision"] == "approve"
                and approval_entry["payload"]["applied"] is True
                and audit_approve.get("audit_error") is None,
                f"entry={approval_entry} audit_error={audit_approve.get('audit_error')}",
            )
            _record(
                "audit_execution_result_recorded",
                execution_entry is not None and execution_entry["payload"]["source"] == "approve_file_write_result",
                f"entry={execution_entry}",
            )
            # The approval pipeline stays unaware of identity (P2-4) and the schema
            # refuses it outright - assert the recorded payload really has none.
            _record(
                "audit_payload_has_no_owner_identity",
                approval_entry is not None
                and not ({"user_id", "author_id", "discord_user_id", "owner_id"} & set(approval_entry["payload"])),
                f"payload_keys={sorted(approval_entry['payload']) if approval_entry else None}",
            )
            chain_state = verify_audit_chain(audit_paths.chain_file)
            _record(
                "audit_chain_verifies_after_approval",
                chain_state.get("valid") is True and chain_state.get("length", 0) > audit_before,
                f"chain={chain_state}",
            )

            # --- task-0066: startup chain read is warning-only and read-only ----
            # The chain here is already isolated to throwaway state by the block
            # above, so every case below builds on that temp chain and the Owner's
            # real one is never opened.
            chain_file = audit_paths.chain_file
            healthy_bytes = chain_file.read_bytes()

            healthy_state = _audit_chain_state()
            _record(
                "audit_state_reports_healthy_chain",
                healthy_state.get("valid") is True
                and healthy_state.get("length", 0) > 0
                and isinstance(healthy_state.get("head_hash"), str),
                f"state={healthy_state}",
            )

            # Reading must not create, extend or rewrite anything.
            _audit_chain_state()
            _report_audit_chain_at_startup()
            _record(
                "audit_state_never_writes_to_chain",
                chain_file.read_bytes() == healthy_bytes,
                "bytes unchanged after two reads",
            )

            # A chain that has never been written is a normal state, not a failure.
            moved_aside = chain_file.with_suffix(".jsonl.self-check-bak")
            chain_file.rename(moved_aside)
            first_boot_state = _audit_chain_state()
            _record(
                "audit_state_first_boot_is_valid_and_empty",
                first_boot_state.get("valid") is True
                and first_boot_state.get("length") == 0
                and first_boot_state.get("head_hash") is None,
                f"state={first_boot_state}",
            )
            _record(
                "audit_state_read_does_not_create_chain_file",
                not chain_file.exists(),
                f"exists={chain_file.exists()}",
            )

            # An existing but empty file reads the same way.
            chain_file.write_bytes(b"")
            empty_state = _audit_chain_state()
            _record(
                "audit_state_empty_file_is_valid_and_empty",
                empty_state.get("valid") is True and empty_state.get("length") == 0,
                f"state={empty_state}",
            )

            # Tampering: the reported reason is the verifier's stable code, and no
            # value from the chain rides along with it (decision 5).
            tampered = healthy_bytes.replace(_SELF_CHECK_DECISION_APPROVE, _SELF_CHECK_DECISION_REJECT, 1)
            chain_file.write_bytes(tampered)
            tampered_state = _audit_chain_state()
            _record(
                "audit_state_reports_tampered_chain",
                tampered_state.get("valid") is False
                and tampered_state.get("reason") == "hash_mismatch"
                and "length" not in tampered_state
                and "detail" not in tampered_state
                and "first_bad_seq" not in tampered_state,
                f"state={tampered_state}",
            )

            # A torn final write reports the verifier's own code too (task-0061).
            chain_file.write_bytes(healthy_bytes.rstrip(_SELF_CHECK_EOL_BYTES))
            truncated_state = _audit_chain_state()
            _record(
                "audit_state_reports_truncated_final_line",
                truncated_state.get("valid") is False
                and truncated_state.get("reason") == "missing_trailing_newline",
                f"state={truncated_state}",
            )

            # A corrupt chain must not stop the bot: the startup hook returns the
            # same state instead of raising or exiting.
            startup_state = _report_audit_chain_at_startup()
            _record(
                "audit_startup_warns_without_refusing_to_start",
                startup_state.get("valid") is False
                and startup_state.get("reason") == "missing_trailing_newline",
                f"state={startup_state}",
            )

            # Every bad JARVIS_LOCAL_STATE_DIR must surface as a stable code, never
            # as an exception escaping into the startup path.
            state_dir_now = os.environ.get("JARVIS_LOCAL_STATE_DIR")
            # THIS_DIR, unlike REPO_ROOT, is not monkeypatched above - and the
            # store judges "inside the repo" against its own real repo root, not
            # this module's, so the temp tree would not trip the guard.
            real_repo_root = THIS_DIR.parent.parent
            bad_dirs = (
                ("relative", "relative/state/dir", "local_state_dir_must_be_absolute"),
                ("inside_repo", str(real_repo_root), "local_state_dir_inside_repo"),
                ("inside_repo_subdir", str(real_repo_root / "memory"), "local_state_dir_inside_repo"),
            )
            bad_dir_results = []
            for label, value, expected in bad_dirs:
                os.environ["JARVIS_LOCAL_STATE_DIR"] = value
                try:
                    bad_state = _audit_chain_state()
                finally:
                    if state_dir_now is None:
                        os.environ.pop("JARVIS_LOCAL_STATE_DIR", None)
                    else:
                        os.environ["JARVIS_LOCAL_STATE_DIR"] = state_dir_now
                bad_dir_results.append(
                    (label, bad_state.get("valid") is False and bad_state.get("reason") == expected, bad_state)
                )
            _record(
                "audit_state_bad_state_dir_returns_stable_code",
                all(ok for _, ok, _ in bad_dir_results),
                f"results={bad_dir_results}",
            )

            chain_file.write_bytes(healthy_bytes)
            moved_aside.unlink(missing_ok=True)

            # /status carries the chain state without disturbing the task fields.
            status_with_chain = _run_status_lookup(f"/status {task_id_success}")
            chain_in_status = status_with_chain.get("audit_chain")
            _record(
                "status_reports_valid_audit_chain",
                isinstance(chain_in_status, dict)
                and chain_in_status.get("valid") is True
                and chain_in_status.get("length", 0) > 0
                and status_with_chain.get("id") == task_id_success
                and status_with_chain.get("execution_status") == "success",
                f"audit_chain={chain_in_status}",
            )
            _record(
                "status_reply_shows_audit_chain",
                "audit chain:" in _format_reply(status_with_chain),
                f"reply={_format_reply(status_with_chain)}",
            )

            chain_file.write_bytes(tampered)
            status_corrupt = _run_status_lookup(f"/status {task_id_success}")
            corrupt_in_status = status_corrupt.get("audit_chain")
            _record(
                "status_reports_corrupt_audit_chain",
                isinstance(corrupt_in_status, dict)
                and corrupt_in_status.get("valid") is False
                and corrupt_in_status.get("reason") == "hash_mismatch"
                and status_corrupt.get("id") == task_id_success,
                f"audit_chain={corrupt_in_status}",
            )
            chain_file.write_bytes(healthy_bytes)

            # /status must not repair, extend or rewrite the chain.
            before_status_bytes = chain_file.read_bytes()
            _run_status_lookup(f"/status {task_id_success}")
            _record(
                "status_never_writes_to_chain",
                chain_file.read_bytes() == before_status_bytes,
                "bytes unchanged after /status",
            )

            # --- decision 5-b: a rejection must not reach the execution flow ----
            task_id_no_exec = "task-0021-self-check"
            _write_task(task_id_no_exec, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="run demo", summary="self-check summary")
            reject_exec = _run_approve_parse(f"/approve {task_id_no_exec} reject")
            reject_status = _run_status_lookup(f"/status {task_id_no_exec}")
            reject_entries = [e for e in _chain_entries() if e["task_id"] == task_id_no_exec]
            _record(
                "reject_skips_execution_flow",
                reject_exec.get("applied") is True
                and reject_exec.get("execution_result") is None
                and reject_exec.get("execution_candidate") is None
                and reject_exec.get("execution_status_transition_reason") == "execution_skipped_on_reject"
                and reject_status.get("status") == "FAILED",
                f"result={reject_exec} status={reject_status}",
            )
            # The title matches the whitelisted target, so before this fix the
            # rejection ran the subprocess and left execution metadata behind.
            _record(
                "reject_leaves_no_execution_metadata",
                str(reject_status.get("execution_status") or "") == ""
                and str(reject_status.get("execution_result") or "") == "",
                f"status={reject_status}",
            )
            _record(
                "reject_records_no_execution_audit_entry",
                len(reject_entries) == 1 and reject_entries[0]["kind"] == "owner_approval",
                f"entries={[e['kind'] for e in reject_entries]}",
            )

            # --- decision 1: an append failure fails the approval, without rollback
            task_id_audit_fail = "task-0022-self-check"
            _write_task(task_id_audit_fail, "NEEDS_APPROVAL", "2026-04-01 00:00 UTC", title="plain task", summary="self-check summary")
            original_record_owner_approval = globals()["record_owner_approval"]

            def _failing_record(**_fields: Any) -> None:
                raise AuditChainError("audit_store_lock_timeout", detail="C:/secret/path/chain.jsonl")

            globals()["record_owner_approval"] = _failing_record
            try:
                audit_fail_result = _run_approve_parse(f"/approve {task_id_audit_fail} approve")
            finally:
                globals()["record_owner_approval"] = original_record_owner_approval
            audit_fail_status = _run_status_lookup(f"/status {task_id_audit_fail}")
            _record(
                "audit_failure_refuses_approval",
                audit_fail_result.get("applied") is False
                and audit_fail_result.get("error") is True
                and audit_fail_result.get("reason") == "audit_store_lock_timeout"
                and audit_fail_result.get("transition_applied_without_audit") is True,
                f"result={audit_fail_result}",
            )
            # Decision 1 (ii-b): the transition is NOT rolled back, and the task is
            # left visibly stuck rather than quietly reported as fine.
            _record(
                "audit_failure_does_not_roll_back",
                audit_fail_status.get("status") == "DOING",
                f"status={audit_fail_status}",
            )
            # Decision 7: the reply carries the stable code only - the detail that
            # accompanied the error (a path, here) must not travel with it.
            _record(
                "audit_failure_reason_carries_no_detail",
                ":" not in str(audit_fail_result.get("reason") or "")
                and "secret" not in str(audit_fail_result.get("reason") or ""),
                f"reason={audit_fail_result.get('reason')}",
            )
            # And the stuck task cannot be silently retried into a second execution.
            audit_retry_result = _run_approve_parse(f"/approve {task_id_audit_fail} approve")
            _record(
                "audit_failure_retry_blocked",
                audit_retry_result.get("applied") is False
                and audit_retry_result.get("reason") == "status_mismatch",
                f"result={audit_retry_result}",
            )

            # --- decision 3: refused attempts are recorded too -------------------
            missing_before = len([e for e in _chain_entries() if e["task_id"] == "task-0023-self-check"])
            missing_result = _run_approve_parse("/approve task-0023-self-check approve")
            missing_entries = [e for e in _chain_entries() if e["task_id"] == "task-0023-self-check"]
            _record(
                "failed_approval_attempt_recorded",
                missing_before == 0
                and missing_result.get("applied") is False
                and len(missing_entries) == 1
                and missing_entries[0]["payload"]["applied"] is False
                and missing_entries[0]["payload"]["reason"] == "task_not_found",
                f"result={missing_result} entries={missing_entries}",
            )

            # --- decision 2: approval transitions go through the durable writer --
            # task-0052 pinned this to the approval pair only, because execution
            # metadata did not fit the canonical schema then. task-0053 removed that
            # obstacle, so every transition this module performs is now durable -
            # including DOING -> FAILED, which ALLOWED_STATUS_TRANSITIONS never
            # listed even though _apply_execution_result_status_transition performs
            # it. Keying off the writer's own table is what catches that.
            performed_transitions = frozenset(
                {
                    ("NEEDS_APPROVAL", "DOING"),
                    ("NEEDS_APPROVAL", "FAILED"),
                    ("DOING", "DONE"),
                    ("DOING", "FAILED"),
                    ("FAILED", "TODO"),
                    ("TODO", "DOING"),
                }
            )
            _record(
                "every_performed_transition_is_durable",
                performed_transitions.issubset(DURABLE_STATUS_TRANSITIONS)
                and DURABLE_STATUS_TRANSITIONS.issubset(TASK_STATUS_TRANSITIONS),
                f"durable={sorted(DURABLE_STATUS_TRANSITIONS)}",
            )
            # The drift between the two modules' transition tables is what hid the
            # missing FAILED->TODO pair, so assert the guard actually catches it.
            original_writer_transitions = globals()["TASK_STATUS_TRANSITIONS"]
            globals()["TASK_STATUS_TRANSITIONS"] = frozenset({("TODO", "DOING")})
            try:
                drift_ok, drift_reasons = _validate_approve_transition_contract_sync()
            finally:
                globals()["TASK_STATUS_TRANSITIONS"] = original_writer_transitions
            _record(
                "writer_transition_drift_detected",
                drift_ok is False and "approve_contract_writer_transition_missing" in drift_reasons,
                f"reasons={drift_reasons}",
            )
        finally:
            globals()["REPO_ROOT"] = original_repo_root
            if original_state_dir is None:
                os.environ.pop("JARVIS_LOCAL_STATE_DIR", None)
            else:
                os.environ["JARVIS_LOCAL_STATE_DIR"] = original_state_dir

    # task-0158: the whitelisted run decodes like claude_worker._run and survives a run whose
    # captured output is None (a decode failure left it None before).
    original_subprocess_run = subprocess.run
    seen_kwargs: dict[str, Any] = {}

    def _none_output_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess:
        seen_kwargs.update(kwargs)
        return subprocess.CompletedProcess(args, 0, None, None)

    subprocess.run = _none_output_run
    try:
        none_output = _build_execution_result_real(
            {
                "task_id": "task-0001-self-check",
                "execution_type": "script",
                "action": "plan_script_execution",
                "target": "discord_intake_smoke_tests",
            }
        )
        # task-0163: the child is asked for UTF-8 output and keeps the rest of the environment.
        child_env = seen_kwargs.get("env") or {}
        none_output_ok = (
            seen_kwargs.get("encoding") == "utf-8"
            and seen_kwargs.get("errors") == "replace"
            and child_env.get("PYTHONIOENCODING") == "utf-8"
            and child_env.get("PATH") == os.environ.get("PATH")
            and none_output.get("executed") is True
            and none_output.get("success") is True
            and none_output.get("output_summary") == "no_output"
        )
        # Never print the environment itself: it carries the bot token loaded from .env.
        shown_kwargs = {key: value for key, value in seen_kwargs.items() if key != "env"}
        none_output_detail = (
            f"kwargs={shown_kwargs} env_PYTHONIOENCODING={child_env.get('PYTHONIOENCODING')!r} "
            f"env_PATH_kept={child_env.get('PATH') == os.environ.get('PATH')} result={none_output}"
        )
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        none_output_ok, none_output_detail = False, f"{type(exc).__name__}: {exc}"
    finally:
        subprocess.run = original_subprocess_run
    _record("execution_output_utf8_and_none_safe", none_output_ok, none_output_detail)

    # --- task-0161: an empty --self-check '' never reaches the bot start -
    # main() runs with --self-check '' and an env file that does not exist.
    # The env check and the bot start are swapped for stubs that record the
    # call and raise, so even a regression stops before any real start. The
    # captured stdout needs reconfigure(), which io.StringIO does not have.
    import io

    start_calls: list[str] = []

    class _StartReached(Exception):
        pass

    def _stub_validate_required_env() -> tuple[bool, str | None]:
        start_calls.append("_validate_required_env")
        raise _StartReached("_validate_required_env")

    def _stub_start_discord_bot() -> None:
        start_calls.append("_start_discord_bot")
        raise _StartReached("_start_discord_bot")

    original_validate_required_env = _validate_required_env
    original_start_discord_bot = _start_discord_bot
    original_argv = sys.argv
    original_stdout = sys.stdout
    captured = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    exit_code: Any = None
    empty_detail = ""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            missing_env_file = str(Path(tmp) / "missing.env")
            globals()["_validate_required_env"] = _stub_validate_required_env
            globals()["_start_discord_bot"] = _stub_start_discord_bot
            sys.argv = ["bot_minimal.py", "--self-check", "", "--env-file", missing_env_file]
            sys.stdout = captured
            try:
                main()
            except SystemExit as exc:
                exit_code = exc.code
    except _StartReached as exc:
        empty_detail = f"start path reached: {exc}"
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        empty_detail = f"{type(exc).__name__}: {exc}"
    finally:
        sys.stdout = original_stdout
        sys.argv = original_argv
        globals()["_validate_required_env"] = original_validate_required_env
        globals()["_start_discord_bot"] = original_start_discord_bot
    captured.flush()
    empty_output = captured.buffer.getvalue().decode("utf-8", errors="replace")
    _record(
        "self_check_empty_string_is_empty_input_not_bot_start",
        exit_code == 2 and '"empty_input"' in empty_output and not start_calls,
        empty_detail or f"exit={exit_code} start_calls={start_calls} output={empty_output.strip()}",
    )

    # --- task-0164: Worker kinds, the cross-process lock and a stalled DOING ---
    # A throwaway repository root and worktree root, so the real tasks and the real
    # lock file are never touched. No Worker, Discord or claude process is started.
    kinds = claude_worker.WORK_KINDS
    registry_ok = (
        len(kinds) == 3
        and kinds[0] == claude_worker.DEFAULT_WORK_KIND
        and (kinds[0].name, kinds[0].allowed_prefix, kinds[0].test_script)
        # task-0185: the Studyroom kind covers the whole app.
        == ("studyroom_content", "apps/studyroom/", "apps/studyroom/run_smoke_tests.py")
        and (kinds[1].name, kinds[1].allowed_prefix, kinds[1].test_script)
        == ("daily_ai_radar", "apps/daily-ai-radar/", "apps/daily-ai-radar/run_smoke_tests.py")
        # task-0189: Research Council, the third kind.
        and (kinds[2].name, kinds[2].allowed_prefix, kinds[2].test_script)
        == ("research_council", "apps/research-council/", "apps/research-council/run_smoke_tests.py")
        and claude_worker.ALLOWED_PREFIX == kinds[0].allowed_prefix
        and claude_worker.TEST_COMMAND == kinds[0].test_command
        and claude_worker.WORK_KIND == kinds[0].name
    )
    _record(
        "worker_kind_registry_studyroom_first_radar_second",
        registry_ok,
        f"kinds={[(k.name, k.allowed_prefix, k.test_script) for k in kinds]}",
    )

    original_task_pipeline = _run_task_pipeline
    selection: dict[str, Any] = {}
    try:
        globals()["_run_task_pipeline"] = lambda text: {"result_type": "success", "task_id": "task-9164-kind-fixture"}
        selection["radar"] = _run_work("/work Daily AI Radar 보고서 문구 개선")
        selection["studyroom"] = _run_work("/work Studyroom glossary 용어 추가")
        selection["none"] = _run_work("/work 문서 정리")
        selection["both"] = _run_work("/work Studyroom glossary에 Daily AI Radar 용어 추가")
        selection["plain_words"] = _run_work("/work radar 레이더 문구 정리")
        selection["go_none"] = _go_work_kind("문서 정리")
        selection["go_both"] = _go_work_kind("Studyroom glossary에 Daily AI Radar 용어 추가")
        selection["go_plain_words"] = _go_work_kind("radar 레이더 문구 정리")
        selection["go_radar"] = _go_work_kind("Daily  AI  Radar 보고서 문구")
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        selection["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        globals()["_run_task_pipeline"] = original_task_pipeline
    radar = selection.get("radar") or {}
    studyroom = selection.get("studyroom") or {}
    # Studyroom wins when both markers appear, and the plain words radar/레이더 select nothing.
    _record(
        "worker_kind_selected_by_marker",
        "error" not in selection
        and radar.get("result_type") == "work_planned"
        and radar.get("work_kind") == "daily_ai_radar"
        and radar.get("allowed_paths") == "apps/daily-ai-radar/"
        and radar.get("test_command") == "-B apps/daily-ai-radar/run_smoke_tests.py"
        and studyroom.get("work_kind") == "studyroom_content"
        and studyroom.get("allowed_paths") == claude_worker.ALLOWED_PREFIX
        # task-0183: no marker now goes to the read-only lead instead of being held.
        and (selection.get("none") or {}).get("result_type") == "lead_started"
        and (selection.get("both") or {}).get("work_kind") == "studyroom_content"
        and (selection.get("plain_words") or {}).get("result_type") == "lead_started"
        and selection.get("go_none") == "studyroom_content"
        and selection.get("go_both") == "studyroom_content"
        and selection.get("go_plain_words") == "studyroom_content"
        and selection.get("go_radar") == "daily_ai_radar",
        f"selection={selection}",
    )

    original_repo_root = REPO_ROOT
    original_worktree_root = claude_worker.WORKTREE_ROOT
    lock_handle: int | None = None
    go_checks: dict[str, Any] = {}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = Path(tmp) / "repo"
            (fixture_root / "memory" / "tasks").mkdir(parents=True)
            globals()["REPO_ROOT"] = fixture_root
            claude_worker.WORKTREE_ROOT = Path(tmp) / "worktrees"

            def fixture(task_id: str, status: str, source: str = "") -> Path:
                path = fixture_root / "memory" / "tasks" / f"{task_id}.md"
                path.write_text(
                    f"# {task_id}\n\n- id: `{task_id}`\n- title: `Studyroom fixture`\n- status: `{status}`\n"
                    "- repo: `jarvis-core`\n- created_at: `2026-10-17 10:00 UTC`\n"
                    "- updated_at: `2026-10-17 10:00 UTC`\n- summary: `fixture`\n"
                    + (f"- source_command: `{source}`\n" if source else ""),
                    encoding="utf-8",
                )
                return path

            stalled = fixture("task-9164-stalled-doing", "DOING")
            # task-0182: /go starts only a Worker-path task, so the ready task is one /work made.
            ready = fixture("task-9165-ready-todo", "TODO", "/task")
            manual_todo = fixture("task-9166-manual-todo", "TODO", "Owner decision")
            manual_failed = fixture("task-9167-manual-failed", "FAILED")
            before = {path: path.read_bytes() for path in (stalled, ready, manual_todo, manual_failed)}
            go_checks["manual"] = [
                _run_go("/go task-9166-manual-todo").get("reason"),
                _run_go("/go task-9167-manual-failed").get("reason"),
                _run_go("/go task-9167-manual-failed resume").get("reason"),
                _run_go("/go task-9167-manual-failed accept").get("reason"),
            ]
            go_checks["manual_lock_left"] = _WORKER_LOCK.locked() or claude_worker.process_lock_held()
            go_checks["stalled_free"] = _run_go("/go task-9164-stalled-doing").get("reason")
            lock_handle = claude_worker.acquire_process_lock()
            go_checks["held_by_other"] = lock_handle is not None
            go_checks["stalled_held"] = _run_go("/go task-9164-stalled-doing").get("reason")
            go_checks["todo_held"] = _run_go("/go task-9165-ready-todo").get("reason")
            go_checks["thread_lock_left"] = _WORKER_LOCK.locked()
            claude_worker.release_process_lock(lock_handle)
            lock_handle = None
            go_checks["free_after_release"] = not claude_worker.process_lock_held()
            go_checks["files_unchanged"] = all(path.read_bytes() == data for path, data in before.items())
            go_checks["lock_outside_fixture_repo"] = not str(claude_worker.process_lock_path()).startswith(str(fixture_root))
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        go_checks["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        if lock_handle is not None:
            claude_worker.release_process_lock(lock_handle)
        globals()["REPO_ROOT"] = original_repo_root
        claude_worker.WORKTREE_ROOT = original_worktree_root
    _record(
        "worker_lock_across_processes_refuses_with_worker_busy",
        "error" not in go_checks
        and go_checks.get("held_by_other") is True
        and go_checks.get("todo_held") == "worker_busy"
        and go_checks.get("stalled_held") == "worker_busy"
        and go_checks.get("thread_lock_left") is False
        and go_checks.get("free_after_release") is True
        and go_checks.get("lock_outside_fixture_repo") is True
        and go_checks.get("files_unchanged") is True,
        f"checks={go_checks}",
    )
    _record(
        "go_refuses_manual_task_before_any_lock_or_write",
        "error" not in go_checks
        and go_checks.get("manual") == ["go_requires_worker_path"] * 4
        and go_checks.get("manual_lock_left") is False
        and go_checks.get("files_unchanged") is True
        and "`/work`로 만든 task만" in _format_reply(_error_payload("go_requires_worker_path")),
        f"checks={go_checks}",
    )
    _record(
        "go_reports_doing_without_execution_record_and_changes_nothing",
        "error" not in go_checks
        and go_checks.get("stalled_free") == "doing_without_execution_record"
        and go_checks.get("files_unchanged") is True
        and "멈춘 DOING" in _format_reply(_error_payload("doing_without_execution_record")),
        f"checks={go_checks}",
    )

    # task-0165: progress lines, Owner escalation and the read-only start-up check.
    sent_lines: list[str] = []
    progress = _make_progress("task-9165-x", sent_lines.append)
    for stage in ("worker", "reviewer", "repair", "reviewer", "qa", "integrate", "not_a_stage"):
        progress(stage)

    def failing_send(_line: str) -> None:
        raise RuntimeError("send failed")

    swallowed: dict[str, Any] = {}
    try:
        _make_progress("task-9165-x", failing_send)("worker")
        claude_worker._report_progress(failing_send, "worker")
        swallowed["ok"] = True
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        swallowed["error"] = f"{type(exc).__name__}: {exc}"
    _record(
        "progress_reports_each_stage_once_without_mention",
        len(sent_lines) == 6
        and sent_lines[0].startswith("🔧 task-9165-x: Worker")
        and sent_lines[1] == "🔍 task-9165-x: Reviewer 검토 중"
        and "repair 1회차" in sent_lines[2]
        and "(repair 1회 뒤 재검토)" in sent_lines[3]
        and sent_lines[4].startswith("🧪") and sent_lines[5].startswith("📦")
        and not any("<@" in line for line in sent_lines),
        f"lines={sent_lines}",
    )
    _record(
        "progress_report_failure_never_raises",
        swallowed.get("ok") is True,
        f"swallowed={swallowed}",
    )

    # task-0248: the job events beside the progress lines (B-3, B-5, B-6), on a buffer of their own.
    global _EVENTS
    original_events = _EVENTS
    event_checks: dict[str, Any] = {}
    try:
        _EVENTS = event_stream.EventBuffer()
        event_lines: list[str] = []
        event_progress = _make_progress("task-9248-x", event_lines.append)
        event_progress("worker")
        event_progress("repair")
        event_progress("review", "FINDINGS: SECRET-EXCERPT")
        event_progress("repaired", "a.py | tests: SECRET-SUMMARY")
        event_progress("not_a_stage")
        progress_events = [json.loads(text.split("data: ", 1)[1]) for _seq, text in _EVENTS.snapshot()]
        event_checks["progress_lines"] = len(event_lines)
        event_checks["progress_payloads"] = [event["payload"] for event in progress_events]
        event_checks["progress_ok"] = (
            len(event_lines) == 4
            and [event["kind"] for event in progress_events] == ["job.progress"] * 4
            and event_checks["progress_payloads"] == [
                {"stage": "worker", "repairs": 0},
                {"stage": "repair", "repairs": 1},
                {"stage": "review", "repairs": 1, "review_pass": False},
                {"stage": "repaired", "repairs": 1},
            ]
        )
        started = {
            "result_type": "work_started", "task_id": "task-9248-x", "request": "SECRET-REQUEST",
            "command": "/go task-9248-x", "instruction": "SECRET-INSTRUCTION", "audit_error": "SECRET",
            "work_kind": claude_worker.WORK_KINDS[0].name, "resume": False, "read_only": False,
        }
        _publish_event(
            "job.accepted", started["task_id"],
            lambda: event_stream.accepted_payload(started, tuple(kind.name for kind in claude_worker.WORK_KINDS)),
        )
        finished_job = {
            "result_type": "work_result", "task_id": "task-9248-x", "ok": False, "stage": "reviewer",
            "reason": "Traceback: SECRET", "detail": "SECRET-DETAIL", "reviewer_excerpt": "SECRET",
        }
        _publish_event("job.finished", "task-9248-x", lambda: event_stream.finished_payload(finished_job))
        all_events = [json.loads(text.split("data: ", 1)[1]) for _seq, text in _EVENTS.snapshot()]
        event_checks["accepted"] = all_events[4]["payload"]
        event_checks["finished"] = all_events[5]["payload"]
        event_checks["no_secret"] = "SECRET" not in json.dumps(all_events) and "a.py" not in json.dumps(all_events)

        # An event side that is stuck or broken changes neither the line nor the run.
        _EVENTS._lock.acquire()
        try:
            blocked_lines: list[str] = []
            begin = time.monotonic()
            _make_progress("task-9248-x", blocked_lines.append)("qa")
            event_checks["blocked_seconds"] = round(time.monotonic() - begin, 3)
        finally:
            _EVENTS._lock.release()
        event_checks["blocked_ok"] = len(blocked_lines) == 1 and event_checks["blocked_seconds"] < 1.0

        class _BrokenEvents:
            def publish(self, *_args: Any) -> bool:
                raise RuntimeError("SECRET broken buffer")

        _EVENTS = _BrokenEvents()
        broken_lines: list[str] = []
        _make_progress("task-9248-x", broken_lines.append)("integrate")
        # The result reply: the job and its reply are the same after a failed job.finished.
        reply_job = {"result_type": "work_result", "task_id": "task-9248-x", "ok": True, "stage": "done",
                     "reason": "", "repairs": 0, "candidates": []}
        reply_before = _format_reply(reply_job)
        job_before = json.dumps(reply_job, sort_keys=True)
        _publish_event("job.finished", "task-9248-x", lambda: event_stream.finished_payload(reply_job))
        _publish_event("job.accepted", "task-9248-x", lambda: 1 / 0)
        event_checks["reply_same"] = (
            _format_reply(reply_job) == reply_before and json.dumps(reply_job, sort_keys=True) == job_before
        )
        event_checks["broken_ok"] = (
            len(broken_lines) == 1 and broken_lines[0].startswith("📦") and event_checks["reply_same"]
        )

        # A port already in use: the listener does not start and nothing is raised.
        held = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            held.bind(("127.0.0.1", 0))
            held.listen(1)
            _EVENTS = event_stream.EventBuffer()
            event_checks["busy_port_listener"] = _start_event_listener(port=held.getsockname()[1])
        finally:
            held.close()
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        event_checks["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        _EVENTS = original_events
    _record(
        "event_progress_allowed_fields_only",
        event_checks.get("progress_ok") is True,
        f"lines={event_checks.get('progress_lines')} payloads={event_checks.get('progress_payloads')} error={event_checks.get('error')}",
    )
    _record(
        "event_accepted_and_finished_allowed_fields_only",
        event_checks.get("accepted") == {
            "work_kind": claude_worker.WORK_KINDS[0].name, "mode": "", "resume": False, "read_only": False,
        }
        and event_checks.get("finished") == {
            "result_type": "work_result", "stage": "reviewer", "reason": "unknown", "ok": False,
        }
        and event_checks.get("no_secret") is True,
        f"accepted={event_checks.get('accepted')} finished={event_checks.get('finished')} no_secret={event_checks.get('no_secret')}",
    )
    _record(
        "event_failure_never_changes_progress",
        event_checks.get("blocked_ok") is True and event_checks.get("broken_ok") is True,
        f"blocked={event_checks.get('blocked_seconds')} broken={event_checks.get('broken_ok')} "
        f"reply_same={event_checks.get('reply_same')} error={event_checks.get('error')}",
    )
    _record(
        "event_listener_busy_port_does_not_raise",
        "busy_port_listener" in event_checks and event_checks["busy_port_listener"] is None,
        f"listener={event_checks.get('busy_port_listener')} error={event_checks.get('error')}",
    )

    original_owner_ids = os.environ.get(OWNER_IDS_ENV)
    replies: dict[str, str] = {}
    try:
        os.environ[OWNER_IDS_ENV] = "123456789012345678"
        failure = {"result_type": "work_result", "task_id": "task-9165-x", "ok": False, "stage": "scope",
                   "reason": "scope_violation", "detail": "README.md", "worktree": "W"}
        replies["failed"] = _format_reply(failure)
        replies["owner_review"] = _format_reply(dict(failure, stage="qa", reason="qa_unverified_owner_review"))
        replies["exhausted"] = _format_reply(dict(failure, stage="reviewer", reason="reviewer_findings",
                                                  detail="repair budget 1 exhausted, Owner decision needed. x"))
        replies["findings"] = _format_reply(dict(failure, stage="reviewer", reason="reviewer_findings", detail="x"))
        replies["success"] = _format_reply({"result_type": "work_result", "task_id": "task-9165-x", "ok": True,
                                            "changed_files": [], "qa_checks": {}, "candidate": "c", "checkpoint": "d"})
        replies["started"] = _format_reply({"result_type": "work_started", "task_id": "task-9165-x"})
        os.environ[OWNER_IDS_ENV] = ""
        replies["unset"] = _format_reply(failure)
    finally:
        if original_owner_ids is None:
            os.environ.pop(OWNER_IDS_ENV, None)
        else:
            os.environ[OWNER_IDS_ENV] = original_owner_ids
    mention = "<@123456789012345678> "
    _record(
        "failure_reply_mentions_owner_and_tells_owner_decision_apart",
        replies["failed"].startswith(mention + "❌ 실패: task-9165-x")
        and replies["owner_review"].startswith(mention + "🟡 Owner 판단 필요: task-9165-x")
        and replies["exhausted"].startswith(mention + "🟡 Owner 판단 필요")
        and replies["findings"].startswith(mention + "❌ 실패")
        and "<@" not in replies["success"] and "<@" not in replies["started"]
        and replies["unset"].startswith("❌ 실패: task-9165-x"),
        f"heads={ {key: value.splitlines()[0] for key, value in replies.items()} }",
    )

    original_done = _STARTUP_CHECK_DONE
    startup: dict[str, Any] = {}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tasks_dir = Path(tmp)

            def startup_fixture(task_id: str, status: str, source: str, executed: bool = False) -> Path:
                path = tasks_dir / f"{task_id}.md"
                text = (
                    f"# {task_id}\n\n- id: `{task_id}`\n- title: `fixture {task_id}`\n- status: `{status}`\n"
                    "- repo: `jarvis-core`\n- created_at: `2026-10-18 10:00 UTC`\n"
                    "- updated_at: `2026-10-18 10:00 UTC`\n- summary: `fixture`\n"
                    f"- source_command: `{source}`\n"
                )
                if executed:
                    text += (
                        '- execution_result: `{"action":"claude_worker_pipeline","error_reason":"","executed":true,'
                        f'"execution_type":"claude_worker","result_type":"execution_result","success":true,"task_id":"{task_id}"}}`\n'
                        "- executed: `true`\n- success: `true`\n"
                        "- execution_updated_at: `2026-10-18 09:00 UTC`\n- execution_summary: `worker:worker_timeout`\n"
                    )
                path.write_text(text, encoding="utf-8")
                return path

            files = [
                startup_fixture("task-9166-worker-stalled", "DOING", "/task"),
                startup_fixture("task-9167-manual-doing", "DOING", "Owner 승인: manual"),
                startup_fixture("task-9168-worker-recorded", "DOING", "/task", executed=True),
                startup_fixture("task-9169-worker-todo", "TODO", "/task"),
            ]
            before = {path: path.read_bytes() for path in files}
            dms: list[tuple[str, str]] = []

            async def fake_dm(owner_id: str, text: str) -> None:
                dms.append((owner_id, text))

            async def failing_dm(_owner_id: str, _text: str) -> None:
                raise RuntimeError("dm closed")

            os.environ[OWNER_IDS_ENV] = "123456789012345678"
            globals()["_STARTUP_CHECK_DONE"] = False
            startup["first"] = asyncio.run(_startup_check_once(fake_dm, tasks_dir))
            startup["again"] = asyncio.run(_startup_check_once(fake_dm, tasks_dir))
            globals()["_STARTUP_CHECK_DONE"] = False
            startup["dm_failed"] = asyncio.run(_startup_check_once(failing_dm, tasks_dir))
            _WORKER_LOCK.acquire()
            try:
                startup["running"] = _stalled_doing_scan(tasks_dir)
            finally:
                _WORKER_LOCK.release()
            startup["dms"] = dms
            startup["unchanged"] = all(path.read_bytes() == data for path, data in before.items())
    except Exception as exc:  # noqa: BLE001 - recorded as a failed check
        startup["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        globals()["_STARTUP_CHECK_DONE"] = original_done
        if original_owner_ids is None:
            os.environ.pop(OWNER_IDS_ENV, None)
        else:
            os.environ[OWNER_IDS_ENV] = original_owner_ids
    first = startup.get("first") or {}
    first_scan = first.get("scan") or {}
    text = first.get("text") or ""
    _record(
        "startup_check_reports_worker_doing_once_by_dm_and_changes_nothing",
        "error" not in startup
        # task-0167: a Worker-path DOING task with an earlier attempt's record is stalled too.
        and [item["id"] for item in first_scan.get("stalled", [])] == ["task-9166-worker-stalled", "task-9168-worker-recorded"]
        and first_scan.get("other_doing") == 1 and first_scan.get("orphaned") == []
        and "task-9166-worker-stalled" in text and "task-9168-worker-recorded" in text
        and "그 밖의 DOING 1건은 Worker 경로의 task가 아니어서" in text
        and "이전 실행 기록(참고" in text
        and "task-9167" not in text and "task-9169" not in text
        and first.get("sent") == 1 and len(startup.get("dms", [])) == 1
        and startup.get("again") == {"skipped": True}
        and (startup.get("dm_failed") or {}).get("failed") == ["RuntimeError"]
        and (startup.get("running") or {}).get("worker_running") is True
        and _format_startup_report(startup.get("running") or {}) is None
        and startup.get("unchanged") is True,
        f"startup={ {key: value for key, value in startup.items() if key != 'dms'} }",
    )

    stalled_reply = _format_reply({"result_type": "error", "reason": "stalled_doing", "task_id": "task-9172-x",
                                   "previous": "worker:worker_timeout (2026-10-18 15:58 UTC)"})
    recovered_reply = _format_reply({"result_type": "recover_result", "task_id": "task-9172-x", "previous": "", "marker": "m"})
    _record(
        "stalled_and_recover_replies_point_at_recover_and_rerun_nothing",
        "/go task-9172-x recover" in stalled_reply and "worker:worker_timeout" in stalled_reply
        and "이번 시도와 무관할 수 있음" in stalled_reply
        and recovered_reply.startswith("♻️ 복구됨: task-9172-x → FAILED") and "다시 실행하지 않았습니다" in recovered_reply
        and "`/go task-9172-x resume`" in recovered_reply and "<@" not in recovered_reply
        and "실행 표지가 없거나" in _format_reply(_error_payload("recover_worker_marker_missing"))
        and "봇 없이 아직 실행 중" in _format_reply(_error_payload("recover_worker_alive")),
        f"stalled={stalled_reply!r} recovered={recovered_reply!r}",
    )

    failed = [check for check in checks if not check["ok"]]
    if failed:
        return {"result_type": "self_check_suite", "ok": False, "total": len(checks), "failed": failed, "checks": checks}
    return {"result_type": "self_check_suite", "ok": True, "total": len(checks), "checks": checks}


def _validate_required_env() -> tuple[bool, str | None]:
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        return False, "missing_env:DISCORD_BOT_TOKEN"
    # Refuse to start rather than run with no approval boundary. Only the env
    # var NAME appears in the reason - never any configured id.
    if not _load_owner_ids():
        return False, f"missing_env:{OWNER_IDS_ENV}"
    return True, None


# ---------------------------------------------------------------------------
# Discord runtime / CLI entrypoint
# ---------------------------------------------------------------------------
async def _start_discord_bot() -> None:
    if discord is None:
        raise RuntimeError("missing_dependency:discord.py")

    intents = discord.Intents.default()
    intents.message_content = True

    client = discord.Client(intents=intents)

    @client.event
    async def on_ready() -> None:
        print(f"[discord] connected as {client.user}")

        # task-0165: read-only start-up check, reported to each Owner by DM (once per process).
        async def send_dm(owner_id: str, text: str) -> None:
            user = await client.fetch_user(int(owner_id))
            await user.send(text)

        await _startup_check_once(send_dm)

    @client.event
    async def on_message(message: discord.Message) -> None:
        if message.author.bot:
            return

        content = (message.content or "").strip()
        if not content.startswith("/"):
            # task-0184: a message that calls Jarvis by name (or mentions the bot) is a /work request
            # with the rest of the message as the Owner's words; the same gate and path as a typed /work.
            called = _lead_call_body(content, client.user.id if client.user else None)
            if called is not None:
                content = f"/work {called}".rstrip()
            else:
                resolved_command = resolve_intent(content)
                if resolved_command is None:
                    fallback_outcome = resolve_llm_fallback(content)
                    if fallback_outcome.command is not None:
                        resolved_command = fallback_outcome.command
                    elif fallback_outcome.reply is not None:
                        await message.reply(fallback_outcome.reply)
                        return
                    else:
                        return
                content = resolved_command

        if (
            not content.startswith("/help")
            and not content.startswith("/plan")
            and not content.startswith("/task")
            and not content.startswith("/status")
            and not content.startswith("/retry")
            and not content.startswith("/run")
            and not content.startswith("/review-task")
            and not content.startswith("/retro")
            and not content.startswith("/report")
            and not content.startswith("/approve")
            and not content.startswith("/work")
            and not content.startswith("/go")
        ):
            await message.reply(
                "이 봇은 현재 `/help`, `/plan <request>`, `/task <내용>`, `/status <task-id>`, `/review-task <task-id>`, `/report`, `/report today`, `/retro today`, `/approve <task-id> approve|reject`, `/work <요청>`, `/goal <목표>`, `/go <task-id>`만 지원합니다."
            )
            return

        # Single authorization gate for the whole adapter. It sits here, after
        # the natural-language branch has already rewritten `content` into a
        # concrete command, so an NL-synthesized "/approve ..." is gated by the
        # exact same check as a typed one.
        authorized, denial_reason = _authorize_command(content, str(message.author.id))
        if not authorized:
            await message.reply(_format_reply(_error_payload(denial_reason or "unauthorized")))
            return

        result = _run_command(content)
        # The approval result is authoritative and reaches the Owner FIRST.
        # Nothing below can change it, delay it, or make it look failed.
        await message.reply(_format_reply(result))

        # task-0142: the Worker pipeline takes minutes, so it runs off the event
        # loop and reports to the same channel when it finishes or fails.
        if result.get("result_type") == "work_started":
            # task-0248: B-6 fields only; the request, command and instruction never go in.
            _publish_event(
                "job.accepted",
                result.get("task_id"),
                lambda: event_stream.accepted_payload(result, tuple(kind.name for kind in claude_worker.WORK_KINDS)),
            )
            loop = asyncio.get_running_loop()
            # task-0183: progress goes to the task's thread (the lead's, when /go was sent there).
            # task-0191: the final result goes to the channel (see _report_worker below).
            channel = await _task_thread(message, f"{result['task_id']} 작업")

            # task-0165: progress lines from the Worker thread, sent in order to the same channel.
            # task-0183: to the task thread, and to the channel when the thread send fails.
            send_line = _line_sender(loop, channel, message.channel)

            async def _report_worker() -> None:
                job = await asyncio.to_thread(
                    _run_worker_job,
                    str(result["task_id"]),
                    str(result["request"]),
                    str(result["command"]),
                    bool(result.get("resume")),
                    bool(result.get("accept")),
                    _make_progress(str(result["task_id"]), send_line),
                    result.get("work_kind"),
                    bool(result.get("read_only")),
                    str(result.get("mode") or ""),
                    str(result.get("instruction") or ""),
                    result.get("goal_brief"),
                )
                # task-0248: B-3 fields and values only, before the reply.
                _publish_event("job.finished", result.get("task_id"), lambda: event_stream.finished_payload(job))
                # task-0191: the final result goes to the channel; the task thread is the fallback.
                await _send_safely(_result_channel(message), channel, _format_reply(job))

            _BACKGROUND_TASKS.add(asyncio.create_task(_report_worker()))
            return

        # task-0183: the lead takes up to a few minutes, so it also runs off the event loop.
        if result.get("result_type") == "lead_started":

            async def _report_lead() -> None:
                thread = await _task_thread(message, f"팀장: {result['request']}")
                lead_result = await asyncio.to_thread(_run_lead_job, str(result["request"]))
                await _send_safely(thread, message.channel, _format_reply(lead_result))

            _BACKGROUND_TASKS.add(asyncio.create_task(_report_lead()))
            return

        # task-0225: the goal plan is the same read-only lead, so it also runs off the event loop.
        # It is a dry run: the messages below are all it produces besides the plan file.
        if result.get("result_type") == "goal_started":

            async def _report_goal() -> None:
                thread = await _task_thread(message, f"목표: {result['goal']}")
                goal_result = await asyncio.to_thread(_run_goal_job, str(result["goal"]))
                for text in _goal_reply_messages(goal_result):
                    await _send_safely(thread, message.channel, text)

            _BACKGROUND_TASKS.add(asyncio.create_task(_report_goal()))
            return

        # Best-effort outbound notification. Runs off the event loop so a
        # slow relay cannot stall this handler, and its outcome is reported
        # separately - never folded back into `result`.
        publication = await asyncio.to_thread(_publish_approval_notification, result)
        if publication is not None and not publication.get("ok"):
            print(f"[notify] task-status notification failed: {publication.get('reason')} {publication.get('detail', '')}")
            await message.reply(
                "ℹ️ 승인 처리는 정상 완료되었습니다. 위 결과가 확정된 상태입니다.\n"
                f"다만 Buzz 알림 발행에는 실패했습니다 (`{publication.get('reason')}`). 승인 결과에는 영향이 없습니다."
            )

    token = os.environ["DISCORD_BOT_TOKEN"].strip()
    try:
        await client.start(token)
    except Exception as exc:  # noqa: BLE001 - entrypoint level reporting only
        raise RuntimeError(f"discord_connection_failed:{exc}") from exc


def main() -> None:
    args = _parse_args()
    _load_env_file(Path(args.env_file))

    # task-0161: compare with None, so an empty --self-check '' is a self-check (empty_input), not a bot start.
    if args.self_check_suite or args.self_check is not None:
        # task-0158: the self-check JSON carries emoji and Korean; a cp949 stdout cannot encode them.
        sys.stdout.reconfigure(encoding="utf-8")

    if args.self_check_suite:
        suite_result = _run_self_check_suite()
        print(json.dumps(suite_result, ensure_ascii=False, indent=2))
        # task-0160: a failed check exits 1 like the other smoke tests; the JSON is unchanged.
        if suite_result.get("ok") is not True:
            raise SystemExit(1)
        return

    if args.self_check is not None:
        command_text = args.self_check.strip()
        if not command_text:
            print(json.dumps(_error_payload("empty_input"), ensure_ascii=False))
            raise SystemExit(2)
        print(json.dumps(_run_command(command_text), ensure_ascii=False, indent=2))
        return

    is_valid, reason = _validate_required_env()
    if not is_valid:
        print(json.dumps(_error_payload(str(reason)), ensure_ascii=False))
        raise SystemExit(2)

    # task-0066 (A). Read-only, and deliberately NOT inside _validate_required_env:
    # that function's contract is "refuse to start", and the Owner decided audit
    # damage is not a reason to refuse. Keeping it separate also lets the policy
    # change later without moving the call.
    _report_audit_chain_at_startup()

    # task-0248: the read-only event stream. A listener that cannot start only logs; the bot goes on.
    global _EVENT_LISTENER
    _EVENT_LISTENER = _start_event_listener()

    try:
        asyncio.run(_start_discord_bot())
    except RuntimeError as exc:
        print(json.dumps(_error_payload(str(exc)), ensure_ascii=False))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
