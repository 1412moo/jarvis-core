"""task-0248: Core daemon S1, the read-only event stream (core-daemon-s1-sse-v0.1).

One standard-library SSE listener inside the Discord bot process, bound to 127.0.0.1:8792 only. It
sends Worker job events that already happened; it takes no command, handles no approval, runs no
Worker, lead or git, and writes nothing to disk (SOP §10.1 "S1 이벤트 리스너" row).

- Buffer: memory only and bounded. The whole buffer keeps the last BUFFER_LIMIT events (the oldest is
  dropped, so a client that comes back sees a seq gap). Each connection queues at most
  CONNECTION_QUEUE_LIMIT live events; a connection that overflows is closed and its client comes back
  with Last-Event-ID. At most CONNECTION_LIMIT connections; a new one past that gets 503 with
  Retry-After and the open ones stay.
- Publishing never raises and never waits long: the buffer lock and each connection's lock are waited
  for at most PUBLISH_LOCK_TIMEOUT_SECONDS each (so at most CONNECTION_LIMIT + 1 such waits). An event
  the buffer lock refuses is dropped; a connection whose lock is not free in time is closed (its client
  comes back with Last-Event-ID). Each drop or close is logged without the exception message.
- Every method but GET is answered 405.
- Payloads carry only the allowed fields of task-0248 B-3, B-5 and B-6, with enum values; anything
  outside a list becomes "unknown". No prompt, request text, model answer, Reviewer excerpt, file
  list, test summary, exception message or secret goes into an event.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import threading
from typing import Any, Iterable
from urllib.parse import urlsplit

HOST = "127.0.0.1"
PORT = 8792
STREAM_PATH = "/v1/events/stream"
BUFFER_LIMIT = 1000
CONNECTION_QUEUE_LIMIT = 100
CONNECTION_LIMIT = 4
RETRY_AFTER_SECONDS = 5
KEEPALIVE_SECONDS = 15.0
# A client that stops reading makes a write fail after this long, so its thread ends.
SOCKET_TIMEOUT_SECONDS = 30.0
PUBLISH_LOCK_TIMEOUT_SECONDS = 0.1

UNKNOWN = "unknown"
KINDS = ("job.accepted", "job.progress", "job.finished")
TASK_ID_PATTERN = re.compile(r"^task-\d{4}(?:-[a-z0-9]+)*$")

# B-6: job.accepted.
WORK_MODES = ("", "revise", "recheck")
ACCEPTED_FLAGS = ("retry", "resume", "accept", "read_only")

# B-5: job.progress. The stages the bot's progress callback reports.
PROGRESS_STAGES = ("worker", "resume", "reviewer", "repair", "repaired", "review", "qa", "integrate")

# B-3: job.finished. The values claude_worker.WorkerRunResult and its StageFailure codes use.
FINISHED_RESULT_TYPES = ("work_result",)
FINISHED_STAGES = (
    "preflight", "worktree", "worker", "resume", "scope", "tests", "candidate", "reviewer", "repair",
    "qa", "owner_review", "awaiting_owner", "integrate", "checkpoint", "done", "approval", "accept",
    "revise", "recheck", "report", "git",
)
FINISHED_REASONS = (
    "",
    "accept_attempt_ambiguous", "accept_baseline_moved", "accept_branch_missing",
    "accept_candidate_mismatch", "accept_chain_mismatch", "accept_main_dirty",
    "accept_main_not_checked_out", "accept_newer_attempt", "accept_qa_failed",
    "accept_recheck_findings", "accept_record_invalid", "accept_scope_violation",
    "accept_transition_failed", "accept_worktree_dirty", "accept_worktree_mismatch",
    "accept_worktree_missing", "awaiting_not_recorded", "baseline_moved", "call_gate_refused",
    "claude_not_found", "forbidden_addition", "git_failed", "git_status_failed",
    "goal_budget_amount_invalid", "goal_budget_amount_out_of_range", "goal_budget_busy",
    "goal_budget_event_invalid", "goal_budget_exhausted", "goal_budget_ledger_invalid",
    "goal_budget_ledger_write_failed", "goal_budget_lock_not_held", "goal_budget_not_increased",
    "goal_budget_required", "goal_budget_stage_unknown", "goal_budget_unsettled_call",
    "goal_budget_usage_log_failed", "goal_budget_usage_unverified", "main_not_checked_out",
    "main_tree_dirty", "no_changes", "qa_failed", "qa_unverified_owner_review", "recheck_findings",
    "recheck_transition_failed", "report_changed_files", "report_empty", "resume_conflict",
    "resume_instruction_not_saved", "resume_instruction_unreadable", "resume_no_changes",
    "resume_no_previous_attempt", "resume_scope_violation", "reviewer_blocked", "reviewer_findings",
    "reviewer_findings_not_repairable", "reviewer_self_deviation", "reviewer_timeout",
    "revise_empty_change_set", "revise_instruction_not_saved", "scope_violation",
    "task_result_not_recorded", "tests_failed", "unexpected_error", "worker_failed",
    "worker_timeout", "worktree_inside_repo",
)


def _log(text: str) -> None:
    print(f"[events] {text}")


def _enum(value: Any, allowed: Iterable[str]) -> str:
    return value if isinstance(value, str) and value in tuple(allowed) else UNKNOWN


def safe_task_id(value: Any) -> str:
    return value if isinstance(value, str) and TASK_ID_PATTERN.match(value) else UNKNOWN


def accepted_payload(result: dict[str, Any], work_kinds: Iterable[str]) -> dict[str, Any]:
    """B-6: the allowed fields of a work_started result. request, command, instruction, the goal
    fields and audit_error never go in."""

    payload: dict[str, Any] = {
        "work_kind": _enum(result.get("work_kind"), work_kinds),
        "mode": _enum(result.get("mode", ""), WORK_MODES),
    }
    for name in ACCEPTED_FLAGS:
        if isinstance(result.get(name), bool):
            payload[name] = result[name]
    return payload


def progress_payload(stage: Any, repairs: Any, review_pass: Any = None) -> dict[str, Any]:
    """B-5: stage, repairs (an int of 0 or more) and, for "review", review_pass (a bool). The progress
    detail (Reviewer excerpt, changed files, test summary) is never passed in: the caller hands over
    only whether the verdict was PASS."""

    checked_stage = _enum(stage, PROGRESS_STAGES)
    payload: dict[str, Any] = {"stage": checked_stage}
    if isinstance(repairs, int) and not isinstance(repairs, bool) and repairs >= 0:
        payload["repairs"] = repairs
    if checked_stage == "review" and isinstance(review_pass, bool):
        payload["review_pass"] = review_pass
    return payload


def finished_payload(job: dict[str, Any]) -> dict[str, Any]:
    """B-3: ok, result_type, stage and reason with allowed values only. detail and the rest never go in."""

    payload: dict[str, Any] = {
        "result_type": _enum(job.get("result_type"), FINISHED_RESULT_TYPES),
        "stage": _enum(job.get("stage"), FINISHED_STAGES),
        "reason": _enum(job.get("reason"), FINISHED_REASONS),
    }
    if isinstance(job.get("ok"), bool):
        payload["ok"] = job["ok"]
    return payload


def format_event(seq: int, kind: str, data: dict[str, Any]) -> str:
    return f"id: {seq}\nevent: {kind}\ndata: {json.dumps(data, ensure_ascii=True, separators=(',', ':'))}\n\n"


class Subscriber:
    """One connection's queue of live events. Only the buffer appends; only the connection pops."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.items: deque[str] = deque()
        self.closed = False
        self.cond = threading.Condition()

    def offer(self, text: str, timeout: float = PUBLISH_LOCK_TIMEOUT_SECONDS) -> bool:
        """Queue one event; False (and closed) when the queue is already full or its lock is not free
        within `timeout`. A connection that missed an event is closed rather than left with a gap."""

        if not self.cond.acquire(timeout=timeout):
            self.closed = True
            return False
        try:
            if self.closed:
                return False
            if len(self.items) >= self.limit:
                self.closed = True
                self.items.clear()
                self.cond.notify_all()
                return False
            self.items.append(text)
            self.cond.notify_all()
            return True
        finally:
            self.cond.release()

    def close(self) -> None:
        with self.cond:
            self.closed = True
            self.cond.notify_all()

    def next(self, timeout: float) -> str | None:
        """The next event, or None after timeout (time for a keep-alive) or when closed."""

        with self.cond:
            if not self.items and not self.closed:
                self.cond.wait(timeout)
            if self.items and not self.closed:
                return self.items.popleft()
            return None


class EventBuffer:
    def __init__(
        self,
        buffer_limit: int = BUFFER_LIMIT,
        queue_limit: int = CONNECTION_QUEUE_LIMIT,
        connection_limit: int = CONNECTION_LIMIT,
        keepalive_seconds: float = KEEPALIVE_SECONDS,
    ) -> None:
        self.queue_limit = queue_limit
        self.connection_limit = connection_limit
        self.keepalive_seconds = keepalive_seconds
        self._lock = threading.Lock()
        self._events: deque[tuple[int, str]] = deque(maxlen=buffer_limit)
        self._seq = 0
        self._dropped = 0
        self._subscribers: set[Subscriber] = set()

    def publish(self, kind: str, task_id: Any, payload: dict[str, Any]) -> bool:
        """Store and fan out one event. Never raises; waits at most PUBLISH_LOCK_TIMEOUT_SECONDS for the
        buffer lock and for each connection's lock. False when the event was dropped."""

        try:
            if kind not in KINDS:
                _log("dropped event: kind not allowed")
                return False
            if not self._lock.acquire(timeout=PUBLISH_LOCK_TIMEOUT_SECONDS):
                _log("dropped event: buffer busy")
                return False
            try:
                seq = self._seq + 1
                data = {
                    "seq": seq,
                    "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "kind": kind,
                    "task_id": safe_task_id(task_id),
                    "payload": payload,
                }
                # Encoded before seq moves, so an event that cannot be encoded leaves no gap.
                text = format_event(seq, kind, data)
                self._seq = seq
                if len(self._events) == self._events.maxlen:
                    # One line for the first drop and then one per 100, not one per event.
                    self._dropped += 1
                    if self._dropped == 1 or self._dropped % 100 == 0:
                        _log(f"buffer full: {self._dropped} oldest events dropped so far (at seq {seq})")
                self._events.append((seq, text))
                for subscriber in list(self._subscribers):
                    if not subscriber.offer(text):
                        self._subscribers.discard(subscriber)
                        _log(f"connection closed at seq {seq} (queue full or busy)")
            finally:
                self._lock.release()
            return True
        except Exception as exc:  # noqa: BLE001 - a lost event never reaches the caller
            _log(f"dropped event ({type(exc).__name__})")
            return False

    def subscribe(self, last_event_id: str | None) -> tuple[Subscriber | None, list[str]]:
        """Register one connection and return the buffered events after Last-Event-ID. None when the
        connection limit is reached. No Last-Event-ID (or an unreadable one) means live events only; a
        Last-Event-ID past the newest seq (the bot restarted) means the whole buffer."""

        with self._lock:
            if len(self._subscribers) >= self.connection_limit:
                return None, []
            after: int | None = None
            if last_event_id is not None and last_event_id.strip().isdigit():
                after = int(last_event_id.strip())
                if after > self._seq:
                    after = 0
            replay = [text for seq, text in self._events if after is not None and seq > after]
            subscriber = Subscriber(self.queue_limit)
            self._subscribers.add(subscriber)
            return subscriber, replay

    def unsubscribe(self, subscriber: Subscriber) -> None:
        with self._lock:
            self._subscribers.discard(subscriber)
        subscriber.close()

    def snapshot(self) -> list[tuple[int, str]]:
        with self._lock:
            return list(self._events)

    def connection_count(self) -> int:
        with self._lock:
            return len(self._subscribers)


def _allowed_hosts(port: int) -> tuple[str, ...]:
    return (f"{HOST}:{port}", f"localhost:{port}")


class _Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second socket bind a port already in use; never set it.
    allow_reuse_address = False
    allow_reuse_port = False
    daemon_threads = True

    def __init__(self, port: int, buffer: EventBuffer) -> None:
        self.events = buffer
        super().__init__((HOST, port), _Handler)


class _Handler(BaseHTTPRequestHandler):
    server: _Server
    timeout = SOCKET_TIMEOUT_SECONDS

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - BaseHTTPRequestHandler API
        return

    def _reply(self, status: int, error: str, extra: dict[str, str] | None = None) -> None:
        body = json.dumps({"ok": False, "error": error}).encode("ascii")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def parse_request(self) -> bool:
        """Every method but GET, known or not (POST, HEAD, TRACE, FOO ...), gets 405 before any handler."""

        if not super().parse_request():
            return False
        if self.command != "GET":
            self._reply(405, "method_not_allowed", {"Allow": "GET"})
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        port = self.server.server_address[1]
        if urlsplit(self.path).path != STREAM_PATH:
            self._reply(404, "not_found")
            return
        if self.headers.get("Host", "") not in _allowed_hosts(port):
            self._reply(403, "forbidden")
            return
        origin = self.headers.get("Origin")
        if origin is not None and origin not in tuple(f"http://{host}" for host in _allowed_hosts(port)):
            self._reply(403, "forbidden")
            return
        buffer = self.server.events
        subscriber, replay = buffer.subscribe(self.headers.get("Last-Event-ID"))
        if subscriber is None:
            self._reply(503, "too_many_connections", {"Retry-After": str(RETRY_AFTER_SECONDS)})
            return
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for text in replay:
                self.wfile.write(text.encode("utf-8"))
            self.wfile.flush()
            while True:
                text = subscriber.next(buffer.keepalive_seconds)
                if subscriber.closed:
                    break
                self.wfile.write((text if text is not None else ": keep-alive\n\n").encode("utf-8"))
                self.wfile.flush()
        except Exception:  # noqa: BLE001 - a client that went away ends only its own connection
            pass
        finally:
            buffer.unsubscribe(subscriber)


def start_listener(buffer: EventBuffer, port: int = PORT) -> ThreadingHTTPServer | None:
    """Bind 127.0.0.1:<port> and serve the stream on a daemon thread. None (and a log line) when the
    listener cannot start, e.g. the port is in use; the caller goes on without it."""

    try:
        server = _Server(port, buffer)
    except Exception as exc:  # noqa: BLE001 - a listener that cannot start never stops the bot
        _log(f"listener not started ({type(exc).__name__})")
        return None
    thread = threading.Thread(target=server.serve_forever, name="jarvis-event-stream", daemon=True)
    thread.start()
    _log(f"listening on {HOST}:{server.server_address[1]}{STREAM_PATH}")
    return server
