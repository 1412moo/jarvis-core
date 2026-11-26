"""task-0248: smoke tests for the Core daemon S1 event stream (orchestrator/core-daemon/event_stream.py).

Verifies, on an ephemeral loopback port (never 8792, so a running bot is not touched):
1. Loopback bind, and a second listener on a port in use does not start
2. SSE event format (id, event, data with seq/at/kind/task_id/payload)
3. Last-Event-ID replay, the whole buffer after a seq reset, live only without it
4. Whole buffer overflow drops the oldest (a seq gap), per-connection overflow closes that connection
5. The connection limit answers 503 with Retry-After and keeps the open connections
6. Every method but GET (405), other paths, a foreign Host or Origin are refused
7. Keep-alive comment lines
8. publish never waits long or raises (busy buffer, busy connection), and refuses unknown kinds
9. Payload allow-lists and enum values (B-3, B-5, B-6)
"""

from __future__ import annotations

import json
from pathlib import Path
import socket
import sys
import threading
import time
from typing import Any

CORE_DAEMON_DIR = Path(__file__).resolve().parent
if str(CORE_DAEMON_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DAEMON_DIR))

import event_stream as es  # noqa: E402


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


class _Listener:
    def __init__(self, **kwargs: Any) -> None:
        self.buffer = es.EventBuffer(**kwargs)
        server = es.start_listener(self.buffer, port=0)
        _assert(server is not None, "listener did not start on an ephemeral port")
        self.server = server
        self.port = server.server_address[1]

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def __enter__(self) -> "_Listener":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()


def _open_stream(port: int, headers: dict[str, str] | None = None, path: str = es.STREAM_PATH) -> tuple[socket.socket, bytes]:
    """Send a raw GET and return the socket and the response head (status line and headers)."""

    sock = socket.create_connection((es.HOST, port), timeout=5)
    lines = [f"GET {path} HTTP/1.1", f"Host: {es.HOST}:{port}"]
    for name, value in (headers or {}).items():
        lines.append(f"{name}: {value}")
    sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
    head = b""
    while b"\r\n\r\n" not in head:
        chunk = sock.recv(1)
        if not chunk:
            break
        head += chunk
    return sock, head


def _read_events(sock: socket.socket, count: int, timeout: float = 5.0) -> list[dict[str, Any]]:
    """Read `count` SSE events (comment lines are skipped) as {id, event, data} dicts."""

    sock.settimeout(timeout)
    events: list[dict[str, Any]] = []
    raw = b""
    while len(events) < count:
        chunk = sock.recv(4096)
        if not chunk:
            break
        raw += chunk
        while b"\n\n" in raw:
            block, raw = raw.split(b"\n\n", 1)
            fields: dict[str, Any] = {}
            for line in block.decode("utf-8").split("\n"):
                if line.startswith(":") or not line:
                    continue
                name, _, value = line.partition(": ")
                fields[name] = value
            if fields:
                fields["data"] = json.loads(fields["data"])
                events.append(fields)
    return events


def _wait_for(condition: Any, timeout: float = 5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_loopback_bind_and_port_in_use() -> None:
    with _Listener() as listener:
        _assert(listener.server.server_address[0] == "127.0.0.1", "listener is not bound to 127.0.0.1")
        second = es.start_listener(es.EventBuffer(), port=listener.port)
        _assert(second is None, "a second listener started on a port in use")
    _assert(es.HOST == "127.0.0.1" and es.PORT == 8792, "host or port constant changed")
    _assert(
        (es.BUFFER_LIMIT, es.CONNECTION_QUEUE_LIMIT, es.CONNECTION_LIMIT) == (1000, 100, 4),
        "buffer limits differ from the approved 1,000 / 100 / 4",
    )


def test_event_format() -> None:
    with _Listener() as listener:
        sock, head = _open_stream(listener.port)
        try:
            _assert(head.startswith(b"HTTP/1.0 200"), f"stream status: {head[:40]!r}")
            _assert(b"text/event-stream" in head, "stream content type is not text/event-stream")
            _assert(_wait_for(lambda: listener.buffer.connection_count() == 1), "connection not registered")
            listener.buffer.publish("job.progress", "task-9248-x", es.progress_payload("qa", 0))
            (event,) = _read_events(sock, 1)
        finally:
            sock.close()
    _assert(event["id"] == "1" and event["event"] == "job.progress", f"event head: {event}")
    data = event["data"]
    _assert(set(data) == {"seq", "at", "kind", "task_id", "payload"}, f"data fields: {sorted(data)}")
    _assert(data["seq"] == 1 and data["kind"] == "job.progress" and data["task_id"] == "task-9248-x", f"data: {data}")
    _assert(data["payload"] == {"stage": "qa", "repairs": 0}, f"payload: {data['payload']}")
    _assert(data["at"].endswith("Z") and "T" in data["at"], f"at: {data['at']}")


def test_last_event_id_replay() -> None:
    with _Listener() as listener:
        for stage in ("worker", "reviewer", "qa"):
            listener.buffer.publish("job.progress", "task-9248-x", es.progress_payload(stage, 0))
        sock, _head = _open_stream(listener.port, {"Last-Event-ID": "1"})
        try:
            ids = [event["id"] for event in _read_events(sock, 2)]
        finally:
            sock.close()
        _assert(ids == ["2", "3"], f"replay after 1: {ids}")
        sock, _head = _open_stream(listener.port, {"Last-Event-ID": "999"})
        try:
            ids = [event["id"] for event in _read_events(sock, 3)]
        finally:
            sock.close()
        _assert(ids == ["1", "2", "3"], f"replay after a seq reset: {ids}")
    buffer = es.EventBuffer()
    buffer.publish("job.progress", "task-9248-x", {})
    for header in (None, "abc", ""):
        subscriber, replay = buffer.subscribe(header)
        _assert(subscriber is not None and replay == [], f"Last-Event-ID {header!r} replayed {len(replay)}")
        buffer.unsubscribe(subscriber)


def test_buffer_and_connection_overflow() -> None:
    buffer = es.EventBuffer()
    for _ in range(1005):
        buffer.publish("job.progress", "task-9248-x", {})
    seqs = [seq for seq, _text in buffer.snapshot()]
    _assert(len(seqs) == 1000 and seqs[0] == 6 and seqs[-1] == 1005, f"buffer kept {len(seqs)}, first {seqs[0]}")
    subscriber, replay = buffer.subscribe("1")
    _assert(replay[0].startswith("id: 6\n"), "replay after a dropped seq does not start at the oldest kept")
    _assert(len(replay) == 1000, f"replay length {len(replay)}")
    for _ in range(100):
        buffer.publish("job.progress", "task-9248-x", {})
    _assert(buffer.connection_count() == 1 and not subscriber.closed, "a full but not overflowing queue closed")
    buffer.publish("job.progress", "task-9248-x", {})
    _assert(subscriber.closed and buffer.connection_count() == 0, "an overflowing connection stayed open")
    _assert(subscriber.next(0.01) is None, "a closed connection still hands out events")


def test_connection_limit() -> None:
    # A closed client is noticed at the next write, so a short keep-alive frees its slot quickly.
    with _Listener(keepalive_seconds=0.2) as listener:
        socks = []
        try:
            for _ in range(4):
                sock, head = _open_stream(listener.port)
                socks.append(sock)
                _assert(head.startswith(b"HTTP/1.0 200"), f"connection under the limit refused: {head[:40]!r}")
            _assert(_wait_for(lambda: listener.buffer.connection_count() == 4), "four connections not registered")
            sock, head = _open_stream(listener.port)
            sock.close()
            _assert(head.startswith(b"HTTP/1.0 503"), f"fifth connection: {head[:40]!r}")
            _assert(b"Retry-After: 5" in head, "503 without Retry-After")
            _assert(listener.buffer.connection_count() == 4, "the 503 closed an open connection")
            listener.buffer.publish("job.progress", "task-9248-x", {})
            (event,) = _read_events(socks[0], 1)
            _assert(event["id"] == "1", "an open connection stopped receiving after the 503")
        finally:
            for sock in socks:
                sock.close()
        _assert(_wait_for(lambda: listener.buffer.connection_count() == 0, timeout=10), "closed connections stay counted")


def test_refusals() -> None:
    with _Listener(keepalive_seconds=0.2) as listener:
        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD", "TRACE", "CONNECT", "FOO"):
            sock = socket.create_connection((es.HOST, listener.port), timeout=5)
            request = f"{method} {es.STREAM_PATH} HTTP/1.1\r\nHost: {es.HOST}:{listener.port}\r\n\r\n"
            sock.sendall(request.encode("ascii"))
            head = sock.recv(64)
            sock.close()
            _assert(head.startswith(b"HTTP/1.0 405"), f"{method} answered {head[:40]!r}")
        for path in ("/", "/v1/events", "/v1/commands/preview", "/v1/events/stream/x"):
            sock, head = _open_stream(listener.port, path=path)
            sock.close()
            _assert(head.startswith(b"HTTP/1.0 404"), f"{path} answered {head[:40]!r}")
        sock, head = _open_stream(listener.port, {"Origin": "http://evil.example"})
        sock.close()
        _assert(head.startswith(b"HTTP/1.0 403"), f"foreign Origin answered {head[:40]!r}")
        sock, head = _open_stream(listener.port, {"Origin": f"http://127.0.0.1:{listener.port}"})
        sock.close()
        _assert(head.startswith(b"HTTP/1.0 200"), f"own Origin answered {head[:40]!r}")
        sock = socket.create_connection((es.HOST, listener.port), timeout=5)
        sock.sendall(f"GET {es.STREAM_PATH} HTTP/1.1\r\nHost: evil.example\r\n\r\n".encode("ascii"))
        head = sock.recv(64)
        sock.close()
        _assert(head.startswith(b"HTTP/1.0 403"), f"foreign Host answered {head[:40]!r}")
        _assert(_wait_for(lambda: listener.buffer.connection_count() == 0), "refused requests left a connection")


def test_keepalive() -> None:
    with _Listener(keepalive_seconds=0.1) as listener:
        sock, _head = _open_stream(listener.port)
        try:
            sock.settimeout(5)
            data = b""
            while b": keep-alive" not in data:
                chunk = sock.recv(256)
                if not chunk:
                    break
                data += chunk
        finally:
            sock.close()
    _assert(b": keep-alive\n\n" in data, "no keep-alive comment line")


def test_publish_never_waits_or_raises() -> None:
    buffer = es.EventBuffer()
    buffer._lock.acquire()
    try:
        start = time.monotonic()
        stored = buffer.publish("job.progress", "task-9248-x", {})
        elapsed = time.monotonic() - start
    finally:
        buffer._lock.release()
    _assert(stored is False and elapsed < 1.0, f"publish on a busy buffer: stored={stored} elapsed={elapsed:.2f}")
    _assert(buffer.publish("task.changed", "task-9248-x", {}) is False, "an unknown kind was stored")
    _assert(buffer.publish("job.progress", "task-9248-x", {"bad": object()}) is False, "an unencodable payload raised or was stored")
    _assert(buffer.snapshot() == [], "a dropped event stayed in the buffer")
    # A connection whose own lock is held: publish still returns quickly and closes that connection.
    # The lock is held from another thread: the Condition's lock is re-entrant for its owner.
    subscriber, _replay = buffer.subscribe(None)
    held, release = threading.Event(), threading.Event()

    def _hold() -> None:
        with subscriber.cond:
            held.set()
            release.wait(5)

    holder = threading.Thread(target=_hold, daemon=True)
    holder.start()
    held.wait(5)
    try:
        start = time.monotonic()
        stored = buffer.publish("job.progress", "task-9248-x", {})
        elapsed = time.monotonic() - start
    finally:
        release.set()
        holder.join(5)
    _assert(stored is True and elapsed < 1.0, f"publish past a busy connection: stored={stored} elapsed={elapsed:.2f}")
    _assert(subscriber.closed and buffer.connection_count() == 0, "a connection that missed an event stayed open")
    buffer = es.EventBuffer()
    _assert(buffer.publish("job.progress", "../etc", {}) is True, "a bad task id was not stored as unknown")
    _assert('"task_id":"unknown"' in buffer.snapshot()[0][1], "a bad task id was sent as is")


def test_payload_allow_lists() -> None:
    accepted = es.accepted_payload(
        {
            "result_type": "work_started", "task_id": "task-9248-x", "request": "SECRET-REQUEST",
            "command": "/go task-9248-x", "instruction": "SECRET-INSTRUCTION", "goal_brief": object(),
            "audit_error": "Boom: SECRET", "work_kind": "docs", "mode": "revise", "retry": False,
            "resume": True, "accept": "yes", "read_only": False,
        },
        ("docs", "code"),
    )
    _assert(accepted == {"work_kind": "docs", "mode": "revise", "retry": False, "resume": True, "read_only": False}, f"accepted: {accepted}")
    _assert(es.accepted_payload({"work_kind": "other", "mode": "x"}, ("docs",)) == {"work_kind": "unknown", "mode": "unknown"}, "accepted enums")
    _assert(es.accepted_payload({}, ("docs",))["mode"] == "", "a run without a mode is not the empty mode")
    _assert(set(es.accepted_payload({}, ())) <= {"work_kind", "mode", *es.ACCEPTED_FLAGS}, "accepted fields")

    _assert(es.progress_payload("worker", 0) == {"stage": "worker", "repairs": 0}, "progress worker")
    _assert(es.progress_payload("not_a_stage", 2) == {"stage": "unknown", "repairs": 2}, "progress unknown stage")
    for bad in (-1, True, "3", 1.5, None):
        _assert("repairs" not in es.progress_payload("qa", bad), f"repairs {bad!r} was sent")
    review_fail = es.progress_payload("review", 1, False)
    _assert(review_fail == {"stage": "review", "repairs": 1, "review_pass": False}, f"review findings: {review_fail}")
    _assert(es.progress_payload("review", 0, True)["review_pass"] is True, "review PASS")
    for bad in ("PASS", "FINDINGS: SECRET-EXCERPT", 1, None):
        _assert("review_pass" not in es.progress_payload("review", 0, bad), f"review_pass {bad!r} was sent")
    _assert("review_pass" not in es.progress_payload("qa", 0, True), "review_pass outside the review stage")
    repaired = es.progress_payload("repaired", 1)
    _assert(repaired == {"stage": "repaired", "repairs": 1}, f"repaired: {repaired}")

    finished = es.finished_payload(
        {
            "result_type": "work_result", "task_id": "task-9248-x", "ok": False, "stage": "reviewer",
            "reason": "reviewer_findings", "detail": "SECRET-DETAIL", "reviewer_excerpt": "SECRET",
            "changed_files": ["a.py"], "test_summary": "SECRET", "report": "SECRET",
        }
    )
    _assert(finished == {"result_type": "work_result", "stage": "reviewer", "reason": "reviewer_findings", "ok": False}, f"finished: {finished}")
    odd = es.finished_payload({"result_type": "error", "stage": "nowhere", "reason": "Traceback: SECRET", "ok": "true"})
    _assert(odd == {"result_type": "unknown", "stage": "unknown", "reason": "unknown"}, f"finished enums: {odd}")
    _assert(es.finished_payload({"ok": True, "stage": "done", "reason": "", "result_type": "work_result"})["reason"] == "", "a success reason")
    text = json.dumps([accepted, review_fail, repaired, finished, odd])
    _assert("SECRET" not in text, "a secret marker reached a payload")


def main() -> int:
    tests = [
        test_loopback_bind_and_port_in_use,
        test_event_format,
        test_last_event_id_replay,
        test_buffer_and_connection_overflow,
        test_connection_limit,
        test_refusals,
        test_keepalive,
        test_publish_never_waits_or_raises,
        test_payload_allow_lists,
    ]
    print("Running task-0248 core daemon event stream smoke tests...")
    for test in tests:
        test()
        print(f"  ok   {test.__name__}")
    print(f"\n{len(tests)} passed, 0 failed")
    print("Core daemon event stream smoke tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
