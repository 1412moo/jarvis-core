"""Lead stage v0.1 (task-0183): a read-only Claude team lead in front of the Worker pipeline.

For a /work request that names no work kind, the lead reads the repository and answers with a
small plan: which registered work kind fits (or none), a task title, the steps, a risk level,
whether an Owner decision is needed, and a one-line instruction for the Worker.

The lead never changes anything. It runs the same `claude` CLI the Worker uses, in a temporary
detached worktree of HEAD outside the repository (committed files only, so no jarvis.bat or .env),
with only Read, Grep and Glob, in plan permission mode, under a time limit.
It takes no Worker lock. Its answer is untrusted data: anything outside the fixed fields fails
closed, and nothing here creates a task or starts a run. The bot does that, and a run still
starts only with the Owner's /go.

task-0225: for a /goal, run_goal_plan asks the same lead, in the same way, to break one goal into
sub-tasks (goal_plan.py) and judges each with the deterministic Policy Gate (policy_gate.py). That is
a dry run: it creates no task and starts nothing.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_worker  # noqa: E402
import goal_plan  # noqa: E402
import policy_gate  # noqa: E402

LEAD_TIMEOUT_SECONDS = 300
LEAD_ALLOWED_TOOLS = "Read,Grep,Glob"
LEAD_DISALLOWED_TOOLS = "Edit,Write,NotebookEdit,Bash,WebFetch,WebSearch"
# task-0195: the only built-in tools the lead may see; no MCP server is loaded.
LEAD_TOOLS = "Read,Grep,Glob"
LEAD_RISKS = ("low", "medium", "high")
LEAD_MAX_STEPS = 7
LEAD_MAX_TITLE_CHARS = 100
LEAD_MAX_LINE_CHARS = 300
FIELD_PATTERN = re.compile(r"^(kind|title|risk|owner_decision|worker_request):[ \t]*(.*)$")
STEP_PATTERN = re.compile(r"^-[ \t]+(.+)$")

# One lead at a time in this process; a second request is refused rather than queued.
_LEAD_LOCK = threading.Lock()
# The repository the lead's clean worktree is made from; None means claude_worker.REPO_ROOT.
LEAD_REPO_ROOT: Path | None = None


@dataclass
class LeadPlan:
    kind: str | None
    title: str
    steps: list[str] = field(default_factory=list)
    risk: str = ""
    owner_decision: str | None = None
    worker_request: str = ""


@dataclass
class LeadResult:
    ok: bool
    reason: str = ""
    plan: LeadPlan | None = None
    # task-0242: the numbers the lead call reported (claude_worker.usage_of), {} when no call ran.
    usage: dict = field(default_factory=dict)


def lead_prompt(request: str) -> str:
    kinds = "\n".join(
        f"- {kind.name}: may change only files under {kind.allowed_prefix} (tests: {kind.test_script})"
        for kind in claude_worker.WORK_KINDS
    )
    return (
        "You are the Jarvis-Core team lead. You plan; you never change anything.\n"
        f"Owner request (verbatim): {request}\n\n"
        "Read the repository as needed (Read, Grep, Glob only) and decide how the Worker team should handle "
        "the request. The Worker can only run one of these registered work kinds:\n"
        f"{kinds}\n\n"
        "Rules:\n"
        "- Pick a kind only if the whole request can be done by changing files under that kind's path. "
        "Otherwise answer kind: none and say why in owner_decision.\n"
        "- Never read or open jarvis.bat or any .env file.\n"
        "- Task records under memory/tasks and design documents are history, not current rules.\n"
        "- owner_decision is none unless the Owner must decide something first (cost, external service, "
        "security, deleting data, a path outside the kind, or an unclear request); then give the reason.\n"
        "- worker_request is one line suggesting what the Worker should change. The Owner sees it; the Worker "
        "gets the Owner request itself.\n\n"
        "Answer with exactly this block and nothing else (no backticks):\n"
        "kind: <one of the kind names above, or none>\n"
        "title: <one line, at most 100 characters, no backticks>\n"
        "steps:\n"
        "- <step>\n"
        "- <step>\n"
        "risk: <low|medium|high>\n"
        "owner_decision: <none, or the reason the Owner must decide>\n"
        "worker_request: <one line>\n"
    )


def _clean_line(value: str, max_chars: int, *, allow_backticks: bool = True) -> str | None:
    """One non-empty line within the limit. task-0183 repair 6: backticks are refused only where the text
    goes into a task file (the title); the steps, the suggested instruction and the Owner-decision reason
    are only shown in Discord, so a backtick there no longer fails the plan."""

    value = " ".join(value.split())
    if not value or len(value) > max_chars or (not allow_backticks and "`" in value):
        return None
    return value


def parse_lead_answer(text: str) -> tuple[LeadPlan | None, str]:
    """Return (plan, "") or (None, reason). Any deviation from the block fails closed."""

    lines = [line.rstrip() for line in text.strip().splitlines() if line.strip()]
    fields: dict[str, str] = {}
    steps: list[str] = []
    in_steps = False
    for line in lines:
        if line.strip() == "steps:":
            if in_steps or steps or "steps" in fields:
                return None, "lead_answer_malformed:steps"
            in_steps = True
            fields["steps"] = ""
            continue
        step = STEP_PATTERN.match(line.strip())
        if in_steps and step:
            steps.append(step.group(1))
            continue
        matched = FIELD_PATTERN.match(line.strip())
        if matched is None:
            return None, "lead_answer_malformed:unexpected_line"
        in_steps = False
        name, value = matched.groups()
        if name in fields:
            return None, f"lead_answer_malformed:duplicate:{name}"
        fields[name] = value
    for name in ("kind", "title", "steps", "risk", "owner_decision", "worker_request"):
        if name not in fields:
            return None, f"lead_answer_malformed:missing:{name}"
    kind_name = fields["kind"].strip()
    if kind_name != "none" and claude_worker.work_kind_by_name(kind_name) is None:
        return None, "lead_answer_malformed:kind"
    title = _clean_line(fields["title"], LEAD_MAX_TITLE_CHARS, allow_backticks=False)
    worker_request = _clean_line(fields["worker_request"], LEAD_MAX_LINE_CHARS)
    owner_decision = _clean_line(fields["owner_decision"], LEAD_MAX_LINE_CHARS)
    risk = fields["risk"].strip().lower()
    clean_steps = [_clean_line(step, LEAD_MAX_LINE_CHARS) for step in steps]
    if title is None or worker_request is None or owner_decision is None:
        return None, "lead_answer_malformed:text"
    if risk not in LEAD_RISKS:
        return None, "lead_answer_malformed:risk"
    if kind_name == "none" and owner_decision.lower() == "none":
        # A plan the Worker cannot take must say why, for the Owner.
        return None, "lead_answer_malformed:reason"
    if not clean_steps or len(clean_steps) > LEAD_MAX_STEPS or None in clean_steps:
        return None, "lead_answer_malformed:steps"
    return (
        LeadPlan(
            kind=None if kind_name == "none" else kind_name,
            title=title,
            steps=[step for step in clean_steps if step],
            risk=risk,
            owner_decision=None if owner_decision.lower() == "none" else owner_decision,
            worker_request=worker_request,
        ),
        "",
    )


def _run_claude(prompt: str, repo_root: Path) -> subprocess.CompletedProcess:
    return claude_worker._run(
        [
            *claude_worker._claude_command(),
            "-p",
            "--output-format",
            "json",
            "--permission-mode",
            "plan",
            "--allowedTools",
            LEAD_ALLOWED_TOOLS,
            "--disallowedTools",
            LEAD_DISALLOWED_TOOLS,
            "--tools",
            LEAD_TOOLS,
            "--strict-mcp-config",
        ],
        cwd=repo_root,
        timeout=LEAD_TIMEOUT_SECONDS,
        stdin_text=prompt,
    )


def _lead_worktree(repo_root: Path) -> Path:
    """task-0183 repair 2: a detached worktree of HEAD outside the repository, holding committed files
    only. Untracked files of the main tree (jarvis.bat, any .env) are not in it, so the lead's Read,
    Grep and Glob cannot reach them whatever the model does."""

    path = Path(tempfile.mkdtemp(prefix="jarvis-lead-")) / "tree"
    try:
        claude_worker._ensure_outside_repo(path, repo_root)
        claude_worker._git(["worktree", "add", "--detach", str(path), "HEAD"], repo_root)
    except BaseException:
        # task-0183 repair 3: a failed or half-made worktree is cleaned up like a finished one.
        _remove_lead_worktree(repo_root, path)
        raise
    return path


def _drop_lead_registrations(repo_root: Path, parent: Path) -> None:
    """Remove git's record of a worktree inside `parent` only when that worktree's folder no longer
    exists. Records whose gitdir points elsewhere are never touched. A record whose folder is still on
    disk is kept, so git keeps listing the leftover tree, and the failure is logged (task-0183 repair 4)."""

    completed = claude_worker._run(["git", "rev-parse", "--git-common-dir"], cwd=repo_root,
                                   timeout=claude_worker.GIT_TIMEOUT_SECONDS)
    if completed.returncode != 0:
        return
    common = Path(completed.stdout.strip())
    if not common.is_absolute():
        common = repo_root / common
    records = common / "worktrees"
    if not records.is_dir():
        return
    own = str(parent.resolve()).replace("\\", "/").lower()
    for record in records.iterdir():
        gitdir = record / "gitdir"
        try:
            written = gitdir.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        # Case-folded only to decide ownership; the folder check uses the path exactly as git wrote it.
        if not written.replace("\\", "/").lower().startswith(own + "/"):
            continue
        tree = Path(written).parent
        if tree.exists():
            print(f"[lead] cleanup incomplete: worktree folder {tree} remains; its git record is kept")
            continue
        shutil.rmtree(record, ignore_errors=True)


def _remove_lead_worktree(repo_root: Path, path: Path) -> None:
    """Remove the lead's worktree, git's record of it and its temporary parent, also when the worktree
    was only half made. If the folder cannot be deleted, the failure is logged and git's record is
    kept, so the leftover tree stays listed. Best effort; never raises."""

    try:
        claude_worker._run(["git", "worktree", "remove", "--force", str(path)], cwd=repo_root,
                           timeout=claude_worker.GIT_TIMEOUT_SECONDS)
    except Exception:  # noqa: BLE001 - a leftover temp tree must not fail the lead
        pass
    shutil.rmtree(path.parent, ignore_errors=True)
    if path.parent.exists():
        print(f"[lead] cleanup failed: temporary folder {path.parent} remains")
    try:
        _drop_lead_registrations(repo_root, path.parent)
    except Exception:  # noqa: BLE001 - see above
        pass


def _consult(
    prompt: str,
    repo_root: Path | None,
    runner: Callable[[str, Path], subprocess.CompletedProcess] | None,
    stage: str = "lead",
) -> tuple[subprocess.CompletedProcess | None, str, dict]:
    """Run the lead once on `prompt` in a clean worktree, one lead at a time. Returns (completed, "",
    usage) for a zero exit, else (None, reason, usage). Never raises. task-0225: run_lead's own steps,
    moved here unchanged so run_lead and run_goal_plan share them.

    task-0242: usage is what the call reported under `stage` (a non-zero exit included), a timeout
    entry with an unknown cost when it ran out of time, and {} when no call ran (busy, no worktree,
    the command could not start or raised)."""

    if not _LEAD_LOCK.acquire(blocking=False):
        return None, "lead_busy", {}
    try:
        root = repo_root or LEAD_REPO_ROOT or claude_worker.REPO_ROOT
        try:
            tree = _lead_worktree(root)
        except Exception:  # noqa: BLE001 - no clean tree, no lead
            return None, "lead_failed:worktree", {}
        try:
            completed = (runner or _run_claude)(prompt, tree)
        except subprocess.TimeoutExpired:
            return None, "lead_timeout", claude_worker.timeout_usage(stage)
        except claude_worker.StageFailure as exc:
            return None, f"lead_failed:{exc.reason}", {}
        except Exception as exc:  # noqa: BLE001 - the lead never takes the bot down
            return None, f"lead_failed:{type(exc).__name__}", {}
        finally:
            _remove_lead_worktree(root, tree)
        usage = claude_worker.safe_usage_of(stage, completed.stdout, completed.returncode)
        if completed.returncode != 0:
            return None, "lead_failed:exit", usage
        return completed, "", usage
    finally:
        _LEAD_LOCK.release()


def _answer_text(stdout: str) -> str:
    try:
        return str(json.loads(stdout).get("result", stdout))
    except (json.JSONDecodeError, AttributeError):
        return stdout


def run_lead(
    request: str,
    repo_root: Path | None = None,
    runner: Callable[[str, Path], subprocess.CompletedProcess] | None = None,
) -> LeadResult:
    """Ask the lead once, in a clean worktree. Never raises; every failure is a LeadResult with ok False.

    The answer text never leaves this function except through a parsed plan: a failure carries only
    its reason code (task-0183 repair 2).
    """

    completed, reason, usage = _consult(lead_prompt(request), repo_root, runner, "lead_work")
    if completed is None:
        return LeadResult(False, reason, usage=usage)
    plan, reason = parse_lead_answer(_answer_text(completed.stdout))
    if plan is None:
        return LeadResult(False, reason, usage=usage)
    return LeadResult(True, plan=plan, usage=usage)


@dataclass
class GoalPlanResult:
    ok: bool
    reason: str = ""
    plan: goal_plan.GoalPlan | None = None
    verdict: policy_gate.GoalVerdict | None = None
    digest: str = ""
    usage: dict = field(default_factory=dict)
    # task-0242 self-review: the entry for the usage log, what _consult read (a non-zero exit and a
    # timeout included). `usage` keeps its task-0225 meaning, so the plan file and the reply are unchanged.
    call_usage: dict = field(default_factory=dict)


def run_goal_plan(
    goal: str,
    repo_root: Path | None = None,
    runner: Callable[[str, Path], subprocess.CompletedProcess] | None = None,
) -> GoalPlanResult:
    """task-0225: ask the lead once to break a goal into sub-tasks, then judge each one with the Policy
    Gate. A dry run: nothing is created, assigned or started here or by the caller. Never raises; a
    failure carries only its reason code, never the model's text (as run_lead)."""

    completed, reason, call_usage = _consult(goal_plan.goal_prompt(goal), repo_root, runner, "lead_goal")
    if completed is None:
        return GoalPlanResult(False, reason, call_usage=call_usage)
    usage: dict = {}
    try:
        # task-0225 repair 1: usage_of reads the same stdout, so it sits inside the guard too.
        usage = claude_worker.usage_of("lead_goal", completed.stdout, completed.returncode)
        plan, reason = goal_plan.parse_goal_answer(_answer_text(completed.stdout))
    except Exception:  # noqa: BLE001 - e.g. RecursionError on a deeply nested answer; fail closed
        plan, reason = None, "goal_answer_malformed:unreadable"
    if plan is None:
        return GoalPlanResult(False, reason, usage=usage, call_usage=call_usage)
    return GoalPlanResult(True, plan=plan, verdict=policy_gate.judge_plan(plan, goal),
                          digest=goal_plan.plan_digest(plan), usage=usage, call_usage=call_usage)


def task_title_for(plan: LeadPlan) -> str | None:
    """The TODO task title for a plan with a registered kind: the kind's first marker, then the lead's
    title, so /go settles the same kind from it. None when the plan has no kind, or when the title
    would settle another kind."""

    if plan.kind is None:
        return None
    kind = claude_worker.work_kind_by_name(plan.kind)
    if kind is None:
        return None
    title = f"{kind.markers[0]}: {plan.title}"
    if claude_worker.select_work_kind(title) is not kind:
        return None
    return title[:120].rstrip()
