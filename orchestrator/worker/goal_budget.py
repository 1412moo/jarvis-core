"""Goal budget ledger (task-0243): the Owner's budget for one goal plan, append-only, outside the repository.

One goal has one ledger file `<goal_id>.jsonl` in the budget folder. Each line is one event:

- budget_set: the first budget the Owner set, in integer cents
- budget_raise: a larger total the Owner set later (a budget is never lowered)
- approval_recorded: what `/goal <goal-id> approve` approved (plan hash, policy version, the sub-tasks
  that become tasks, the budget at that moment and whether it was under the warning amount)

The ledger is read fail-closed: a file that is missing, unreadable or not exactly in this format gives
no budget, so the approval is refused. Nothing here repairs or removes a line. Writes take one lock
file per goal without waiting, check the ledger again under the lock, append one line with fsync and
read it back. A write that cannot be confirmed is reported as failed; a half-written line makes the
next read corrupt, which is fail-closed too.

task-0244 (stage 2) adds one reserve before and one settle after each AI call of a goal task (RunGate,
given to the Worker by the bot), and the checks that stop a call before it starts. The amounts are
API cost estimates (the claude CLI's total_cost_usd), not a subscription charge.

task-0252 (stage 3) adds run_check, read by /go before a goal task's run locks, moves or creates
anything: the stage 2 blocks and the budget a run of that kind needs to reach its first review.
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_worker  # noqa: E402

LEDGER_VERSION = 1
BUDGET_MIN_CENTS = 1
BUDGET_MAX_CENTS = 10_000
LEDGER_MAX_BYTES = 1_000_000
COMMAND_MAX_CHARS = 500
# Owner decision (task-0243 D-2): a budget below this per task to create is a warning, never a refusal.
WARNING_CENTS_PER_TASK = 250

GOAL_ID_PATTERN = re.compile(r"goal-\d{8}-\d{6}-\d{3}", re.ASCII)
AMOUNT_PATTERN = re.compile(r"\$?([0-9]{1,3})(?:\.([0-9]{1,2}))?", re.ASCII)
AT_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", re.ASCII)
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}", re.ASCII)
SUB_TASK_PATTERN = re.compile(r"T[1-9][0-9]?", re.ASCII)

CALL_ID_PATTERN = re.compile(r"[0-9a-f]{32}", re.ASCII)
TASK_ID_PATTERN = re.compile(r"task-\d{4}-[a-z0-9][a-z0-9-]*", re.ASCII)

# task-0244 (Owner decision): what one call of each stage reserves before it runs.
RESERVE_CENTS = {"worker": 60, "reviewer": 35}
SETTLE_OUTCOMES = ("ok", "error", "timeout", "unknown")
# task-0244 (Owner decision 5): how long a call waits for the ledger lock before it stops.
LOCK_WAIT_SECONDS = 5.0
LOCK_POLL_SECONDS = 0.2
# task-0244: the real usage log is read like /goal status reads it; a larger one is not read.
USAGE_LOG_MAX_BYTES = 20_000_000
USAGE_CALL_STAGES = ("worker", "reviewer")

EVENT_KEYS = {
    "budget_set": frozenset({"amount_cents"}),
    "budget_raise": frozenset({"amount_cents", "previous_cents"}),
    "approval_recorded": frozenset({"plan_sha256", "policy_version", "eligible", "budget_cents", "warning"}),
    # task-0244: one AI call of a goal task, reserved before it runs and settled after it.
    "reserve": frozenset({"call_id", "task_id", "stage", "amount_cents"}),
    "settle": frozenset({"call_id", "outcome", "cost_usd", "charged_cents", "usage_logged"}),
}
COMMON_KEYS = frozenset({"v", "seq", "at", "goal_id", "event", "command"})
# The five fields an approval record is reused on (task-0243, Owner decision).
APPROVAL_MATCH_FIELDS = ("plan_sha256", "policy_version", "eligible", "budget_cents", "warning")


_fsync = os.fsync  # a name of its own, so a smoke test can make it fail without touching os


def parse_amount(text: object) -> tuple[int | None, str]:
    """(cents, "") for an amount in USD with at most two decimals, an optional leading "$" and ASCII
    digits only, within $0.01..$100.00; (None, reason) otherwise. No float is used."""

    if not isinstance(text, str):
        return None, "goal_budget_amount_invalid"
    match = AMOUNT_PATTERN.fullmatch(text)
    if match is None:
        return None, "goal_budget_amount_invalid"
    cents = int(match.group(1)) * 100 + int((match.group(2) or "0").ljust(2, "0"))
    if not BUDGET_MIN_CENTS <= cents <= BUDGET_MAX_CENTS:
        return None, "goal_budget_amount_out_of_range"
    return cents, ""


def format_cents(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"


def ceil_cents(cost_usd: float | int) -> int:
    """task-0244 (Owner decision 1): a call's cost in whole cents, rounded up, from its decimal text
    so that 0.21 stays 21 cents."""

    from decimal import ROUND_CEILING, Decimal

    return int((Decimal(repr(cost_usd)) * 100).to_integral_value(rounding=ROUND_CEILING))


def charge_for(amount_cents: int, outcome: str, cost_usd: object) -> int:
    """What one settled call counts as spent: its cost rounded up to cents, or the reserve when the
    cost is unknown, the call timed out or ended in an exception (Owner decision). A cost above the
    reserve is kept as it is (Owner decision 2)."""

    if outcome in ("timeout", "unknown") or not _is_cost(cost_usd):
        return amount_cents
    return ceil_cents(cost_usd)  # type: ignore[arg-type]


def _is_cost(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 1_000_000 and value == value


def warning_for(budget_cents: int, task_count: int) -> bool:
    """True when the budget is below WARNING_CENTS_PER_TASK for each task the approval would create."""

    return budget_cents < task_count * WARNING_CENTS_PER_TASK


def ledger_path(budget_dir: Path, goal_id: str) -> Path:
    return budget_dir / f"{goal_id}.jsonl"


def _lock_path(budget_dir: Path, goal_id: str) -> Path:
    return budget_dir / f"{goal_id}.lock"


def _outside_repo(budget_dir: Path, repo_root: Path) -> bool:
    try:
        claude_worker._ensure_outside_repo(budget_dir, repo_root)
    except claude_worker.StageFailure:
        return False
    return True


@dataclass
class Ledger:
    """One goal's ledger as read. state: ok, missing, corrupt or unreadable."""

    goal_id: str
    state: str
    reason: str = ""
    entries: list[dict] = field(default_factory=list)
    budget_cents: int | None = None
    # task-0244: call_id -> {"amount": reserved cents, "settled": bool}, in ledger order.
    calls: dict = field(default_factory=dict)

    @property
    def approvals(self) -> list[dict]:
        return [entry for entry in self.entries if entry["event"] == "approval_recorded"]

    @property
    def budget_events(self) -> list[dict]:
        return [entry for entry in self.entries if entry["event"] in ("budget_set", "budget_raise")]

    @property
    def settles(self) -> list[dict]:
        return [entry for entry in self.entries if entry["event"] == "settle"]

    @property
    def unsettled(self) -> list[dict]:
        """task-0244: the reserves no settle line closes (a call cut off, or a settle never written)."""

        settled = {entry["call_id"] for entry in self.settles}
        return [entry for entry in self.entries if entry["event"] == "reserve" and entry["call_id"] not in settled]

    @property
    def first_reserve_at(self) -> str:
        return next((entry["at"] for entry in self.entries if entry["event"] == "reserve"), "")

    @property
    def settled_cents(self) -> int:
        return sum(entry["charged_cents"] for entry in self.settles)

    @property
    def unsettled_cents(self) -> int:
        return sum(entry["amount_cents"] for entry in self.unsettled)

    @property
    def spent_cents(self) -> int:
        """task-0244: settled charges plus every reserve without a settle, never less."""

        return self.settled_cents + self.unsettled_cents

    @property
    def over_reserve_cents(self) -> int:
        """task-0244: how much the settled calls cost above what they reserved."""

        amounts = {entry["call_id"]: entry["amount_cents"] for entry in self.entries if entry["event"] == "reserve"}
        return sum(max(0, entry["charged_cents"] - amounts[entry["call_id"]]) for entry in self.settles)


def _cents(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and BUDGET_MIN_CENTS <= value <= BUDGET_MAX_CENTS:
        return value
    return None


def _line_error(entry: object, seq: int, goal_id: str, budget: int | None, calls: dict | None = None) -> str:
    """"" when the line is the next valid event of this ledger, else what is wrong with it. calls is
    the ledger's calls so far (task-0244); a reserve or settle is checked against it."""

    if not isinstance(entry, dict):
        return "not_an_object"
    event = entry.get("event")
    if not isinstance(event, str) or event not in EVENT_KEYS:
        return "unknown_event"
    if set(entry) != COMMON_KEYS | EVENT_KEYS[event]:
        return "keys"
    if entry["v"] != LEDGER_VERSION or isinstance(entry["v"], bool):
        return "version"
    if entry["seq"] != seq or isinstance(entry["seq"], bool):
        return "seq"
    if not isinstance(entry["at"], str) or not AT_PATTERN.fullmatch(entry["at"]):
        return "at"
    if entry["goal_id"] != goal_id:
        return "goal_id"
    command = entry["command"]
    if not isinstance(command, str) or not command.strip() or len(command) > COMMAND_MAX_CHARS:
        return "command"
    if event == "budget_set":
        if seq != 1 or budget is not None:
            return "budget_set_not_first"
        return "" if _cents(entry["amount_cents"]) is not None else "amount"
    if budget is None:
        return "no_budget_first"
    calls = calls if calls is not None else {}
    if event == "reserve":
        if not isinstance(entry["call_id"], str) or not CALL_ID_PATTERN.fullmatch(entry["call_id"]):
            return "call_id"
        if entry["call_id"] in calls:
            return "call_id_repeated"
        if not isinstance(entry["task_id"], str) or not TASK_ID_PATTERN.fullmatch(entry["task_id"]):
            return "task_id"
        if not isinstance(entry["stage"], str) or entry["stage"] not in RESERVE_CENTS:
            return "stage"
        # task-0244 repair 1: a reserve holds exactly its stage's fixed amount.
        amount = entry["amount_cents"]
        # task-0244 repair 2: integer cents only (60.0 equals 60 but is not cents).
        if not isinstance(amount, int) or isinstance(amount, bool) or amount != RESERVE_CENTS[entry["stage"]]:
            return "amount"
        return ""
    if event == "settle":
        call = calls.get(entry["call_id"]) if isinstance(entry["call_id"], str) else None
        if call is None:
            return "settle_without_reserve"
        if call["settled"]:
            return "settle_repeated"
        if entry["outcome"] not in SETTLE_OUTCOMES:
            return "outcome"
        if entry["cost_usd"] is not None and not _is_cost(entry["cost_usd"]):
            return "cost_usd"
        if not isinstance(entry["usage_logged"], bool):
            return "usage_logged"
        charged = entry["charged_cents"]
        if (not isinstance(charged, int) or isinstance(charged, bool)
                or charged != charge_for(call["amount"], entry["outcome"], entry["cost_usd"])):
            return "charged_cents"
        return ""
    if event == "budget_raise":
        amount, previous = _cents(entry["amount_cents"]), _cents(entry["previous_cents"])
        if amount is None or previous is None:
            return "amount"
        if previous != budget or amount <= previous:
            return "raise_not_an_increase"
        return ""
    # approval_recorded
    if not isinstance(entry["plan_sha256"], str) or not SHA256_PATTERN.fullmatch(entry["plan_sha256"]):
        return "plan_sha256"
    if (not isinstance(entry["policy_version"], str) or not entry["policy_version"].strip()
            or len(entry["policy_version"]) > COMMAND_MAX_CHARS):
        return "policy_version"
    eligible = entry["eligible"]
    if (not isinstance(eligible, list) or not eligible or len(set(map(str, eligible))) != len(eligible)
            or not all(isinstance(sub, str) and SUB_TASK_PATTERN.fullmatch(sub) for sub in eligible)):
        return "eligible"
    if _cents(entry["budget_cents"]) != budget:
        return "budget_cents"
    if not isinstance(entry["warning"], bool):
        return "warning"
    return ""


def read_ledger(budget_dir: Path, goal_id: str, repo_root: Path) -> Ledger:
    """The ledger of one goal, read only. Never raises; anything that is not exactly a ledger is
    corrupt or unreadable, never a budget."""

    if not isinstance(goal_id, str) or not GOAL_ID_PATTERN.fullmatch(goal_id):
        return Ledger(str(goal_id), "unreadable", "goal_id_invalid")
    if not _outside_repo(budget_dir, repo_root):
        return Ledger(goal_id, "unreadable", "budget_dir_inside_repo")
    path = ledger_path(budget_dir, goal_id)
    try:
        if not path.exists():
            return Ledger(goal_id, "missing")
        if not path.is_file():
            return Ledger(goal_id, "unreadable", "not_a_file")
        size = path.stat().st_size
        if size == 0:
            # Only a first write that failed before its first byte leaves an empty file: no budget yet.
            return Ledger(goal_id, "missing", "empty")
        if size > LEDGER_MAX_BYTES:
            return Ledger(goal_id, "corrupt", "too_large")
        raw = path.read_bytes()
    except OSError:
        return Ledger(goal_id, "unreadable", "os_error")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return Ledger(goal_id, "corrupt", "not_utf8")
    if not text.endswith("\n") or "\r" in text:
        return Ledger(goal_id, "corrupt", "line_end")
    entries: list[dict] = []
    budget: int | None = None
    calls: dict = {}
    for number, line in enumerate(text[:-1].split("\n"), start=1):
        try:
            entry = json.loads(line)
        except (ValueError, RecursionError):
            return Ledger(goal_id, "corrupt", f"line_{number}:json")
        error = _line_error(entry, number, goal_id, budget, calls)
        if error:
            return Ledger(goal_id, "corrupt", f"line_{number}:{error}")
        if entry["event"] in ("budget_set", "budget_raise"):
            budget = entry["amount_cents"]
        elif entry["event"] == "reserve":
            calls[entry["call_id"]] = {"amount": entry["amount_cents"], "settled": False}
        elif entry["event"] == "settle":
            calls[entry["call_id"]]["settled"] = True
        entries.append(entry)
    return Ledger(goal_id, "ok", "", entries, budget, calls)


def approval_record(plan_sha256: str, policy_version: str, eligible: list[str], budget_cents: int) -> dict:
    """The fields of an approval_recorded line for this approval (without the common fields)."""

    return {
        "plan_sha256": plan_sha256,
        "policy_version": policy_version,
        "eligible": list(eligible),
        "budget_cents": budget_cents,
        "warning": warning_for(budget_cents, len(eligible)),
    }


def approval_decision(ledger: Ledger, record: dict) -> str:
    """For an ok ledger: "write" when it holds no approval record, "reuse" when it holds exactly one
    and all five fields match, "mismatch" when one differs, "multiple" when it holds more than one."""

    approvals = ledger.approvals
    if not approvals:
        return "write"
    if len(approvals) > 1:
        return "multiple"
    existing = approvals[0]
    return "reuse" if all(existing[name] == record[name] for name in APPROVAL_MATCH_FIELDS) else "mismatch"


class LedgerLock:
    """The lock of one goal's ledger, taken without waiting. Only a held lock appends."""

    def __init__(self, budget_dir: Path, goal_id: str, repo_root: Path, handle: int) -> None:
        self.budget_dir, self.goal_id, self.repo_root, self._handle = budget_dir, goal_id, repo_root, handle

    def read(self) -> Ledger:
        return read_ledger(self.budget_dir, self.goal_id, self.repo_root)

    def append(self, event: str, fields: dict, command: str) -> tuple[bool, str, Ledger]:
        """Append one event after checking the ledger again. (True, "", ledger after) once the line
        is read back as the ledger's last line; (False, reason, ledger as read) otherwise."""

        if self._handle is None:
            return False, "goal_budget_lock_not_held", Ledger(self.goal_id, "unreadable", "lock_not_held")
        before = self.read()
        if before.state not in ("ok", "missing") or (before.state == "missing" and event != "budget_set"):
            return False, "goal_budget_ledger_invalid", before
        entry = {
            "v": LEDGER_VERSION,
            "seq": len(before.entries) + 1,
            "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "goal_id": self.goal_id,
            "event": event,
            **fields,
            "command": command,
        }
        if _line_error(entry, entry["seq"], self.goal_id, before.budget_cents, before.calls):
            return False, "goal_budget_event_invalid", before
        data = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
        path = ledger_path(self.budget_dir, self.goal_id)
        try:
            handle = os.open(str(path), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
            try:
                written = os.write(handle, data)
                _fsync(handle)
            finally:
                os.close(handle)
        except OSError:
            return False, "goal_budget_ledger_write_failed", self.read()
        after = self.read()
        if written != len(data) or after.state != "ok" or not after.entries or after.entries[-1] != entry:
            return False, "goal_budget_ledger_write_failed", after
        return True, "", after

    def release(self) -> None:
        if self._handle is not None:
            claude_worker.release_process_lock(self._handle)
            self._handle = None


def take_lock(budget_dir: Path, goal_id: str, repo_root: Path) -> tuple[LedgerLock | None, str]:
    """(lock, "") or (None, reason): goal_budget_busy when another holder has it, or
    goal_budget_ledger_write_failed when the lock file cannot be made. Creates the budget folder."""

    if not isinstance(goal_id, str) or not GOAL_ID_PATTERN.fullmatch(goal_id):
        return None, "goal_budget_ledger_invalid"
    if not _outside_repo(budget_dir, repo_root):
        return None, "goal_budget_ledger_invalid"
    try:
        budget_dir.mkdir(parents=True, exist_ok=True)
        handle = claude_worker.acquire_process_lock(_lock_path(budget_dir, goal_id))
    except (OSError, claude_worker.StageFailure):
        return None, "goal_budget_ledger_write_failed"
    if handle is None:
        return None, "goal_budget_busy"
    return LedgerLock(budget_dir, goal_id, repo_root, handle), ""


def set_budget(budget_dir: Path, goal_id: str, repo_root: Path, cents: int, command: str) -> dict:
    """The Owner's `/goal <goal-id> budget <USD>`: budget_set when the goal has no ledger, budget_raise
    when the new total is larger, refused otherwise. The amount is a total, never an increment, so the
    same command handled twice raises once."""

    lock, reason = take_lock(budget_dir, goal_id, repo_root)
    if lock is None:
        return {"ok": False, "reason": reason}
    try:
        ledger = lock.read()
        if ledger.state == "missing":
            ok, why, after = lock.append("budget_set", {"amount_cents": cents}, command)
            return {"ok": ok, "reason": why, "event": "budget_set", "previous_cents": None, "amount_cents": cents,
                    "seq": len(after.entries) if ok else None}
        if ledger.state != "ok":
            return {"ok": False, "reason": "goal_budget_ledger_invalid", "ledger_reason": f"{ledger.state}:{ledger.reason}"}
        current = ledger.budget_cents or 0
        if cents <= current:
            return {"ok": False, "reason": "goal_budget_not_increased", "current_cents": current, "amount_cents": cents}
        ok, why, after = lock.append("budget_raise", {"amount_cents": cents, "previous_cents": current}, command)
        return {"ok": ok, "reason": why, "event": "budget_raise", "previous_cents": current, "amount_cents": cents,
                "seq": len(after.entries) if ok else None}
    finally:
        lock.release()


def take_lock_waiting(budget_dir: Path, goal_id: str, repo_root: Path, wait_seconds: float | None = None,
                      poll_seconds: float | None = None) -> tuple[LedgerLock | None, str]:
    """task-0244: take_lock for a call of a running goal task, waiting up to LOCK_WAIT_SECONDS while
    another holder (a budget command, an approval) has the lock. Any other refusal is returned at once."""

    import time

    wait = LOCK_WAIT_SECONDS if wait_seconds is None else wait_seconds
    poll = LOCK_POLL_SECONDS if poll_seconds is None else poll_seconds
    deadline = time.monotonic() + wait
    while True:
        lock, reason = take_lock(budget_dir, goal_id, repo_root)
        if lock is not None or reason != "goal_budget_busy" or time.monotonic() >= deadline:
            return lock, reason
        time.sleep(poll)


def usage_log_check(usage_log: Path, goal_id: str, ledger: Ledger) -> str:
    """task-0244: "" when the real usage log agrees with the ledger, else why it cannot be confirmed.

    The usage log has no call id, so lines cannot be paired with reserves one by one; only counts are
    compared. Since the ledger's first reserve, the log must hold exactly as many Worker and Reviewer
    lines of this goal (timeout lines included, lead lines not) as the ledger has settles with
    usage_logged true. A missing, unreadable or too large log, or any line that cannot be read, is
    no confirmation. A goal with no reserve yet has nothing to compare. Reads only."""

    if not ledger.first_reserve_at:
        return ""
    try:
        if not usage_log.is_file():
            return "usage_log_missing"
        if usage_log.stat().st_size > USAGE_LOG_MAX_BYTES:
            return "usage_log_too_large"
        text = usage_log.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return "usage_log_unreadable"
    since = ledger.first_reserve_at
    count = 0
    for raw in text.splitlines():
        if not raw.strip():
            continue
        try:
            line = json.loads(raw)
        except (ValueError, RecursionError):
            return "usage_log_bad_line"
        if not isinstance(line, dict):
            return "usage_log_bad_line"
        if line.get("goal_id") != goal_id or line.get("stage") not in USAGE_CALL_STAGES:
            continue
        at = line.get("at")
        if not isinstance(at, str) or not AT_PATTERN.fullmatch(at):
            return "usage_log_bad_line"
        if at >= since:
            count += 1
    logged = sum(1 for entry in ledger.settles if entry["usage_logged"])
    if count != logged:
        return f"usage_count_mismatch:{count}!={logged}"
    return ""


def call_block(ledger: Ledger, usage_log: Path) -> tuple[str, str]:
    """task-0244: (reason, detail) for why no AI call of this goal may start, or ("", "") when one
    may as far as the ledger and the usage log go (the budget is checked apart). Every reason here is
    read from files, so it holds for a new run and after a bot restart; nothing clears it."""

    if ledger.state == "missing":
        return "goal_budget_required", ""
    if ledger.state != "ok":
        return "goal_budget_ledger_invalid", f"{ledger.state}:{ledger.reason}"
    failed = [entry for entry in ledger.settles if not entry["usage_logged"]]
    if failed:
        return "goal_budget_usage_log_failed", f"{len(failed)} call(s) without a usage line"
    if ledger.unsettled:
        return "goal_budget_unsettled_call", f"{len(ledger.unsettled)} reserve(s) without a settle"
    mismatch = usage_log_check(usage_log, ledger.goal_id, ledger)
    if mismatch:
        return "goal_budget_usage_unverified", mismatch
    return "", ""


class RunGate:
    """task-0244: the budget check of one goal task's run, called by the Worker around each AI call.

    before(stage) waits for the ledger lock, reads the ledger and the usage log again, refuses with a
    reason or writes a reserve and returns its ticket. after(ticket, ...) writes the settle. A failure
    to write a settle, or a call whose usage line was not written, also blocks the rest of this run
    in memory, but the block that matters is the one read back from the files."""

    def __init__(self, budget_dir: Path, goal_id: str, task_id: str, repo_root: Path, usage_log: Path,
                 wait_seconds: float | None = None) -> None:
        self.budget_dir, self.goal_id, self.task_id = budget_dir, goal_id, task_id
        self.repo_root, self.usage_log, self.wait_seconds = repo_root, usage_log, wait_seconds
        self.failed = ""

    def before(self, stage: str) -> tuple[dict | None, str, str]:
        """(ticket, "", "") when the call may run, else (None, reason, detail). Never raises."""

        try:
            if stage not in RESERVE_CENTS:
                return None, "goal_budget_stage_unknown", stage
            if self.failed:
                return None, self.failed, "an earlier call of this run"
            lock, reason = take_lock_waiting(self.budget_dir, self.goal_id, self.repo_root, self.wait_seconds)
            if lock is None:
                return None, reason, ""
            try:
                ledger = lock.read()
                blocked, detail = call_block(ledger, self.usage_log)
                if blocked:
                    return None, blocked, detail
                amount = RESERVE_CENTS[stage]
                budget = ledger.budget_cents or 0
                if ledger.spent_cents + amount > budget:
                    return None, "goal_budget_exhausted", (
                        f"budget {format_cents(budget)}, spent {format_cents(ledger.spent_cents)}, "
                        f"this {stage} call reserves {format_cents(amount)}")
                import uuid

                call_id = uuid.uuid4().hex
                ok, why, _after = lock.append(
                    "reserve", {"call_id": call_id, "task_id": self.task_id, "stage": stage, "amount_cents": amount},
                    f"call reserve {stage} for {self.task_id}")
                if not ok:
                    return None, why or "goal_budget_ledger_write_failed", ""
                return {"call_id": call_id, "stage": stage, "amount_cents": amount}, "", ""
            finally:
                lock.release()
        except Exception as exc:  # noqa: BLE001 - a check that cannot run never lets a call start
            return None, "goal_budget_ledger_invalid", type(exc).__name__

    def after(self, ticket: dict, cost_usd: object, outcome: str, usage_logged: bool) -> None:
        """Write the settle of one call. Never raises; a settle that is not written leaves the reserve
        open, which blocks the next call of the goal from the file as well."""

        if not usage_logged:
            self.failed = "goal_budget_usage_log_failed"
        outcome = outcome if outcome in SETTLE_OUTCOMES else "unknown"
        cost = cost_usd if _is_cost(cost_usd) else None
        fields = {
            "call_id": ticket["call_id"],
            "outcome": outcome,
            "cost_usd": cost,
            "charged_cents": charge_for(ticket["amount_cents"], outcome, cost),
            "usage_logged": bool(usage_logged),
        }
        try:
            lock, _reason = take_lock_waiting(self.budget_dir, self.goal_id, self.repo_root, self.wait_seconds)
            if lock is None:
                self.failed = self.failed or "goal_budget_unsettled_call"
                return
            try:
                ok, _why, _after = lock.append("settle", fields, f"call settle {ticket['stage']} for {self.task_id}")
            finally:
                lock.release()
            if not ok:
                self.failed = self.failed or "goal_budget_unsettled_call"
        except Exception:  # noqa: BLE001
            self.failed = self.failed or "goal_budget_unsettled_call"


def spend_summary(ledger: Ledger) -> dict:
    """task-0244: what /goal status shows of the calls: spent, settled, open reserves, over-reserve
    cost and what is left. Reads only."""

    budget = ledger.budget_cents or 0
    return {
        "spent_cents": ledger.spent_cents,
        "settled_cents": ledger.settled_cents,
        "settled_calls": len(ledger.settles),
        "unsettled_cents": ledger.unsettled_cents,
        "unsettled_calls": len(ledger.unsettled),
        "over_reserve_cents": ledger.over_reserve_cents,
        "left_cents": budget - ledger.spent_cents,
    }


# task-0252 (stage 3, Owner decision D3-1 B): the calls one /go of each kind needs to reach its first
# review result, in order. The amount it needs is their reserves added up; no new amount is set here.
RUN_STAGES = {
    "modify": ("worker", "reviewer"),
    "revise": ("worker", "reviewer"),
    "resume": ("reviewer",),
    "recheck": ("reviewer",),
    "report": ("worker",),
}
# task-0252 (Owner decision D3-6 A): the one new reason, for a budget below what the run needs.
RUN_SHORT = "goal_budget_run_short"


def run_need_cents(run_kind: str) -> int:
    """task-0252: what a /go of this kind needs left before it starts. Raises KeyError for an unknown kind."""

    return sum(RESERVE_CENTS[stage] for stage in RUN_STAGES[run_kind])


def run_check(budget_dir: Path, goal_id: str, repo_root: Path, usage_log: Path, run_kind: str) -> dict:
    """task-0252 (stage 3): whether a /go of this kind may start for this goal, before anything is
    locked, moved or created. Reads the ledger without its lock (Owner decision D3-5 A) and the usage
    log, and writes nothing: no line, no lock file, no folder. Never raises.

    {"reason": "", ...} lets the run start; otherwise reason is one of the stage 2 blocks of
    call_block (D3-2 B) or goal_budget_run_short when the budget left is below the run's need
    (D3-1 B). RunGate still checks every call; passing here never lets a call start by itself."""

    try:
        need = run_need_cents(run_kind)
    except KeyError:
        return {"reason": "goal_budget_ledger_invalid", "detail": f"run_kind_unknown:{run_kind}",
                "need_cents": 0, "left_cents": 0}
    try:
        ledger = read_ledger(budget_dir, goal_id, repo_root)
        blocked, detail = call_block(ledger, usage_log)
        if blocked:
            return {"reason": blocked, "detail": detail, "need_cents": need, "left_cents": 0}
        left = (ledger.budget_cents or 0) - ledger.spent_cents
        if left < need:
            return {"reason": RUN_SHORT, "detail": f"left {format_cents(max(0, left))}, this run needs {format_cents(need)}",
                    "need_cents": need, "left_cents": max(0, left)}
        return {"reason": "", "detail": "", "need_cents": need, "left_cents": left}
    except Exception as exc:  # noqa: BLE001 - a check that cannot run never lets a run start
        return {"reason": "goal_budget_ledger_invalid", "detail": type(exc).__name__, "need_cents": need, "left_cents": 0}


def approval_state(ledger: Ledger, linked: dict[str, str], unreadable: str,
                   plan_sha256: str = "", policy_version: str = "") -> dict:
    """How the approval record and the task records stand, for `/goal <goal-id> status`. Reads only.

    linked maps sub-task id to task id (the task records found for the goal). state is one of:
    none (no record, no task), legacy (tasks but no record: approved before task-0243),
    consistent, recorded_only (a record and no task), partial (some sub-tasks of the record have no
    task), mismatch (a task outside the record, an unreadable task record or more than one record)
    and ledger_invalid (the ledger cannot be read). Nothing is repaired or created here."""

    result: dict = {"records": 0, "eligible": [], "created": [], "missing": [], "extra": [],
                    "unreadable": unreadable, "conditions_changed": []}
    if ledger.state in ("corrupt", "unreadable"):
        result["state"] = "ledger_invalid"
        return result
    approvals = ledger.approvals
    result["records"] = len(approvals)
    if not approvals:
        result["state"] = "legacy" if linked or unreadable else "none"
        return result
    if len(approvals) > 1:
        result["state"] = "mismatch"
        return result
    record = approvals[0]
    eligible = list(record["eligible"])
    result["eligible"] = eligible
    result["created"] = [(sub, linked[sub]) for sub in eligible if sub in linked]
    result["missing"] = [sub for sub in eligible if sub not in linked]
    result["extra"] = sorted((sub, task) for sub, task in linked.items() if sub not in eligible)
    if result["extra"] or unreadable:
        result["state"] = "mismatch"
    elif not result["missing"]:
        result["state"] = "consistent"
    elif not result["created"]:
        result["state"] = "recorded_only"
        # What a new approval would compare and can be told here; eligible needs the full approval checks.
        if record["budget_cents"] != ledger.budget_cents:
            result["conditions_changed"].append("budget_cents")
        if plan_sha256 and record["plan_sha256"] != plan_sha256:
            result["conditions_changed"].append("plan_sha256")
        if policy_version and record["policy_version"] != policy_version:
            result["conditions_changed"].append("policy_version")
    else:
        result["state"] = "partial"
    return result
