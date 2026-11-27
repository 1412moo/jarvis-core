"""Smoke tests for Jarvis Console v0.1."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
import hashlib
from http.client import HTTPConnection
from io import StringIO
import inspect
import json
from http import HTTPStatus
from pathlib import Path
import os
import socket
import subprocess
import shutil
from tempfile import TemporaryDirectory
import threading
from typing import Any

import run_web_app
import render_owner_decision
from owner_decision import (
    AUTHORITY_BOUNDARY,
    CONTRACT_TYPE,
    MAX_JSON_BYTES,
    PROJECT_ID,
    RESPONSE_TEMPLATE,
    STATUSES_WITH_SELECTION,
    VERSION as OWNER_DECISION_VERSION,
    OwnerDecisionError,
    normalize_owner_decision,
    owner_decision_to_dict,
    parse_owner_decision_json,
    render_owner_decision_markdown,
    serialize_owner_decision,
)
from owner_decision_data import (
    OWNER_DECISION_LOCKS,
    OwnerDecisionDataError,
    build_owner_decision_from_snapshot,
)
from project_control_registry import (
    MAX_PROJECTS,
    REGISTRY_TYPE,
    REGISTRY_VERSION,
    ProjectRegistryError,
    evaluate_project_registry,
    normalize_project_registry,
)
from recent_milestone_evidence import (
    CONTRACT_TYPE as RECENT_MILESTONE_CONTRACT_TYPE,
    MAX_COMMITS as RECENT_MILESTONE_MAX_COMMITS,
    MAX_FILES_PER_COMMIT,
    MAX_RAW_LOG_BYTES,
    RECORD_SEPARATOR,
    FIELD_SEPARATOR,
    VERSION as RECENT_MILESTONE_VERSION,
    RecentMilestoneEvidenceError,
    parse_recent_milestone_log,
    recent_milestone_evidence_to_dict,
    serialize_recent_milestone_evidence,
)
from hermes_manager_pilot.director_reporting import (
    AUTHORITY_BOUNDARY as DIRECTOR_AUTHORITY_BOUNDARY,
    CONTRACT_TYPE as DIRECTOR_CONTRACT_TYPE,
    VERSION as DIRECTOR_VERSION,
    normalize_director_report,
)
from hermes_manager_pilot.manager_reporting import (
    MANAGER_CONTRACT_TYPE,
    VERSION as MANAGER_REPORTING_VERSION,
    normalize_manager_report,
)

# task-0101: importing run_web_app puts orchestrator/discord-intake on sys.path,
# so the writer's own transition constant can be compared against the copy this
# file spells out.
from task_file_writer import (
    TASK_CLOSE_TRANSITIONS,
    TASK_HOLD_FROM_STATUSES,
    TASK_HOLD_TRANSITIONS,
    TASK_STATUS_TRANSITIONS,
    close_task_file,
    hold_task_file,
    resume_task_file,
)


def _test_tasks_reports_registry_copy() -> None:
    baseline_commit = "064f82bf4806198a4e904e58b85c3c87a2ca8123"
    registry_path = Path(run_web_app.REGISTRY_PATH)
    relative_registry_path = registry_path.relative_to(
        run_web_app.REPO_ROOT
    ).as_posix()
    baseline_result = subprocess.run(
        ("git", "show", f"{baseline_commit}:{relative_registry_path}"),
        cwd=run_web_app.REPO_ROOT,
        check=False,
        capture_output=True,
    )
    assert baseline_result.returncode == 0, baseline_result.stderr.decode(
        "utf-8",
        errors="replace",
    )
    baseline_raw = baseline_result.stdout
    # task-0074 removed the memory_skills object from the registry. Cut the same
    # object out of the baseline bytes so the byte-level comparison below keeps
    # its full strength for every skill that still exists, instead of being
    # weakened or dropped.
    baseline_lines = baseline_raw.decode("utf-8").split("\n")
    _start = next(
        index
        for index, line in enumerate(baseline_lines)
        if '"skill_id": "memory_skills"' in line
    ) - 1
    _depth = 0
    for _end in range(_start, len(baseline_lines)):
        _depth += baseline_lines[_end].count("{") - baseline_lines[_end].count("}")
        if _depth == 0:
            break
    baseline_raw = ("\n".join(
        baseline_lines[:_start] + baseline_lines[_end + 1:]
    )).encode("utf-8")
    current_raw = registry_path.read_bytes()
    # task-0153: git stores the registry with LF. When the working tree holds CRLF over
    # an LF index and core.autocrlf is true or input, git stores this file back as LF, so
    # that CRLF is the checkout conversion: undo exactly it before the byte-level checks,
    # and any other CR still fails them. With core.autocrlf false (or unset) a CRLF
    # working tree is a real change and keeps the raw comparison. .gitattributes is not
    # consulted. Any git failure or unexpected value fails closed.
    eol_result = subprocess.run(
        ("git", "ls-files", "--eol", "--", relative_registry_path),
        cwd=run_web_app.REPO_ROOT,
        check=False,
        capture_output=True,
    )
    assert eol_result.returncode == 0, eol_result.stderr.decode(
        "utf-8",
        errors="replace",
    )
    eol_fields = eol_result.stdout.decode("utf-8").split()
    assert len(eol_fields) >= 2, eol_result.stdout
    if eol_fields[0] == "i/lf" and eol_fields[1] == "w/crlf":
        autocrlf_result = subprocess.run(
            ("git", "config", "--get", "core.autocrlf"),
            cwd=run_web_app.REPO_ROOT,
            check=False,
            capture_output=True,
        )
        # Exit 1 with no output is git's "not set", whose default is false.
        assert autocrlf_result.returncode == 0 or (
            autocrlf_result.returncode == 1 and not autocrlf_result.stdout.strip()
        ), autocrlf_result.stderr.decode("utf-8", errors="replace")
        autocrlf = autocrlf_result.stdout.decode("utf-8").strip().lower() or "false"
        assert autocrlf in ("true", "input", "false"), autocrlf
        if autocrlf in ("true", "input"):
            current_raw = current_raw.replace(b"\r\n", b"\n")
            assert b"\r" not in current_raw
    baseline_registry = json.loads(baseline_raw.decode("utf-8"))
    current_registry = json.loads(current_raw.decode("utf-8"))
    # task-0074 removed memory_skills from the registry. Drop it from the
    # baseline too, so this stays a copy-drift guard over the skills that still
    # exist instead of failing on every positional path after the removal.
    baseline_registry["skills"] = [
        skill
        for skill in baseline_registry["skills"]
        if skill["skill_id"] != "memory_skills"
    ]

    baseline_index = next(
        index
        for index, skill in enumerate(baseline_registry["skills"])
        if skill["skill_id"] == "tasks_reports"
    )
    current_index = next(
        index
        for index, skill in enumerate(current_registry["skills"])
        if skill["skill_id"] == "tasks_reports"
    )
    assert current_index == baseline_index
    baseline_research_index = next(
        index
        for index, skill in enumerate(baseline_registry["skills"])
        if skill["skill_id"] == "research_council"
    )
    current_research_index = next(
        index
        for index, skill in enumerate(current_registry["skills"])
        if skill["skill_id"] == "research_council"
    )
    assert current_research_index == baseline_research_index

    replacements = (
        (
            "Review the refined input.",
            (
                "Review the evidence gaps, risks, and minimum experiments "
                "in the launcher output."
            ),
            (
                "skills",
                current_research_index,
                "action_guide",
                4,
            ),
        ),
        (
            "Run the report.",
            (
                "Bring any follow-up work into Jarvis yourself; the console "
                "creates no Task from this report."
            ),
            (
                "skills",
                current_research_index,
                "action_guide",
                5,
            ),
        ),
        (
            "Jarvis Console does not run Research Council automatically.",
            (
                "Jarvis Console does not run Research Council and creates no "
                "Task from its report."
            ),
            (
                "skills",
                current_research_index,
                "safety_notes",
                1,
            ),
        ),
        (
            "Treat this as a future surface; v0.1 does not mutate tasks or reports.",
            (
                "Review bounded local Task details; all Task writes require "
                "Preview and explicit Confirm."
            ),
            ("skills", current_index, "primary_next_action_description"),
        ),
        (
            "Do not mutate tasks in v0.1.",
            (
                "Only after Preview and explicit Confirm may Start / Complete "
                "change status and updated_at for TODO → DOING or DOING → DONE."
            ),
            ("skills", current_index, "action_guide", 1),
        ),
        (
            "Use this as a future placeholder.",
            (
                "Record Completion Evidence may append one evidence value and "
                "update only updated_at for an eligible DOING Task after "
                "Preview and explicit Confirm; it does not validate evidence, "
                "change status, complete, or execute the Task."
            ),
            ("skills", current_index, "action_guide", 2),
        ),
        (
            "v0.1 does not mutate tasks or write reports from this console.",
            (
                "No general Task content editing, Task work execution, AI "
                "judgment, automatic execution, or generic status editing."
            ),
            ("skills", current_index, "safety_notes", 0),
        ),
        (
            "No task mutation.",
            "No Task work execution or report persistence from this console.",
            ("skills", current_index, "non_goals", 0),
        ),
        (
            "Use later when Jarvis Console has a local task and report queue.",
            (
                "Use when reviewing discovered local Task status, reports, "
                "and checkpoints."
            ),
            ("skills", current_index, "when_to_use"),
        ),
        (
            "Use this as a placeholder for future task and report visibility.",
            (
                "Review the Actionable Task View; every Task write needs "
                "Preview and explicit Confirm."
            ),
            ("skills", current_index, "safe_next_action"),
        ),
        (
            "Review placeholder",
            "Review local Tasks",
            ("skills", current_index, "primary_next_action_label"),
        ),
        (
            "Review planned task/report concepts.",
            (
                "Review discovered local Task status, reports, and "
                "checkpoints."
            ),
            ("skills", current_index, "action_guide", 0),
        ),
        (
            "planned",
            "available",
            ("skills", current_index, "status"),
            (
                '"display_name": "Tasks / Reports",\n      "status": "planned",',
                '"display_name": "Tasks / Reports",\n      "status": "available",',
            ),
        ),
        (
            "Future approval and report queue for Jarvis Console.",
            (
                "Local Task lifecycle status, reports, and checkpoints for "
                "Jarvis Console."
            ),
            ("skills", current_index, "short_description"),
        ),
        (
            "Show task status, approval-needed items, reports, and checkpoints.",
            (
                "Show task status, reports, checkpoints, and items needing "
                "attention."
            ),
            ("skills", current_index, "purpose"),
        ),
    )

    def string_values(
        value: Any,
        path: tuple[Any, ...] = (),
    ) -> dict[tuple[Any, ...], str]:
        if isinstance(value, str):
            return {path: value}
        collected: dict[tuple[Any, ...], str] = {}
        if isinstance(value, list):
            for index, item in enumerate(value):
                collected.update(string_values(item, (*path, index)))
        elif isinstance(value, dict):
            for key, item in value.items():
                collected.update(string_values(item, (*path, key)))
        return collected

    baseline_strings = string_values(baseline_registry)
    current_strings = string_values(current_registry)
    assert baseline_strings.keys() == current_strings.keys()
    approved_paths = {entry[2] for entry in replacements}

    def raw_anchor(entry: tuple[Any, ...]) -> tuple[str, str]:
        # A short value such as "planned" also occurs on other skills, so an
        # entry may supply a longer unique slice for the byte-level checks.
        return entry[3] if len(entry) > 3 else (entry[0], entry[1])

    for path, baseline_value in baseline_strings.items():
        if path not in approved_paths:
            assert current_strings[path].encode("utf-8") == baseline_value.encode(
                "utf-8"
            )
    for entry in replacements:
        obsolete, replacement, path = entry[0], entry[1], entry[2]
        assert baseline_strings[path] == obsolete
        assert current_strings[path] == replacement
        raw_obsolete, raw_replacement = raw_anchor(entry)
        assert raw_obsolete.encode("utf-8") not in current_raw
        assert current_raw.count(raw_replacement.encode("utf-8")) == 1

    restored_raw = current_raw
    for entry in replacements:
        raw_obsolete, raw_replacement = raw_anchor(entry)
        restored_raw = restored_raw.replace(
            raw_replacement.encode("utf-8"),
            raw_obsolete.encode("utf-8"),
        )
    assert restored_raw == baseline_raw

    tasks_reports = current_registry["skills"][current_index]
    assert tasks_reports["status"] == "available"
    assert "all Task writes require" in tasks_reports[
        "primary_next_action_description"
    ]
    transition_copy = tasks_reports["action_guide"][1]
    assert "Preview and explicit Confirm" in transition_copy
    assert "TODO → DOING" in transition_copy
    assert "DOING → DONE" in transition_copy
    assert "status and updated_at" in transition_copy
    evidence_copy = tasks_reports["action_guide"][2]
    for exact_evidence_boundary in (
        "Record Completion Evidence",
        "append one evidence value",
        "update only updated_at",
        "eligible DOING Task",
        "Preview and explicit Confirm",
        "does not validate evidence",
        "change status",
        "complete",
        "execute the Task",
    ):
        assert exact_evidence_boundary in evidence_copy
    prohibition_copy = tasks_reports["safety_notes"][0]
    for exact_prohibition in (
        "No general Task content editing",
        "Task work execution",
        "AI judgment",
        "automatic execution",
        "generic status editing",
    ):
        assert exact_prohibition in prohibition_copy
    assert tasks_reports["non_goals"] == [
        "No Task work execution or report persistence from this console.",
        "No report persistence from this console.",
    ]


def _test_create_local_task_vertical_slice() -> None:
    class FakeClock:
        def __init__(self) -> None:
            self.value = 1000.0

        def __call__(self) -> float:
            return self.value

        def advance(self, seconds: float) -> None:
            self.value += seconds

    class TokenFactory:
        def __init__(self) -> None:
            self.counter = 0

        def __call__(self) -> str:
            self.counter += 1
            return f"create-local-task-token-{self.counter:08d}"

    class FailingTextFile:
        def __init__(self, path: Path, stage: str) -> None:
            self._file = path.open("x", encoding="utf-8", newline="\n")
            self._stage = stage

        def write(self, content: str) -> int:
            if self._stage == "write":
                raise OSError("injected write failure")
            return self._file.write(content)

        def flush(self) -> None:
            if self._stage == "flush":
                raise OSError("injected flush failure")
            self._file.flush()

        def fileno(self) -> int:
            return self._file.fileno()

        def close(self) -> None:
            self._file.close()
            if self._stage == "close":
                raise OSError("injected close failure")

    html = Path(run_web_app.WEB_ROOT, "index.html").read_text(encoding="utf-8")
    assert (
        "Safety mode: Task discovery and basic details are read-only. Create "
        "Local Task creates one local TODO from Voice Inbox; Start / Complete "
        "changes only status and "
        "updated_at; Record Completion Evidence appends one evidence value and "
        "updates only updated_at for an eligible DOING Task. Every Task "
        "preview remains write-free. Every write requires Preview and "
        "explicit Confirm. Evidence is not validated, status stays DOING, and "
        "no flow executes or automatically completes Task work. Jarvis does not "
        "create approvals or reports, run skills, commit, push, or make external "
        "calls."
        in html
    )
    assert run_web_app.handle_post_api(
        run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT,
        {"transcript": "must use guarded handler"},
    )[0] == HTTPStatus.NOT_FOUND
    assert run_web_app.handle_post_api(
        run_web_app.CREATE_LOCAL_TASK_CONFIRM_ENDPOINT,
        {"token": "must-use-guarded-handler", "confirmation": "CREATE LOCAL TASK"},
    )[0] == HTTPStatus.NOT_FOUND

    with TemporaryDirectory(prefix="jarvis-create-local-task-") as temp_dir:
        tasks_dir = Path(temp_dir) / "memory" / "tasks"
        tasks_dir.mkdir(parents=True)
        clock = FakeClock()
        registry = run_web_app.CreateLocalTaskRegistry(
            clock=clock,
            token_factory=TokenFactory(),
            ttl_seconds=60,
            capacity=8,
        )

        preview_status, preview = run_web_app.preview_create_local_task(
            {"transcript": "오늘 장보기 목록 정리해줘\n우유와 계란을 확인해줘"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert preview_status == HTTPStatus.OK
        assert preview["product_name"] == "Create Local Task"
        assert preview["preview"] == {
            "title": "오늘 장보기 목록 정리해줘 우유와 계란을 확인해줘",
            "summary": "오늘 장보기 목록 정리해줘 우유와 계란을 확인해줘",
            "status": "TODO",
            "local_destination": "memory/tasks/task-0001-list-cleanup.md",
        }
        assert preview["raw_transcript_saved"] is False
        assert not list(tasks_dir.iterdir())

        token = preview["token"]
        wrong_literal_status, wrong_literal = run_web_app.confirm_create_local_task(
            {"token": token, "confirmation": "confirm"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert wrong_literal_status == HTTPStatus.BAD_REQUEST
        assert wrong_literal["error"] == "exact_confirmation_required"
        assert not list(tasks_dir.iterdir())

        clock.advance(59)
        confirm_status, confirmed = run_web_app.confirm_create_local_task(
            {
                "token": token,
                "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert confirm_status == HTTPStatus.OK
        assert confirmed["result_type"] == "created"
        receipt = confirmed["receipt"]
        assert set(receipt) == {
            "task_id",
            "title",
            "status",
            "storage_location",
            "created_at",
            "next_recommended_action",
        }
        assert receipt["task_id"] == "task-0001-list-cleanup"
        assert receipt["title"] == preview["preview"]["title"]
        assert receipt["status"] == "TODO"
        assert receipt["storage_location"] == "memory/tasks/task-0001-list-cleanup.md"
        assert receipt["created_at"]
        assert receipt["next_recommended_action"]
        task_path = tasks_dir / "task-0001-list-cleanup.md"
        assert task_path.is_file()
        task_text = task_path.read_text(encoding="utf-8")
        assert f"- title: `{receipt['title']}`" in task_text
        assert "- status: `TODO`" in task_text
        assert "\n우유와" not in task_text

        # Keep an idempotent receipt available for a bounded window after a
        # late confirmation, even once the original preview TTL has elapsed.
        clock.advance(2)
        duplicate_status, duplicate = run_web_app.confirm_create_local_task(
            {
                "token": token,
                "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert duplicate_status == HTTPStatus.OK
        assert duplicate["result_type"] == "already_created"
        assert duplicate["receipt"] == receipt
        assert len(list(tasks_dir.glob("task-*.md"))) == 1

        collision_status, collision_preview = run_web_app.preview_create_local_task(
            {"transcript": "내일 일정 정리"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert collision_status == HTTPStatus.OK
        assert collision_preview["preview"]["local_destination"] == (
            "memory/tasks/task-0002-cleanup.md"
        )
        collision_confirm_status, collision_confirmed = (
            run_web_app.confirm_create_local_task(
                {
                    "token": collision_preview["token"],
                    "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
                },
                registry=registry,
                tasks_dir=tasks_dir,
            )
        )
        assert collision_confirm_status == HTTPStatus.OK
        assert collision_confirmed["receipt"]["task_id"] == "task-0002-cleanup"

        expired_status, expired_preview = run_web_app.preview_create_local_task(
            {"transcript": "만료 확인 작업"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert expired_status == HTTPStatus.OK
        clock.advance(61)
        expired_confirm_status, expired_confirm = run_web_app.confirm_create_local_task(
            {
                "token": expired_preview["token"],
                "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert expired_confirm_status == HTTPStatus.NOT_FOUND
        assert expired_confirm["error"] == "invalid_or_expired_create_local_task_token"

        unknown_status, unknown = run_web_app.confirm_create_local_task(
            {
                "token": "unknown-create-local-task-token",
                "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert unknown_status == HTTPStatus.NOT_FOUND
        assert unknown["error"] == "invalid_or_expired_create_local_task_token"

        malformed_status, malformed = run_web_app.confirm_create_local_task(
            {
                "token": "short/token",
                "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert malformed_status == HTTPStatus.NOT_FOUND
        assert malformed["error"] == "invalid_or_expired_create_local_task_token"

        unsafe_status, unsafe = run_web_app.preview_create_local_task(
            {"transcript": "제목에 ` 구분자 넣기"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert unsafe_status == HTTPStatus.CONFLICT
        assert unsafe["error"] == "unsafe_markdown_delimiter:title"
        extra_status, extra = run_web_app.preview_create_local_task(
            {"transcript": "정상", "status": "DONE"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert extra_status == HTTPStatus.BAD_REQUEST
        assert extra["error"] == "create_local_task_preview_accepts_transcript_only"
        mutable_confirm_status, mutable_confirm = run_web_app.confirm_create_local_task(
            {
                "token": token,
                "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
                "title": "tampered",
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert mutable_confirm_status == HTTPStatus.BAD_REQUEST
        assert (
            mutable_confirm["error"]
            == "create_local_task_confirm_accepts_token_and_confirmation_only"
        )

        writer_draft = {
            "title": "safe-title",
            "status": "TODO",
            "repo": "jarvis-core",
            "summary": "unsafe\nsummary",
            "source_command": "Voice Inbox",
        }
        writer_result = run_web_app.preview_task_file_write(
            writer_draft,
            tasks_dir=tasks_dir,
        )
        assert writer_result.result_type == "hold"
        assert writer_result.reason == "unsafe_metadata_newline:summary"

        safe_writer_draft = {
            "title": "failure atomic task",
            "status": "TODO",
            "repo": "jarvis-core",
            "summary": "No partial final task may survive an I/O failure.",
            "source_command": "Voice Inbox",
        }
        for failure_stage in ("write", "flush", "close", "publish"):
            failure_dir = tasks_dir / f"failure-{failure_stage}"
            failure_dir.mkdir()

            def injected_open(
                path: Path,
                stage: str = failure_stage,
            ) -> FailingTextFile:
                return FailingTextFile(path, stage)

            def injected_publish(_temp_path: Path, _target_path: Path) -> None:
                raise OSError("injected publish failure")

            failure_kwargs: dict[str, Any] = {
                "_temp_token_factory": lambda: "f" * 16,
            }
            if failure_stage == "publish":
                failure_kwargs["_publish_temp_file"] = injected_publish
            else:
                failure_kwargs["_open_temp_file"] = injected_open
            failed_write = run_web_app.write_task_file(
                safe_writer_draft,
                tasks_dir=failure_dir,
                **failure_kwargs,
            )
            assert failed_write.result_type == "error"
            assert not list(failure_dir.glob("task-*.md"))
            assert not list(failure_dir.iterdir())

            recovery = run_web_app.write_task_file(
                safe_writer_draft,
                tasks_dir=failure_dir,
            )
            assert recovery.result_type == "created"
            assert recovery.task_id == "task-0001-failure-atomic-task"
            assert len(list(failure_dir.glob("task-*.md"))) == 1

    with TemporaryDirectory(prefix="jarvis-create-local-task-limit-") as limit_dir:
        tasks_dir = Path(limit_dir)
        (tasks_dir / "task-9999-limit.md").write_text("fixture\n", encoding="utf-8")
        limit_result = run_web_app.preview_task_file_write(
            {
                "title": "next-task",
                "status": "TODO",
                "repo": "jarvis-core",
                "summary": "Must fail beyond the four-digit task ID boundary.",
                "source_command": "Voice Inbox",
            },
            tasks_dir=tasks_dir,
        )
        assert limit_result.result_type == "error"
        assert limit_result.reason == "task_number_limit_reached"

    valid_headers = [
        ("Host", "127.0.0.1:43210"),
        ("Origin", "http://127.0.0.1:43210"),
        ("Content-Type", "application/json"),
        ("Content-Length", "2"),
    ]
    metadata_status, metadata = run_web_app.validate_create_local_task_http_request(
        path=run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT,
        query="",
        header_pairs=valid_headers,
        bound_port=43210,
    )
    assert metadata_status == HTTPStatus.OK
    assert metadata["body_length"] == 2
    duplicate_header_status, _ = run_web_app.validate_create_local_task_http_request(
        path=run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT,
        query="",
        header_pairs=[*valid_headers, ("Host", "127.0.0.1:43210")],
        bound_port=43210,
    )
    assert duplicate_header_status == HTTPStatus.BAD_REQUEST
    transfer_status, _ = run_web_app.validate_create_local_task_http_request(
        path=run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT,
        query="",
        header_pairs=[*valid_headers, ("Transfer-Encoding", "chunked")],
        bound_port=43210,
    )
    assert transfer_status == HTTPStatus.BAD_REQUEST
    query_status, _ = run_web_app.validate_create_local_task_http_request(
        path=run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT,
        query="unexpected=1",
        header_pairs=valid_headers,
        bound_port=43210,
    )
    assert query_status == HTTPStatus.NOT_FOUND
    assert run_web_app.parse_create_local_task_json_body(
        b'{"transcript":"one","transcript":"two"}'
    )[0] == HTTPStatus.BAD_REQUEST

    with TemporaryDirectory(prefix="jarvis-create-local-task-http-") as http_dir:
        tasks_dir = Path(http_dir) / "tasks"
        tasks_dir.mkdir()
        registry = run_web_app.CreateLocalTaskRegistry(
            token_factory=TokenFactory(),
            ttl_seconds=60,
            capacity=8,
        )
        server = run_web_app.ThreadingHTTPServer(
            (run_web_app.DEFAULT_HOST, 0),
            run_web_app.JarvisConsoleHandler,
        )
        server.create_local_task_registry = registry
        server.create_local_tasks_dir = tasks_dir
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        port = int(server.server_address[1])

        def post_json(path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            connection = HTTPConnection(run_web_app.DEFAULT_HOST, port, timeout=5)
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            connection.request(
                "POST",
                path,
                body=body,
                headers={
                    "Origin": f"http://{run_web_app.DEFAULT_HOST}:{port}",
                    "Content-Type": "application/json",
                },
            )
            response = connection.getresponse()
            response_payload = json.loads(response.read().decode("utf-8"))
            status = response.status
            connection.close()
            return status, response_payload

        try:
            truncated_body = b'{"transcript":"truncated request"}'
            declared_length = len(truncated_body) + 7
            raw_request = (
                f"POST {run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT} HTTP/1.1\r\n"
                f"Host: {run_web_app.DEFAULT_HOST}:{port}\r\n"
                f"Origin: http://{run_web_app.DEFAULT_HOST}:{port}\r\n"
                "Content-Type: application/json\r\n"
                f"Content-Length: {declared_length}\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("ascii") + truncated_body
            with socket.create_connection(
                (run_web_app.DEFAULT_HOST, port),
                timeout=5,
            ) as truncated_socket:
                truncated_socket.sendall(raw_request)
                truncated_socket.shutdown(socket.SHUT_WR)
                response_chunks: list[bytes] = []
                while True:
                    chunk = truncated_socket.recv(4096)
                    if not chunk:
                        break
                    response_chunks.append(chunk)
            truncated_response = b"".join(response_chunks)
            assert b" 400 " in truncated_response.split(b"\r\n", 1)[0]
            assert b"create_local_task_body_length_mismatch" in truncated_response
            assert not list(tasks_dir.iterdir())

            route_preview_status, route_preview = post_json(
                run_web_app.CREATE_LOCAL_TASK_PREVIEW_ENDPOINT,
                {"transcript": "HTTP 경로 작업 생성"},
            )
            assert route_preview_status == HTTPStatus.OK
            route_confirm_status, route_confirm = post_json(
                run_web_app.CREATE_LOCAL_TASK_CONFIRM_ENDPOINT,
                {
                    "token": route_preview["token"],
                    "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
                },
            )
            assert route_confirm_status == HTTPStatus.OK
            assert route_confirm["receipt"]["status"] == "TODO"
            route_duplicate_status, route_duplicate = post_json(
                run_web_app.CREATE_LOCAL_TASK_CONFIRM_ENDPOINT,
                {
                    "token": route_preview["token"],
                    "confirmation": run_web_app.CREATE_LOCAL_TASK_CONFIRMATION_LITERAL,
                },
            )
            assert route_duplicate_status == HTTPStatus.OK
            assert route_duplicate["result_type"] == "already_created"
            assert len(list(tasks_dir.glob("task-*.md"))) == 1
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=5)
        assert not server_thread.is_alive()


def _test_project_control_snapshot() -> None:
    with TemporaryDirectory(prefix="jarvis-project-control-") as temp_dir:
        root = Path(temp_dir)
        docs = root / "docs"
        docs.mkdir()
        plan = docs / "master-plan.md"
        baseline = """# Fixture Master Plan

## 2. 현재 기준점

- Last verified: 2026-07-22
- Verified implementation HEAD: `0123456789abcdef`
- Branch: `main`
- Known protected untracked file: `jarvis.bat`
- Current goal: Develop Jarvis-Core as a local-first human-approved assistant
- Manager reporting milestone ID: `manager-reporting-v0.1`
- Manager reporting status: `in_progress`
- Manager reporting next package ID: `manager-reporting-v0.1c`
- Current workstream: Prompt Queue / Project Control Panel
- Current milestone: Read-only owner project card
- Recommended next step: Verify the local vertical slice
- Next user-visible milestone: One trusted project card in Jarvis Console
- Current reason: Make internal progress understandable without reading every document
- Owner outcome: See current status and the next decision in one place
- Recent completed: Project Control v0.1D design
- Approval state: none
- Approval note: No approval is needed for the bounded read-only slice
- Owner decision status: selection_required
- Owner decision recommendation: hermes-manager

### Manager Reporting Workflow v0.1 package evidence

| Work package | Result type | Summary | Commit |
| --- | --- | --- | --- |
| manager-reporting-v0.1a | implementation | Reporting contracts completed | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |

## 3. Later

## 5. 작업 축별 상태

| 작업 축 | 현재 상태 | 사용자에게 보이는 기능 | 다음 안전 단계 |
| --- | --- | --- | --- |
| Hermes Manager | copy-only handoff verified | prompt drafting | repeated local use |
| Memory / Skills | keep locked | write-free preview | remain locked |
| Jarvis Console | v0.1D design complete | owner project card | implement read-only slice |
| Research Council | local report app | idea and risk review | usage feedback |
| Daily AI Radar | curated local scout | local radar report | keep manual sources |
| Task / Discord / Dashboard | workflow foundation | task dashboard | bounded maintenance |
"""
        plan.write_text(baseline, encoding="utf-8")
        first = run_web_app.read_master_plan_snapshot(plan, root)
        second = run_web_app.read_master_plan_snapshot(plan, root)
        assert first == second
        assert first == {
            "last_verified": "2026-07-22",
            "verified_implementation_head": "0123456789abcdef",
            "branch": "main",
            "known_protected_untracked_file": "jarvis.bat",
            "current_goal": "Develop Jarvis-Core as a local-first human-approved assistant",
            "manager_reporting_milestone_id": "manager-reporting-v0.1",
            "manager_reporting_status": "in_progress",
            "manager_reporting_next_package_id": "manager-reporting-v0.1c",
            "current_workstream": "Prompt Queue / Project Control Panel",
            "current_milestone": "Read-only owner project card",
            "recommended_next_step": "Verify the local vertical slice",
            "next_user_visible_milestone": "One trusted project card in Jarvis Console",
            "current_reason": "Make internal progress understandable without reading every document",
            "owner_outcome": "See current status and the next decision in one place",
            "recent_completed": "Project Control v0.1D design",
            "approval_state": "none",
            "approval_note": "No approval is needed for the bounded read-only slice",
            "owner_decision_status": "selection_required",
            "owner_decision_recommended_workstream_id": "hermes-manager",
            # task-0127: this plan declares no selection, so both optional
            # fields parse as absent rather than as empty text.
            "owner_decision_selected_workstream_id": None,
            "owner_decision_desired_outcome": None,
            "manager_reporting_work_packages": [
                {
                    "work_package_id": "manager-reporting-v0.1a",
                    "result_type": "implementation",
                    "summary": "Reporting contracts completed",
                    "commit_hash": "a" * 40,
                }
            ],
            "workstreams": [
                {
                    "workstream_id": "hermes-manager",
                    "display_name": "Hermes Manager",
                    "status_summary": "copy-only handoff verified",
                    "user_visible_capability": "prompt drafting",
                    "next_safe_step": "repeated local use",
                    "read_only": True,
                },
                {
                    "workstream_id": "memory-skills",
                    "display_name": "Memory / Skills",
                    "status_summary": "keep locked",
                    "user_visible_capability": "write-free preview",
                    "next_safe_step": "remain locked",
                    "read_only": True,
                },
                {
                    "workstream_id": "jarvis-console",
                    "display_name": "Jarvis Console",
                    "status_summary": "v0.1D design complete",
                    "user_visible_capability": "owner project card",
                    "next_safe_step": "implement read-only slice",
                    "read_only": True,
                },
                {
                    "workstream_id": "research-council",
                    "display_name": "Research Council",
                    "status_summary": "local report app",
                    "user_visible_capability": "idea and risk review",
                    "next_safe_step": "usage feedback",
                    "read_only": True,
                },
                {
                    "workstream_id": "daily-ai-radar",
                    "display_name": "Daily AI Radar",
                    "status_summary": "curated local scout",
                    "user_visible_capability": "local radar report",
                    "next_safe_step": "keep manual sources",
                    "read_only": True,
                },
                {
                    "workstream_id": "task-discord-dashboard",
                    "display_name": "Task / Discord / Dashboard",
                    "status_summary": "workflow foundation",
                    "user_visible_capability": "task dashboard",
                    "next_safe_step": "bounded maintenance",
                    "read_only": True,
                },
            ],
            "source": "docs/master-plan.md",
        }

        owner_decision = build_owner_decision_from_snapshot(first)
        assert owner_decision.contract_type == CONTRACT_TYPE
        assert owner_decision.version == OWNER_DECISION_VERSION
        assert owner_decision.status == "selection_required"
        assert owner_decision.recommended_workstream_id == "hermes-manager"
        assert owner_decision.selected_workstream_id is None
        assert len(owner_decision.candidates) == 6
        assert owner_decision.candidates[1].locked_capabilities == tuple(
            sorted(
                OWNER_DECISION_LOCKS["memory-skills"],
                key=lambda item: (item.casefold(), item),
            )
        )
        assert "owner project card" in owner_decision.candidates[2].current_capability
        first_serialized = serialize_owner_decision(owner_decision)
        assert first_serialized == serialize_owner_decision(
            build_owner_decision_from_snapshot(first)
        )

        def assert_decision_data_rejected(payload: object, message: str) -> None:
            try:
                build_owner_decision_from_snapshot(payload)  # type: ignore[arg-type]
            except OwnerDecisionDataError as exc:
                assert message in str(exc), str(exc)
            else:
                raise AssertionError(f"owner decision data should fail closed: {message}")

        assert_decision_data_rejected([], "must be an object")
        missing_workstreams = dict(first)
        missing_workstreams.pop("workstreams")
        assert_decision_data_rejected(missing_workstreams, "workstreams must be a list")
        incomplete_workstreams = dict(first)
        incomplete_workstreams["workstreams"] = first["workstreams"][:-1]
        assert_decision_data_rejected(incomplete_workstreams, "exact allowed workstreams")
        duplicate_workstreams = json.loads(json.dumps(first))
        duplicate_workstreams["workstreams"][1]["workstream_id"] = "hermes-manager"
        assert_decision_data_rejected(duplicate_workstreams, "duplicate workstream IDs")
        mismatched_display = json.loads(json.dumps(first))
        mismatched_display["workstreams"][0]["display_name"] = "Hermes"
        assert_decision_data_rejected(mismatched_display, "display name does not match")
        # task-0127: a selected status still needs both values. Before this
        # task the adapter hardcoded them to None, so this case was the only
        # reachable one; now the accepted case below is reachable too.
        selected_without_selection_data = dict(first)
        selected_without_selection_data["owner_decision_status"] = "selected_for_proposal"
        assert_decision_data_rejected(selected_without_selection_data, "selected status requires")
        half_filled = dict(first)
        half_filled["owner_decision_status"] = "selected_for_proposal"
        half_filled["owner_decision_selected_workstream_id"] = "jarvis-console"
        assert_decision_data_rejected(half_filled, "selected status requires")
        outcome_only = dict(first)
        outcome_only["owner_decision_status"] = "selected_for_proposal"
        outcome_only["owner_decision_desired_outcome"] = "ship the console"
        assert_decision_data_rejected(outcome_only, "selected status requires")
        not_a_candidate = dict(first)
        not_a_candidate["owner_decision_status"] = "selected_for_proposal"
        not_a_candidate["owner_decision_selected_workstream_id"] = "unknown-workstream"
        not_a_candidate["owner_decision_desired_outcome"] = "ship the console"
        assert_decision_data_rejected(not_a_candidate, "selected status requires")
        # An unselected status must stay empty, so a stray value is refused
        # rather than silently ignored.
        unselected_with_choice = dict(first)
        unselected_with_choice["owner_decision_selected_workstream_id"] = "jarvis-console"
        unselected_with_choice["owner_decision_desired_outcome"] = "ship the console"
        assert_decision_data_rejected(unselected_with_choice, "unselected status must not")
        # The accepted case: a real candidate plus an outcome.
        selected = dict(first)
        selected["owner_decision_status"] = "selected_for_proposal"
        selected["owner_decision_selected_workstream_id"] = "jarvis-console"
        selected["owner_decision_desired_outcome"] = "ship the console"
        selected_decision = build_owner_decision_from_snapshot(selected)
        assert selected_decision.status == "selected_for_proposal"
        assert selected_decision.selected_workstream_id == "jarvis-console"
        assert selected_decision.desired_outcome == "ship the console"
        unknown_recommendation = dict(first)
        unknown_recommendation["owner_decision_recommended_workstream_id"] = "unknown"
        assert_decision_data_rejected(unknown_recommendation, "reference a candidate")

        adapter_source = Path(__file__).with_name("owner_decision_data.py").read_text(
            encoding="utf-8"
        )
        forbidden_adapter_patterns = (
            "pathlib",
            "subprocess",
            "requests",
            "urlopen",
            "http.server",
            "open(",
            ".read_text(",
            ".read_bytes(",
            ".write_text(",
            ".write_bytes(",
            "run_web_app",
        )
        assert all(pattern not in adapter_source for pattern in forbidden_adapter_patterns)

        duplicate = baseline.replace(
            "- Last verified: 2026-07-22",
            "- Last verified: 2026-07-22\n- Last verified: 2026-07-23",
        )
        plan.write_text(duplicate, encoding="utf-8")
        try:
            run_web_app.read_master_plan_snapshot(plan, root)
        except run_web_app.RegistryError as exc:
            assert "duplicated" in str(exc)
        else:
            raise AssertionError("duplicate master-plan fields must be rejected")

        plan.write_text(baseline.replace("- Branch: `main`\n", ""), encoding="utf-8")
        try:
            run_web_app.read_master_plan_snapshot(plan, root)
        except run_web_app.RegistryError as exc:
            assert "missing" in str(exc)
        else:
            raise AssertionError("missing master-plan fields must be rejected")

        invalid_cases = (
            (
                baseline.replace("- Approval state: none", "- Approval state: maybe"),
                "approval state",
            ),
            (
                baseline.replace(
                    "- Manager reporting status: `in_progress`",
                    "- Manager reporting status: `complete-ish`",
                ),
                "Manager Reporting status",
            ),
            (
                baseline.replace(
                    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                    "short-hash",
                    1,
                ),
                "Manager Reporting commit",
            ),
            (
                baseline.split(
                    "### Manager Reporting Workflow v0.1 package evidence",
                    1,
                )[0]
                + "\n## 3. Later\n"
                + baseline.split("## 3. Later\n", 1)[1],
                "Manager Reporting package section",
            ),
            (
                baseline.split("## 5. 작업 축별 상태", 1)[0],
                "workstream section",
            ),
            (
                baseline.replace("| Hermes Manager |", "| Unknown Workstream |", 1),
                "order or name",
            ),
            (
                baseline.replace("| Daily AI Radar |", "| Research Council |", 1),
                "duplicated",
            ),
            (
                baseline.replace("| Memory / Skills | keep locked |", "| Memory / Skills |  |", 1),
                "empty or too long",
            ),
            (
                baseline.replace("copy-only handoff verified", "x" * 501, 1),
                "empty or too long",
            ),
            (
                baseline.replace("copy-only handoff verified", "copy-only\x01handoff", 1),
                "control character",
            ),
            (
                baseline.replace(
                    "| Task / Discord / Dashboard | workflow foundation | task dashboard | bounded maintenance |\n",
                    "",
                    1,
                ),
                "missing or extra rows",
            ),
            (
                baseline.replace("| 작업 축 | 현재 상태 |", "| Project | 현재 상태 |", 1),
                "header",
            ),
        )
        for invalid_source, expected_error in invalid_cases:
            plan.write_text(invalid_source, encoding="utf-8")
            try:
                run_web_app.read_master_plan_snapshot(plan, root)
            except run_web_app.RegistryError as exc:
                assert expected_error in str(exc)
            else:
                raise AssertionError(f"invalid master plan must be rejected: {expected_error}")

        plan.write_bytes(b"x" * (run_web_app.MASTER_PLAN_MAX_BYTES + 1))
        try:
            run_web_app.read_master_plan_snapshot(plan, root)
        except run_web_app.RegistryError as exc:
            assert "exceeds" in str(exc)
        else:
            raise AssertionError("oversized master plans must be rejected")


def _test_project_control_reporting_state_invariants() -> None:
    no_conflict_manager = {
        "status": "in_progress",
        "owner_action": "none",
        "owner_decision": "",
        "source_conflicts": [],
    }
    no_conflict_director = {
        "status": "in_progress",
        "owner_action": "none",
        "owner_decision": "",
    }
    assert run_web_app.reconcile_project_control_reporting_state(
        [],
        no_conflict_manager,
        no_conflict_director,
    ) == ("observed", [])

    conflicts = [
        "Verified implementation HEAD is absent from live Git evidence",
        "Checkpoint package commit is absent from Git evidence",
    ]
    blocked_manager = {
        "status": "blocked",
        "owner_action": "decision_required",
        "owner_decision": "Resolve reporting source conflicts before continuing.",
        "source_conflicts": conflicts,
    }
    blocked_director = {
        "status": "blocked",
        "owner_action": "decision_required",
        "owner_decision": "Resolve reporting source conflicts before continuing.",
    }
    status, reasons = run_web_app.reconcile_project_control_reporting_state(
        ["Live branch differs from the Master Plan."],
        blocked_manager,
        blocked_director,
    )
    assert status == "attention"
    assert reasons == [
        "Live branch differs from the Master Plan.",
        *conflicts,
    ]

    approval_manager = {
        "status": "in_progress",
        "owner_action": "decision_required",
        "owner_decision": "Owner approval is required.",
        "source_conflicts": [],
    }
    approval_director = {
        "status": "in_progress",
        "owner_action": "decision_required",
        "owner_decision": "Owner approval is required.",
    }
    assert run_web_app.reconcile_project_control_reporting_state(
        [],
        approval_manager,
        approval_director,
    ) == ("attention", ["Owner approval is required."])

    try:
        run_web_app.reconcile_project_control_reporting_state(
            [],
            blocked_manager,
            no_conflict_director,
        )
    except run_web_app.RegistryError as exc:
        assert "status disagree" in str(exc)
    else:
        raise AssertionError("reporting status disagreement must fail closed")

    mismatched_decision_director = dict(blocked_director)
    mismatched_decision_director["owner_decision"] = "Another decision."
    try:
        run_web_app.reconcile_project_control_reporting_state(
            [],
            blocked_manager,
            mismatched_decision_director,
        )
    except run_web_app.RegistryError as exc:
        assert "decision disagree" in str(exc)
    else:
        raise AssertionError("reporting decision disagreement must fail closed")

    empty_decision_manager = dict(blocked_manager)
    empty_decision_manager["owner_decision"] = ""
    empty_decision_director = dict(blocked_director)
    empty_decision_director["owner_decision"] = ""
    try:
        run_web_app.reconcile_project_control_reporting_state(
            [],
            empty_decision_manager,
            empty_decision_director,
        )
    except run_web_app.RegistryError as exc:
        assert "requires a decision" in str(exc)
    else:
        raise AssertionError("empty required reporting decision must fail closed")

    unexpected_decision_manager = dict(no_conflict_manager)
    unexpected_decision_manager["owner_decision"] = "Unexpected."
    unexpected_decision_director = dict(no_conflict_director)
    unexpected_decision_director["owner_decision"] = "Unexpected."
    try:
        run_web_app.reconcile_project_control_reporting_state(
            [],
            unexpected_decision_manager,
            unexpected_decision_director,
        )
    except run_web_app.RegistryError as exc:
        assert "requires empty decisions" in str(exc)
    else:
        raise AssertionError("no-action reporting decision must be empty")


def _project_registry_fixture() -> dict[str, Any]:
    return {
        "registry_type": REGISTRY_TYPE,
        "version": REGISTRY_VERSION,
        "projects": [
            {
                "project_id": "jarvis-core",
                "display_name": "Jarvis-Core",
                "trusted_root_key": "jarvis_core",
                "master_plan_path": "docs/master-plan.md",
                "expected_branch": "main",
                "protected_paths": ["jarvis.bat"],
                "expected_untracked": ["jarvis.bat"],
                "validation_command_ids": ["git_status_short", "git_diff_check"],
            },
            {
                "project_id": "care-note",
                "display_name": "CareNote",
                "trusted_root_key": "care_note",
                "master_plan_path": "docs/project-plan.md",
                "expected_branch": "feature/project-control-v1",
                "protected_paths": [],
                "expected_untracked": [],
                "validation_command_ids": ["git_status_short"],
            },
        ],
    }


def _test_read_only_git_preserves_porcelain_status() -> None:
    outputs = iter(
        (
            " M file\n",
            "?? file\n",
            " M file\r\n?? file\r\n",
            "",
            " M file\r\n",
            " M file\n",
        )
    )

    class FixtureResult:
        def __init__(self, stdout: str) -> None:
            self.stdout = stdout

    def fixture_run_process(*args: Any, **kwargs: Any) -> FixtureResult:
        return FixtureResult(next(outputs))

    original_run_process = run_web_app.run_process
    run_web_app.run_process = fixture_run_process
    try:
        assert run_web_app.run_read_only_git(("status", "--short")) == " M file"
        assert run_web_app.run_read_only_git(("status", "--short")) == "?? file"
        assert (
            run_web_app.run_read_only_git(("status", "--short"))
            == " M file\r\n?? file"
        )
        assert run_web_app.run_read_only_git(("status", "--short")) == ""
        assert run_web_app.run_read_only_git(("status", "--short")) == " M file"
        assert run_web_app.run_read_only_git(("status", "--short")) == " M file"
    finally:
        run_web_app.run_process = original_run_process


def _owner_decision_fixture() -> dict[str, Any]:
    return {
        "contract_type": CONTRACT_TYPE,
        "version": OWNER_DECISION_VERSION,
        "project_id": PROJECT_ID,
        "decision_kind": "workstream_selection",
        "status": "selection_required",
        "reason": (
            "Choose the next Jarvis-Core workstream without treating the choice "
            "as implementation authority."
        ),
        "authority_boundary": AUTHORITY_BOUNDARY,
        "recommended_workstream_id": "jarvis-console",
        "candidates": [
            {
                "workstream_id": "hermes-manager",
                "display_name": "Hermes Manager",
                "current_capability": "Copy-only prompt and review handoff",
                "next_user_outcome": "Reduce manual coordination friction",
                "locked_capabilities": [
                    "Automatic Codex or ChatGPT invocation",
                    "Push or pull request",
                ],
            },
            {
                "workstream_id": "memory-skills",
                "display_name": "Memory / Skills",
                "current_capability": "Write-free candidate preview",
                "next_user_outcome": "Review one bounded memory safety slice",
                "locked_capabilities": [
                    "Live candidate save",
                    "UI Save or Confirm",
                    "Voice Inbox auto-save",
                ],
            },
            {
                "workstream_id": "jarvis-console",
                "display_name": "Jarvis Console",
                "current_capability": "Single-repo read-only Owner Dashboard",
                "next_user_outcome": "Read one shared decision contract across renderers",
                "locked_capabilities": [
                    "Approval or execution action",
                    "Second repository connection",
                ],
            },
            {
                "workstream_id": "research-council",
                "display_name": "Research Council",
                "current_capability": "Deterministic local idea and risk report",
                "next_user_outcome": "Improve one real-use report workflow",
                "locked_capabilities": ["External research calls"],
            },
            {
                "workstream_id": "daily-ai-radar",
                "display_name": "Daily AI Radar",
                "current_capability": "Manually curated local radar report",
                "next_user_outcome": "Improve one local scouting workflow",
                "locked_capabilities": ["External source collection"],
            },
            {
                "workstream_id": "task-discord-dashboard",
                "display_name": "Task / Discord / Dashboard",
                "current_capability": "Task workflow and read-only dashboard",
                "next_user_outcome": "Improve one bounded owner task workflow",
                "locked_capabilities": [
                    "Remote execution",
                    "Unattended execution",
                ],
            },
        ],
        "selected_workstream_id": None,
        "desired_outcome": None,
        "response_template": RESPONSE_TEMPLATE,
        "read_only": True,
    }


def _test_owner_decision_contract() -> None:
    fixture = _owner_decision_fixture()
    first = normalize_owner_decision(fixture)
    second = normalize_owner_decision(fixture)
    assert first == second
    assert isinstance(first.candidates, tuple)
    assert all(isinstance(candidate.locked_capabilities, tuple) for candidate in first.candidates)
    assert [candidate.workstream_id for candidate in first.candidates] == [
        "hermes-manager",
        "memory-skills",
        "jarvis-console",
        "research-council",
        "daily-ai-radar",
        "task-discord-dashboard",
    ]
    try:
        first.status = "selected_for_proposal"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("OwnerDecision must be immutable")
    try:
        first.candidates[0].display_name = "Changed"  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("OwnerDecisionCandidate must be immutable")

    canonical = serialize_owner_decision(first)
    assert canonical == serialize_owner_decision(second)
    assert parse_owner_decision_json(canonical) == first
    assert owner_decision_to_dict(first) == json.loads(canonical)
    assert " " not in canonical[: canonical.index('"authority_boundary"')]

    reordered = json.loads(json.dumps(fixture))
    reordered["candidates"].reverse()
    for candidate in reordered["candidates"]:
        candidate["locked_capabilities"].reverse()
    assert serialize_owner_decision(normalize_owner_decision(reordered)) == canonical

    before_render = serialize_owner_decision(first)
    markdown = render_owner_decision_markdown(first)
    assert markdown.startswith("# Owner Decision\n")
    assert "## Workstream Candidates" in markdown
    assert "### 3. Jarvis Console" in markdown
    assert RESPONSE_TEMPLATE in markdown
    assert "bounded work-package proposal only" in markdown
    assert "`work_package_proposal_only`" in markdown
    assert markdown.endswith("\n")
    assert serialize_owner_decision(first) == before_render

    escaped_fixture = json.loads(json.dumps(fixture))
    escaped_fixture["candidates"][0]["current_capability"] = (
        "Draft *prompts* without <script> execution"
    )
    escaped = render_owner_decision_markdown(
        normalize_owner_decision(escaped_fixture)
    )
    assert r"\*prompts\*" in escaped
    assert r"\<script\>" in escaped

    selected_fixture = json.loads(json.dumps(fixture))
    selected_fixture.update(
        {
            "status": "selected_for_proposal",
            "selected_workstream_id": "jarvis-console",
            "desired_outcome": "Show one transport-neutral read-only decision",
        }
    )
    selected = normalize_owner_decision(selected_fixture)
    assert selected.selected_workstream_id == "jarvis-console"
    assert "Show one transport-neutral" in render_owner_decision_markdown(selected)

    superseded_fixture = json.loads(json.dumps(selected_fixture))
    superseded_fixture["status"] = "superseded"
    assert normalize_owner_decision(superseded_fixture).status == "superseded"
    rejected_fixture = json.loads(json.dumps(fixture))
    rejected_fixture["status"] = "selection_rejected"
    assert normalize_owner_decision(rejected_fixture).status == "selection_rejected"

    def assert_rejected(payload: object, message: str) -> None:
        try:
            normalize_owner_decision(payload)  # type: ignore[arg-type]
        except OwnerDecisionError as exc:
            assert message in str(exc), str(exc)
        else:
            raise AssertionError(f"Owner Decision input should fail closed: {message}")

    assert_rejected([], "must be an object")
    assert_rejected({**fixture, "unknown": True}, "unknown fields")
    assert_rejected({**fixture, "contract_type": "other"}, "contract_type must be")
    assert_rejected({**fixture, "version": "0.1B"}, "version must be")
    assert_rejected({**fixture, "project_id": "other"}, "project_id must be")
    assert_rejected({**fixture, "decision_kind": "implementation"}, "decision_kind must be")
    assert_rejected({**fixture, "status": "approved"}, "status is not supported")
    assert_rejected({**fixture, "reason": "Unsafe\nreason"}, "control character")
    assert_rejected({**fixture, "reason": "x" * 501}, "too long")
    assert_rejected({**fixture, "authority_boundary": "execute"}, "authority_boundary must be")
    assert_rejected({**fixture, "recommended_workstream_id": "unknown"}, "reference a candidate")
    assert_rejected({**fixture, "read_only": False}, "read_only must be true")
    assert_rejected({**fixture, "response_template": "Approve"}, "not the v0.1A template")
    assert_rejected({**fixture, "candidates": fixture["candidates"][:-1]}, "all six")

    duplicate_candidate = json.loads(json.dumps(fixture))
    duplicate_candidate["candidates"][1] = json.loads(
        json.dumps(duplicate_candidate["candidates"][0])
    )
    assert_rejected(duplicate_candidate, "duplicate workstream IDs")
    unknown_candidate = json.loads(json.dumps(fixture))
    unknown_candidate["candidates"][0]["workstream_id"] = "unknown"
    assert_rejected(unknown_candidate, "is not allowed")
    mismatched_name = json.loads(json.dumps(fixture))
    mismatched_name["candidates"][0]["display_name"] = "Memory / Skills"
    assert_rejected(mismatched_name, "does not match")
    unknown_candidate_field = json.loads(json.dumps(fixture))
    unknown_candidate_field["candidates"][0]["route"] = "/api/decision"
    assert_rejected(unknown_candidate_field, "unknown fields")
    duplicate_locks = json.loads(json.dumps(fixture))
    duplicate_locks["candidates"][0]["locked_capabilities"] = ["Push", "push"]
    assert_rejected(duplicate_locks, "duplicate values")

    unselected_with_choice = json.loads(json.dumps(fixture))
    unselected_with_choice["selected_workstream_id"] = "jarvis-console"
    unselected_with_choice["desired_outcome"] = "Unexpected implied selection"
    assert_rejected(unselected_with_choice, "unselected status")
    selected_without_choice = json.loads(json.dumps(fixture))
    selected_without_choice["status"] = "selected_for_proposal"
    assert_rejected(selected_without_choice, "selected status requires")
    selected_unknown = json.loads(json.dumps(selected_fixture))
    selected_unknown["selected_workstream_id"] = "unknown"
    assert_rejected(selected_unknown, "selected status requires")

    noncanonical = replace(first, candidates=tuple(reversed(first.candidates)))
    try:
        serialize_owner_decision(noncanonical)
    except OwnerDecisionError as exc:
        assert "not canonically normalized" in str(exc)
    else:
        raise AssertionError("noncanonical contract instance must fail closed")

    duplicate_json = canonical.replace(
        '"version":"0.1A"',
        '"version":"0.1A","version":"0.1A"',
        1,
    )
    try:
        parse_owner_decision_json(duplicate_json)
    except OwnerDecisionError as exc:
        assert "duplicate key" in str(exc)
    else:
        raise AssertionError("duplicate JSON keys must fail closed")
    try:
        parse_owner_decision_json(canonical.replace('"read_only":true', '"read_only":NaN'))
    except OwnerDecisionError as exc:
        assert "non-finite" in str(exc)
    else:
        raise AssertionError("non-finite JSON values must fail closed")
    try:
        parse_owner_decision_json("x" * (MAX_JSON_BYTES + 1))
    except OwnerDecisionError as exc:
        assert "exceeds the input limit" in str(exc)
    else:
        raise AssertionError("oversized JSON must fail closed")

    markdown_stdout = StringIO()
    markdown_stderr = StringIO()
    assert render_owner_decision.run_cli(
        ["--format", "markdown"],
        stdin=StringIO(canonical),
        stdout=markdown_stdout,
        stderr=markdown_stderr,
    ) == 0
    assert markdown_stdout.getvalue() == markdown
    assert markdown_stderr.getvalue() == ""

    json_stdout = StringIO()
    json_stderr = StringIO()
    assert render_owner_decision.run_cli(
        ["--format", "json"],
        stdin=StringIO(canonical),
        stdout=json_stdout,
        stderr=json_stderr,
    ) == 0
    assert json_stdout.getvalue() == canonical + "\n"
    assert json_stderr.getvalue() == ""

    invalid_stdout = StringIO()
    invalid_stderr = StringIO()
    assert render_owner_decision.run_cli(
        [],
        stdin=StringIO("{}"),
        stdout=invalid_stdout,
        stderr=invalid_stderr,
    ) == 2
    assert invalid_stdout.getvalue() == ""
    assert invalid_stderr.getvalue().startswith("Owner Decision error:")

    module_source = Path(__file__).with_name("owner_decision.py").read_text(encoding="utf-8")
    cli_source = Path(__file__).with_name("render_owner_decision.py").read_text(encoding="utf-8")
    forbidden_core_patterns = (
        "pathlib",
        "subprocess",
        "requests",
        "urlopen",
        "http.server",
        "open(",
        ".read_text(",
        ".read_bytes(",
        ".write_text(",
        ".write_bytes(",
        "socket",
    )
    forbidden_cli_patterns = forbidden_core_patterns + ("run_web_app",)
    assert all(pattern not in module_source for pattern in forbidden_core_patterns)
    assert all(pattern not in cli_source for pattern in forbidden_cli_patterns)


def _test_project_control_registry_primitives() -> None:
    roots = {"jarvis_core", "care_note"}
    commands = {"git_status_short", "git_diff_check"}
    fixture = _project_registry_fixture()
    first = normalize_project_registry(
        fixture,
        trusted_root_keys=roots,
        validation_command_ids=commands,
    )
    second = normalize_project_registry(
        fixture,
        trusted_root_keys=roots,
        validation_command_ids=commands,
    )
    assert first == second
    assert [project.project_id for project in first.projects] == ["jarvis-core", "care-note"]
    assert first.projects[0].protected_paths == ("jarvis.bat",)
    assert first.projects[1].expected_branch == "feature/project-control-v1"
    assert "repo_path" not in json.dumps(fixture, ensure_ascii=False, sort_keys=True)
    accepted = evaluate_project_registry(
        fixture,
        trusted_root_keys=roots,
        validation_command_ids=commands,
    )
    assert accepted.is_blocked is False
    assert accepted.registry == first
    assert accepted.blocking_reasons == ()

    def assert_rejected(payload: object, message: str) -> None:
        decision = evaluate_project_registry(
            payload,  # type: ignore[arg-type]
            trusted_root_keys=roots,
            validation_command_ids=commands,
        )
        assert decision.is_blocked is True
        assert decision.registry is None
        assert len(decision.blocking_reasons) == 1
        assert message in decision.blocking_reasons[0]

    assert_rejected([], "must be an object")
    unknown_envelope = json.loads(json.dumps(fixture))
    unknown_envelope["repo_path"] = "C:/work/other"
    assert_rejected(unknown_envelope, "unknown fields")
    wrong_version = json.loads(json.dumps(fixture))
    wrong_version["version"] = "0.1C"
    assert_rejected(wrong_version, "version must be")
    assert_rejected({**fixture, "projects": []}, "between 1 and")
    assert_rejected(
        {**fixture, "projects": [fixture["projects"][0]] * (MAX_PROJECTS + 1)},
        "between 1 and",
    )

    invalid_cases = (
        ("project_id", "Jarvis-Core", "normalized lowercase ID"),
        ("trusted_root_key", "unknown_root", "not server-trusted"),
        ("master_plan_path", "../master-plan.md", "unsafe path component"),
        ("master_plan_path", "C:/work/master-plan.md", "repo-relative"),
        ("master_plan_path", "docs\\master-plan.md", "normalized POSIX"),
        ("master_plan_path", "docs/plan:stream.md", "non-portable path component"),
        ("master_plan_path", "docs/plan?.md", "non-portable path component"),
        ("master_plan_path", "docs/NUL.md", "non-portable path component"),
        ("master_plan_path", "docs/plan./master.md", "non-portable path component"),
        ("master_plan_path", ".private/master-plan.md", "non-hidden Markdown"),
        ("master_plan_path", "docs/master-plan.txt", "non-hidden Markdown"),
        ("expected_branch", "feature//unsafe", "bounded branch name"),
        ("display_name", "Unsafe\nName", "control character"),
    )
    for field, value, message in invalid_cases:
        payload = json.loads(json.dumps(fixture))
        payload["projects"][0][field] = value
        assert_rejected(payload, message)

    duplicate_projects = json.loads(json.dumps(fixture))
    duplicate_projects["projects"][1]["project_id"] = "jarvis-core"
    assert_rejected(duplicate_projects, "project_id contains duplicate")
    duplicate_paths = json.loads(json.dumps(fixture))
    duplicate_paths["projects"][0]["protected_paths"] = ["Jarvis.bat", "jarvis.bat"]
    assert_rejected(duplicate_paths, "contains duplicate values")
    duplicate_commands = json.loads(json.dumps(fixture))
    duplicate_commands["projects"][0]["validation_command_ids"] = [
        "git_status_short",
        "git_status_short",
    ]
    assert_rejected(duplicate_commands, "contains duplicate values")
    unknown_command = json.loads(json.dumps(fixture))
    unknown_command["projects"][0]["validation_command_ids"] = ["git_commit"]
    assert_rejected(unknown_command, "unknown command ID")
    empty_commands = json.loads(json.dumps(fixture))
    empty_commands["projects"][0]["validation_command_ids"] = []
    assert_rejected(empty_commands, "must not be empty")

    try:
        normalize_project_registry(
            fixture,
            trusted_root_keys=[],
            validation_command_ids=commands,
        )
    except ProjectRegistryError as exc:
        assert "trusted_root_keys must not be empty" in str(exc)
    else:
        raise AssertionError("empty server root authority must be rejected")

    source = Path(__file__).with_name("project_control_registry.py").read_text(encoding="utf-8")
    forbidden_source_patterns = (
        "subprocess",
        "requests",
        "urlopen",
        ".read_text(",
        ".read_bytes(",
        ".write_text(",
        ".write_bytes(",
        "open(",
        "http.server",
    )
    assert all(pattern not in source for pattern in forbidden_source_patterns)


def _test_recent_milestone_evidence_contract() -> None:
    head = "a" * 40
    older = "b" * 40
    raw_log = (
        f"{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}jarvis-console: show recent milestone evidence\n\n"
        "apps/jarvis-console/recent_milestone_evidence.py\n"
        "apps/jarvis-console/run_web_app.py\n"
        f"{RECORD_SEPARATOR}{older}{FIELD_SEPARATOR}docs: record prior milestone\n\n"
        "docs/master-plan.md\n"
    )
    first = parse_recent_milestone_log(raw_log, head)
    second = parse_recent_milestone_log(raw_log, head)
    assert first == second
    assert first.contract_type == RECENT_MILESTONE_CONTRACT_TYPE
    assert first.version == RECENT_MILESTONE_VERSION
    assert first.repository_id == "jarvis-core"
    assert first.observed_head == head
    assert first.head_matches_latest_commit is True
    assert first.read_only is True
    assert len(first.commits) == 2
    assert first.commits[0].is_head is True
    assert first.commits[0].short_hash == "aaaaaaa"
    assert first.commits[0].changed_file_count == 2
    assert first.commits[0].changed_files == (
        "apps/jarvis-console/recent_milestone_evidence.py",
        "apps/jarvis-console/run_web_app.py",
    )
    assert first.commits[1].is_head is False
    assert first.commits[1].protected_path_present is False
    assert serialize_recent_milestone_evidence(first) == serialize_recent_milestone_evidence(second)
    serialized = recent_milestone_evidence_to_dict(first)
    assert serialized["head_matches_latest_commit"] is True
    assert serialized["commits"][0]["read_only"] is True

    try:
        first.observed_head = older  # type: ignore[misc]
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("recent milestone evidence must be immutable")

    stale = parse_recent_milestone_log(raw_log, "c" * 40)
    assert stale.head_matches_latest_commit is False
    assert all(commit.is_head is False for commit in stale.commits)

    many_paths = "\n".join(f"docs/file-{index:02d}.md" for index in range(MAX_FILES_PER_COMMIT + 1))
    truncated = parse_recent_milestone_log(
        f"{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}bounded files\n\n{many_paths}\n",
        head,
    )
    assert truncated.commits[0].changed_file_count == MAX_FILES_PER_COMMIT + 1
    assert len(truncated.commits[0].changed_files) == MAX_FILES_PER_COMMIT
    assert truncated.commits[0].files_truncated is True

    protected = parse_recent_milestone_log(
        f"{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}protected fixture\n\njarvis.bat\n",
        head,
    )
    assert protected.commits[0].protected_path_present is True

    rejected = (
        (f"unexpected{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}subject\n", "before its first record"),
        (f"{RECORD_SEPARATOR}not-a-hash{FIELD_SEPARATOR}subject\n", "full lowercase Git hash"),
        (f"{RECORD_SEPARATOR}{head} subject\n", "header is malformed"),
        (f"{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}subject\n\n../outside.txt\n", "repository-relative"),
        (
            f"{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}one\n"
            f"{RECORD_SEPARATOR}{head}{FIELD_SEPARATOR}two\n",
            "duplicate commit",
        ),
        (
            "".join(
                f"{RECORD_SEPARATOR}{index + 1:040x}{FIELD_SEPARATOR}commit {index}\n"
                for index in range(RECENT_MILESTONE_MAX_COMMITS + 1)
            ),
            "too many commits",
        ),
        ("x" * (MAX_RAW_LOG_BYTES + 1), "exceeds the display limit"),
    )
    for payload, message in rejected:
        try:
            parse_recent_milestone_log(payload, head)
        except RecentMilestoneEvidenceError as exc:
            assert message in str(exc), str(exc)
        else:
            raise AssertionError(f"recent milestone evidence should fail closed: {message}")

    source = Path(__file__).with_name("recent_milestone_evidence.py").read_text(encoding="utf-8")
    forbidden_source_patterns = (
        "subprocess",
        "requests",
        "urlopen",
        ".read_text(",
        ".read_bytes(",
        ".write_text(",
        ".write_bytes(",
        "open(",
        "http.server",
    )
    assert all(pattern not in source for pattern in forbidden_source_patterns)


def _test_director_renderer_fails_closed_on_malformed_nested_data() -> None:
    app_js = Path(__file__).resolve().parent.joinpath("web", "app.js").read_text(
        encoding="utf-8"
    )
    escape_source = "function escapeHtml" + app_js.split(
        "function escapeHtml",
        1,
    )[1].split("function truncateText", 1)[0]
    director_source = "function renderDirectorReport" + app_js.split(
        "function renderDirectorReport",
        1,
    )[1].split("function renderManagerReport", 1)[0]
    valid = {
        "contract_type": DIRECTOR_CONTRACT_TYPE,
        "version": DIRECTOR_VERSION,
        "source_contract_type": MANAGER_CONTRACT_TYPE,
        "derived_view": True,
        "read_only": True,
        "authority_boundary": DIRECTOR_AUTHORITY_BOUNDARY,
        "milestone_id": "manager-reporting-v0.1",
        "milestone_summary": "Summarize the verified Manager result for the Owner.",
        "status": "in_progress",
        "owner_outcome": "The Owner sees one bounded Director Summary.",
        "completed_packages": [
            {
                "work_package_id": "manager-reporting-v0.1a",
                "result_type": "implementation",
                "summary": "Reporting contract completed.",
                "commit_hash": "a" * 40,
            }
        ],
        "risk_summary": [
            {"severity": "low", "summary": "Manual handoff remains required."}
        ],
        "owner_action": "none",
        "owner_decision": "",
        "next_recommendation": {
            "work_package_id": "manager-reporting-v0.1c",
            "summary": "Verify the Director projection.",
            "user_value": "The Owner gets a concise read-only summary.",
        },
    }
    malformed: list[dict[str, Any]] = []
    for field, value in (
        ("completed_packages", [None]),
        ("completed_packages", [7]),
        ("risk_summary", [None]),
        ("risk_summary", ["low"]),
        ("next_recommendation", []),
    ):
        item = json.loads(json.dumps(valid))
        item[field] = value
        malformed.append(item)
    missing_nested = json.loads(json.dumps(valid))
    missing_nested["completed_packages"][0].pop("commit_hash")
    malformed.append(missing_nested)
    wrong_nested_type = json.loads(json.dumps(valid))
    wrong_nested_type["completed_packages"][0]["summary"] = 7
    malformed.append(wrong_nested_type)
    missing_risk_field = json.loads(json.dumps(valid))
    missing_risk_field["risk_summary"][0].pop("summary")
    malformed.append(missing_risk_field)
    inconsistent_owner = json.loads(json.dumps(valid))
    inconsistent_owner.update({"status": "blocked", "owner_action": "none"})
    malformed.append(inconsistent_owner)

    harness = (
        f"{escape_source}\n{director_source}\n"
        f"const valid = {json.dumps(valid, ensure_ascii=False)};\n"
        f"const malformed = {json.dumps(malformed, ensure_ascii=False)};\n"
        """
const validHtml = renderDirectorReport(valid);
if (!validHtml.includes('aria-label="Director Summary"') ||
    validHtml.includes('Unavailable')) {
  throw new Error("valid Director payload did not render");
}
for (const [index, payload] of malformed.entries()) {
  let html;
  try {
    html = renderDirectorReport(payload);
  } catch (error) {
    throw new Error(`malformed payload ${index} threw: ${error}`);
  }
  if (!html.includes("Unavailable")) {
    throw new Error(`malformed payload ${index} did not fail closed`);
  }
}
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, (
        "Director renderer harness failed: "
        f"{completed.stdout}\n{completed.stderr}"
    )


def _test_task_hold_resume() -> None:
    """task-0173: Hold / Resume through the writer and the Console flow.

    Hold moves TODO or NEEDS_APPROVAL to ON_HOLD and records hold_from in the
    same replace; Resume returns to exactly that status and removes it. DOING
    is refused at every layer, a broken hold_from fails closed, and a Task that
    waited for approval comes back to NEEDS_APPROVAL.
    """

    fixture_root = run_web_app.REPO_ROOT / "task-hold-resume-test-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    tasks_dir = fixture_root / "tasks"
    tasks_dir.mkdir(parents=True)
    planned = "2026-07-25 12:00 UTC"

    def task_bytes(task_id: str, status: str, *extra: str) -> bytes:
        return (
            "\r\n".join(
                [
                    f"# {task_id}",
                    "",
                    f"- id: `{task_id}`",
                    "- title: `Hold fixture`",
                    f"- status: `{status}`",
                    *extra,
                    "- repo: `jarvis-core`",
                    "- created_at: `2026-07-25 09:00 UTC`",
                    "- updated_at: `2026-07-25 10:00 UTC`",
                    "- summary: `Hold reason: Owner paused this fixture.`",
                    "",
                    "## Body",
                    "",
                    "- a body bullet, not metadata",
                ]
            )
            + "\r\n"
        ).encode("utf-8")

    def write_task(task_id: str, status: str, *extra: str) -> tuple[Path, bytes]:
        path = tasks_dir / f"{task_id}.md"
        raw = task_bytes(task_id, status, *extra)
        path.write_bytes(raw)
        return path, raw

    def digest(raw: bytes) -> str:
        return hashlib.sha256(raw).hexdigest()

    class TokenFactory:
        def __init__(self) -> None:
            self.counter = 0

        def __call__(self) -> str:
            self.counter += 1
            return f"holdresumetoken{self.counter:016d}"

    try:
        # Rule agreement between the writer, task-model 5-1 and the Console.
        console_pairs = {
            (source, run_web_app.TASK_HOLD_STATUS)
            for source in run_web_app.TASK_HOLD_ACTIONS["hold"][0]
        } | {
            (run_web_app.TASK_HOLD_STATUS, target)
            for target in TASK_HOLD_FROM_STATUSES
        }
        assert console_pairs == set(TASK_HOLD_TRANSITIONS)
        assert console_pairs <= set(TASK_STATUS_TRANSITIONS)
        assert run_web_app.TASK_HOLD_ACTIONS["hold"][0] == TASK_HOLD_FROM_STATUSES
        assert "DOING" not in run_web_app.TASK_HOLD_ACTIONS["hold"][0]
        assert run_web_app.TASK_HOLD_ACTIONS["resume"][0] == frozenset({"ON_HOLD"})
        assert run_web_app.TASK_HOLD_ACTIONS["hold"][1] == "HOLD TASK"
        assert run_web_app.TASK_HOLD_ACTIONS["resume"][1] == "RESUME TASK"
        assert not set(run_web_app.TASK_HOLD_ACTIONS) & set(
            run_web_app.TASK_TRANSITION_ACTIONS
        )
        assert run_web_app.TASK_ALLOWED_METADATA == run_web_app.TASK_VIEW_ALLOWED_FIELDS
        assert "hold_from" in run_web_app.TASK_VIEW_ALLOWED_FIELDS
        # task-0229: the goal link fields are readable here too, under the writer's rule:
        # a whole link parses, a partial one goes to metadata review.
        assert {"goal_id", "goal_task", "goal_plan_sha256", "goal_depends_on"} <= (
            run_web_app.TASK_VIEW_ALLOWED_FIELDS
        )
        goal_record = "\n".join(
            [
                "# task-0230-goal-link",
                "",
                "- id: `task-0230-goal-link`",
                "- title: `studyroom: goal link`",
                "- status: `TODO`",
                "- repo: `jarvis-core`",
                "- created_at: `2026-11-12 09:00 UTC`",
                "- updated_at: `2026-11-12 09:00 UTC`",
                "- summary: `goal link`",
                "- source_command: `/task`",
                "- goal_id: `goal-20261110-080023-693`",
                "- goal_task: `T2`",
                "- goal_plan_sha256: `" + "a" * 64 + "`",
                "- goal_depends_on: `task-0229-goal-first`",
                "",
            ]
        )
        goal_view = run_web_app.parse_task_view_text("task-0230-goal-link.md", goal_record)
        assert goal_view["parse_state"] == "valid" and goal_view["status"] == "TODO"
        partial_view = run_web_app.parse_task_view_text(
            "task-0230-goal-link.md", goal_record.replace("- goal_task: `T2`\n", "")
        )
        assert partial_view["parse_state"] == "invalid"
        assert partial_view["reason_code"] == "invalid_text"
        assert partial_view["reason_field"] == "goal_id"
        # The page keeps its own copy of the group list; it must match.
        app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(encoding="utf-8")
        groups_source = app_js.split("function renderActionableTaskView", 1)[1].split(
            "];", 1
        )[0]
        assert [
            line.strip().rstrip(",")
            for line in groups_source.splitlines()
            if line.strip().startswith('["')
        ] == [
            json.dumps([group_id, label])
            for group_id, label in run_web_app.TASK_VIEW_GROUPS
        ]

        # Writer: Hold and Resume round trip, byte for byte.
        for index, source_status in enumerate(("TODO", "NEEDS_APPROVAL"), start=1):
            task_id = f"task-81{index:02d}-round-trip"
            path, before = write_task(task_id, source_status)
            held = hold_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status=source_status,
                planned_updated_at=planned,
            )
            assert held.result_type == "updated", held
            held_raw = path.read_bytes()
            assert held_raw == before.replace(
                f"- status: `{source_status}`\r\n".encode("utf-8"),
                (
                    "- status: `ON_HOLD`\r\n"
                    f"- hold_from: `{source_status}`\r\n"
                ).encode("utf-8"),
                1,
            ).replace(
                b"- updated_at: `2026-07-25 10:00 UTC`",
                f"- updated_at: `{planned}`".encode("utf-8"),
                1,
            )
            resumed = resume_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(held_raw),
                current_status="ON_HOLD",
                planned_updated_at="2026-07-25 10:00 UTC",
            )
            assert resumed.result_type == "updated", resumed
            assert resumed.current_status == source_status
            assert path.read_bytes() == before

        # Writer: Hold refuses every other status, including DOING.
        for index, status in enumerate(
            ("DOING", "BLOCKED", "FAILED", "DONE", "ON_HOLD"),
            start=1,
        ):
            task_id = f"task-82{index:02d}-hold-refused"
            extra = ("- hold_from: `TODO`",) if status == "ON_HOLD" else ()
            path, before = write_task(task_id, status, *extra)
            refused = hold_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status=status,
                planned_updated_at=planned,
            )
            assert refused == run_web_app.TaskStatusTransitionResult(
                "hold", "invalid_task_transition"
            ), (status, refused)
            assert path.read_bytes() == before

        # Writer: Resume fails closed on a missing or invalid hold_from, and
        # refuses anything that is not ON_HOLD.
        for index, (status, extra, reason) in enumerate(
            (
                ("ON_HOLD", (), "task_file_invalid_hold_from_metadata"),
                ("ON_HOLD", ("- hold_from: `DOING`",), "task_file_invalid_hold_from_metadata"),
                ("ON_HOLD", ("- hold_from: `todo`",), "task_file_invalid_hold_from_metadata"),
                ("ON_HOLD", ("- hold_from: `ON_HOLD`",), "task_file_invalid_hold_from_metadata"),
                (
                    "ON_HOLD",
                    ("- hold_from: `TODO`", "- hold_from: `TODO`"),
                    "task_file_duplicate_metadata",
                ),
                ("TODO", ("- hold_from: `TODO`",), "invalid_task_transition"),
                ("NEEDS_APPROVAL", (), "invalid_task_transition"),
            ),
            start=1,
        ):
            task_id = f"task-83{index:02d}-resume-refused"
            path, before = write_task(task_id, status, *extra)
            refused = resume_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status=status,
                planned_updated_at=planned,
            )
            assert refused.result_type == "hold", (status, extra, refused)
            assert refused.reason == reason, (status, extra, refused)
            assert path.read_bytes() == before

        # Writer: a failed write leaves the original bytes and no temp file;
        # a file changed after Preview is never overwritten.
        def failing_replace(_temp: Path, _target: Path) -> None:
            raise OSError("injected replace failure")

        def failing_fsync(_fd: int) -> None:
            raise OSError("injected fsync failure")

        def failing_open(_path: Path) -> Any:
            raise OSError("injected open failure")

        for index, (keyword, value, reason) in enumerate(
            (
                ("_replace_file", failing_replace, "task_hold_replace_failed"),
                ("_fsync_file", failing_fsync, "task_hold_fsync_failed"),
                ("_open_temp_file", failing_open, "task_hold_temp_create_failed"),
            ),
            start=1,
        ):
            task_id = f"task-84{index:02d}-hold-failure"
            path, before = write_task(task_id, "TODO")
            failed = hold_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status="TODO",
                planned_updated_at=planned,
                **{keyword: value},
            )
            assert failed.result_type == "error", failed
            assert failed.reason == reason, failed
            assert path.read_bytes() == before
            assert not list(tasks_dir.glob(".*.tmp"))
        path, before = write_task("task-8410-hold-stale", "TODO")
        changed = before.replace(b"Owner paused", b"Someone edited")
        stale = hold_task_file(
            tasks_dir=tasks_dir,
            task_id="task-8410-hold-stale",
            expected_digest=digest(before),
            current_status="TODO",
            planned_updated_at=planned,
            _before_final_check=lambda target: target.write_bytes(changed),
        )
        assert stale.result_type == "stale", stale
        assert path.read_bytes() == changed
        assert not list(tasks_dir.glob(".*.tmp"))
        resume_path, resume_before = write_task(
            "task-8411-resume-failure", "ON_HOLD", "- hold_from: `NEEDS_APPROVAL`"
        )
        failed_resume = resume_task_file(
            tasks_dir=tasks_dir,
            task_id="task-8411-resume-failure",
            expected_digest=digest(resume_before),
            current_status="ON_HOLD",
            planned_updated_at=planned,
            _replace_file=failing_replace,
        )
        assert failed_resume.reason == "task_resume_replace_failed"
        assert resume_path.read_bytes() == resume_before
        for leftover in tasks_dir.iterdir():
            leftover.unlink()

        # Console: Preview + Confirm for Hold and Resume.
        registry = run_web_app.TaskTransitionRegistry(token_factory=TokenFactory())

        def preview(task_id: str, action: str) -> tuple[int, dict[str, Any]]:
            return run_web_app.preview_task_transition(
                {"task_id": task_id, "action": action},
                registry=registry,
                tasks_dir=tasks_dir,
                utc_now=lambda: planned,
            )

        def confirm(token: str, literal: str) -> tuple[int, dict[str, Any]]:
            return run_web_app.confirm_task_transition(
                {"token": token, "confirmation": literal},
                registry=registry,
                tasks_dir=tasks_dir,
            )

        approval_path, approval_before = write_task(
            "task-8501-waiting-approval", "NEEDS_APPROVAL"
        )
        todo_path, todo_before = write_task("task-8502-todo", "TODO")
        doing_path, doing_before = write_task("task-8503-doing", "DOING")
        for task_id in ("task-8501-waiting-approval", "task-8502-todo"):
            status, payload = preview(task_id, "resume")
            assert status == HTTPStatus.CONFLICT
            assert payload["error"] == "task_status_transition_not_allowed"
        # DOING is refused by the Console before any token exists.
        status, payload = preview("task-8503-doing", "hold")
        assert status == HTTPStatus.CONFLICT
        assert payload["error"] == "task_status_transition_not_allowed"
        assert doing_path.read_bytes() == doing_before
        # The request names only the task and the action, never a target.
        status, payload = run_web_app.preview_task_transition(
            {"task_id": "task-8502-todo", "action": "resume", "target": "TODO"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert status == HTTPStatus.BAD_REQUEST

        status, payload = preview("task-8501-waiting-approval", "hold")
        assert status == HTTPStatus.OK, payload
        assert payload["confirmation_literal"] == "HOLD TASK"
        hold_preview = payload["preview"]
        assert hold_preview["current_state"] == "NEEDS_APPROVAL"
        assert hold_preview["proposed_state"] == "ON_HOLD"
        assert hold_preview["notice"] == run_web_app.TASK_HOLD_NOTICE
        assert hold_preview["warning"] == run_web_app.TASK_HOLD_WARNING
        assert hold_preview["approval_notice"] == run_web_app.TASK_HOLD_APPROVAL_NOTICE
        assert hold_preview["summary"] == "Hold reason: Owner paused this fixture."
        assert hold_preview["no_execution"] is True
        assert approval_path.read_bytes() == approval_before
        hold_token = payload["token"]
        status, payload = confirm(hold_token, "START TASK")
        assert status == HTTPStatus.BAD_REQUEST
        assert payload["error"] == "exact_confirmation_required"
        status, payload = confirm(hold_token, "HOLD TASK")
        assert status == HTTPStatus.OK, payload
        assert payload["receipt"]["current_state"] == "ON_HOLD"
        held_raw = approval_path.read_bytes()
        assert b"- status: `ON_HOLD`\r\n- hold_from: `NEEDS_APPROVAL`\r\n" in held_raw

        todo_status, todo_payload = preview("task-8502-todo", "hold")
        assert todo_status == HTTPStatus.OK
        assert "approval_notice" not in todo_payload["preview"]

        # While ON_HOLD, Hold, Start and Complete are refused.
        for action in ("hold", "start", "complete"):
            status, payload = preview("task-8501-waiting-approval", action)
            assert status == HTTPStatus.CONFLICT, (action, payload)

        # Resume returns to NEEDS_APPROVAL, where Start is still refused.
        status, payload = preview("task-8501-waiting-approval", "resume")
        assert status == HTTPStatus.OK, payload
        assert payload["confirmation_literal"] == "RESUME TASK"
        assert payload["preview"]["hold_from"] == "NEEDS_APPROVAL"
        assert payload["preview"]["proposed_state"] == "NEEDS_APPROVAL"
        assert payload["preview"]["notice"] == run_web_app.TASK_RESUME_NOTICE
        status, payload = confirm(payload["token"], "RESUME TASK")
        assert status == HTTPStatus.OK, payload
        assert payload["receipt"]["current_state"] == "NEEDS_APPROVAL"
        assert approval_path.read_bytes() == approval_before.replace(
            b"- updated_at: `2026-07-25 10:00 UTC`",
            f"- updated_at: `{planned}`".encode("utf-8"),
            1,
        )
        status, payload = preview("task-8501-waiting-approval", "start")
        assert status == HTTPStatus.CONFLICT
        assert payload["error"] == "task_status_transition_not_allowed"

        # A file changed after Preview is never written.
        status, payload = preview("task-8502-todo", "hold")
        assert status == HTTPStatus.OK
        todo_path.write_bytes(todo_before.replace(b"Owner paused", b"Edited"))
        status, payload = confirm(payload["token"], "HOLD TASK")
        assert status == HTTPStatus.CONFLICT
        assert payload["error"] == "task_changed_since_preview"
        assert b"- status: `TODO`" in todo_path.read_bytes()

        # The parser keeps a broken ON_HOLD record out of the actionable
        # statuses, so Resume never sees it.
        write_task("task-8504-broken-hold", "ON_HOLD")
        status, payload = preview("task-8504-broken-hold", "resume")
        assert status == HTTPStatus.NOT_FOUND
        assert payload["error"] == "task_not_found_in_actionable_view"
    finally:
        shutil.rmtree(fixture_root, ignore_errors=True)
    assert not fixture_root.exists()


def _test_task_close() -> None:
    """task-0180: Close through the writer and the Console flow.

    Close moves a manual DOING Task to CLOSED and writes the Owner's
    closed_reason right after status in the same replace. A DOING Worker-path
    Task (source_command /task) is refused at every layer, the reason follows
    the completion_evidence text rules, CLOSED is final, and nothing runs.
    task-0206: a FAILED Task closes too, manual or Worker path.
    """

    fixture_root = run_web_app.REPO_ROOT / "task-close-test-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    tasks_dir = fixture_root / "tasks"
    tasks_dir.mkdir(parents=True)
    planned = "2026-07-26 12:00 UTC"
    reason = "Owner closed this manual Task without the completion conditions."

    def task_bytes(task_id: str, status: str, *extra: str) -> bytes:
        return (
            "\r\n".join(
                [
                    f"# {task_id}",
                    "",
                    f"- id: `{task_id}`",
                    "- title: `Close fixture`",
                    f"- status: `{status}`",
                    "- repo: `jarvis-core`",
                    "- created_at: `2026-07-26 09:00 UTC`",
                    "- updated_at: `2026-07-26 10:00 UTC`",
                    "- summary: `Manual Task the Owner may close.`",
                    *extra,
                    "",
                    "## Body",
                    "",
                    "- a body bullet, not metadata",
                ]
            )
            + "\r\n"
        ).encode("utf-8")

    def write_task(task_id: str, status: str, *extra: str) -> tuple[Path, bytes]:
        path = tasks_dir / f"{task_id}.md"
        raw = task_bytes(task_id, status, *extra)
        path.write_bytes(raw)
        return path, raw

    def digest(raw: bytes) -> str:
        return hashlib.sha256(raw).hexdigest()

    def held_task(task_id: str, hold_from: str) -> tuple[Path, bytes]:
        # task-0218: an ON_HOLD record as the Hold writer lays it out, hold_from
        # right after status.
        path = tasks_dir / f"{task_id}.md"
        raw = task_bytes(task_id, "ON_HOLD").replace(
            b"- status: `ON_HOLD`\r\n",
            b"- status: `ON_HOLD`\r\n- hold_from: `" + hold_from.encode("ascii") + b"`\r\n",
            1,
        )
        path.write_bytes(raw)
        return path, raw

    def closed_held_bytes(raw: bytes, hold_from: str) -> bytes:
        return closed_bytes(
            raw.replace(
                b"- hold_from: `" + hold_from.encode("ascii") + b"`\r\n", b"", 1
            ),
            status="ON_HOLD",
        )

    def closed_bytes(
        raw: bytes, closed_reason: str = reason, status: str = "DOING"
    ) -> bytes:
        return raw.replace(
            f"- status: `{status}`\r\n".encode("ascii"),
            b"- status: `CLOSED`\r\n- closed_reason: `"
            + closed_reason.encode("utf-8")
            + b"`\r\n",
            1,
        ).replace(
            b"- updated_at: `2026-07-26 10:00 UTC`",
            f"- updated_at: `{planned}`".encode("utf-8"),
            1,
        )

    class TokenFactory:
        def __init__(self) -> None:
            self.counter = 0

        def __call__(self) -> str:
            self.counter += 1
            return f"closetasktoken{self.counter:016d}"

    import task_file_writer

    try:
        # Rule agreement between the writer and the Console.
        assert TASK_CLOSE_TRANSITIONS == frozenset(
            {("DOING", "CLOSED"), ("FAILED", "CLOSED"), ("ON_HOLD", "CLOSED")}
        )
        assert TASK_CLOSE_TRANSITIONS <= TASK_STATUS_TRANSITIONS
        # task-0218: ON_HOLD -> CLOSED is a Close pair, never a Hold / Resume pair.
        assert not TASK_CLOSE_TRANSITIONS & TASK_HOLD_TRANSITIONS
        assert run_web_app.TASK_CLOSE_ACTIONS["close"] == (
            frozenset({"DOING", "FAILED", "ON_HOLD"}),
            "CLOSE TASK",
        )
        assert not set(run_web_app.TASK_CLOSE_ACTIONS) & (
            set(run_web_app.TASK_TRANSITION_ACTIONS) | set(run_web_app.TASK_HOLD_ACTIONS)
        )
        # task-0220: a run waiting for final approval names the two Discord commands on its card.
        final_record = f"qa:owner_final_review candidate={'a' * 40} baseline={'b' * 40} attempt=1"
        waiting_view = run_web_app.parse_task_view_text(
            "task-8631-waiting.md",
            task_bytes(
                "task-8631-waiting", "NEEDS_APPROVAL", "- source_command: `/task`",
                "- executed: `true`", "- success: `true`", f"- execution_summary: `{final_record}`",
            ).decode("utf-8"),
        )
        assert waiting_view["parse_state"] == "valid", waiting_view
        assert "/go task-8631-waiting accept" in waiting_view["next_action"]
        assert "/go task-8631-waiting reject" in waiting_view["next_action"]
        plain_view = run_web_app.parse_task_view_text(
            "task-8632-plain.md", task_bytes("task-8632-plain", "NEEDS_APPROVAL").decode("utf-8")
        )
        assert "/go" not in plain_view["next_action"]
        assert "wait_label" not in (waiting_view["execution"] or {})
        # task-0236: a run waiting on the Owner-review record (task-0233) names accept and
        # reject only, and the card labels the wait; the derived status stays "failed".
        owner_record = f"qa:qa_unverified_owner_review candidate={'a' * 40} baseline={'b' * 40} attempt=2"

        def owner_review_view(task_id: str, status: str, success: str, summary: str) -> dict:
            return run_web_app.parse_task_view_text(
                f"{task_id}.md",
                task_bytes(
                    task_id, status, "- source_command: `/task`",
                    "- executed: `true`", f"- success: `{success}`", f"- execution_summary: `{summary}`",
                ).decode("utf-8"),
            )

        owner_view = owner_review_view("task-8634-owner-review", "NEEDS_APPROVAL", "false", owner_record)
        assert owner_view["parse_state"] == "valid", owner_view
        assert owner_view["execution"] == {
            "status": "failed",
            "summary": owner_record,
            "wait_label": run_web_app.TASK_VIEW_OWNER_REVIEW_WAIT_LABEL,
        }
        assert "/go task-8634-owner-review accept" in owner_view["next_action"]
        assert "/go task-8634-owner-review reject" in owner_view["next_action"]
        for refused in ("/go task-8634-owner-review revise", "/go task-8634-owner-review recheck"):
            assert refused not in owner_view["next_action"]
        assert owner_view["next_action"] != run_web_app.TASK_VIEW_STATUS_RULES["NEEDS_APPROVAL"][2]
        assert run_web_app.task_failure_guidance(owner_view) is None
        # Not this wait: another status, a succeeded run, or a record that does not fullmatch.
        for task_id, status, success, summary in (
            ("task-8635-owner-failed", "FAILED", "false", owner_record),
            ("task-8636-owner-success", "NEEDS_APPROVAL", "true", owner_record),
            ("task-8637-owner-tail", "NEEDS_APPROVAL", "false", f"{owner_record} extra"),
            ("task-8638-owner-short", "NEEDS_APPROVAL", "false", "qa:qa_unverified_owner_review"),
        ):
            other_view = owner_review_view(task_id, status, success, summary)
            assert other_view["parse_state"] == "valid", other_view
            assert "wait_label" not in other_view["execution"], task_id
            assert other_view["next_action"] == run_web_app.TASK_VIEW_STATUS_RULES[status][2], task_id
        # A FAILED Task stopped before task-0233 keeps its Korean guidance and accept.
        legacy_guidance = run_web_app.task_failure_guidance(
            owner_review_view("task-8635-owner-failed", "FAILED", "false", owner_record)
        )
        assert legacy_guidance["known"] is True
        assert any("/go task-8635-owner-failed accept" in option for option in legacy_guidance["options"])
        rejected_record = f"owner:owner_rejected candidate={'a' * 40} baseline={'b' * 40} attempt=1"
        rejected_guidance = run_web_app.task_failure_guidance(
            {"parse_state": "valid", "status": "FAILED", "id": "task-8633-x", "source_command": "/task",
             "execution": {"summary": rejected_record}}
        )
        assert rejected_guidance["known"] is True and "거절" in rejected_guidance["meaning"]
        assert not any(" accept" in option for option in rejected_guidance["options"])
        assert "CLOSED" in run_web_app.TASK_ALLOWED_STATUSES
        assert "closed_reason" in run_web_app.TASK_VIEW_ALLOWED_FIELDS
        assert run_web_app.TASK_VIEW_STATUS_RULES["CLOSED"][0] == "closed"
        assert list(run_web_app.TASK_VIEW_STATUS_RULES)[-1] == "CLOSED"
        assert run_web_app.TASK_VIEW_GROUPS[-1] == ("closed", "Closed")

        # Writer: a manual DOING Task closes byte for byte, LF or CRLF, with or
        # without source_command, and the result is final.
        for task_id, extra in (
            ("task-8601-manual", ()),
            ("task-8602-manual-source", ("- source_command: `Owner decision`",)),
        ):
            path, before = write_task(task_id, "DOING", *extra)
            result = close_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status="DOING",
                closed_reason=reason,
                planned_updated_at=planned,
            )
            assert result == run_web_app.TaskStatusTransitionResult(
                "updated",
                task_id=task_id,
                previous_status="DOING",
                current_status="CLOSED",
                updated_at=planned,
                file_path=str(path.resolve()),
            ), result
            assert path.read_bytes() == closed_bytes(before)
            closed = path.read_bytes()
            for target in ("DOING", "DONE", "FAILED", "TODO", "ON_HOLD"):
                assert run_web_app.transition_task_file_status(
                    tasks_dir=tasks_dir,
                    task_id=task_id,
                    expected_digest=digest(closed),
                    current_status="CLOSED",
                    target_status=target,
                    planned_updated_at=planned,
                ).reason == "invalid_task_transition"
            assert path.read_bytes() == closed
        lf_path = tasks_dir / "task-8603-manual-lf.md"
        lf_before = task_bytes("task-8603-manual-lf", "DOING").replace(b"\r\n", b"\n")
        lf_path.write_bytes(lf_before)
        assert close_task_file(
            tasks_dir=tasks_dir,
            task_id="task-8603-manual-lf",
            expected_digest=digest(lf_before),
            current_status="DOING",
            closed_reason=reason,
            planned_updated_at=planned,
        ).result_type == "updated"
        assert lf_path.read_bytes() == closed_bytes(
            lf_before.replace(b"\n", b"\r\n")
        ).replace(b"\r\n", b"\n")

        # task-0206: a FAILED Task closes byte for byte, manual or Worker path,
        # and the generic and execution-result writers refuse that pair.
        for task_id, extra in (
            ("task-8605-failed-manual", ()),
            ("task-8606-failed-worker", ("- source_command: `/task`",)),
        ):
            path, before = write_task(task_id, "FAILED", *extra)
            assert run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status="FAILED",
                target_status="CLOSED",
                planned_updated_at=planned,
            ).reason == "close_transition_requires_close_writer"
            assert task_file_writer.record_task_execution_result(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                execution_fields={},
                current_status="FAILED",
                target_status="CLOSED",
                planned_updated_at=planned,
            ).reason == "close_transition_requires_close_writer"
            assert path.read_bytes() == before
            result = close_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status="FAILED",
                closed_reason=reason,
                planned_updated_at=planned,
            )
            assert result.result_type == "updated", result
            assert result.previous_status == "FAILED"
            assert result.current_status == "CLOSED"
            assert path.read_bytes() == closed_bytes(before, status="FAILED")

        # task-0218: an ON_HOLD Task closes byte for byte from either hold_from
        # value, hold_from goes in the same replace, and the generic writer
        # refuses that pair. A closed former ON_HOLD Task cannot be resumed.
        for task_id, hold_from in (
            ("task-8607-held-todo", "TODO"),
            ("task-8608-held-approval", "NEEDS_APPROVAL"),
        ):
            path, before = held_task(task_id, hold_from)
            assert run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status="ON_HOLD",
                target_status="CLOSED",
                planned_updated_at=planned,
            ).reason == "close_transition_requires_close_writer"
            assert task_file_writer.record_task_execution_result(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                execution_fields={},
                current_status="ON_HOLD",
                target_status="CLOSED",
                planned_updated_at=planned,
            ).reason == "close_transition_requires_close_writer"
            assert path.read_bytes() == before
            result = close_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status="ON_HOLD",
                closed_reason=reason,
                planned_updated_at=planned,
            )
            assert result.result_type == "updated", result
            assert result.previous_status == "ON_HOLD"
            assert result.current_status == "CLOSED"
            closed = path.read_bytes()
            assert closed == closed_held_bytes(before, hold_from)
            assert b"hold_from" not in closed
            assert task_file_writer.resume_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(closed),
                current_status="CLOSED",
                planned_updated_at=planned,
            ).reason == "invalid_task_transition"
            assert path.read_bytes() == closed
        # An ON_HOLD record without hold_from fails closed before anything is written.
        broken_path, broken_before = write_task("task-8609-held-broken", "ON_HOLD")
        assert close_task_file(
            tasks_dir=tasks_dir,
            task_id="task-8609-held-broken",
            expected_digest=digest(broken_before),
            current_status="ON_HOLD",
            closed_reason=reason,
            planned_updated_at=planned,
        ).reason == "task_file_invalid_hold_from_metadata"
        assert broken_path.read_bytes() == broken_before

        # Writer: every other status, a DOING Worker-path Task, a bad reason,
        # and a stale file are refused and leave the bytes as they were.
        for index, status in enumerate(
            ("TODO", "BLOCKED", "DONE", "NEEDS_APPROVAL"), start=1
        ):
            task_id = f"task-86{10 + index:02d}-close-refused"
            path, before = write_task(task_id, status)
            assert close_task_file(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=digest(before),
                current_status=status,
                closed_reason=reason,
                planned_updated_at=planned,
            ).reason == "invalid_task_transition"
            assert path.read_bytes() == before
        worker_path, worker_before = write_task(
            "task-8620-worker", "DOING", "- source_command: `/task`"
        )
        assert close_task_file(
            tasks_dir=tasks_dir,
            task_id="task-8620-worker",
            expected_digest=digest(worker_before),
            current_status="DOING",
            closed_reason=reason,
            planned_updated_at=planned,
        ).reason == "close_requires_manual_task"
        assert worker_path.read_bytes() == worker_before
        # The execution-result writer refuses the close pair too.
        exec_path, exec_before = write_task("task-8622-exec-close", "DOING")
        assert task_file_writer.record_task_execution_result(
            tasks_dir=tasks_dir,
            task_id="task-8622-exec-close",
            expected_digest=digest(exec_before),
            execution_fields={},
            current_status="DOING",
            target_status="CLOSED",
            planned_updated_at=planned,
        ).reason == "close_transition_requires_close_writer"
        assert exec_path.read_bytes() == exec_before
        bad_path, bad_before = write_task("task-8621-bad-reason", "DOING")
        for bad_reason in ("", " padded ", "a`b", "two\nlines", "x" * 501, None):
            assert close_task_file(
                tasks_dir=tasks_dir,
                task_id="task-8621-bad-reason",
                expected_digest=digest(bad_before),
                current_status="DOING",
                closed_reason=bad_reason,
                planned_updated_at=planned,
            ).reason == "invalid_closed_reason", bad_reason
        assert close_task_file(
            tasks_dir=tasks_dir,
            task_id="task-8621-bad-reason",
            expected_digest=digest(b"other"),
            current_status="DOING",
            closed_reason=reason,
            planned_updated_at=planned,
        ).reason == "task_changed_since_preview"
        assert bad_path.read_bytes() == bad_before

        # Parser: closed_reason is present exactly while the Task is CLOSED.
        for status, extra, valid in (
            ("CLOSED", (f"- closed_reason: `{reason}`",), True),
            ("CLOSED", (), False),
            ("CLOSED", ("- closed_reason: ``",), False),
            ("CLOSED", ("- closed_reason: ` padded`",), False),
            ("CLOSED", (f"- closed_reason: `{reason}`",) * 2, False),
            ("DONE", (f"- closed_reason: `{reason}`",), False),
            ("DOING", (f"- closed_reason: `{reason}`",), False),
        ):
            text = task_bytes("task-8630-parse", status, *extra).decode("utf-8")
            view = run_web_app.parse_task_view_text("task-8630-parse.md", text)
            writer_metadata, _error = run_web_app_writer_metadata(
                text.encode("utf-8"), "task-8630-parse.md"
            )
            assert (view["parse_state"] == "valid") is valid, (status, extra, view)
            assert (writer_metadata is not None) is valid, (status, extra)
            if valid:
                assert view["closed_reason"] == reason
                assert view["group_id"] == "closed"
        for leftover in tasks_dir.iterdir():
            leftover.unlink()

        # Console: Preview + Confirm for Close.
        registry = run_web_app.TaskTransitionRegistry(token_factory=TokenFactory())

        def preview(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            return run_web_app.preview_task_transition(
                payload,
                registry=registry,
                tasks_dir=tasks_dir,
                utc_now=lambda: planned,
            )

        def confirm(token: str, literal: str) -> tuple[int, dict[str, Any]]:
            return run_web_app.confirm_task_transition(
                {"token": token, "confirmation": literal},
                registry=registry,
                tasks_dir=tasks_dir,
            )

        doing_path, doing_before = write_task("task-8701-doing", "DOING")
        todo_path, todo_before = write_task("task-8702-todo", "TODO")
        worker_path, worker_before = write_task(
            "task-8703-worker", "DOING", "- source_command: `/task`"
        )
        # The reason is required for Close and refused for every other action.
        status, payload = preview({"task_id": "task-8701-doing", "action": "close"})
        assert status == HTTPStatus.BAD_REQUEST
        assert payload["error"] == "invalid_closed_reason"
        for bad_reason in ("", "   ", "a`b", "x" * 501, 7):
            status, payload = preview(
                {"task_id": "task-8701-doing", "action": "close", "closed_reason": bad_reason}
            )
            assert status == HTTPStatus.BAD_REQUEST, bad_reason
        status, payload = preview(
            {"task_id": "task-8701-doing", "action": "complete", "closed_reason": reason}
        )
        assert status == HTTPStatus.BAD_REQUEST
        assert payload["error"] == "task_transition_preview_accepts_task_id_and_action_only"
        status, payload = preview(
            {"task_id": "task-8701-doing", "action": "close", "closed_reason": reason, "target": "DONE"}
        )
        assert status == HTTPStatus.BAD_REQUEST
        # Only DOING or FAILED, and never a DOING Worker-path Task.
        status, payload = preview(
            {"task_id": "task-8702-todo", "action": "close", "closed_reason": reason}
        )
        assert status == HTTPStatus.CONFLICT
        assert payload["error"] == "task_status_transition_not_allowed"
        status, payload = preview(
            {"task_id": "task-8703-worker", "action": "close", "closed_reason": reason}
        )
        assert status == HTTPStatus.CONFLICT
        assert payload["error"] == "close_requires_manual_task"
        assert todo_path.read_bytes() == todo_before
        assert worker_path.read_bytes() == worker_before

        # The reason is normalized the way completion evidence is.
        status, payload = preview(
            {"task_id": "task-8701-doing", "action": "close", "closed_reason": f"  {reason}  "}
        )
        assert status == HTTPStatus.OK, payload
        assert payload["confirmation_literal"] == "CLOSE TASK"
        close_preview = payload["preview"]
        assert close_preview["current_state"] == "DOING"
        assert close_preview["proposed_state"] == "CLOSED"
        assert close_preview["transition"] == "DOING \u2192 CLOSED"
        assert close_preview["closed_reason"] == reason
        assert close_preview["reversible"] is False
        assert close_preview["notice"] == run_web_app.TASK_CLOSE_NOTICE
        assert close_preview["warning"] == run_web_app.TASK_CLOSE_WARNING
        assert close_preview["no_execution"] is True
        assert doing_path.read_bytes() == doing_before
        close_token = payload["token"]
        for wrong in ("COMPLETE TASK", "close task", "CLOSE"):
            status, payload = confirm(close_token, wrong)
            assert status == HTTPStatus.BAD_REQUEST
            assert payload["error"] == "exact_confirmation_required"
        assert doing_path.read_bytes() == doing_before
        status, payload = confirm(close_token, "CLOSE TASK")
        assert status == HTTPStatus.OK, payload
        assert payload["receipt"]["current_state"] == "CLOSED"
        assert payload["receipt"]["transition"] == "DOING \u2192 CLOSED"
        assert payload["receipt"]["closed_reason"] == reason
        assert payload["receipt"]["no_execution"] is True
        assert doing_path.read_bytes() == closed_bytes(doing_before)
        # The same token answers with the same receipt and writes nothing more.
        status, again = confirm(close_token, "CLOSE TASK")
        assert status == HTTPStatus.OK
        assert again["result_type"] == "already_updated"
        assert again["receipt"] == payload["receipt"]
        assert doing_path.read_bytes() == closed_bytes(doing_before)

        # A closed Task offers nothing: every action is refused.
        for action in ("start", "complete", "hold", "resume"):
            status, payload = preview({"task_id": "task-8701-doing", "action": action})
            assert status == HTTPStatus.CONFLICT, (action, payload)
        status, payload = preview(
            {"task_id": "task-8701-doing", "action": "close", "closed_reason": reason}
        )
        assert status == HTTPStatus.CONFLICT
        assert doing_path.read_bytes() == closed_bytes(doing_before)

        # task-0206: a FAILED Task closes, Worker path included, and the
        # Preview warns that kept attempt worktrees stay and /go no longer takes it.
        for task_id, extra in (
            ("task-8706-failed-worker", ("- source_command: `/task`",)),
            ("task-8707-failed-manual", ()),
        ):
            failed_path, failed_before = write_task(task_id, "FAILED", *extra)
            status, payload = preview(
                {"task_id": task_id, "action": "close", "closed_reason": reason}
            )
            assert status == HTTPStatus.OK, payload
            failed_preview = payload["preview"]
            assert failed_preview["transition"] == "FAILED \u2192 CLOSED"
            assert failed_preview["reversible"] is False
            assert failed_preview["warning"] == run_web_app.TASK_CLOSE_WARNING
            assert failed_path.read_bytes() == failed_before
            status, payload = confirm(payload["token"], "CLOSE TASK")
            assert status == HTTPStatus.OK, payload
            assert payload["receipt"]["transition"] == "FAILED \u2192 CLOSED"
            assert payload["receipt"]["closed_reason"] == reason
            assert failed_path.read_bytes() == closed_bytes(
                failed_before, status="FAILED"
            )
            for action in ("start", "complete", "hold", "resume"):
                status, payload = preview({"task_id": task_id, "action": action})
                assert status == HTTPStatus.CONFLICT, (action, payload)
            status, payload = preview(
                {"task_id": task_id, "action": "close", "closed_reason": reason}
            )
            assert status == HTTPStatus.CONFLICT, payload
            assert failed_path.read_bytes() == closed_bytes(
                failed_before, status="FAILED"
            )
        # task-0220: Hold on a Worker result waiting for final approval names /go, and
        # Hold then Resume leaves the status and the record as they were.
        final_summary = f"qa:owner_final_review candidate={'a' * 40} baseline={'b' * 40} attempt=1"
        waiting_path, _waiting_before = write_task(
            "task-8710-waiting", "NEEDS_APPROVAL", "- source_command: `/task`",
            "- executed: `true`", "- success: `true`", f"- execution_summary: `{final_summary}`",
        )
        status, payload = preview({"task_id": "task-8710-waiting", "action": "hold"})
        assert status == HTTPStatus.OK, payload
        assert payload["preview"]["approval_notice"] == run_web_app.TASK_HOLD_FINAL_REVIEW_NOTICE
        assert "/go accept" in payload["preview"]["approval_notice"]
        status, payload = confirm(payload["token"], "HOLD TASK")
        assert status == HTTPStatus.OK, payload
        status, payload = preview({"task_id": "task-8710-waiting", "action": "resume"})
        assert status == HTTPStatus.OK, payload
        status, payload = confirm(payload["token"], "RESUME TASK")
        assert status == HTTPStatus.OK, payload
        resumed_text = waiting_path.read_text(encoding="utf-8")
        assert "- status: `NEEDS_APPROVAL`" in resumed_text
        assert f"- execution_summary: `{final_summary}`" in resumed_text
        assert "hold_from" not in resumed_text
        # task-0236: Hold on a Worker result waiting on the Owner-review record (task-0233)
        # names /go accept or reject, never /approve; Hold and Resume keep the record.
        owner_summary = f"qa:qa_unverified_owner_review candidate={'a' * 40} baseline={'b' * 40} attempt=1"
        owner_path, _owner_before = write_task(
            "task-8711-owner-review", "NEEDS_APPROVAL", "- source_command: `/task`",
            "- executed: `true`", "- success: `false`", f"- execution_summary: `{owner_summary}`",
        )
        status, payload = preview({"task_id": "task-8711-owner-review", "action": "hold"})
        assert status == HTTPStatus.OK, payload
        assert payload["preview"]["approval_notice"] == run_web_app.TASK_HOLD_OWNER_REVIEW_NOTICE
        assert "/go accept" in payload["preview"]["approval_notice"]
        assert "/go reject" in payload["preview"]["approval_notice"]
        assert "only Discord /approve" not in payload["preview"]["approval_notice"]
        status, payload = confirm(payload["token"], "HOLD TASK")
        assert status == HTTPStatus.OK, payload
        status, payload = preview({"task_id": "task-8711-owner-review", "action": "resume"})
        assert status == HTTPStatus.OK, payload
        status, payload = confirm(payload["token"], "RESUME TASK")
        assert status == HTTPStatus.OK, payload
        owner_text = owner_path.read_text(encoding="utf-8")
        assert "- status: `NEEDS_APPROVAL`" in owner_text
        assert f"- execution_summary: `{owner_summary}`" in owner_text
        # The same record on a run that succeeded is not this wait: the plain notice stays.
        write_task(
            "task-8712-owner-review-success", "NEEDS_APPROVAL", "- source_command: `/task`",
            "- executed: `true`", "- success: `true`", f"- execution_summary: `{owner_summary}`",
        )
        status, payload = preview({"task_id": "task-8712-owner-review-success", "action": "hold"})
        assert status == HTTPStatus.OK, payload
        assert payload["preview"]["approval_notice"] == run_web_app.TASK_HOLD_APPROVAL_NOTICE

        # task-0218: an ON_HOLD Task closes from the Console too, and the
        # Preview warns that Resume can no longer return it.
        for task_id, hold_from in (
            ("task-8708-held-todo", "TODO"),
            ("task-8709-held-approval", "NEEDS_APPROVAL"),
        ):
            held_path, held_before = held_task(task_id, hold_from)
            status, payload = preview(
                {"task_id": task_id, "action": "close", "closed_reason": reason}
            )
            assert status == HTTPStatus.OK, payload
            held_preview = payload["preview"]
            assert held_preview["transition"] == "ON_HOLD \u2192 CLOSED"
            assert held_preview["reversible"] is False
            assert held_preview["warning"] == run_web_app.TASK_CLOSE_WARNING
            assert held_preview["notice"] == run_web_app.TASK_CLOSE_NOTICE
            assert "removes hold_from from an ON_HOLD Task" in held_preview["notice"]
            assert held_path.read_bytes() == held_before
            status, payload = confirm(payload["token"], "CLOSE TASK")
            assert status == HTTPStatus.OK, payload
            assert payload["receipt"]["transition"] == "ON_HOLD \u2192 CLOSED"
            assert payload["receipt"]["closed_reason"] == reason
            assert held_path.read_bytes() == closed_held_bytes(held_before, hold_from)
            for action in ("start", "complete", "hold", "resume"):
                status, payload = preview({"task_id": task_id, "action": action})
                assert status == HTTPStatus.CONFLICT, (action, payload)
            assert held_path.read_bytes() == closed_held_bytes(held_before, hold_from)
        warning = run_web_app.TASK_CLOSE_WARNING
        assert "FAILED Task" in warning
        assert "kept Worker attempt worktrees in place" in warning
        assert "/go retry, resume and accept no longer take it" in warning
        assert "an ON_HOLD Task" in warning
        assert "Closing an ON_HOLD Task removes hold_from" in warning
        assert "Resume can no longer return it" in warning

        # A file changed after Preview is never written.
        stale_path, stale_before = write_task("task-8704-stale", "DOING")
        status, payload = preview(
            {"task_id": "task-8704-stale", "action": "close", "closed_reason": reason}
        )
        assert status == HTTPStatus.OK
        stale_path.write_bytes(stale_before.replace(b"may close", b"edited"))
        status, payload = confirm(payload["token"], "CLOSE TASK")
        assert status == HTTPStatus.CONFLICT
        assert payload["error"] == "task_changed_since_preview"
        assert b"- status: `DOING`" in stale_path.read_bytes()

        # An expired Close token is refused and writes nothing.
        clock = {"now": 1000.0}
        expiring = run_web_app.TaskTransitionRegistry(
            clock=lambda: clock["now"], token_factory=TokenFactory()
        )
        expire_path, expire_before = write_task("task-8705-expire", "DOING")
        status, payload = run_web_app.preview_task_transition(
            {"task_id": "task-8705-expire", "action": "close", "closed_reason": reason},
            registry=expiring,
            tasks_dir=tasks_dir,
            utc_now=lambda: planned,
        )
        assert status == HTTPStatus.OK, payload
        clock["now"] += run_web_app.TASK_TRANSITION_TOKEN_TTL_SECONDS
        status, payload = run_web_app.confirm_task_transition(
            {"token": payload["token"], "confirmation": "CLOSE TASK"},
            registry=expiring,
            tasks_dir=tasks_dir,
        )
        assert status == HTTPStatus.NOT_FOUND
        assert payload["error"] == "invalid_or_expired_task_transition_token"
        assert expire_path.read_bytes() == expire_before

        # The page: Close appears only for a manual DOING Task, a FAILED Task
        # or an ON_HOLD Task (task-0218), with its own reason input, and sends
        # closed_reason only for Close.
        app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(encoding="utf-8")
        assert '(view.status === "DOING" && view.source_command !== "/task")' in app_js
        assert '|| view.status === "FAILED"' in app_js
        assert '|| view.status === "ON_HOLD");' in app_js
        assert 'data-task-action="close">Close Task</button>' in app_js
        assert 'class="closed-reason-input"' in app_js
        assert '"CLOSE TASK": "Confirm Close"' in app_js
        assert "request.closed_reason = input?.value" in app_js
        assert "body: JSON.stringify(request)," in app_js
    finally:
        shutil.rmtree(fixture_root, ignore_errors=True)
    assert not fixture_root.exists()


def run_web_app_writer_metadata(raw: bytes, file_name: str) -> tuple[Any, Any]:
    """The writer's own header parser, for the parser-agreement checks above."""

    import task_file_writer

    return task_file_writer._transition_metadata(raw, file_name)


def _test_task_transition_vertical_slice() -> None:
    fixture_root = run_web_app.REPO_ROOT / "task-transition-test-fixture"
    resolved_fixture = fixture_root.resolve()
    assert resolved_fixture.parent == run_web_app.REPO_ROOT.resolve()
    assert not fixture_root.exists()

    watched_roots = (
        run_web_app.REPO_ROOT / "memory" / "tasks",
        run_web_app.REPO_ROOT / "reports",
    )

    def artifact_snapshot() -> tuple[tuple[str, int, int], ...]:
        snapshot: list[tuple[str, int, int]] = []
        for root in watched_roots:
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    stat_result = path.stat()
                    snapshot.append(
                        (
                            path.relative_to(run_web_app.REPO_ROOT).as_posix(),
                            stat_result.st_size,
                            stat_result.st_mtime_ns,
                        )
                    )
        return tuple(snapshot)

    before_artifacts = artifact_snapshot()
    before_overview_tasks = run_web_app.overview_payload()["tasks"]
    # task-0116: the selection-scope block below borrows the production Task
    # discovery source so it exercises the real selection rule. Both handles
    # are saved here and restored in this function's finally, so a failed
    # assertion inside the block cannot leak the patch into later tests.
    scope_original_lookup = run_web_app.overview_directory_by_key
    scope_original_tasks_dir = run_web_app.CREATE_LOCAL_TASKS_DIR
    fixture_root.mkdir()
    tasks_dir = fixture_root / "tasks"
    tasks_dir.mkdir()

    def task_bytes(
        task_id: str,
        status: str,
        *,
        title: str = "Fixture Task",
        summary: str = "Fixture summary",
        updated_at: str = "2026-07-23 10:00 UTC",
        newline: str = "\r\n",
        extra_lines: tuple[str, ...] = (),
    ) -> bytes:
        # task-0173: a valid ON_HOLD record carries hold_from, so the fixture
        # gives it one unless the case supplies its own lines.
        hold_lines = (
            ("- hold_from: `TODO`",)
            if status == "ON_HOLD" and not extra_lines
            else ()
        ) + (
            # task-0180: likewise a valid CLOSED record carries closed_reason.
            ("- closed_reason: `fixture close`",)
            if status == "CLOSED" and not extra_lines
            else ()
        )
        return (
            newline.join(
                [
                    f"# {task_id}",
                    "",
                    f"- id: `{task_id}`",
                    f"- title: `{title}`",
                    f"- status: `{status}`",
                    *hold_lines,
                    "- repo: `jarvis-core`",
                    "- created_at: `2026-07-23 09:00 UTC`",
                    f"- updated_at: `{updated_at}`",
                    f"- summary: `{summary}`",
                    *extra_lines,
                ]
            )
            + newline
        ).encode("utf-8")

    def write_task(
        task_id: str,
        status: str,
        **kwargs: Any,
    ) -> tuple[Path, bytes]:
        path = tasks_dir / f"{task_id}.md"
        raw = task_bytes(task_id, status, **kwargs)
        path.write_bytes(raw)
        return path, raw

    class TokenFactory:
        def __init__(self, prefix: str = "tasktransitiontoken") -> None:
            self.prefix = prefix
            self.counter = 0

        def __call__(self) -> str:
            self.counter += 1
            return f"{self.prefix}{self.counter:016d}"

    class FakeClock:
        def __init__(self) -> None:
            self.value = 1000.0

        def __call__(self) -> float:
            return self.value

    class FailingBinaryFile:
        def __init__(self, path: Path, stage: str) -> None:
            self.file = path.open("xb")
            self.stage = stage

        @property
        def closed(self) -> bool:
            return self.file.closed

        def write(self, data: bytes) -> int:
            if self.stage == "write":
                raise OSError("injected write failure")
            return self.file.write(data)

        def flush(self) -> None:
            if self.stage == "flush":
                raise OSError("injected flush failure")
            self.file.flush()

        def fileno(self) -> int:
            return self.file.fileno()

        def close(self) -> None:
            self.file.close()
            if self.stage == "close":
                raise OSError("injected close failure")

    try:
        writer_path, writer_before = write_task("task-7001-writer", "TODO")
        planned_start = "2026-07-23 10:30 UTC"
        start_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7001-writer",
            expected_digest=hashlib.sha256(writer_before).hexdigest(),
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
            _temp_token_factory=lambda: "a" * 16,
        )
        assert start_result.result_type == "updated"
        start_bytes = writer_path.read_bytes()
        assert start_bytes == writer_before.replace(
            b"- status: `TODO`",
            b"- status: `DOING`",
            1,
        ).replace(
            b"- updated_at: `2026-07-23 10:00 UTC`",
            b"- updated_at: `2026-07-23 10:30 UTC`",
            1,
        )
        assert start_bytes.count(b"\r\n") == writer_before.count(b"\r\n")

        planned_complete = "2026-07-23 11:00 UTC"
        complete_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7001-writer",
            expected_digest=hashlib.sha256(start_bytes).hexdigest(),
            current_status="DOING",
            target_status="DONE",
            planned_updated_at=planned_complete,
            _temp_token_factory=lambda: "b" * 16,
        )
        assert complete_result.result_type == "updated"
        complete_bytes = writer_path.read_bytes()
        assert complete_bytes == start_bytes.replace(
            b"- status: `DOING`",
            b"- status: `DONE`",
            1,
        ).replace(
            b"- updated_at: `2026-07-23 10:30 UTC`",
            b"- updated_at: `2026-07-23 11:00 UTC`",
            1,
        )

        all_statuses = (
            "TODO",
            "DOING",
            "BLOCKED",
            "ON_HOLD",
            "DONE",
            "FAILED",
            "NEEDS_APPROVAL",
            "CLOSED",
        )
        # task-0052 widened task_file_writer.TASK_STATUS_TRANSITIONS so the
        # Discord approval path can use this durable writer instead of a bare
        # write_text(). This stays an explicit contract test - the set is
        # spelled out rather than imported - so any further widening has to
        # be made deliberately here too. task-0173 added the four ON_HOLD
        # pairs, which only the Hold / Resume writers apply. task-0180 added
        # DOING -> CLOSED, which only the Close writer applies. task-0206 added
        # FAILED -> CLOSED and task-0218 ON_HOLD -> CLOSED, both Close-only.
        official_transitions = frozenset(
            {
                ("TODO", "DOING"),
                ("DOING", "DONE"),
                ("NEEDS_APPROVAL", "DOING"),
                ("NEEDS_APPROVAL", "FAILED"),
                ("DOING", "FAILED"),
                ("FAILED", "TODO"),
                ("TODO", "ON_HOLD"),
                ("NEEDS_APPROVAL", "ON_HOLD"),
                ("ON_HOLD", "TODO"),
                ("ON_HOLD", "NEEDS_APPROVAL"),
                ("DOING", "CLOSED"),
                ("FAILED", "CLOSED"),
                ("ON_HOLD", "CLOSED"),
                # task-0220: only with the run's execution record, in the Discord bot.
                ("DOING", "NEEDS_APPROVAL"),
            }
        )
        close_transitions = frozenset(
            {("DOING", "CLOSED"), ("FAILED", "CLOSED"), ("ON_HOLD", "CLOSED")}
        )
        hold_transitions = frozenset(
            pair
            for pair in official_transitions
            if "ON_HOLD" in pair and pair not in close_transitions
        )
        # task-0101: spelling the set out only works if something checks it
        # against the writer's own constant. Nothing did, so the two could
        # drift apart in silence - the way the status vocabulary sat out of
        # sync until task-0098. The count keeps a coordinated shrink of both
        # sides from passing quietly.
        assert official_transitions == TASK_STATUS_TRANSITIONS
        assert len(official_transitions) == 14
        assert hold_transitions == TASK_HOLD_TRANSITIONS
        assert len(hold_transitions) == 4
        assert close_transitions == TASK_CLOSE_TRANSITIONS
        # task-0180: CLOSED is final; nothing leaves it.
        assert not any(source == "CLOSED" for source, _target in official_transitions)
        # The generic writer refuses the close pair: written there, closed_reason
        # would be missing.
        # task-0220: a wait is written only with the run's record.
        awaiting_path, awaiting_before = write_task("task-7004-generic-awaiting", "DOING")
        assert run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7004-generic-awaiting",
            expected_digest=hashlib.sha256(awaiting_before).hexdigest(),
            current_status="DOING",
            target_status="NEEDS_APPROVAL",
            planned_updated_at=planned_complete,
        ).reason == "awaiting_transition_requires_execution_record"
        assert awaiting_path.read_bytes() == awaiting_before
        awaiting_path.unlink()
        generic_path, generic_before = write_task("task-7003-generic-close", "DOING")
        assert run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7003-generic-close",
            expected_digest=hashlib.sha256(generic_before).hexdigest(),
            current_status="DOING",
            target_status="CLOSED",
            planned_updated_at=planned_complete,
        ) == run_web_app.TaskStatusTransitionResult(
            "hold",
            "close_transition_requires_close_writer",
        )
        assert generic_path.read_bytes() == generic_before
        generic_path.unlink()
        # task-0173 (E2): a run may still be working on a DOING Task, so it can
        # never be held.
        assert ("DOING", "ON_HOLD") not in official_transitions
        # The generic writer refuses the hold pairs: written there, hold_from
        # would fall out of step with the status.
        for source_status, target_status in sorted(hold_transitions):
            generic_path, generic_before = write_task(
                "task-7002-generic-hold", source_status
            )
            assert run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id="task-7002-generic-hold",
                expected_digest=hashlib.sha256(generic_before).hexdigest(),
                current_status=source_status,
                target_status=target_status,
                planned_updated_at=planned_complete,
            ) == run_web_app.TaskStatusTransitionResult(
                "hold",
                "hold_transition_requires_hold_writer",
            )
            assert generic_path.read_bytes() == generic_before
            generic_path.unlink()
        for source_status in all_statuses:
            for target_status in all_statuses:
                if (source_status, target_status) in official_transitions:
                    continue
                invalid_result = run_web_app.transition_task_file_status(
                    tasks_dir=tasks_dir,
                    task_id="task-7001-writer",
                    expected_digest=hashlib.sha256(complete_bytes).hexdigest(),
                    current_status=source_status,
                    target_status=target_status,
                    planned_updated_at=planned_complete,
                )
                assert invalid_result == run_web_app.TaskStatusTransitionResult(
                    "hold",
                    "invalid_task_transition",
                )

        # task-0101: every official pair is also exercised positively, on a
        # real file, rather than only skipped by the rejection loop above.
        # Four of the six - the approval-path transitions - were asserted
        # nowhere in any regression suite before this, so dropping one from
        # the writer's constant left every suite green.
        planned_positive = "2026-07-23 12:00 UTC"
        # task-0173: the hold pairs go through their own writers, positively
        # here: Hold writes hold_from after status, Resume returns to exactly
        # that status and removes it, and nothing else in the file moves.
        for index, (source_status, target_status) in enumerate(
            sorted(hold_transitions),
            start=7151,
        ):
            hold_id = f"task-{index:04d}-positive-hold"
            plain_status = target_status if source_status == "ON_HOLD" else source_status
            hold_path, plain_before = write_task(hold_id, plain_status)
            held_bytes = plain_before.replace(
                f"- status: `{plain_status}`\r\n".encode("utf-8"),
                f"- status: `ON_HOLD`\r\n- hold_from: `{plain_status}`\r\n".encode("utf-8"),
                1,
            ).replace(
                b"- updated_at: `2026-07-23 10:00 UTC`",
                f"- updated_at: `{planned_positive}`".encode("utf-8"),
                1,
            )
            if source_status == "ON_HOLD":
                hold_path.write_bytes(held_bytes)
                resume_result = resume_task_file(
                    tasks_dir=tasks_dir,
                    task_id=hold_id,
                    expected_digest=hashlib.sha256(held_bytes).hexdigest(),
                    current_status="ON_HOLD",
                    planned_updated_at="2026-07-23 10:00 UTC",
                )
                assert resume_result.result_type == "updated", resume_result
                assert resume_result.current_status == target_status
                assert hold_path.read_bytes() == plain_before
            else:
                hold_result = hold_task_file(
                    tasks_dir=tasks_dir,
                    task_id=hold_id,
                    expected_digest=hashlib.sha256(plain_before).hexdigest(),
                    current_status=source_status,
                    planned_updated_at=planned_positive,
                )
                assert hold_result.result_type == "updated", hold_result
                assert hold_result.current_status == "ON_HOLD"
                assert hold_path.read_bytes() == held_bytes
        for index, (source_status, target_status) in enumerate(
            # task-0220: the wait is written only with its execution record, checked below.
            sorted(official_transitions - hold_transitions - close_transitions - {("DOING", "NEEDS_APPROVAL")}),
            start=7101,
        ):
            positive_id = f"task-{index:04d}-positive-transition"
            positive_path, positive_before = write_task(
                positive_id,
                source_status,
            )
            positive_result = run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id=positive_id,
                expected_digest=hashlib.sha256(positive_before).hexdigest(),
                current_status=source_status,
                target_status=target_status,
                planned_updated_at=planned_positive,
            )
            assert positive_result.result_type == "updated", (
                source_status,
                target_status,
                positive_result,
            )
            positive_after = positive_path.read_bytes()
            assert positive_after == positive_before.replace(
                f"- status: `{source_status}`".encode("utf-8"),
                f"- status: `{target_status}`".encode("utf-8"),
                1,
            ).replace(
                b"- updated_at: `2026-07-23 10:00 UTC`",
                f"- updated_at: `{planned_positive}`".encode("utf-8"),
                1,
            )
            assert positive_after.count(b"\r\n") == positive_before.count(b"\r\n")

        # task-0103: the Actionable Task View is a capped selection, not the
        # backlog, and the write surface is scoped to it. A Task that parses
        # fine but falls outside OVERVIEW_MAX_ITEMS_PER_DIRECTORY has to stay
        # unreachable from Start, Complete and Record Completion Evidence.
        # Nothing asserted that, and widening the selection can only add
        # selectable Tasks, so every such widening left the suite green.
        #
        # The same eleven records carry the second contract: Record Completion
        # Evidence is DOING-only and was checked against a TODO record alone,
        # so admitting one more status also passed. The in-view statuses cover
        # the whole vocabulary, which makes an eighth status fail here.
        scope_dir = fixture_root / "selection-scope"
        scope_dir.mkdir()
        scope_statuses = (
            "BLOCKED",
            "ON_HOLD",
            "DONE",
            "FAILED",
            "NEEDS_APPROVAL",
            "DOING",
            "TODO",
            "TODO",
            "TODO",
            "CLOSED",
        )
        assert (
            len(scope_statuses) == run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY
        )
        assert set(scope_statuses) == set(run_web_app.TASK_VIEW_STATUS_RULES)
        scope_in_view: list[tuple[str, str]] = []
        for offset, scope_status in enumerate(scope_statuses):
            scope_id = f"task-72{offset:02d}-in-view"
            scope_path = scope_dir / f"{scope_id}.md"
            scope_path.write_bytes(task_bytes(scope_id, scope_status))
            # explicit descending mtimes keep the ordering independent of the
            # filesystem's timestamp resolution
            scope_stamp = 2_000_000 - offset
            os.utime(scope_path, (scope_stamp, scope_stamp))
            scope_in_view.append((scope_id, scope_status))
        outside_id = "task-7299-outside-view"
        outside_path = scope_dir / f"{outside_id}.md"
        # task-0116: selection ranks by task_view_sort_key, not file mtime, so
        # "outside" means lowest priority rather than oldest file. CLOSED is the
        # lowest display_rank (task-0180; DONE before it) and this record loses
        # the path tie-break to the in-view CLOSED, which puts it at position
        # eleven. A TODO here would outrank that in-view CLOSED and be selected.
        #
        # Its mtime is the newest in the directory on purpose. That makes the
        # record inside the view under the pre-task-0114 rule and outside it
        # under the current one, so the assertions below fail if production
        # ever goes back to capping by file recency.
        outside_path.write_bytes(task_bytes(outside_id, "CLOSED"))
        os.utime(outside_path, (3_000_000, 3_000_000))
        outside_before = outside_path.read_bytes()

        # task-0116: point the production Task discovery at this fixture and
        # make it the canonical tasks directory, so every call below takes
        # selected_task_transition_items' default branch - the one
        # /api/overview actually uses. Before this the block ran the
        # non-default branch, which still caps by file mtime, so it was
        # pinning a selection rule task-0114 had already replaced.
        scope_mapping = dict(scope_original_lookup())
        scope_mapping["memory_tasks"] = {
            "key": "memory_tasks",
            "label": "Tasks",
            "path": scope_dir.relative_to(run_web_app.REPO_ROOT).as_posix(),
        }
        run_web_app.overview_directory_by_key = lambda: scope_mapping
        run_web_app.CREATE_LOCAL_TASKS_DIR = scope_dir

        scope_selected = run_web_app.selected_task_transition_items(
            tasks_dir=scope_dir,
        )
        assert (
            len(scope_selected) == run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY
        )
        assert all(
            item["task_view"]["parse_state"] == "valid"
            for item in scope_selected
        )
        scope_selected_ids = {
            Path(item["path"]).stem for item in scope_selected
        }
        assert scope_selected_ids == {
            scope_id for scope_id, _status in scope_in_view
        }
        assert outside_id not in scope_selected_ids

        # task-0116: the excluded record is CLOSED and so is an in-view one. The
        # in-view CLOSED answers 409 because it was selected and its status is
        # wrong; the excluded CLOSED answers 404 because it was never selected.
        # Same status, different gate - that is what proves the 404 below is
        # the selection gate rather than a status or path error.
        in_view_done = next(
            scope_id
            for scope_id, scope_status in scope_in_view
            if scope_status == "CLOSED"
        )
        in_view_done_start = run_web_app.preview_task_transition(
            {"task_id": in_view_done, "action": "start"},
            registry=run_web_app.TaskTransitionRegistry(
                token_factory=TokenFactory("scopeinviewdone"),
            ),
            tasks_dir=scope_dir,
        )
        assert in_view_done_start[0] == HTTPStatus.CONFLICT
        assert in_view_done_start[1]["error"] == (
            "task_status_transition_not_allowed"
        )

        # an in-view TODO is startable, so the view itself blocks nothing
        in_view_todo = next(
            scope_id
            for scope_id, scope_status in scope_in_view
            if scope_status == "TODO"
        )
        in_view_start = run_web_app.preview_task_transition(
            {"task_id": in_view_todo, "action": "start"},
            registry=run_web_app.TaskTransitionRegistry(
                token_factory=TokenFactory("scopeinview"),
            ),
            tasks_dir=scope_dir,
        )
        assert in_view_start[0] == HTTPStatus.OK

        for scope_action in ("start", "complete"):
            outside_transition = run_web_app.preview_task_transition(
                {"task_id": outside_id, "action": scope_action},
                registry=run_web_app.TaskTransitionRegistry(
                    token_factory=TokenFactory("scopeoutside"),
                ),
                tasks_dir=scope_dir,
            )
            assert outside_transition[0] == HTTPStatus.NOT_FOUND, scope_action
            assert outside_transition[1]["error"] == (
                "task_not_found_in_actionable_view"
            ), scope_action

        outside_evidence = run_web_app.preview_completion_evidence(
            {"task_id": outside_id, "completion_evidence": "proof"},
            registry=run_web_app.CompletionEvidenceRegistry(
                token_factory=TokenFactory("scopeoutsideevidence"),
            ),
            tasks_dir=scope_dir,
        )
        assert outside_evidence[0] == HTTPStatus.NOT_FOUND
        assert outside_evidence[1]["error"] == (
            "completion_evidence_task_not_found_in_actionable_view"
        )
        assert outside_path.read_bytes() == outside_before

        for scope_id, scope_status in scope_in_view:
            if scope_status == "DOING":
                continue
            scope_path = scope_dir / f"{scope_id}.md"
            scope_before = scope_path.read_bytes()
            not_doing_result = run_web_app.preview_completion_evidence(
                {"task_id": scope_id, "completion_evidence": "proof"},
                registry=run_web_app.CompletionEvidenceRegistry(
                    token_factory=TokenFactory("scopenotdoing"),
                ),
                tasks_dir=scope_dir,
            )
            assert not_doing_result[0] == HTTPStatus.CONFLICT, scope_status
            assert not_doing_result[1]["error"] == (
                "completion_evidence_task_not_doing"
            ), scope_status
            assert scope_path.read_bytes() == scope_before

        traversal_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="../escape",
            expected_digest="0" * 64,
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
        )
        assert traversal_result.reason == "invalid_task_id"

        duplicate_path, duplicate_raw = write_task(
            "task-7002-duplicate",
            "TODO",
            extra_lines=("- status: `TODO`",),
        )
        duplicate_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7002-duplicate",
            expected_digest=hashlib.sha256(duplicate_raw).hexdigest(),
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
        )
        assert duplicate_result.reason == "task_file_duplicate_metadata"
        assert duplicate_path.read_bytes() == duplicate_raw

        def assert_transition_grammar_rejected(
            task_id: str,
            raw: bytes,
            expected_reason: str,
        ) -> None:
            grammar_path = tasks_dir / f"{task_id}.md"
            grammar_path.write_bytes(raw)
            try:
                parsed = run_web_app.parse_task_view_text(
                    grammar_path.name,
                    raw.decode("utf-8", errors="strict"),
                )
            except UnicodeDecodeError:
                assert expected_reason == "task_file_invalid_utf8"
            else:
                assert parsed is not None
                assert parsed["parse_state"] != "valid"
            grammar_result = run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=hashlib.sha256(raw).hexdigest(),
                current_status="TODO",
                target_status="DOING",
                planned_updated_at=planned_start,
            )
            assert grammar_result == run_web_app.TaskStatusTransitionResult(
                "hold",
                expected_reason,
            )
            assert grammar_path.read_bytes() == raw

        grammar_cases: list[tuple[str, bytes, str]] = []

        missing_id = "task-7020-missing"
        missing_raw = task_bytes(missing_id, "TODO").replace(
            f"- title: `Fixture Task`\r\n".encode(),
            b"",
            1,
        )
        grammar_cases.append(
            (missing_id, missing_raw, "task_file_missing_metadata")
        )

        malformed_id = "task-7021-malformed"
        malformed_raw = task_bytes(malformed_id, "TODO").replace(
            b"- title: `Fixture Task`",
            b"- title: Fixture Task",
            1,
        )
        grammar_cases.append(
            (malformed_id, malformed_raw, "task_file_invalid_metadata")
        )

        unsupported_id = "task-7022-unsupported"
        unsupported_raw = task_bytes(
            unsupported_id,
            "TODO",
            extra_lines=("- owner: `local`",),
        )
        grammar_cases.append(
            (
                unsupported_id,
                unsupported_raw,
                "task_file_unsupported_metadata",
            )
        )

        invalid_id = "task-7023-invalid-id"
        invalid_id_raw = task_bytes(invalid_id, "TODO").replace(
            f"- id: `{invalid_id}`".encode(),
            b"- id: `bad`",
            1,
        )
        grammar_cases.append(
            (invalid_id, invalid_id_raw, "task_file_invalid_id")
        )

        path_mismatch_id = "task-7024-path-mismatch"
        path_mismatch_raw = task_bytes(path_mismatch_id, "TODO").replace(
            f"- id: `{path_mismatch_id}`".encode(),
            b"- id: `task-9998-other`",
            1,
        )
        grammar_cases.append(
            (
                path_mismatch_id,
                path_mismatch_raw,
                "task_id_path_mismatch",
            )
        )

        invalid_status_id = "task-7025-invalid-status"
        invalid_status_raw = task_bytes(
            invalid_status_id,
            "UNKNOWN",
        )
        grammar_cases.append(
            (
                invalid_status_id,
                invalid_status_raw,
                "task_file_invalid_status",
            )
        )

        invalid_created_id = "task-7026-invalid-created"
        invalid_created_raw = task_bytes(invalid_created_id, "TODO").replace(
            b"- created_at: `2026-07-23 09:00 UTC`",
            b"- created_at: `2026-07-23T09:00:00Z`",
            1,
        )
        grammar_cases.append(
            (
                invalid_created_id,
                invalid_created_raw,
                "task_file_invalid_updated_at",
            )
        )

        invalid_updated_id = "task-7027-invalid-updated"
        invalid_updated_raw = task_bytes(
            invalid_updated_id,
            "TODO",
            updated_at="2026-07-23 9:00 UTC",
        )
        grammar_cases.append(
            (
                invalid_updated_id,
                invalid_updated_raw,
                "task_file_invalid_updated_at",
            )
        )

        for number, field_name, original, oversized in (
            (7028, "title", "Fixture Task", "T" * 121),
            (7029, "repo", "jarvis-core", "r" * 81),
            (7030, "summary", "Fixture summary", "S" * 501),
        ):
            task_id = f"task-{number:04d}-{field_name}-limit"
            oversized_raw = task_bytes(task_id, "TODO").replace(
                f"- {field_name}: `{original}`".encode(),
                f"- {field_name}: `{oversized}`".encode(),
                1,
            )
            grammar_cases.append(
                (task_id, oversized_raw, "task_file_field_too_long")
            )

        empty_title_id = "task-7031-empty-title"
        empty_title_raw = task_bytes(
            empty_title_id,
            "TODO",
            title="   ",
        )
        grammar_cases.append(
            (empty_title_id, empty_title_raw, "task_file_invalid_text")
        )

        control_title_id = "task-7032-control-title"
        control_title_raw = task_bytes(
            control_title_id,
            "TODO",
            title="Unsafe\x00title",
        )
        grammar_cases.append(
            (control_title_id, control_title_raw, "task_file_invalid_text")
        )

        empty_optional_id = "task-7033-empty-optional"
        empty_optional_raw = task_bytes(
            empty_optional_id,
            "TODO",
            extra_lines=("- source_command: ``",),
        )
        grammar_cases.append(
            (empty_optional_id, empty_optional_raw, "task_file_invalid_text")
        )

        long_optional_id = "task-7034-long-optional"
        long_optional_raw = task_bytes(
            long_optional_id,
            "TODO",
            extra_lines=(f"- execution_request: `{'x' * 501}`",),
        )
        grammar_cases.append(
            (
                long_optional_id,
                long_optional_raw,
                "task_file_field_too_long",
            )
        )

        invalid_boolean_id = "task-7035-invalid-boolean"
        invalid_boolean_raw = task_bytes(
            invalid_boolean_id,
            "TODO",
            extra_lines=("- execution_candidate: `yes`",),
        )
        grammar_cases.append(
            (
                invalid_boolean_id,
                invalid_boolean_raw,
                "task_file_invalid_text",
            )
        )

        invalid_optional_time_id = "task-7036-invalid-optional-time"
        invalid_optional_time_raw = task_bytes(
            invalid_optional_time_id,
            "TODO",
            extra_lines=("- execution_updated_at: `yesterday`",),
        )
        grammar_cases.append(
            (
                invalid_optional_time_id,
                invalid_optional_time_raw,
                "task_file_invalid_updated_at",
            )
        )

        invalid_utf8_id = "task-7037-invalid-utf8"
        invalid_utf8_raw = task_bytes(invalid_utf8_id, "TODO").replace(
            b"Fixture summary",
            b"Fixture \xff summary",
            1,
        )
        grammar_cases.append(
            (
                invalid_utf8_id,
                invalid_utf8_raw,
                "task_file_invalid_utf8",
            )
        )

        for task_id, raw, expected_reason in grammar_cases:
            assert_transition_grammar_rejected(
                task_id,
                raw,
                expected_reason,
            )

        optional_id = "task-7038-valid-optional"
        optional_path, optional_raw = write_task(
            optional_id,
            "TODO",
            extra_lines=(
                "- source_command: `Start this task`",
                "- execution_request: `Review the implementation`",
                "- execution_result: `No execution performed`",
                "- execution_summary: `Status-only transition`",
                "- execution_candidate: `true`",
                "- executed: `false`",
                "- success: `true`",
                "- dry_run: `false`",
                "- execution_updated_at: `2026-07-23 10:15 UTC`",
            ),
        )
        parsed_optional = run_web_app.parse_task_view_text(
            optional_path.name,
            optional_raw.decode("utf-8", errors="strict"),
        )
        assert parsed_optional is not None
        assert parsed_optional["parse_state"] == "valid"
        optional_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id=optional_id,
            expected_digest=hashlib.sha256(optional_raw).hexdigest(),
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
            _temp_token_factory=lambda: "e" * 16,
        )
        assert optional_result.result_type == "updated"
        assert optional_path.read_bytes() == optional_raw.replace(
            b"- status: `TODO`",
            b"- status: `DOING`",
            1,
        ).replace(
            b"- updated_at: `2026-07-23 10:00 UTC`",
            b"- updated_at: `2026-07-23 10:30 UTC`",
            1,
        )

        empty_optional_time_id = "task-7039-empty-optional-time"
        empty_optional_time_path, empty_optional_time_raw = write_task(
            empty_optional_time_id,
            "TODO",
            extra_lines=("- execution_updated_at: ``",),
        )
        parsed_empty_optional_time = run_web_app.parse_task_view_text(
            empty_optional_time_path.name,
            empty_optional_time_raw.decode("utf-8", errors="strict"),
        )
        assert parsed_empty_optional_time is not None
        assert parsed_empty_optional_time["parse_state"] == "valid"
        empty_optional_time_result = (
            run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id=empty_optional_time_id,
                expected_digest=hashlib.sha256(
                    empty_optional_time_raw
                ).hexdigest(),
                current_status="TODO",
                target_status="DOING",
                planned_updated_at=planned_start,
                _temp_token_factory=lambda: "f" * 16,
            )
        )
        assert empty_optional_time_result.result_type == "updated"
        assert b"- execution_updated_at: ``" in empty_optional_time_path.read_bytes()

        mismatch_path, mismatch_raw = write_task(
            "task-7003-mismatch",
            "TODO",
        )
        digest_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7003-mismatch",
            expected_digest="0" * 64,
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
        )
        assert digest_result.reason == "task_changed_since_preview"
        current_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7003-mismatch",
            expected_digest=hashlib.sha256(mismatch_raw).hexdigest(),
            current_status="DOING",
            target_status="DONE",
            planned_updated_at=planned_start,
        )
        assert current_result.reason == "task_changed_since_preview"
        assert mismatch_path.read_bytes() == mismatch_raw

        deleted_path, deleted_raw = write_task("task-7004-deleted", "TODO")
        deleted_digest = hashlib.sha256(deleted_raw).hexdigest()
        deleted_path.unlink()
        deleted_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7004-deleted",
            expected_digest=deleted_digest,
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
        )
        assert deleted_result.reason == "task_changed_since_preview"

        final_path, final_raw = write_task("task-7005-final-check", "TODO")
        externally_changed = final_raw.replace(
            b"Fixture summary",
            b"Externally changed summary",
        )

        def change_before_final_check(path: Path) -> None:
            path.write_bytes(externally_changed)

        final_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id="task-7005-final-check",
            expected_digest=hashlib.sha256(final_raw).hexdigest(),
            current_status="TODO",
            target_status="DOING",
            planned_updated_at=planned_start,
            _temp_token_factory=lambda: "c" * 16,
            _before_final_check=change_before_final_check,
        )
        assert final_result.reason == "task_changed_since_preview"
        assert final_path.read_bytes() == externally_changed
        assert not list(tasks_dir.glob(".*.transition.tmp"))

        failure_expectations = {
            "open": "task_transition_temp_create_failed",
            "write": "task_transition_write_failed",
            "flush": "task_transition_flush_failed",
            "fsync": "task_transition_fsync_failed",
            "close": "task_transition_close_failed",
            "replace": "task_transition_replace_failed",
        }
        for index, (stage, expected_reason) in enumerate(
            failure_expectations.items(),
            start=7101,
        ):
            task_id = f"task-{index:04d}-{stage}"
            failure_path, failure_raw = write_task(task_id, "TODO")

            def open_file(path: Path, failure_stage: str = stage) -> Any:
                if failure_stage == "open":
                    raise OSError("injected open failure")
                return FailingBinaryFile(path, failure_stage)

            def fsync_file(_fd: int, failure_stage: str = stage) -> None:
                if failure_stage == "fsync":
                    raise OSError("injected fsync failure")
                return None

            def replace_file(
                temp_path: Path,
                target_path: Path,
                failure_stage: str = stage,
            ) -> None:
                if failure_stage == "replace":
                    raise OSError("injected replace failure")
                temp_path.replace(target_path)

            failure_result = run_web_app.transition_task_file_status(
                tasks_dir=tasks_dir,
                task_id=task_id,
                expected_digest=hashlib.sha256(failure_raw).hexdigest(),
                current_status="TODO",
                target_status="DOING",
                planned_updated_at=planned_start,
                _open_temp_file=open_file,
                _replace_file=replace_file,
                _fsync_file=fsync_file,
                _temp_token_factory=lambda: "d" * 16,
            )
            assert failure_result.reason == expected_reason
            assert failure_path.read_bytes() == failure_raw
            assert not list(tasks_dir.glob(".*.transition.tmp"))

        fixed_utc = lambda: "2026-07-23 12:00 UTC"
        registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory(),
        )
        snapshot_path, snapshot_raw = write_task(
            "task-7999-snapshot-title",
            "TODO",
            title="Projected title",
        )
        authoritative_raw = snapshot_raw.replace(
            b"- title: `Projected title`",
            b"- title: `Authoritative title`",
            1,
        )

        def edit_title_after_selection(path: Path) -> None:
            assert path == snapshot_path.resolve()
            path.write_bytes(authoritative_raw)

        snapshot_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("snapshottasktransition"),
        )
        snapshot_preview_status, snapshot_preview = (
            run_web_app.preview_task_transition(
                {
                    "task_id": "task-7999-snapshot-title",
                    "action": "start",
                },
                registry=snapshot_registry,
                tasks_dir=tasks_dir,
                utc_now=fixed_utc,
                _after_selection=edit_title_after_selection,
            )
        )
        assert snapshot_preview_status == HTTPStatus.OK
        assert snapshot_preview["preview"]["title"] == "Authoritative title"
        snapshot_confirm_status, snapshot_confirmed = (
            run_web_app.confirm_task_transition(
                {
                    "token": snapshot_preview["token"],
                    "confirmation": "START TASK",
                },
                registry=snapshot_registry,
                tasks_dir=tasks_dir,
            )
        )
        assert snapshot_confirm_status == HTTPStatus.OK
        assert (
            snapshot_confirmed["receipt"]["title"]
            == snapshot_preview["preview"]["title"]
        )
        snapshot_after = snapshot_path.read_bytes()
        assert b"- title: `Authoritative title`" in snapshot_after
        assert b"- status: `DOING`" in snapshot_after

        start_path, start_raw = write_task(
            "task-8001-start",
            "TODO",
            title="Start me",
            summary="No content inference is allowed.",
        )
        preview_status, start_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8001-start", "action": "start"},
            registry=registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )
        assert preview_status == HTTPStatus.OK
        assert start_path.read_bytes() == start_raw
        assert start_preview["confirmation_literal"] == "START TASK"
        assert start_preview["preview"] == {
            "task_id": "task-8001-start",
            "title": "Start me",
            "current_state": "TODO",
            "transition": "TODO \u2192 DOING",
            "proposed_state": "DOING",
            "updated_at": "2026-07-23 12:00 UTC",
            "storage_location": (
                "task-transition-test-fixture/tasks/task-8001-start.md"
            ),
            "no_execution": True,
            "notice": run_web_app.TASK_TRANSITION_NOTICE,
            "warning": "",
        }
        complete_path, complete_raw = write_task(
            "task-8002-complete",
            "DOING",
            title="Complete me",
        )
        complete_preview_status, complete_preview = (
            run_web_app.preview_task_transition(
                {"task_id": "task-8002-complete", "action": "complete"},
                registry=registry,
                tasks_dir=tasks_dir,
                utc_now=fixed_utc,
            )
        )
        assert complete_preview_status == HTTPStatus.OK
        assert complete_path.read_bytes() == complete_raw
        assert complete_preview["confirmation_literal"] == "COMPLETE TASK"
        assert (
            complete_preview["preview"]["warning"]
            == run_web_app.TASK_TRANSITION_COMPLETE_WARNING
        )
        # task-0130: Complete shows the recorded evidence, or null when none is
        # recorded. Showing it is not an evaluation, so the preview succeeds and
        # keeps the same warning either way.
        assert complete_preview["preview"]["completion_evidence"] is None
        assert set(complete_preview["preview"]) == {
            *start_preview["preview"],
            "completion_evidence",
        }

        evidence_path, evidence_raw = write_task(
            "task-8130-evidence-shown",
            "DOING",
            extra_lines=("- completion_evidence: `commit abc1234 smoke passed`",),
        )
        evidence_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("evidenceshowntasktransitiontoken"),
        )
        evidence_preview_status, evidence_preview = (
            run_web_app.preview_task_transition(
                {"task_id": "task-8130-evidence-shown", "action": "complete"},
                registry=evidence_registry,
                tasks_dir=tasks_dir,
                utc_now=fixed_utc,
            )
        )
        assert evidence_preview_status == HTTPStatus.OK
        assert evidence_path.read_bytes() == evidence_raw
        assert (
            evidence_preview["preview"]["completion_evidence"]
            == "commit abc1234 smoke passed"
        )
        assert (
            evidence_preview["preview"]["warning"]
            == run_web_app.TASK_TRANSITION_COMPLETE_WARNING
        )
        assert evidence_preview["confirmation_literal"] == "COMPLETE TASK"

        # Evidence appended after preview must not be completed under a value
        # the Owner never saw: the existing snapshot digest rejects it.
        late_path, late_raw = write_task("task-8131-evidence-late", "DOING")
        late_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("evidencelatetasktransitiontoken"),
        )
        late_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8131-evidence-late", "action": "complete"},
            registry=late_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]
        assert late_preview["preview"]["completion_evidence"] is None
        late_path.write_bytes(
            late_raw
            + b"- completion_evidence: `recorded after preview`\r\n"
        )
        assert run_web_app.confirm_task_transition(
            {
                "token": late_preview["token"],
                "confirmation": "COMPLETE TASK",
            },
            registry=late_registry,
            tasks_dir=tasks_dir,
        ) == (
            HTTPStatus.CONFLICT,
            {"ok": False, "error": "task_changed_since_preview"},
        )
        assert b"- status: `DOING`" in late_path.read_bytes()

        # No-evidence Complete is not blocked: confirm still succeeds.
        bare_path, _ = write_task("task-8132-evidence-absent", "DOING")
        bare_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("evidenceabsenttasktransitiontoken"),
        )
        bare_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8132-evidence-absent", "action": "complete"},
            registry=bare_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]
        assert bare_preview["preview"]["completion_evidence"] is None
        assert run_web_app.confirm_task_transition(
            {
                "token": bare_preview["token"],
                "confirmation": "COMPLETE TASK",
            },
            registry=bare_registry,
            tasks_dir=tasks_dir,
        )[0] == HTTPStatus.OK
        assert b"- status: `DONE`" in bare_path.read_bytes()

        assert run_web_app.preview_task_transition(
            {"task_id": "task-8001-start", "action": "start", "path": "x"},
            registry=registry,
            tasks_dir=tasks_dir,
        )[1]["error"] == (
            "task_transition_preview_accepts_task_id_and_action_only"
        )
        assert run_web_app.preview_task_transition(
            {"task_id": "task-8001-start", "action": "retry"},
            registry=registry,
            tasks_dir=tasks_dir,
        )[1]["error"] == "invalid_task_transition_action"
        assert run_web_app.preview_task_transition(
            {"task_id": "task-8001-start", "action": "complete"},
            registry=registry,
            tasks_dir=tasks_dir,
        )[1]["error"] == "task_status_transition_not_allowed"

        varied_path, _ = write_task(
            "task-8003-varied",
            "TODO",
            title="Different title",
            summary="Completely unrelated summary and body.",
        )
        varied_status, varied_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8003-varied", "action": "start"},
            registry=registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )
        assert varied_status == HTTPStatus.OK
        for field_name in (
            "current_state",
            "transition",
            "proposed_state",
            "updated_at",
            "no_execution",
            "notice",
            "warning",
        ):
            assert (
                varied_preview["preview"][field_name]
                == start_preview["preview"][field_name]
            )
        assert varied_preview["confirmation_literal"] == "START TASK"
        assert varied_path.exists()

        assert run_web_app.confirm_task_transition(
            {
                "token": start_preview["token"],
                "confirmation": "START TASK",
                "status": "DONE",
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )[1]["error"] == (
            "task_transition_confirm_accepts_token_and_confirmation_only"
        )
        assert run_web_app.confirm_task_transition(
            {
                "token": start_preview["token"],
                "confirmation": "COMPLETE TASK",
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )[1]["error"] == "exact_confirmation_required"
        confirm_status, confirmed = run_web_app.confirm_task_transition(
            {
                "token": start_preview["token"],
                "confirmation": "START TASK",
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert confirm_status == HTTPStatus.OK
        expected_receipt = {
            "task_id": "task-8001-start",
            "title": "Start me",
            "previous_state": "TODO",
            "transition": "TODO \u2192 DOING",
            "current_state": "DOING",
            "updated_at": "2026-07-23 12:00 UTC",
            "storage_location": (
                "task-transition-test-fixture/tasks/task-8001-start.md"
            ),
            "no_execution": True,
        }
        assert confirmed["receipt"] == expected_receipt
        assert (
            start_preview["preview"]["current_state"]
            == confirmed["receipt"]["previous_state"]
        )
        assert (
            start_preview["preview"]["transition"]
            == confirmed["receipt"]["transition"]
        )
        assert (
            start_preview["preview"]["proposed_state"]
            == confirmed["receipt"]["current_state"]
        )
        for field_name in ("task_id", "title", "updated_at", "storage_location"):
            assert (
                start_preview["preview"][field_name]
                == confirmed["receipt"][field_name]
            )
        actual_started = start_path.read_bytes()
        assert b"- status: `DOING`" in actual_started
        assert b"- updated_at: `2026-07-23 12:00 UTC`" in actual_started
        repeat_status, repeated = run_web_app.confirm_task_transition(
            {
                "token": start_preview["token"],
                "confirmation": "START TASK",
            },
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert repeat_status == HTTPStatus.OK
        assert repeated["result_type"] == "already_updated"
        assert repeated["receipt"] == confirmed["receipt"]

        two_path, _ = write_task("task-8004-dual-preview", "TODO")
        two_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("twotasktransitiontoken"),
        )
        two_preview_results = [
            run_web_app.preview_task_transition(
                {"task_id": "task-8004-dual-preview", "action": "start"},
                registry=two_registry,
                tasks_dir=tasks_dir,
                utc_now=fixed_utc,
            )
            for _ in range(2)
        ]
        assert all(
            status == HTTPStatus.OK
            for status, _payload in two_preview_results
        )
        two_previews = [payload for _status, payload in two_preview_results]
        first_two = run_web_app.confirm_task_transition(
            {
                "token": two_previews[0]["token"],
                "confirmation": "START TASK",
            },
            registry=two_registry,
            tasks_dir=tasks_dir,
        )
        second_two = run_web_app.confirm_task_transition(
            {
                "token": two_previews[1]["token"],
                "confirmation": "START TASK",
            },
            registry=two_registry,
            tasks_dir=tasks_dir,
        )
        assert first_two[0] == HTTPStatus.OK
        assert second_two == (
            HTTPStatus.CONFLICT,
            {"ok": False, "error": "task_changed_since_preview"},
        )
        assert b"- status: `DOING`" in two_path.read_bytes()

        concurrent_path, _ = write_task("task-8005-concurrent", "TODO")
        concurrent_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("concurrenttasktoken"),
        )
        concurrent_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8005-concurrent", "action": "start"},
            registry=concurrent_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]
        writer_calls = 0
        writer_call_lock = threading.Lock()

        def counting_writer(**kwargs: Any) -> Any:
            nonlocal writer_calls
            with writer_call_lock:
                writer_calls += 1
            return run_web_app.transition_task_file_status(**kwargs)

        concurrent_results: list[tuple[int, dict[str, Any]]] = []

        def confirm_concurrently() -> None:
            concurrent_results.append(
                concurrent_registry.confirm(
                    token=concurrent_preview["token"],
                    confirmation="START TASK",
                    tasks_dir=tasks_dir,
                    writer=counting_writer,
                )
            )

        threads = [threading.Thread(target=confirm_concurrently) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
            assert not thread.is_alive()
        assert writer_calls == 1
        assert sorted(
            result[1]["result_type"] for result in concurrent_results
        ) == ["already_updated", "updated"]
        assert (
            concurrent_results[0][1]["receipt"]
            == concurrent_results[1][1]["receipt"]
        )
        assert b"- status: `DOING`" in concurrent_path.read_bytes()

        stale_path, stale_raw = write_task("task-8006-stale", "TODO")
        stale_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("staletasktransitiontoken"),
        )
        stale_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8006-stale", "action": "start"},
            registry=stale_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]
        stale_path.write_bytes(
            stale_raw.replace(b"Fixture summary", b"Changed after preview")
        )
        assert run_web_app.confirm_task_transition(
            {
                "token": stale_preview["token"],
                "confirmation": "START TASK",
            },
            registry=stale_registry,
            tasks_dir=tasks_dir,
        ) == (
            HTTPStatus.CONFLICT,
            {"ok": False, "error": "task_changed_since_preview"},
        )

        delete_path, _ = write_task("task-8007-delete", "TODO")
        delete_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("deletetasktransitiontoken"),
        )
        delete_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8007-delete", "action": "start"},
            registry=delete_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]
        delete_path.unlink()
        assert run_web_app.confirm_task_transition(
            {
                "token": delete_preview["token"],
                "confirmation": "START TASK",
            },
            registry=delete_registry,
            tasks_dir=tasks_dir,
        )[1]["error"] == "task_changed_since_preview"

        expired_path, _ = write_task("task-8008-expired", "TODO")
        expired_clock = FakeClock()
        expired_registry = run_web_app.TaskTransitionRegistry(
            clock=expired_clock,
            token_factory=TokenFactory("expiredtasktransitiontoken"),
            ttl_seconds=10,
        )
        expired_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8008-expired", "action": "start"},
            registry=expired_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]
        expired_clock.value += 11
        expired_confirm = run_web_app.confirm_task_transition(
            {
                "token": expired_preview["token"],
                "confirmation": "START TASK",
            },
            registry=expired_registry,
            tasks_dir=tasks_dir,
        )
        assert expired_confirm[0] == HTTPStatus.NOT_FOUND
        assert expired_confirm[1]["error"] == (
            "invalid_or_expired_task_transition_token"
        )
        assert b"- status: `TODO`" in expired_path.read_bytes()

        # a token the pattern rejects answers with the same status and code as
        # one that simply is not held, so a caller cannot tell the two apart
        malformed_confirm = run_web_app.confirm_task_transition(
            {
                "token": "short/token",
                "confirmation": "START TASK",
            },
            registry=expired_registry,
            tasks_dir=tasks_dir,
        )
        assert malformed_confirm[0] == HTTPStatus.NOT_FOUND
        assert malformed_confirm[1]["error"] == (
            "invalid_or_expired_task_transition_token"
        )
        assert b"- status: `TODO`" in expired_path.read_bytes()

        consumed_path, _ = write_task("task-8009-consumed", "TODO")
        consumed_registry = run_web_app.TaskTransitionRegistry(
            token_factory=TokenFactory("consumedtasktransitiontoken"),
        )
        consumed_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8009-consumed", "action": "start"},
            registry=consumed_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )[1]

        class ErrorResult:
            result_type = "error"
            reason = "injected_transition_failure"

        assert consumed_registry.confirm(
            token=consumed_preview["token"],
            confirmation="START TASK",
            tasks_dir=tasks_dir,
            writer=lambda **_kwargs: ErrorResult(),
        )[1]["error"] == "injected_transition_failure"
        assert consumed_registry.confirm(
            token=consumed_preview["token"],
            confirmation="START TASK",
            tasks_dir=tasks_dir,
        )[1]["error"] == "task_transition_token_already_consumed"
        assert b"- status: `TODO`" in consumed_path.read_bytes()

        http_path, http_raw = write_task("task-8010-http", "TODO")
        direct_http_registry = run_web_app.TaskTransitionRegistry(
            token_factory=lambda: "h" * 32,
        )
        direct_preview = run_web_app.preview_task_transition(
            {"task_id": "task-8010-http", "action": "start"},
            registry=direct_http_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_utc,
        )
        direct_confirm = run_web_app.confirm_task_transition(
            {
                "token": direct_preview[1]["token"],
                "confirmation": "START TASK",
            },
            registry=direct_http_registry,
            tasks_dir=tasks_dir,
        )
        assert direct_preview[0] == direct_confirm[0] == HTTPStatus.OK
        http_path.write_bytes(http_raw)

        http_registry = run_web_app.TaskTransitionRegistry(
            token_factory=lambda: "h" * 32,
        )
        server = run_web_app.ThreadingHTTPServer(
            (run_web_app.DEFAULT_HOST, 0),
            run_web_app.JarvisConsoleHandler,
        )
        server.task_transition_registry = http_registry
        server.task_transition_tasks_dir = tasks_dir
        server.task_transition_utc_now = fixed_utc
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        port = int(server.server_address[1])

        def post_transition(
            path: str,
            payload: dict[str, Any],
            *,
            origin: str | None = None,
        ) -> tuple[int, dict[str, Any]]:
            connection = HTTPConnection(run_web_app.DEFAULT_HOST, port, timeout=10)
            body = json.dumps(payload, ensure_ascii=True).encode("ascii")
            connection.request(
                "POST",
                path,
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Origin": origin or f"http://{run_web_app.DEFAULT_HOST}:{port}",
                },
            )
            response = connection.getresponse()
            response_payload = json.loads(response.read().decode("utf-8"))
            response_status = response.status
            connection.close()
            return response_status, response_payload

        try:
            rejected_status, rejected = post_transition(
                run_web_app.TASK_TRANSITION_PREVIEW_ENDPOINT,
                {"task_id": "task-8010-http", "action": "start"},
                origin="http://127.0.0.1:1",
            )
            assert rejected_status == HTTPStatus.FORBIDDEN
            assert rejected["error"] == "task_transition_origin_rejected"
            http_preview = post_transition(
                run_web_app.TASK_TRANSITION_PREVIEW_ENDPOINT,
                {"task_id": "task-8010-http", "action": "start"},
            )
            assert http_preview == direct_preview
            http_confirm = post_transition(
                run_web_app.TASK_TRANSITION_CONFIRM_ENDPOINT,
                {
                    "token": http_preview[1]["token"],
                    "confirmation": "START TASK",
                },
            )
            assert http_confirm == direct_confirm
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=5)
        assert not server_thread.is_alive()
        assert http_path.read_bytes() == actual_started.replace(
            b"task-8001-start",
            b"task-8010-http",
        ).replace(
            b"Start me",
            b"Fixture Task",
        ).replace(
            b"No content inference is allowed.",
            b"Fixture summary",
        )

        app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(encoding="utf-8")
        web_source = Path(run_web_app.__file__).read_text(encoding="utf-8")
        for exact_text in (
            "/api/task-transition/preview",
            "/api/task-transition/confirm",
            "Start Task",
            "Complete Task",
            "Task Transition Preview",
            "Task Transition Receipt",
            "Previous State",
            "Transition",
            "Current State",
            "Proposed State",
            "No execution",
        ):
            assert exact_text in app_js or exact_text in web_source
        assert run_web_app.TASK_TRANSITION_COMPLETE_WARNING == (
            "Confirm Complete only if verification evidence is already recorded. "
            "Jarvis does not evaluate whether verification evidence exists or infer "
            "completion from task content or summary."
        )
        transition_renderer = app_js.split(
            "function actionableTaskItemMarkup",
            1,
        )[1].split("function renderActionableTaskView", 1)[0]
        # task-0173: the buttons per status. Hold never appears for DOING; the
        # server and the writer refuse it as well.
        for status_actions in (
            'TODO: [["start", "Start Task"], ["hold", "Hold Task"]]',
            'DOING: [["complete", "Complete Task"]]',
            'NEEDS_APPROVAL: [["hold", "Hold Task"]]',
            'ON_HOLD: [["resume", "Resume Task"]]',
        ):
            assert status_actions in transition_renderer
        for exact_text in (
            "Hold Task",
            "Resume Task",
            '"HOLD TASK": "Confirm Hold"',
            '"RESUME TASK": "Confirm Resume"',
            "escapeHtml(preview.approval_notice)",
            "escapeHtml(preview.hold_from || \"\")",
            "escapeHtml(preview.summary || \"\")",
        ):
            assert exact_text in app_js, exact_text
        assert "escapeHtml(preview.title || \"\")" in transition_renderer
        assert "escapeHtml(preview.current_state || \"\")" in transition_renderer
        assert "escapeHtml(preview.transition || \"\")" in transition_renderer
        assert "escapeHtml(preview.proposed_state || \"\")" in transition_renderer
        assert "escapeHtml(preview.warning)" in transition_renderer
        # task-0130: the row renders only when the payload carries the field
        # (Complete), escapes the recorded value, and names absence plainly.
        assert '"completion_evidence" in preview' in transition_renderer
        assert (
            'escapeHtml(preview.completion_evidence || "Not recorded")'
            in transition_renderer
        )
        preview_renderer = app_js.split(
            "function renderTaskTransitionPreview",
            1,
        )[1].split("async function previewTaskTransition", 1)[0]
        assert "<dt>Completion evidence</dt>" in preview_renderer
        assert "has_completion_evidence" not in preview_renderer
        assert "disabled" not in preview_renderer
        assert "escapeHtml(receipt.transition || \"\")" in transition_renderer
        assert "await loadOverview({ announce: false })" in transition_renderer
        transition_source = (
            inspect.getsource(run_web_app.preview_task_transition)
            + inspect.getsource(run_web_app.confirm_task_transition)
            + inspect.getsource(run_web_app.TaskTransitionRegistry)
        ).lower().replace("fullmatch", "")
        assert 'task_view["summary"]' not in transition_source
        # task-0130: evidence is displayed by preview only; confirm and the
        # registry never read it, so it cannot allow or block Complete.
        confirm_source = (
            inspect.getsource(run_web_app.confirm_task_transition)
            + inspect.getsource(run_web_app.TaskTransitionRegistry)
        )
        assert "completion_evidence" not in confirm_source
        assert "openai" not in transition_source
        assert "llm" not in transition_source
        assert "subprocess" not in transition_source
        assert not list(tasks_dir.glob(".*.transition.tmp"))
    finally:
        run_web_app.overview_directory_by_key = scope_original_lookup
        run_web_app.CREATE_LOCAL_TASKS_DIR = scope_original_tasks_dir
        if fixture_root.exists():
            shutil.rmtree(fixture_root)

    assert not fixture_root.exists()
    actual_overview = run_web_app.overview_payload()
    assert actual_overview["tasks"] == before_overview_tasks
    assert artifact_snapshot() == before_artifacts


def _test_completion_evidence_vertical_slice() -> None:
    fixture_root = run_web_app.REPO_ROOT / "completion-evidence-test-fixture"
    tasks_dir = fixture_root / "tasks"
    production_dir = run_web_app.REPO_ROOT / "memory" / "tasks"

    def production_snapshot() -> dict[str, str]:
        return {
            path.relative_to(production_dir).as_posix(): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in sorted(production_dir.rglob("*"))
            if path.is_file()
        }

    def task_bytes(
        task_id: str,
        status: str = "DOING",
        *,
        evidence: str | None = None,
        updated_at: str = "2026-07-24 01:00 UTC",
        newline: str = "\n",
    ) -> bytes:
        lines = [
            f"# {task_id}",
            "",
            f"- id: `{task_id}`",
            f"- title: `Evidence task`",
            f"- status: `{status}`",
            f"- repo: `jarvis-core`",
            f"- created_at: `2026-07-24 00:00 UTC`",
            f"- updated_at: `{updated_at}`",
            f"- summary: `Verify the bounded result`",
        ]
        if evidence is not None:
            lines.append(f"- completion_evidence: `{evidence}`")
        return (newline.join(lines) + newline).encode("utf-8")

    class TokenFactory:
        def __init__(self, prefix: str) -> None:
            self.prefix = prefix
            self.index = 0

        def __call__(self) -> str:
            self.index += 1
            return f"{self.prefix}{self.index:08d}"

    before_production = production_snapshot()
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    assert run_web_app.TASK_ALLOWED_METADATA == (
        run_web_app.TASK_VIEW_ALLOWED_FIELDS
    )
    # task-0098: the Task view declares its own copy of the status vocabulary.
    # When ON_HOLD was adopted the model, the template and task_file_writer were
    # widened and this copy was not, so a documented status read as
    # invalid_status for months. Compare the two sets rather than trusting the
    # next widening to remember this file.
    assert run_web_app.TASK_ALLOWED_STATUSES == frozenset(
        run_web_app.TASK_VIEW_STATUS_RULES
    )
    shutil.rmtree(fixture_root, ignore_errors=True)
    tasks_dir.mkdir(parents=True)
    try:
        assert run_web_app.normalize_completion_evidence(
            "  cafe\u0301\u00a0 proof  "
        ) == "café proof"
        for rejected in (
            "",
            " ",
            "line\rbreak",
            "line\nbreak",
            "line\u0085break",
            "line\u2028break",
            "line\u2029break",
            "bad`value",
            "bad\x00value",
            "bad\tvalue",
            "bad\u200bvalue",
            "bad\ud800value",
            "x" * 501,
        ):
            assert run_web_app.normalize_completion_evidence(rejected) is None
        assert run_web_app.normalize_completion_evidence("x" * 500) == "x" * 500
        assert run_web_app.normalize_completion_evidence(1) is None

        # task-0131: the browser stops empty input before sending, but the
        # server contract is unchanged and still rejects it on its own.
        for empty_value in ("", "   "):
            assert run_web_app.preview_completion_evidence(
                {"task_id": "task-9001-evidence", "completion_evidence": empty_value},
                tasks_dir=tasks_dir,
            ) == (
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": "completion_evidence_invalid_value"},
            )
        # read_text already translates newlines; normalizing again keeps the
        # "\n"-based splits below correct whatever the checkout's line endings.
        app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(
            encoding="utf-8"
        ).replace("\r\n", "\n")
        assert (
            'const COMPLETION_EVIDENCE_EMPTY_MESSAGE = (\n'
            '  "Enter completion evidence before Record Evidence. '
            'Nothing was sent or recorded."\n'
            ');'
        ) in app_js
        evidence_preview_source = app_js.split(
            "async function previewCompletionEvidence",
            1,
        )[1].split("async function confirmCompletionEvidence", 1)[0]
        empty_guard = "if (!completionEvidence.trim()) {"
        preview_fetch = 'fetch("/api/completion-evidence/preview"'
        assert evidence_preview_source.count(empty_guard) == 1
        assert (
            evidence_preview_source.index(empty_guard)
            < evidence_preview_source.index("completionEvidenceBusy = true;")
            < evidence_preview_source.index(preview_fetch)
        )
        guard_block = evidence_preview_source.split(empty_guard, 1)[1].split(
            "\n    return;\n", 1
        )[0]
        assert preview_fetch not in guard_block
        for cleared in (
            'completionEvidenceToken = "";',
            'completionEvidenceConfirmation = "";',
            'completionEvidenceTaskId = "";',
        ):
            assert cleared in guard_block
        assert "escapeHtml(COMPLETION_EVIDENCE_EMPTY_MESSAGE)" in guard_block
        assert "statusText.textContent = COMPLETION_EVIDENCE_EMPTY_MESSAGE;" in guard_block
        assert "<strong>Record Evidence:</strong>" in guard_block

        task_id = "task-9001-evidence"
        task_path = tasks_dir / f"{task_id}.md"
        original = task_bytes(task_id, newline="\r\n")
        task_path.write_bytes(original)
        view = run_web_app.parse_task_view_text(
            task_path.name,
            original.decode("utf-8"),
        )
        assert view is not None
        assert view["completion_evidence"] is None
        assert view["has_completion_evidence"] is False
        ordered = run_web_app.parse_task_view_text(
            "task-9010-ordered.md",
            task_bytes(
                "task-9010-ordered",
                evidence="proof",
            ).decode("utf-8"),
        )
        assert ordered is not None
        assert ordered["parse_state"] == "valid"
        assert ordered["completion_evidence"] == "proof"
        assert ordered["has_completion_evidence"] is True
        misordered_raw = task_bytes(
            "task-9011-misordered",
            evidence="proof",
        ).replace(
            (
                b"- summary: `Verify the bounded result`\n"
                b"- completion_evidence: `proof`\n"
            ),
            (
                b"- completion_evidence: `proof`\n"
                b"- summary: `Verify the bounded result`\n"
            ),
        )
        misordered = run_web_app.parse_task_view_text(
            "task-9011-misordered.md",
            misordered_raw.decode("utf-8"),
        )
        assert misordered is not None
        assert misordered["parse_state"] == "invalid"
        assert misordered["reason_field"] == "completion_evidence"

        registry = run_web_app.CompletionEvidenceRegistry(
            token_factory=TokenFactory("evidencepreviewtoken"),
        )
        preview_status, preview = run_web_app.preview_completion_evidence(
            {
                "task_id": task_id,
                "completion_evidence": "  build\u00a0 42 passed  ",
            },
            registry=registry,
            tasks_dir=tasks_dir,
            utc_now=lambda: "2026-07-24 02:00 UTC",
        )
        assert preview_status == HTTPStatus.OK
        assert task_path.read_bytes() == original
        assert set(preview) == {
            "ok",
            "product_name",
            "token",
            "expires",
            "confirmation_literal",
            "preview",
        }
        assert preview["product_name"] == "Record Completion Evidence"
        assert preview["confirmation_literal"] == "RECORD EVIDENCE"
        assert set(preview["preview"]) == {
            "task_id",
            "title",
            "current_status",
            "existing_evidence",
            "proposed_evidence",
            "observed_updated_at",
            "planned_updated_at",
            "storage_location",
            "evidence_validated",
            "status_changed",
            "no_execution",
            "notice",
        }
        assert preview["preview"]["proposed_evidence"] == "build 42 passed"
        assert preview["preview"]["current_status"] == "DOING"
        assert preview["preview"]["existing_evidence"] is None
        assert preview["preview"]["evidence_validated"] is False
        assert preview["preview"]["status_changed"] is False
        assert preview["preview"]["no_execution"] is True

        wrong_status, wrong = run_web_app.confirm_completion_evidence(
            {"token": preview["token"], "confirmation": "record evidence"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert wrong_status == HTTPStatus.BAD_REQUEST
        assert (
            wrong["error"]
            == "completion_evidence_exact_confirmation_required"
        )
        assert task_path.read_bytes() == original

        confirm_status, confirmed = run_web_app.confirm_completion_evidence(
            {"token": preview["token"], "confirmation": "RECORD EVIDENCE"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert confirm_status == HTTPStatus.OK
        assert confirmed["result_type"] == "recorded"
        assert confirmed["receipt"] == {
            "task_id": task_id,
            "title": "Evidence task",
            "current_status": "DOING",
            "completion_evidence": "build 42 passed",
            "updated_at": "2026-07-24 02:00 UTC",
            "storage_location": (
                "completion-evidence-test-fixture/tasks/task-9001-evidence.md"
            ),
            "evidence_validated": False,
            "status_changed": False,
            "no_execution": True,
            "recommendation": run_web_app.COMPLETION_EVIDENCE_RECOMMENDATION,
        }
        expected = original.replace(
            b"- updated_at: `2026-07-24 01:00 UTC`",
            b"- updated_at: `2026-07-24 02:00 UTC`",
        ).replace(
            b"- summary: `Verify the bounded result`\r\n",
            (
                b"- summary: `Verify the bounded result`\r\n"
                b"- completion_evidence: `build 42 passed`\r\n"
            ),
        )
        assert task_path.read_bytes() == expected
        recorded_view = run_web_app.parse_task_view_text(
            task_path.name,
            expected.decode("utf-8"),
        )
        assert recorded_view is not None
        assert recorded_view["completion_evidence"] == "build 42 passed"
        assert recorded_view["has_completion_evidence"] is True
        replay_status, replay = run_web_app.confirm_completion_evidence(
            {"token": preview["token"], "confirmation": "RECORD EVIDENCE"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert replay_status == HTTPStatus.OK
        assert replay["result_type"] == "already_recorded"
        assert replay["receipt"] == confirmed["receipt"]
        assert task_path.read_bytes() == expected

        existing_status, existing = run_web_app.preview_completion_evidence(
            {"task_id": task_id, "completion_evidence": "second"},
            registry=registry,
            tasks_dir=tasks_dir,
        )
        assert existing_status == HTTPStatus.CONFLICT
        assert existing["error"] == "completion_evidence_already_exists"

        complete_result = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id=task_id,
            expected_digest=hashlib.sha256(expected).hexdigest(),
            current_status="DOING",
            target_status="DONE",
            planned_updated_at="2026-07-24 03:00 UTC",
        )
        assert complete_result.result_type == "updated"
        completed_bytes = task_path.read_bytes()
        assert b"- completion_evidence: `build 42 passed`" in completed_bytes
        assert completed_bytes == expected.replace(
            b"- status: `DOING`",
            b"- status: `DONE`",
        ).replace(
            b"- updated_at: `2026-07-24 02:00 UTC`",
            b"- updated_at: `2026-07-24 03:00 UTC`",
        )

        created = run_web_app.write_task_file(
            {
                "title": "Created without evidence",
                "status": "TODO",
                "repo": "jarvis-core",
                "summary": "Creation must omit optional evidence.",
            },
            tasks_dir=tasks_dir,
        )
        assert created.result_type == "created"
        created_path = Path(created.file_path or "")
        created_raw = created_path.read_bytes()
        assert b"completion_evidence" not in created_raw
        started = run_web_app.transition_task_file_status(
            tasks_dir=tasks_dir,
            task_id=str(created.task_id),
            expected_digest=hashlib.sha256(created_raw).hexdigest(),
            current_status="TODO",
            target_status="DOING",
            planned_updated_at="2026-07-24 04:00 UTC",
        )
        assert started.result_type == "updated"
        assert b"completion_evidence" not in created_path.read_bytes()

        stale_id = "task-9002-stale"
        stale_path = tasks_dir / f"{stale_id}.md"
        stale_path.write_bytes(task_bytes(stale_id))
        stale_registry = run_web_app.CompletionEvidenceRegistry(
            token_factory=TokenFactory("evidencestaletoken"),
        )
        stale_preview = run_web_app.preview_completion_evidence(
            {"task_id": stale_id, "completion_evidence": "proof"},
            registry=stale_registry,
            tasks_dir=tasks_dir,
            utc_now=lambda: "2026-07-24 05:00 UTC",
        )[1]
        stale_path.write_bytes(
            stale_path.read_bytes().replace(
                b"Verify the bounded result",
                b"Changed after preview",
            )
        )
        stale_before = stale_path.read_bytes()
        stale_status, stale = run_web_app.confirm_completion_evidence(
            {
                "token": stale_preview["token"],
                "confirmation": "RECORD EVIDENCE",
            },
            registry=stale_registry,
            tasks_dir=tasks_dir,
        )
        assert stale_status == HTTPStatus.CONFLICT
        assert stale["error"] == "completion_evidence_task_changed_since_preview"
        assert stale_path.read_bytes() == stale_before
        consumed = run_web_app.confirm_completion_evidence(
            {
                "token": stale_preview["token"],
                "confirmation": "RECORD EVIDENCE",
            },
            registry=stale_registry,
            tasks_dir=tasks_dir,
        )
        assert consumed[0] == HTTPStatus.CONFLICT
        assert consumed[1]["error"] == "completion_evidence_token_already_consumed"

        class Clock:
            def __init__(self) -> None:
                self.value = 0.0

            def __call__(self) -> float:
                return self.value

        expired_id = "task-9003-expired"
        expired_path = tasks_dir / f"{expired_id}.md"
        expired_raw = task_bytes(expired_id)
        expired_path.write_bytes(expired_raw)
        clock = Clock()
        expired_registry = run_web_app.CompletionEvidenceRegistry(
            clock=clock,
            ttl_seconds=1,
            token_factory=TokenFactory("evidenceexpiredtoken"),
        )
        expired_preview = run_web_app.preview_completion_evidence(
            {"task_id": expired_id, "completion_evidence": "proof"},
            registry=expired_registry,
            tasks_dir=tasks_dir,
        )[1]
        clock.value = 2.0
        expired_confirm = run_web_app.confirm_completion_evidence(
            {
                "token": expired_preview["token"],
                "confirmation": "RECORD EVIDENCE",
            },
            registry=expired_registry,
            tasks_dir=tasks_dir,
        )
        assert expired_confirm[0] == HTTPStatus.NOT_FOUND
        assert expired_confirm[1]["error"] == (
            "completion_evidence_invalid_or_expired_token"
        )
        assert expired_path.read_bytes() == expired_raw

        malformed_confirm = run_web_app.confirm_completion_evidence(
            {
                "token": "short/token",
                "confirmation": "RECORD EVIDENCE",
            },
            registry=expired_registry,
            tasks_dir=tasks_dir,
        )
        assert malformed_confirm[0] == HTTPStatus.NOT_FOUND
        assert malformed_confirm[1]["error"] == (
            "completion_evidence_invalid_or_expired_token"
        )
        assert expired_path.read_bytes() == expired_raw

        capacity_a_id = "task-9004-capacity-a"
        capacity_b_id = "task-9005-capacity-b"
        (tasks_dir / f"{capacity_a_id}.md").write_bytes(task_bytes(capacity_a_id))
        (tasks_dir / f"{capacity_b_id}.md").write_bytes(task_bytes(capacity_b_id))
        capacity_registry = run_web_app.CompletionEvidenceRegistry(
            capacity=1,
            token_factory=TokenFactory("evidencecapacitytoken"),
        )
        assert run_web_app.preview_completion_evidence(
            {"task_id": capacity_a_id, "completion_evidence": "proof a"},
            registry=capacity_registry,
            tasks_dir=tasks_dir,
        )[0] == HTTPStatus.OK
        capacity_status, capacity_payload = (
            run_web_app.preview_completion_evidence(
                {"task_id": capacity_b_id, "completion_evidence": "proof b"},
                registry=capacity_registry,
                tasks_dir=tasks_dir,
            )
        )
        assert capacity_status == HTTPStatus.SERVICE_UNAVAILABLE
        assert (
            capacity_payload["error"]
            == "completion_evidence_temporarily_unavailable"
        )

        concurrent_id = "task-9006-concurrent"
        concurrent_path = tasks_dir / f"{concurrent_id}.md"
        concurrent_path.write_bytes(task_bytes(concurrent_id))
        concurrent_registry = run_web_app.CompletionEvidenceRegistry(
            token_factory=TokenFactory("evidenceconcurrenttoken"),
        )
        concurrent_preview = run_web_app.preview_completion_evidence(
            {"task_id": concurrent_id, "completion_evidence": "one proof"},
            registry=concurrent_registry,
            tasks_dir=tasks_dir,
            utc_now=lambda: "2026-07-24 05:30 UTC",
        )[1]
        concurrent_results: list[tuple[int, dict[str, Any]]] = []

        def confirm_concurrently() -> None:
            concurrent_results.append(
                run_web_app.confirm_completion_evidence(
                    {
                        "token": concurrent_preview["token"],
                        "confirmation": "RECORD EVIDENCE",
                    },
                    registry=concurrent_registry,
                    tasks_dir=tasks_dir,
                )
            )

        threads = [
            threading.Thread(target=confirm_concurrently)
            for _ in range(2)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
            assert not thread.is_alive()
        assert sorted(
            payload["result_type"] for _status, payload in concurrent_results
        ) == ["already_recorded", "recorded"]
        assert (
            concurrent_path.read_text(encoding="utf-8").count(
                "- completion_evidence:"
            )
            == 1
        )

        todo_id = "task-9007-not-doing"
        todo_path = tasks_dir / f"{todo_id}.md"
        todo_raw = task_bytes(todo_id, status="TODO")
        todo_path.write_bytes(todo_raw)
        not_doing = run_web_app.preview_completion_evidence(
            {"task_id": todo_id, "completion_evidence": "proof"},
            registry=run_web_app.CompletionEvidenceRegistry(
                token_factory=TokenFactory("evidencenotdoingtoken")
            ),
            tasks_dir=tasks_dir,
        )
        assert not_doing[0] == HTTPStatus.CONFLICT
        assert not_doing[1]["error"] == "completion_evidence_task_not_doing"
        assert todo_path.read_bytes() == todo_raw

        atomic_id = "task-9003-atomic"
        atomic_path = tasks_dir / f"{atomic_id}.md"
        atomic_raw = task_bytes(atomic_id)
        atomic_path.write_bytes(atomic_raw)

        def fail_replace(_temp: Path, _target: Path) -> None:
            raise OSError("injected replace failure")

        atomic_result = run_web_app.record_task_completion_evidence(
            tasks_dir=tasks_dir,
            task_id=atomic_id,
            completion_evidence="proof",
            expected_digest=hashlib.sha256(atomic_raw).hexdigest(),
            planned_updated_at="2026-07-24 06:00 UTC",
            _replace_file=fail_replace,
            _temp_token_factory=lambda: "0123456789abcdef",
        )
        assert atomic_result == run_web_app.CompletionEvidenceWriteResult(
            "error",
            "completion_evidence_replace_failed",
        )
        assert atomic_path.read_bytes() == atomic_raw
        assert not list(tasks_dir.glob(".*.evidence.tmp"))

        header_pairs = [
            ("Host", "127.0.0.1:8790"),
            ("Origin", "http://127.0.0.1:8790"),
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", "2"),
        ]
        assert run_web_app.validate_completion_evidence_http_request(
            path=run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
            query="",
            header_pairs=header_pairs,
            bound_port=8790,
        ) == (HTTPStatus.OK, {"ok": True, "body_length": 2})
        for pairs, expected_status, expected_error in (
            (
                header_pairs + [("Host", "127.0.0.1:8790")],
                HTTPStatus.BAD_REQUEST,
                "completion_evidence_headers_rejected",
            ),
            (
                [pair for pair in header_pairs if pair[0] != "Origin"],
                HTTPStatus.BAD_REQUEST,
                "completion_evidence_headers_rejected",
            ),
            (
                [
                    (name, "http://127.0.0.1:9999")
                    if name == "Origin"
                    else (name, value)
                    for name, value in header_pairs
                ],
                HTTPStatus.FORBIDDEN,
                "completion_evidence_origin_rejected",
            ),
            (
                [
                    (name, "text/plain")
                    if name == "Content-Type"
                    else (name, value)
                    for name, value in header_pairs
                ],
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                "completion_evidence_json_required",
            ),
            (
                [
                    (name, "0")
                    if name == "Content-Length"
                    else (name, value)
                    for name, value in header_pairs
                ],
                HTTPStatus.BAD_REQUEST,
                "completion_evidence_invalid_content_length",
            ),
            (
                header_pairs + [("Transfer-Encoding", "chunked")],
                HTTPStatus.BAD_REQUEST,
                "completion_evidence_transfer_encoding_not_allowed",
            ),
        ):
            rejected_status, rejected_payload = (
                run_web_app.validate_completion_evidence_http_request(
                    path=run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
                    query="",
                    header_pairs=pairs,
                    bound_port=8790,
                )
            )
            assert rejected_status == expected_status
            assert rejected_payload["error"] == expected_error
        query_rejected = run_web_app.validate_completion_evidence_http_request(
            path=run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
            query="x=1",
            header_pairs=header_pairs,
            bound_port=8790,
        )
        assert query_rejected == (
            HTTPStatus.NOT_FOUND,
            {"ok": False, "error": "completion_evidence_not_found"},
        )
        path_rejected = run_web_app.validate_completion_evidence_http_request(
            path="/api/completion-evidence/other",
            query="",
            header_pairs=header_pairs,
            bound_port=8790,
        )
        assert path_rejected == (
            HTTPStatus.NOT_FOUND,
            {"ok": False, "error": "completion_evidence_not_found"},
        )
        assert run_web_app.validate_completion_evidence_http_request(
            path=run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
            query="",
            header_pairs=header_pairs
            + [(f"X-Test-{index}", "x") for index in range(29)],
            bound_port=8790,
        )[0] == HTTPStatus.REQUEST_HEADER_FIELDS_TOO_LARGE
        assert run_web_app.parse_completion_evidence_json_body(
            b'{"task_id":"a","task_id":"b"}'
        )[0] == HTTPStatus.BAD_REQUEST
        assert run_web_app.parse_completion_evidence_json_body(b"[]")[0] == (
            HTTPStatus.BAD_REQUEST
        )
        assert run_web_app.handle_post_api(
            run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
            {},
        )[0] == HTTPStatus.NOT_FOUND

        http_id = "task-9008-http"
        http_path = tasks_dir / f"{http_id}.md"
        http_raw = task_bytes(http_id)
        http_path.write_bytes(http_raw)
        fixed_http_utc = lambda: "2026-07-24 07:00 UTC"
        direct_registry = run_web_app.CompletionEvidenceRegistry(
            token_factory=lambda: "h" * 32,
        )
        direct_preview = run_web_app.preview_completion_evidence(
            {"task_id": http_id, "completion_evidence": "HTTP proof"},
            registry=direct_registry,
            tasks_dir=tasks_dir,
            utc_now=fixed_http_utc,
        )
        assert direct_preview[0] == HTTPStatus.OK
        assert http_path.read_bytes() == http_raw

        http_registry = run_web_app.CompletionEvidenceRegistry(
            token_factory=lambda: "h" * 32,
        )
        server = run_web_app.ThreadingHTTPServer(
            (run_web_app.DEFAULT_HOST, 0),
            run_web_app.JarvisConsoleHandler,
        )
        server.completion_evidence_registry = http_registry
        server.completion_evidence_tasks_dir = tasks_dir
        server.completion_evidence_utc_now = fixed_http_utc
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        port = int(server.server_address[1])

        def post_evidence(
            path: str,
            payload: dict[str, Any],
            *,
            origin: str | None = None,
        ) -> tuple[int, dict[str, Any]]:
            connection = HTTPConnection(
                run_web_app.DEFAULT_HOST,
                port,
                timeout=10,
            )
            body = json.dumps(payload, ensure_ascii=True).encode("ascii")
            connection.request(
                "POST",
                path,
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Origin": (
                        origin
                        or f"http://{run_web_app.DEFAULT_HOST}:{port}"
                    ),
                },
            )
            response = connection.getresponse()
            response_payload = json.loads(response.read().decode("utf-8"))
            response_status = response.status
            connection.close()
            return response_status, response_payload

        try:
            rejected_http = post_evidence(
                run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
                {"task_id": http_id, "completion_evidence": "HTTP proof"},
                origin="http://127.0.0.1:1",
            )
            assert rejected_http[0] == HTTPStatus.FORBIDDEN
            assert (
                rejected_http[1]["error"]
                == "completion_evidence_origin_rejected"
            )
            http_preview = post_evidence(
                run_web_app.COMPLETION_EVIDENCE_PREVIEW_ENDPOINT,
                {"task_id": http_id, "completion_evidence": "HTTP proof"},
            )
            assert http_preview == direct_preview
            http_confirm = post_evidence(
                run_web_app.COMPLETION_EVIDENCE_CONFIRM_ENDPOINT,
                {
                    "token": http_preview[1]["token"],
                    "confirmation": "RECORD EVIDENCE",
                },
            )
            assert http_confirm[0] == HTTPStatus.OK
            assert http_confirm[1]["result_type"] == "recorded"
            assert http_confirm[1]["receipt"]["current_status"] == "DOING"
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=5)
        assert not server_thread.is_alive()
        assert (
            http_path.read_text(encoding="utf-8").count(
                "- completion_evidence: `HTTP proof`"
            )
            == 1
        )
    finally:
        shutil.rmtree(fixture_root, ignore_errors=True)

    assert not fixture_root.exists()
    assert production_snapshot() == before_production


def _test_task_view_bounded_reader() -> None:
    """Keep the bounded Task read scoped to the header block (task-0097).

    OVERVIEW_SNIPPET_BYTES bounds the read, not the file. The rule this
    replaced rejected any Task file larger than the bound before the parser saw
    it, so a valid header with an ordinary long body failed closed into
    metadata review and the Console displayed nothing else. These cases use the
    real read_task_view_text on real files: every other projection test in this
    file injects a text_reader and never reaches it.
    """

    limit = run_web_app.OVERVIEW_SNIPPET_BYTES
    file_name = "task-0510-bounded-reader.md"
    header = (
        "# task-0510-bounded-reader\n"
        "\n"
        "- id: `task-0510-bounded-reader`\n"
        "- title: `bounded reader probe`\n"
        "- status: `TODO`\n"
        "- repo: `jarvis-core`\n"
        "- created_at: `2026-01-01 00:00 UTC`\n"
        "- updated_at: `2026-01-01 00:00 UTC`\n"
        "- summary: `bounded reader probe summary`\n"
    ).encode("utf-8")
    assert len(header) < limit

    def read_probe(file_bytes: bytes) -> Any:
        with TemporaryDirectory() as probe_dir:
            probe_path = Path(probe_dir) / file_name
            probe_path.write_bytes(file_bytes)
            try:
                text = run_web_app.read_task_view_text(probe_path)
            except UnicodeDecodeError:
                return "invalid_utf8"
            except ValueError:
                return "fail_closed"
            assert len(text.encode("utf-8")) <= limit
            view = run_web_app.parse_task_view_text(file_name, text)
            assert view is not None
            return view

    # a body of ordinary column-0 Markdown bullets - the task-0096 shape - now
    # long enough that the reader has to carry it too
    bullet_body = b"\n## Body\n\n" + b"- an ordinary prose bullet\n" * 200
    assert len(header + bullet_body) > limit
    NL = b"\n"
    CONT_A = "  - 규칙: 위 필드의 연속이다".encode("utf-8")
    CONT_B = "  들여쓴 설명 줄도 마찬가지다".encode("utf-8")
    # an indented line continues the field above it, the shape this
    # repository's own task-template.md uses, and it must not close the
    # block early and strand the required fields below it
    continued_header = header.replace(
        b"- status: `TODO`" + NL,
        (b"- status: `TODO`" + NL + CONT_A + NL + CONT_B + NL),
    )
    for probe_bytes, expected_state, expected_reason, expected_field in (
        (header + b"\n## Body\n", "valid", None, None),
        (header + bullet_body, "valid", None, None),
        (continued_header + bullet_body, "valid", None, None),
        (
            header.replace(b"- repo: `jarvis-core`", b"- repo: jarvis-core")
            + bullet_body,
            "invalid",
            "invalid_text",
            "repo",
        ),
        (
            header.replace(b"- repo: `jarvis-core`", b"- bogus: `x`")
            + bullet_body,
            "invalid",
            "unsupported_field",
            "bogus",
        ),
    ):
        view = read_probe(probe_bytes)
        assert not isinstance(view, str), view
        assert view["parse_state"] == expected_state
        if expected_reason is None:
            assert view["group_id"] != "metadata_review"
        else:
            assert view["reason_code"] == expected_reason
            assert view["reason_field"] == expected_field
            assert view["group_id"] == "metadata_review"

    # the header block's terminator line decides: whole inside the prefix, or
    # not reachable at all
    terminator = b"## Body\n"
    for terminator_end, expected_valid in ((limit, True), (limit + 1, False)):
        lead = terminator_end - len(header) - len(terminator) - 8
        assert lead >= 0
        sweep = read_probe(
            b"<!--" + b"p" * lead + b"-->\n"
            + header
            + terminator
            + b"tail padding\n" * 400
        )
        if expected_valid:
            assert not isinstance(sweep, str), terminator_end
            assert sweep["parse_state"] == "valid"
        else:
            assert sweep == "fail_closed", terminator_end

    # a multi-byte character split by the bound must not reach the decoder
    multibyte_base = header + b"\n## Body\n"
    multibyte = (
        multibyte_base
        + b"x" * ((limit - len(multibyte_base) - 1) % 3)
        + "가".encode("utf-8") * 2000
    )
    try:
        multibyte[:limit].decode("utf-8", errors="strict")
        raise AssertionError("multi-byte probe must straddle the bound")
    except UnicodeDecodeError:
        pass
    multibyte_view = read_probe(multibyte)
    assert not isinstance(multibyte_view, str), multibyte_view
    assert multibyte_view["parse_state"] == "valid"

    # a header block wider than the bound, and invalid UTF-8 inside one
    assert read_probe(
        header + b"- source_command: `" + b"x" * limit + b"`\n" + b"\n## Body\n"
    ) == "fail_closed"
    assert read_probe(
        header.replace(b"- title: `bounded reader probe`", b"- title: `\x80`")
        + b"\n## Body\n"
    ) == "invalid_utf8"

    # the read stays bounded: one bounded prefix, never the whole file
    reader_source = inspect.getsource(run_web_app.read_task_view_text)
    assert "file.read(OVERVIEW_SNIPPET_BYTES + 1)" in reader_source
    assert "read_bytes" not in reader_source
    assert "read_text" not in reader_source

    # the default reader, through the projection: a Task file that is gone
    # still fails closed the way it always did
    missing_projection = run_web_app.project_task_view_items(
        [{"path": "memory/tasks/task-9999-not-on-disk.md"}]
    )
    assert len(missing_projection) == 1
    missing_view = missing_projection[0]["task_view"]
    assert missing_view["parse_state"] == "invalid"
    assert missing_view["reason_code"] == "invalid_text"
    assert missing_view["group_id"] == "metadata_review"

    # and on the real corpus: no Task whose stored header parses may be shown
    # as metadata review just because its body is long
    tasks_root = run_web_app.REPO_ROOT / "memory" / "tasks"
    corpus = sorted(
        path
        for path in tasks_root.rglob("*.md")
        if path.name != "task-template.md"
        and run_web_app.TASK_FILE_PATTERN.fullmatch(path.name)
    )
    assert corpus, "expected local Task records to check"
    for path in corpus:
        whole = run_web_app.parse_task_view_text(
            path.name, path.read_text(encoding="utf-8")
        )
        assert whole is not None
        projected = run_web_app.project_task_view_items(
            [{"path": path.relative_to(run_web_app.REPO_ROOT).as_posix()}]
        )[0]["task_view"]
        assert projected["parse_state"] == whole["parse_state"], path.name
        assert projected.get("reason_code") == whole.get("reason_code"), path.name


def _test_actionable_task_view_vertical_slice() -> None:
    _test_task_transition_vertical_slice()
    _test_completion_evidence_vertical_slice()
    _test_task_view_bounded_reader()
    watched_roots = (
        run_web_app.REPO_ROOT / "memory" / "tasks",
        run_web_app.REPO_ROOT / "reports",
    )

    def artifact_snapshot() -> tuple[tuple[str, int, int], ...]:
        snapshot: list[tuple[str, int, int]] = []
        for root in watched_roots:
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    stat_result = path.stat()
                    snapshot.append(
                        (
                            path.relative_to(run_web_app.REPO_ROOT).as_posix(),
                            stat_result.st_size,
                            stat_result.st_mtime_ns,
                        )
                    )
        return tuple(snapshot)

    def task_markdown(
        task_id: str,
        status: str,
        *,
        title: str = "Task title",
        summary: str = "Task summary",
        created_at: str = "2026-07-23 09:00 UTC",
        updated_at: str = "2026-07-23 10:00 UTC",
        repo: str = "jarvis-core",
        optional_lines: tuple[str, ...] = (),
    ) -> str:
        return (
            "\n".join(
                [
                    f"# {task_id}",
                    "",
                    f"- id: `{task_id}`",
                    f"- title: `{title}`",
                    f"- status: `{status}`",
                    # task-0173: a valid ON_HOLD record carries hold_from.
                    *(
                        ("- hold_from: `TODO`",)
                        if status == "ON_HOLD"
                        and not any(
                            line.startswith("- hold_from:")
                            for line in optional_lines
                        )
                        else ()
                    ),
                    # task-0180: a valid CLOSED record carries closed_reason.
                    *(
                        ("- closed_reason: `fixture close`",)
                        if status == "CLOSED"
                        and not any(
                            line.startswith("- closed_reason:")
                            for line in optional_lines
                        )
                        else ()
                    ),
                    f"- repo: `{repo}`",
                    f"- created_at: `{created_at}`",
                    f"- updated_at: `{updated_at}`",
                    f"- summary: `{summary}`",
                    *optional_lines,
                ]
            )
            + "\n"
        )

    before_artifacts = artifact_snapshot()
    expected_status_rules = {
        "NEEDS_APPROVAL": (
            "needs_attention",
            10,
            "Review the summary and make the required decision outside Jarvis Console.",
        ),
        "BLOCKED": (
            "needs_attention",
            20,
            "Review the summary and clear the blocker outside Jarvis Console.",
        ),
        "FAILED": (
            "needs_attention",
            30,
            "Read the failure meaning and options on this card, then follow them or close it here with Close.",
        ),
        "DOING": (
            "in_progress",
            40,
            "Continue the work described in the summary outside Jarvis Console.",
        ),
        "TODO": (
            "ready",
            50,
            "Decide whether to start this task outside Jarvis Console.",
        ),
        # task-0173 (O4): its own group after Ready and before Completed.
        "ON_HOLD": (
            "on_hold",
            55,
            "Resume only after the Owner re-prioritizes this Task; the summary records why it is on hold.",
        ),
        "DONE": (
            "completed",
            60,
            "No next action is required.",
        ),
        # task-0180: final, after Completed.
        "CLOSED": (
            "closed",
            70,
            "No next action. The Owner closed this Task; closed_reason records why.",
        ),
    }
    # The rule table's own order is the display order, which task_view_counts
    # reuses for its hidden-by-status listing.
    assert list(run_web_app.TASK_VIEW_STATUS_RULES) == list(expected_status_rules)
    assert [group_id for group_id, _label in run_web_app.TASK_VIEW_GROUPS] == [
        "metadata_review",
        "needs_attention",
        "in_progress",
        "ready",
        "on_hold",
        "completed",
        "closed",
    ]
    for index, (status, expected_rule) in enumerate(
        expected_status_rules.items(),
        start=101,
    ):
        task_id = f"task-{index:04d}-{status.lower().replace('_', '-')}"
        view = run_web_app.parse_task_view_text(
            f"{task_id}.md",
            task_markdown(task_id, status),
        )
        assert view is not None
        assert view["parse_state"] == "valid"
        assert (
            view["group_id"],
            view["display_rank"],
            view["next_action"],
        ) == expected_rule
        assert set(view) == {
            "parse_state",
            "id",
            "title",
            "status",
            "updated_at",
            "summary",
            "completion_evidence",
            "has_completion_evidence",
            "execution",
            "hold_from",
            "closed_reason",
            "source_command",
            "group_id",
            "display_rank",
            "next_action",
            "read_only",
        }
        assert view["read_only"] is True
        assert view["hold_from"] == ("TODO" if status == "ON_HOLD" else None)
        assert view["closed_reason"] == (
            "fixture close" if status == "CLOSED" else None
        )
        assert view["source_command"] is None
        # task-0155: a Task without execution metadata has no execution section.
        assert view["execution"] is None

    # task-0155: the recorded Worker result is shown read-only. execution_status
    # follows docs/task-model.md section 10: executed and success -> success,
    # executed alone -> failed, otherwise not_executed. It is derived from
    # values that already passed the parser's checks and is never stored.
    execution_cases = (
        (
            "success",
            "DONE",
            (
                "- executed: `true`",
                "- success: `true`",
                "- dry_run: `false`",
                "- execution_summary: `worker candidate 2fe5262 passed Reviewer and QA after 0 repair(s)`",
            ),
            {
                "status": "success",
                "summary": "worker candidate 2fe5262 passed Reviewer and QA after 0 repair(s)",
            },
        ),
        (
            "failed",
            "FAILED",
            (
                "- executed: `true`",
                "- success: `false`",
                "- dry_run: `false`",
                "- execution_summary: `scope:repair_no_changes`",
            ),
            {"status": "failed", "summary": "scope:repair_no_changes"},
        ),
        (
            "not-executed",
            "DOING",
            (
                "- executed: `false`",
                "- success: `false`",
                "- dry_run: `true`",
                "- execution_summary: `dry run only`",
            ),
            {"status": "not_executed", "summary": "dry run only"},
        ),
        (
            "not-executed-success-flag",
            "DOING",
            ("- executed: `false`", "- success: `true`"),
            {"status": "not_executed", "summary": None},
        ),
        (
            "executed-without-success",
            "FAILED",
            ("- executed: `true`",),
            {"status": "failed", "summary": None},
        ),
        (
            "summary-missing",
            "DONE",
            ("- executed: `true`", "- success: `true`"),
            {"status": "success", "summary": None},
        ),
        # Any of the eight stored execution fields means execution metadata
        # exists; without `executed` the status is not_executed.
        (
            "summary-without-executed",
            "TODO",
            ("- execution_summary: `orphan summary`",),
            {"status": "not_executed", "summary": "orphan summary"},
        ),
        (
            "candidate-only",
            "TODO",
            ("- execution_candidate: `false`",),
            {"status": "not_executed", "summary": None},
        ),
        (
            "updated-at-only",
            "TODO",
            ("- execution_updated_at: `2026-07-23 10:30 UTC`",),
            {"status": "not_executed", "summary": None},
        ),
        (
            "success-without-executed",
            "DONE",
            ("- success: `true`",),
            {"status": "not_executed", "summary": None},
        ),
        # source_command is written by /task for every Task and is not an
        # execution field.
        (
            "source-command-only",
            "TODO",
            ("- source_command: `/task`",),
            None,
        ),
    )
    assert run_web_app.TASK_VIEW_EXECUTION_FIELDS == (
        (
            run_web_app.TASK_VIEW_OPTIONAL_TEXT_FIELDS
            - {"completion_evidence", "source_command"}
        )
        | run_web_app.TASK_VIEW_OPTIONAL_BOOLEAN_FIELDS
        | run_web_app.TASK_VIEW_OPTIONAL_TIMESTAMP_FIELDS
    )
    assert len(run_web_app.TASK_VIEW_EXECUTION_FIELDS) == 8
    for index, (slug, status, optional_lines, expected) in enumerate(
        execution_cases,
        start=201,
    ):
        task_id = f"task-{index:04d}-execution-{slug}"
        view = run_web_app.parse_task_view_text(
            f"{task_id}.md",
            task_markdown(task_id, status, optional_lines=optional_lines),
        )
        assert view is not None
        assert view["parse_state"] == "valid", (slug, view)
        assert view["status"] == status
        assert view["execution"] == expected, (slug, view["execution"])
        assert (view["group_id"], view["display_rank"]) == (
            run_web_app.TASK_VIEW_STATUS_RULES[status][:2]
        )
        assert "execution_updated_at" not in view
        if view["execution"] is not None:
            assert set(view["execution"]) == {"status", "summary"}

    # An execution boolean that fails the existing check still sends the Task
    # to metadata review; no execution section is derived from it.
    for index, (field_name, bad_value) in enumerate(
        (
            ("executed", "True"),
            ("executed", "1"),
            ("success", "yes"),
            ("executed", ""),
        ),
        start=221,
    ):
        task_id = f"task-{index:04d}-execution-invalid-boolean"
        optional_lines = (
            ("- executed: `true`", f"- success: `{bad_value}`")
            if field_name == "success"
            else (f"- executed: `{bad_value}`", "- success: `true`")
        )
        view = run_web_app.parse_task_view_text(
            f"{task_id}.md",
            task_markdown(task_id, "DONE", optional_lines=optional_lines),
        )
        assert view is not None
        assert view["parse_state"] == "invalid", (field_name, bad_value, view)
        assert view["group_id"] == "metadata_review"
        assert view["reason_code"] == "invalid_text"
        assert view["reason_field"] == field_name
        assert "execution" not in view

    # task-0098: a record using the documented ON_HOLD status is a valid Task,
    # not a metadata problem. task-0173 moved it to its own On hold group.
    on_hold_projection = run_web_app.project_task_view_items(
        [{"path": "memory/tasks/task-0108-on-hold.md"}],
        text_reader=lambda _path: task_markdown("task-0108-on-hold", "ON_HOLD"),
    )
    assert len(on_hold_projection) == 1
    on_hold_view = on_hold_projection[0]["task_view"]
    assert on_hold_view["parse_state"] == "valid"
    assert on_hold_view.get("reason_code") is None
    assert on_hold_view["status"] == "ON_HOLD"
    assert on_hold_view["group_id"] == "on_hold"
    assert on_hold_view["display_rank"] == 55
    assert on_hold_view["hold_from"] == "TODO"

    # task-0173: hold_from is present exactly while the Task is ON_HOLD and
    # names TODO or NEEDS_APPROVAL. The Console parser applies the writer's
    # rule, so any other shape is metadata review and cannot be resumed.
    assert TASK_HOLD_FROM_STATUSES == frozenset({"TODO", "NEEDS_APPROVAL"})
    for hold_status, hold_lines, expect_valid in (
        ("ON_HOLD", ("- hold_from: `NEEDS_APPROVAL`",), True),
        ("ON_HOLD", ("- hold_from: `DOING`",), False),
        ("ON_HOLD", ("- hold_from: `ON_HOLD`",), False),
        ("ON_HOLD", ("- hold_from: `todo`",), False),
        ("ON_HOLD", ("- hold_from: ``",), False),
        ("ON_HOLD", ("- hold_from: `TODO`", "- hold_from: `TODO`"), False),
        ("TODO", ("- hold_from: `TODO`",), False),
        ("NEEDS_APPROVAL", ("- hold_from: `NEEDS_APPROVAL`",), False),
        ("DOING", ("- hold_from: `TODO`",), False),
    ):
        hold_view = run_web_app.parse_task_view_text(
            "task-0109-hold-from.md",
            task_markdown(
                "task-0109-hold-from",
                hold_status,
                optional_lines=hold_lines,
            ),
        )
        assert (hold_view["parse_state"] == "valid") is expect_valid, (
            hold_status,
            hold_lines,
            hold_view,
        )
        if not expect_valid:
            assert hold_view["reason_field"] == "hold_from", hold_view
    missing_hold_from = task_markdown("task-0110-no-hold-from", "ON_HOLD").replace(
        "- hold_from: `TODO`\n", ""
    )
    assert "hold_from" not in missing_hold_from
    missing_view = run_web_app.parse_task_view_text(
        "task-0110-no-hold-from.md", missing_hold_from
    )
    assert missing_view["parse_state"] == "invalid"
    assert missing_view["reason_field"] == "hold_from"

    # task-0096: the metadata block ends at the first column-0 line that is not
    # a field, so an ordinary Markdown list in the body is prose. Before the fix
    # every "- " line anywhere in the file was read as metadata and 35
    # local Task records failed closed into metadata review.
    header_block_base = task_markdown(
        "task-0500-header-block-probe",
        "DONE",
    )
    for body_suffix in (
        "",
        "\n## Body\n\n- a prose bullet\n- another bullet\n",
        "\n## Body\n\n- valid: `true`\n",
        "\n## Body\n\n- status: `TODO`\n",
        "  - 규칙: indented continuation\n",
    ):
        body_view = run_web_app.parse_task_view_text(
            "task-0500-header-block-probe.md",
            header_block_base + body_suffix,
        )
        assert body_view is not None
        assert body_view["parse_state"] == "valid"
        assert body_view["group_id"] != "metadata_review"
        assert body_view["status"] == "DONE"

    # the boundary moved; the field checks inside the block did not
    for broken_text, broken_reason in (
        (
            header_block_base.replace("- repo: `jarvis-core`", "- repo: jarvis-core"),
            "invalid_text",
        ),
        (
            header_block_base.replace("- repo: `jarvis-core`", "- bogus: `x`"),
            "unsupported_field",
        ),
        (header_block_base + "- title: `dup`\n", "duplicate_field"),
        (
            header_block_base.replace("- repo: `jarvis-core`\n", ""),
            "missing_field",
        ),
        (
            header_block_base.replace("- status: `DONE`", "- status: `WEIRD`"),
            "invalid_status",
        ),
    ):
        broken_body_view = run_web_app.parse_task_view_text(
            "task-0500-header-block-probe.md",
            broken_text,
        )
        assert broken_body_view is not None
        assert broken_body_view["parse_state"] == "invalid"
        assert broken_body_view["reason_code"] == broken_reason
        assert broken_body_view["group_id"] == "metadata_review"

    same_status_a = run_web_app.parse_task_view_text(
        "task-0201-copy-a.md",
        task_markdown(
            "task-0201-copy-a",
            "BLOCKED",
            title="First unrelated title",
            summary="First unrelated summary",
        ),
    )
    same_status_b = run_web_app.parse_task_view_text(
        "task-0202-copy-b.md",
        task_markdown(
            "task-0202-copy-b",
            "BLOCKED",
            title="Completely different title",
            summary="Completely different summary",
        ),
    )
    assert same_status_a is not None and same_status_b is not None
    assert (
        same_status_a["next_action"].encode("utf-8")
        == same_status_b["next_action"].encode("utf-8")
    )

    optional_lines = (
        "- source_command: `/task`",
        "- execution_candidate: `true`",
        "- execution_request: `request`",
        "- execution_result: `result`",
        "- executed: `true`",
        "- success: `false`",
        "- dry_run: `true`",
        "- execution_updated_at: ``",
        "- execution_summary: `summary`",
    )
    optional_view = run_web_app.parse_task_view_text(
        "task-0301-optional.md",
        task_markdown(
            "task-0301-optional",
            "TODO",
            optional_lines=optional_lines,
        ),
    )
    plain_view = run_web_app.parse_task_view_text(
        "task-0301-optional.md",
        task_markdown("task-0301-optional", "TODO"),
    )
    assert optional_view is not None and plain_view is not None
    # task-0155: execution metadata now adds only the derived execution
    # section; every other key stays exactly as for the plain Task.
    # task-0180: source_command is shown too, so Close can tell a Worker-path Task.
    assert optional_view["execution"] == {
        "status": "failed",
        "summary": "summary",
    }
    assert plain_view["execution"] is None
    assert optional_view["source_command"] == "/task"
    assert plain_view["source_command"] is None
    assert {
        key: value
        for key, value in optional_view.items()
        if key not in {"execution", "source_command"}
    } == {
        key: value
        for key, value in plain_view.items()
        if key not in {"execution", "source_command"}
    }
    optional_false_view = run_web_app.parse_task_view_text(
        "task-0301-optional.md",
        task_markdown(
            "task-0301-optional",
            "TODO",
            optional_lines=("- execution_candidate: `false`",),
        ),
    )
    assert optional_false_view is not None
    assert optional_false_view["execution"] == {
        "status": "not_executed",
        "summary": None,
    }
    assert {
        key: value
        for key, value in optional_false_view.items()
        if key != "execution"
    } == {key: value for key, value in plain_view.items() if key != "execution"}
    optional_timestamp_view = run_web_app.parse_task_view_text(
        "task-0301-optional.md",
        task_markdown(
            "task-0301-optional",
            "TODO",
            optional_lines=(
                "- execution_updated_at: `2026-07-23 10:30 UTC`",
            ),
        ),
    )
    assert optional_timestamp_view is not None
    assert optional_timestamp_view["execution"] == {
        "status": "not_executed",
        "summary": None,
    }
    assert {
        key: value
        for key, value in optional_timestamp_view.items()
        if key != "execution"
    } == {key: value for key, value in plain_view.items() if key != "execution"}
    assert optional_view["completion_evidence"] is None
    assert optional_view["has_completion_evidence"] is False
    assert all(
        field_name not in optional_view
        for field_name in (
            (
                run_web_app.TASK_VIEW_OPTIONAL_TEXT_FIELDS
                - {"completion_evidence", "source_command"}
            )
            | run_web_app.TASK_VIEW_OPTIONAL_BOOLEAN_FIELDS
            | run_web_app.TASK_VIEW_OPTIONAL_TIMESTAMP_FIELDS
        )
    )

    valid_base = task_markdown("task-0401-invalid", "TODO")
    invalid_cases = (
        (
            "task-0401-invalid.md",
            valid_base.replace("- summary: `Task summary`\n", ""),
            "missing_field",
            "summary",
        ),
        (
            "task-0401-invalid.md",
            valid_base + "- title: `Duplicate`\n",
            "duplicate_field",
            "title",
        ),
        (
            "task-0401-invalid.md",
            valid_base + "- unexpected: `value`\n",
            "unsupported_field",
            "unexpected",
        ),
        (
            "task-0401-invalid.md",
            task_markdown("not-a-task-id", "TODO"),
            "invalid_id",
            "id",
        ),
        (
            "task-0402-other.md",
            valid_base,
            "id_path_mismatch",
            "id",
        ),
        (
            "task-0401-invalid.md",
            task_markdown("task-0401-invalid", "UNKNOWN"),
            "invalid_status",
            "status",
        ),
        (
            "task-0401-invalid.md",
            task_markdown(
                "task-0401-invalid",
                "TODO",
                updated_at="2026-7-23 10:00 UTC",
            ),
            "invalid_updated_at",
            "updated_at",
        ),
        (
            "task-0401-invalid.md",
            task_markdown(
                "task-0401-invalid",
                "TODO",
                title="Unsafe\x00title",
            ),
            "invalid_text",
            "title",
        ),
        (
            "task-0401-invalid.md",
            task_markdown(
                "task-0401-invalid",
                "TODO",
                title="x" * 121,
            ),
            "field_too_long",
            "title",
        ),
        (
            "task-0401-invalid.md",
            valid_base.replace("- title: `Task title`", "- title: Task title"),
            "invalid_text",
            "title",
        ),
        (
            "task-0401-invalid.md",
            valid_base + "- executed: `True`\n",
            "invalid_text",
            "executed",
        ),
        (
            "task-0401-invalid.md",
            valid_base + "- execution_candidate: `candidate`\n",
            "invalid_text",
            "execution_candidate",
        ),
        (
            "task-0401-invalid.md",
            valid_base + "- source_command: ``\n",
            "invalid_text",
            "source_command",
        ),
        (
            "task-0401-invalid.md",
            valid_base + "- execution_updated_at: `yesterday`\n",
            "invalid_updated_at",
            "execution_updated_at",
        ),
        (
            "task-0401-invalid.md",
            valid_base
            + "- source_command: `/task`\n"
            + "- source_command: `/status`\n",
            "duplicate_field",
            "source_command",
        ),
    )
    for file_name, text, reason_code, reason_field in invalid_cases:
        invalid_view = run_web_app.parse_task_view_text(file_name, text)
        assert invalid_view is not None
        assert invalid_view == {
            "parse_state": "invalid",
            "group_id": "metadata_review",
            "display_rank": 0,
            "next_action": (
                "Review this task file's metadata outside Jarvis Console."
            ),
            "reason_code": reason_code,
            "reason_field": reason_field,
            "read_only": True,
        }
    assert (
        run_web_app.parse_task_view_text("task-template.md", valid_base) is None
    )
    assert run_web_app.parse_task_view_text("notes.md", valid_base) is None

    selected_items = [
        {"path": "memory/tasks/task-0507-invalid-b.md"},
        {"path": "memory/tasks/task-0506-invalid-a.md"},
        {"path": "memory/tasks/task-0501-todo-old.md"},
        {"path": "memory/tasks/task-0502-todo-new.md"},
        {"path": "memory/tasks/task-0503-blocked.md"},
        {"path": "memory/tasks/task-0504-done.md"},
        {"path": "memory/tasks/task-0505-doing.md"},
    ]
    task_texts = {
        "memory/tasks/task-0507-invalid-b.md": task_markdown(
            "task-0507-invalid-b",
            "TODO",
        ).replace("- summary: `Task summary`\n", ""),
        "memory/tasks/task-0506-invalid-a.md": task_markdown(
            "task-0506-invalid-a",
            "TODO",
        ).replace("- summary: `Task summary`\n", ""),
        "memory/tasks/task-0501-todo-old.md": task_markdown(
            "task-0501-todo-old",
            "TODO",
            updated_at="2026-07-22 10:00 UTC",
        ),
        "memory/tasks/task-0502-todo-new.md": task_markdown(
            "task-0502-todo-new",
            "TODO",
            updated_at="2026-07-23 10:00 UTC",
        ),
        "memory/tasks/task-0503-blocked.md": task_markdown(
            "task-0503-blocked",
            "BLOCKED",
        ),
        "memory/tasks/task-0504-done.md": task_markdown(
            "task-0504-done",
            "DONE",
        ),
        "memory/tasks/task-0505-doing.md": task_markdown(
            "task-0505-doing",
            "DOING",
        ),
    }

    def fixture_reader(path: Path) -> str:
        relative_path = path.relative_to(run_web_app.REPO_ROOT).as_posix()
        return task_texts[relative_path]

    first_projection = run_web_app.project_task_view_items(
        selected_items,
        text_reader=fixture_reader,
    )
    second_projection = run_web_app.project_task_view_items(
        selected_items,
        text_reader=fixture_reader,
    )
    assert first_projection == second_projection
    assert [item["path"] for item in first_projection] == [
        "memory/tasks/task-0506-invalid-a.md",
        "memory/tasks/task-0507-invalid-b.md",
        "memory/tasks/task-0503-blocked.md",
        "memory/tasks/task-0505-doing.md",
        "memory/tasks/task-0502-todo-new.md",
        "memory/tasks/task-0501-todo-old.md",
        "memory/tasks/task-0504-done.md",
    ]
    group_counts = {
        group_id: sum(
            item["task_view"]["group_id"] == group_id
            for item in first_projection
        )
        for group_id, _title in run_web_app.TASK_VIEW_GROUPS
    }
    assert group_counts == {
        "metadata_review": 2,
        "needs_attention": 1,
        "in_progress": 1,
        "ready": 2,
        "on_hold": 0,
        "completed": 1,
        "closed": 0,
    }

    cap_candidates = [
        *[
            {"path": f"memory/tasks/recent-note-{index}.md"}
            for index in range(9)
        ],
        {"path": "memory/tasks/task-0601-selected.md"},
        {"path": "memory/tasks/task-0602-not-selected.md"},
    ]
    cap_texts = {
        "memory/tasks/task-0601-selected.md": task_markdown(
            "task-0601-selected",
            "TODO",
        ),
        "memory/tasks/task-0602-not-selected.md": task_markdown(
            "task-0602-not-selected",
            "BLOCKED",
        ),
    }
    reader_calls: list[str] = []

    def cap_reader(path: Path) -> str:
        relative_path = path.relative_to(run_web_app.REPO_ROOT).as_posix()
        reader_calls.append(relative_path)
        return cap_texts[relative_path]

    capped_projection = run_web_app.project_task_view_items(
        cap_candidates[: run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY],
        text_reader=cap_reader,
    )
    assert [item["path"] for item in capped_projection] == [
        "memory/tasks/task-0601-selected.md"
    ]
    assert reader_calls == ["memory/tasks/task-0601-selected.md"]

    direct_status, direct_payload = run_web_app.handle_get_api("/api/overview")
    repeat_status, repeat_payload = run_web_app.handle_get_api("/api/overview")
    assert direct_status == repeat_status == HTTPStatus.OK
    assert direct_payload == repeat_payload
    assert direct_payload["notes"][:2] == [
        "/api/overview discovery and basic details are read-only.",
        (
            "Only explicit Start / Complete, Hold / Resume and Close Preview + "
            "Confirm may update a selected valid Task's status and updated_at; "
            "Hold and Resume also write and remove hold_from, and Close writes "
            "closed_reason. Record Completion "
            "Evidence Preview + Confirm may append one completion_evidence "
            "value and update only updated_at for an eligible DOING Task; it "
            "does not validate evidence, change status, complete, or execute "
            "the Task."
        ),
    ]
    assert all(
        "does not create or mutate tasks" not in note
        for note in direct_payload["notes"]
    )
    assert all("task_view" in item for item in direct_payload["tasks"])
    assert len(direct_payload["tasks"]) <= (
        run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY
    )
    assert (
        [group["group_id"] for group in direct_payload["recent_groups"]][0]
        == "tasks"
    )
    assert all(
        "task_view" not in item
        for item in direct_payload["recent_groups"][0]["items"]
    )

    server = run_web_app.ThreadingHTTPServer(
        (run_web_app.DEFAULT_HOST, 0),
        run_web_app.JarvisConsoleHandler,
    )
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    port = int(server.server_address[1])
    try:
        connection = HTTPConnection(run_web_app.DEFAULT_HOST, port, timeout=10)
        connection.request("GET", "/api/overview")
        response = connection.getresponse()
        http_payload = json.loads(response.read().decode("utf-8"))
        response_status = response.status
        connection.close()
        assert response_status == HTTPStatus.OK
        assert http_payload == direct_payload
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
    assert not server_thread.is_alive()

    app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(encoding="utf-8")
    web_app_source = Path(run_web_app.__file__).read_text(encoding="utf-8")
    for exact_text in (
        "Actionable Task View",
        "Read-only discovery",
        "Confirmed bounded Task updates only",
        "Preview + Confirm required",
        "Record Completion Evidence appends one evidence value and updates only updated_at for an eligible DOING Task.",
        "Needs metadata review",
        "Needs attention",
        "In progress",
        "Ready",
        "Completed",
        "Shows up to 10 Tasks, attention first then most recently updated; this is not the full backlog.",
        "Display order:",
        "Displayed total:",
        "Status",
        "Title",
        "Task ID",
        "Updated",
        "Summary",
        "Completion evidence",
        "Record Completion Evidence",
        "Next action",
        "Path",
        "Read-only",
    ):
        assert exact_text in app_js
    # task-0105: the disclosure above states the cap as prose, and its number
    # was a bare literal with nothing tying it to the constant that actually
    # caps the list. Raising OVERVIEW_MAX_ITEMS_PER_DIRECTORY would have left
    # the page claiming "up to 10" while showing more, with every suite green.
    assert (
        f"up to {run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY} Tasks" in app_js
    )
    for _status, (_group_id, _rank, next_action) in (
        expected_status_rules.items()
    ):
        assert next_action in web_app_source
    renderer_source = app_js.split(
        "function actionableTaskItemMarkup",
        1,
    )[1].split("function renderRecentMilestoneEvidence", 1)[0]
    for escaping_contract in (
        "escapeHtml(title)",
        "escapeHtml(status)",
        "escapeHtml(taskId)",
        "escapeHtml(updatedAt)",
        "escapeHtml(summary)",
        "escapeHtml(accessClass)",
        "escapeHtml(accessLabel)",
        'escapeHtml(view.next_action || "")',
        'escapeHtml(item.path || "")',
        "escapeHtml(view.id)",
        "escapeHtml(action)",
        'escapeHtml(view.execution.status || "")',
        'escapeHtml(view.execution.summary || "Not recorded")',
        # task-0236: the Owner-review wait label, shown only when the view carries it.
        "escapeHtml(view.execution.wait_label)",
    ):
        assert escaping_contract in renderer_source
    # task-0155: execution_updated_at is deliberately not displayed.
    assert "execution_updated_at" not in renderer_source
    # task-0173: buttons come from one per-status table; a status missing
    # from it renders none, so DOING never offers Hold.
    assert "const actionsByStatus = {" in renderer_source
    assert (
        "const actions = valid ? actionsByStatus[view.status] || [] : [];"
        in renderer_source
    )
    assert "<form" not in renderer_source
    assert renderer_source.count(
        'fetch("/api/task-transition/preview"'
    ) == 1
    assert renderer_source.count(
        'fetch("/api/task-transition/confirm"'
    ) == 1
    assert renderer_source.count(
        'fetch("/api/completion-evidence/preview"'
    ) == 1
    assert renderer_source.count(
        'fetch("/api/completion-evidence/confirm"'
    ) == 1
    assert renderer_source.count("fetch(") == 4
    assert "onclick" not in renderer_source

    escape_source = "function escapeHtml" + app_js.split(
        "function escapeHtml",
        1,
    )[1].split("function truncateText", 1)[0]
    item_renderer_source = (
        "function actionableTaskItemMarkup"
        + app_js.split(
            "function actionableTaskItemMarkup",
            1,
        )[1].split("function taskTransitionReceiptMarkup", 1)[0]
    )
    # task-0103: these two lists are the renderer's entire status contract,
    # and ON_HOLD ended up in neither when task-0098 widened the vocabulary,
    # so no test ever rendered it. Their union is checked against the status
    # rules, which makes an eighth status fail here instead of slipping past.
    # task-0173: NEEDS_APPROVAL offers Hold and ON_HOLD offers Resume.
    # task-0206: FAILED offers Close.
    badge_guarded_statuses = ("TODO", "DOING", "NEEDS_APPROVAL", "ON_HOLD", "FAILED")
    # task-0180: CLOSED is final, so it renders read-only.
    badge_read_only_statuses = (
        "BLOCKED",
        "DONE",
        "CLOSED",
    )
    assert not set(badge_guarded_statuses) & set(badge_read_only_statuses)
    assert set(badge_guarded_statuses) | set(badge_read_only_statuses) == set(
        run_web_app.TASK_VIEW_STATUS_RULES
    )
    badge_harness = (
        f"{escape_source}\n"
        "const taskTransitionLastReceipt = null;\n"
        "const completionEvidenceLastReceipt = null;\n"
        "function taskTransitionReceiptMarkup() { return \"\"; }\n"
        "function completionEvidenceReceiptMarkup() { return \"\"; }\n"
        f"{item_renderer_source}\n"
        f"const guardedStatuses = {json.dumps(list(badge_guarded_statuses))};\n"
        f"const readOnlyStatuses = {json.dumps(list(badge_read_only_statuses))};\n"
        """
function fixtureItem(status, parseState = "valid") {
  const valid = parseState === "valid";
  return {
    path: `memory/tasks/task-9001-${String(status).toLowerCase()}.md`,
    task_view: valid
      ? {
          parse_state: "valid",
          id: `task-9001-${String(status).toLowerCase().replaceAll("_", "-")}`,
          title: `${status} title`,
          status,
          updated_at: "2026-07-23 10:00 UTC",
          summary: `${status} summary`,
          next_action: "Review next action.",
        }
      : {
          parse_state: "invalid",
          reason_code: "missing_field",
          reason_field: "summary",
          next_action: "Repair metadata.",
        },
  };
}
const guardedBadge =
  '<span class="overview-badge approval-needed">Preview + Confirm required</span>';
const readOnlyBadge =
  '<span class="overview-badge read-only">Read-only</span>';
for (const status of guardedStatuses) {
  const html = actionableTaskItemMarkup(fixtureItem(status));
  if (!html.includes(guardedBadge) || html.includes(readOnlyBadge)) {
    throw new Error(`${status} did not render the guarded badge exactly`);
  }
}
for (const status of readOnlyStatuses) {
  const html = actionableTaskItemMarkup(fixtureItem(status));
  if (!html.includes(readOnlyBadge) || html.includes(guardedBadge)) {
    throw new Error(`${status} did not render the read-only badge exactly`);
  }
  if (!html.includes(`<span class="overview-badge">${status}</span>`)) {
    throw new Error(`${status} did not render its own status badge`);
  }
  if (html.includes("preview-task-transition")) {
    throw new Error(`${status} unexpectedly rendered a transition action`);
  }
  if (html.includes("preview-completion-evidence")) {
    throw new Error(`${status} unexpectedly rendered an evidence action`);
  }
}
const metadataHtml = actionableTaskItemMarkup(
  fixtureItem("METADATA_REVIEW", "invalid"),
);
if (!metadataHtml.includes(readOnlyBadge) ||
    metadataHtml.includes(guardedBadge) ||
    metadataHtml.includes("preview-task-transition")) {
  throw new Error("metadata review did not render read-only exactly");
}
// task-0155: the execution rows appear only when the view carries execution,
// are escaped, and do not change the badge or the action buttons.
for (const status of [...guardedStatuses, ...readOnlyStatuses]) {
  const plainHtml = actionableTaskItemMarkup(fixtureItem(status));
  if (plainHtml.includes("Execution result") ||
      plainHtml.includes("Execution summary")) {
    throw new Error(`${status} without execution rendered execution rows`);
  }
  const withExecution = fixtureItem(status);
  withExecution.task_view.execution = {
    status: "failed",
    summary: "scope:repair_no_changes <b>&</b>",
  };
  const executionHtml = actionableTaskItemMarkup(withExecution);
  if (!executionHtml.includes("<dt>Execution result</dt><dd>failed</dd>") ||
      !executionHtml.includes(
        "<dt>Execution summary</dt><dd>scope:repair_no_changes &lt;b&gt;&amp;&lt;/b&gt;</dd>",
      ) ||
      executionHtml.includes("<b>&</b>")) {
    throw new Error(`${status} did not render escaped execution rows`);
  }
  const strip = (html) => html
    .replace(/<dt>Execution result<\\/dt><dd>[^<]*<\\/dd>/, "")
    .replace(/<dt>Execution summary<\\/dt><dd>[^<]*<\\/dd>/, "")
    .replace(/\\s+/g, " ");
  if (strip(executionHtml) !== strip(plainHtml)) {
    throw new Error(`${status} execution rows changed other card markup`);
  }
}
const missingSummary = fixtureItem("DONE");
missingSummary.task_view.execution = { status: "success", summary: null };
if (!actionableTaskItemMarkup(missingSummary).includes(
  "<dt>Execution summary</dt><dd>Not recorded</dd>",
)) {
  throw new Error("missing execution summary did not render Not recorded");
}
const invalidWithExecution = fixtureItem("METADATA_REVIEW", "invalid");
invalidWithExecution.task_view.execution = { status: "success", summary: "x" };
if (actionableTaskItemMarkup(invalidWithExecution).includes("Execution result")) {
  throw new Error("metadata review rendered execution rows");
}
"""
    )
    badge_completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=badge_harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert badge_completed.returncode == 0, (
        "Actionable Task badge renderer harness failed: "
        f"{badge_completed.stdout}\n{badge_completed.stderr}"
    )
    parser_projection_source = (
        inspect.getsource(run_web_app.parse_task_view_text)
        + inspect.getsource(run_web_app.project_task_view_items)
    ).lower().replace("fullmatch", "")
    assert "llm" not in parser_projection_source
    assert "openai" not in parser_projection_source
    assert artifact_snapshot() == before_artifacts


def _test_overview_refresh_write_receipt_separation() -> None:
    """Keep Task-write receipts authoritative across bounded Overview refreshes."""

    app_js = (
        Path(__file__).resolve().parent / "web" / "app.js"
    ).read_text(encoding="utf-8")
    load_start = app_js.index("async function loadOverview(")
    load_end = app_js.index("\nasync function loadHistory(", load_start)
    evidence_start = app_js.index("async function confirmCompletionEvidence(")
    evidence_end = app_js.index(
        "\nfunction renderTaskTransitionPreview(",
        evidence_start,
    )
    transition_start = app_js.index("async function confirmTaskTransition(")
    transition_end = app_js.index(
        "\nfunction renderActionableTaskView(",
        transition_start,
    )
    load_source = app_js[load_start:load_end]
    evidence_source = app_js[evidence_start:evidence_end]
    transition_source = app_js[transition_start:transition_end]

    assert 'fetch("/api/overview")' in load_source
    assert 'result: "rendered"' in load_source
    assert 'result: "failed"' in load_source
    assert 'result: "stale"' in load_source
    assert "requestGeneration !== overviewRequestGeneration" in load_source
    assert "overviewSettledGeneration = requestGeneration" in load_source
    assert 'fetch("/api/completion-evidence/confirm"' in evidence_source
    assert 'fetch("/api/task-transition/confirm"' in transition_source
    assert "/preview" not in evidence_source
    assert "/preview" not in transition_source
    assert "completionEvidenceLastReceipt = data" in evidence_source
    assert "taskTransitionLastReceipt = data" in transition_source
    assert evidence_source.index("completionEvidenceLastReceipt = data") < (
        evidence_source.index("await loadOverview({ announce: false })")
    )
    assert transition_source.index("taskTransitionLastReceipt = data") < (
        transition_source.index("await loadOverview({ announce: false })")
    )
    assert "const liveTarget = completionEvidenceResultElement(" in evidence_source
    assert "data.receipt?.task_id" in evidence_source
    assert "const liveTarget = taskTransitionResultElement(" in transition_source
    assert "data.receipt?.task_id" in transition_source
    assert "superseded by a newer request" in evidence_source
    assert "superseded by a newer request" in transition_source
    assert (
        "Overview refresh failed. The receipt remains authoritative."
        in transition_source
    )
    assert "Completion evidence write succeeded; Overview refresh failed. " in (
        evidence_source
    )
    assert (
        "overviewSettledGeneration < overviewRequestGeneration"
        in evidence_source
    )
    assert (
        "overviewSettledGeneration < overviewRequestGeneration"
        in transition_source
    )
    actionable_source = app_js[
        app_js.index("function actionableTaskItemMarkup("):
        app_js.index("\nfunction taskTransitionReceiptMarkup(")
    ]
    assert (
        "taskTransitionLastReceipt?.receipt?.task_id === view.id"
        in actionable_source
    )
    assert "taskTransitionReceiptMarkup(taskTransitionLastReceipt)" in actionable_source
    assert (
        "completionEvidenceLastReceipt?.receipt?.task_id === view.id"
        in actionable_source
    )
    assert (
        "completionEvidenceReceiptMarkup(completionEvidenceLastReceipt)"
        in actionable_source
    )
    refresh_handler = app_js[
        app_js.index("if (refreshOverviewButton) {"):
        app_js.index("\nif (refreshHistoryButton) {")
    ]
    assert "retryOverviewRefresh();" in refresh_handler
    assert "function retryOverviewRefresh()" in load_source

    harness = "\n".join(
        (
            "const tasksDetails = { innerHTML: 'initial' };",
            "const statusText = { textContent: '' };",
            "const nextActionText = { textContent: '' };",
            "let overviewRequestGeneration = 0;",
            "let overviewSettledGeneration = 0;",
            "let overviewHasRendered = false;",
            "let completionEvidenceBusy = false;",
            "let completionEvidenceToken = '';",
            "let completionEvidenceConfirmation = '';",
            "let completionEvidenceTaskId = '';",
            "let completionEvidenceLastReceipt = null;",
            "let taskTransitionBusy = false;",
            "let taskTransitionToken = '';",
            "let taskTransitionConfirmation = '';",
            "let taskTransitionTaskId = '';",
            "let taskTransitionLastReceipt = null;",
            "function newTarget() { return { innerHTML: '', querySelector: () => ({ disabled: false, textContent: '' }) }; }",
            "let evidenceTarget = newTarget();",
            "let transitionTarget = newTarget();",
            "function completionEvidenceResultElement() { return evidenceTarget; }",
            "function taskTransitionResultElement() { return transitionTarget; }",
            "function completionEvidenceReceiptMarkup(data) { return `evidence-receipt:${data.receipt.task_id}`; }",
            "function taskTransitionReceiptMarkup(data) { return `transition-receipt:${data.receipt.task_id}`; }",
            "function escapeHtml(value) { return String(value || ''); }",
            "let renderCount = 0;",
            "function renderOverview(data) {",
            "  renderCount += 1;",
            "  tasksDetails.innerHTML = `overview:${data.marker}|evidence:${completionEvidenceLastReceipt?.receipt?.task_id || ''}|transition:${taskTransitionLastReceipt?.receipt?.task_id || ''}`;",
            "}",
            "const fetchCalls = [];",
            "let fetchHandler = null;",
            "function fetch(url, options = {}) {",
            "  fetchCalls.push({ url, method: options.method || 'GET', body: options.body || '' });",
            "  return fetchHandler(url, options);",
            "}",
            "function jsonResponse(status, data) {",
            "  return Promise.resolve({ ok: status >= 200 && status < 300, status, json: async () => data });",
            "}",
            "function malformedResponse(status = 200) {",
            "  return Promise.resolve({ ok: true, status, json: async () => { throw new Error('malformed overview'); } });",
            "}",
            load_source,
            evidence_source,
            transition_source,
            "(async () => {",
            "  fetchHandler = () => jsonResponse(500, { ok: false, error: 'initial unavailable' });",
            "  const initialFailure = await loadOverview();",
            "  if (initialFailure.result !== 'failed' || !tasksDetails.innerHTML.includes('Overview failed: initial unavailable')) {",
            "    throw new Error('initial Overview failure was not rendered');",
            "  }",
            "  fetchHandler = () => jsonResponse(200, { ok: true, marker: 'last-good' });",
            "  const firstSuccess = await loadOverview();",
            "  if (firstSuccess.result !== 'rendered' || tasksDetails.innerHTML !== 'overview:last-good|evidence:|transition:') {",
            "    throw new Error('first successful Overview was not rendered');",
            "  }",
            "  const lastGood = tasksDetails.innerHTML;",
            "  fetchHandler = () => jsonResponse(500, { ok: false, error: 'refresh 500' });",
            "  if ((await loadOverview()).result !== 'failed' || tasksDetails.innerHTML !== lastGood) {",
            "    throw new Error('500 refresh replaced last-good Overview');",
            "  }",
            "  fetchHandler = () => malformedResponse();",
            "  if ((await loadOverview()).result !== 'failed' || tasksDetails.innerHTML !== lastGood) {",
            "    throw new Error('malformed refresh replaced last-good Overview');",
            "  }",
            "  fetchHandler = () => Promise.reject(new Error('transport down'));",
            "  if ((await loadOverview()).result !== 'failed' || tasksDetails.innerHTML !== lastGood) {",
            "    throw new Error('transport failure replaced last-good Overview');",
            "  }",
            "  let resolveA;",
            "  let resolveB;",
            "  let reverseCall = 0;",
            "  fetchHandler = () => new Promise((resolve) => {",
            "    reverseCall += 1;",
            "    if (reverseCall === 1) { resolveA = resolve; } else { resolveB = resolve; }",
            "  });",
            "  const requestA = loadOverview({ announce: false });",
            "  const requestB = loadOverview({ announce: false });",
            "  resolveB({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'newer-B' }) });",
            "  const resultB = await requestB;",
            "  resolveA({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'older-A' }) });",
            "  const resultA = await requestA;",
            "  if (resultB.result !== 'rendered' || resultA.result !== 'stale' || !tasksDetails.innerHTML.startsWith('overview:newer-B')) {",
            "    throw new Error('reverse A/B settlement did not suppress stale Overview');",
            "  }",
            "  const evidenceReceipt = {",
            "    ok: true, result_type: 'recorded',",
            "    receipt: { task_id: 'task-evidence', recommendation: 'Review evidence.' },",
            "  };",
            "  completionEvidenceToken = 'evidence-token';",
            "  completionEvidenceConfirmation = 'RECORD EVIDENCE';",
            "  completionEvidenceTaskId = 'task-evidence';",
            "  const beforeEvidenceOverview = tasksDetails.innerHTML;",
            "  let resolveEvidencePost;",
            "  fetchHandler = (url) => {",
            "    if (url === '/api/completion-evidence/confirm') {",
            "      return new Promise((resolve) => { resolveEvidencePost = resolve; });",
            "    }",
            "    return jsonResponse(500, { ok: false, error: 'post-write refresh failed' });",
            "  };",
            "  const evidenceCallStart = fetchCalls.length;",
            "  const oldEvidenceTarget = evidenceTarget;",
            "  const evidenceConfirm = confirmCompletionEvidence();",
            "  evidenceTarget = newTarget();",
            "  resolveEvidencePost({ ok: true, status: 200, json: async () => evidenceReceipt });",
            "  await evidenceConfirm;",
            "  const evidenceCalls = fetchCalls.slice(evidenceCallStart);",
            "  if (completionEvidenceLastReceipt !== evidenceReceipt || evidenceTarget.innerHTML !== 'evidence-receipt:task-evidence') {",
            "    throw new Error('evidence receipt did not survive refresh failure');",
            "  }",
            "  if (oldEvidenceTarget.innerHTML === 'evidence-receipt:task-evidence') {",
            "    throw new Error('evidence receipt rendered into detached target');",
            "  }",
            "  if (tasksDetails.innerHTML !== beforeEvidenceOverview || !statusText.textContent.includes('write succeeded; Overview refresh failed')) {",
            "    throw new Error('evidence write/refresh result was confused');",
            "  }",
            "  if (evidenceCalls.length !== 2 || evidenceCalls[0].url !== '/api/completion-evidence/confirm' || evidenceCalls[0].method !== 'POST' || evidenceCalls[1].url !== '/api/overview' || evidenceCalls[1].method !== 'GET') {",
            "    throw new Error('evidence request contract changed');",
            "  }",
            "  const evidenceBody = JSON.parse(evidenceCalls[0].body);",
            "  if (JSON.stringify(Object.keys(evidenceBody).sort()) !== JSON.stringify(['confirmation', 'token']) || evidenceBody.token !== 'evidence-token' || evidenceBody.confirmation !== 'RECORD EVIDENCE') {",
            "    throw new Error('evidence confirm body changed');",
            "  }",
            "  const postsBeforeRetry = fetchCalls.filter((call) => call.method === 'POST').length;",
            "  fetchHandler = () => jsonResponse(200, { ok: true, marker: 'retry-good' });",
            "  const retryCallStart = fetchCalls.length;",
            "  if ((await retryOverviewRefresh()).result !== 'rendered') { throw new Error('Overview retry failed'); }",
            "  const retryCalls = fetchCalls.slice(retryCallStart);",
            "  const postsAfterRetry = fetchCalls.filter((call) => call.method === 'POST').length;",
            "  if (postsAfterRetry !== postsBeforeRetry || retryCalls.length !== 1 || retryCalls[0].url !== '/api/overview' || retryCalls[0].method !== 'GET') {",
            "    throw new Error('Overview retry repeated write authority');",
            "  }",
            "  if (retryCalls.some((call) => call.url.includes('/preview') || call.url.includes('/confirm'))) {",
            "    throw new Error('named Overview retry requested write/token authority');",
            "  }",
            "  if (completionEvidenceLastReceipt !== evidenceReceipt || !tasksDetails.innerHTML.includes('evidence:task-evidence')) {",
            "    throw new Error('evidence receipt was lost after successful retry');",
            "  }",
            "  const transitionReceipt = {",
            "    ok: true, result_type: 'updated',",
            "    receipt: { task_id: 'task-transition', transition: 'TODO -> DOING' },",
            "  };",
            "  taskTransitionToken = 'transition-token';",
            "  taskTransitionConfirmation = 'START TASK';",
            "  taskTransitionTaskId = 'task-transition';",
            "  const beforeTransitionOverview = tasksDetails.innerHTML;",
            "  let resolveTransitionPost;",
            "  let resolveTransitionOverview;",
            "  let resolveNewerTransitionOverview;",
            "  let transitionOverviewCount = 0;",
            "  fetchHandler = (url) => {",
            "    if (url === '/api/task-transition/confirm') {",
            "      return new Promise((resolve) => { resolveTransitionPost = resolve; });",
            "    }",
            "    transitionOverviewCount += 1;",
            "    if (transitionOverviewCount === 1) {",
            "      return new Promise((resolve) => { resolveTransitionOverview = resolve; });",
            "    }",
            "    return new Promise((resolve) => { resolveNewerTransitionOverview = resolve; });",
            "  };",
            "  const transitionCallStart = fetchCalls.length;",
            "  const oldTransitionTarget = transitionTarget;",
            "  const transitionConfirm = confirmTaskTransition();",
            "  transitionTarget = newTarget();",
            "  resolveTransitionPost({ ok: true, status: 200, json: async () => transitionReceipt });",
            "  await Promise.resolve();",
            "  await Promise.resolve();",
            "  if (typeof resolveTransitionOverview !== 'function') {",
            "    throw new Error('post-write Overview request did not start');",
            "  }",
            "  const newerTransitionOverview = retryOverviewRefresh();",
            "  resolveTransitionOverview({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'superseded-transition' }) });",
            "  await transitionConfirm;",
            "  const transitionCalls = fetchCalls.slice(transitionCallStart);",
            "  if (taskTransitionLastReceipt !== transitionReceipt || transitionTarget.innerHTML !== 'transition-receipt:task-transition') {",
            "    throw new Error('transition receipt did not survive stale refresh');",
            "  }",
            "  if (oldTransitionTarget.innerHTML === 'transition-receipt:task-transition') {",
            "    throw new Error('transition receipt rendered into detached target');",
            "  }",
            "  if (tasksDetails.innerHTML !== beforeTransitionOverview || !statusText.textContent.includes('Task write succeeded: TODO -> DOING; its Overview refresh was superseded by a newer request')) {",
            "    throw new Error('transition write/stale refresh result was confused');",
            "  }",
            "  if (transitionCalls.length !== 3 || transitionCalls[0].url !== '/api/task-transition/confirm' || transitionCalls[0].method !== 'POST' || transitionCalls[1].url !== '/api/overview' || transitionCalls[1].method !== 'GET' || transitionCalls[2].url !== '/api/overview' || transitionCalls[2].method !== 'GET') {",
            "    throw new Error('transition request contract changed');",
            "  }",
            "  const transitionBody = JSON.parse(transitionCalls[0].body);",
            "  if (JSON.stringify(Object.keys(transitionBody).sort()) !== JSON.stringify(['confirmation', 'token']) || transitionBody.token !== 'transition-token' || transitionBody.confirmation !== 'START TASK') {",
            "    throw new Error('transition confirm body changed');",
            "  }",
            "  resolveNewerTransitionOverview({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'latest-after-pending' }) });",
            "  if ((await newerTransitionOverview).result !== 'rendered') {",
            "    throw new Error('pending newer Overview did not settle');",
            "  }",
            "  const settledLatestStatus = statusText.textContent;",
            "  if (!settledLatestStatus.includes('Project Control overview refreshed')) {",
            "    throw new Error('announcing retry did not publish latest success');",
            "  }",
            "  const transitionReceiptTwo = {",
            "    ok: true, result_type: 'updated',",
            "    receipt: { task_id: 'task-transition-two', transition: 'DOING -> DONE' },",
            "  };",
            "  taskTransitionToken = 'transition-token-two';",
            "  taskTransitionConfirmation = 'COMPLETE TASK';",
            "  taskTransitionTaskId = 'task-transition-two';",
            "  const beforeTransitionFailureOverview = tasksDetails.innerHTML;",
            "  let resolveTransitionFailurePost;",
            "  fetchHandler = (url) => {",
            "    if (url === '/api/task-transition/confirm') {",
            "      return new Promise((resolve) => { resolveTransitionFailurePost = resolve; });",
            "    }",
            "    return jsonResponse(500, { ok: false, error: 'post-write refresh failed' });",
            "  };",
            "  const transitionFailureCallStart = fetchCalls.length;",
            "  const oldTransitionFailureTarget = transitionTarget;",
            "  const transitionFailureConfirm = confirmTaskTransition();",
            "  transitionTarget = newTarget();",
            "  resolveTransitionFailurePost({ ok: true, status: 200, json: async () => transitionReceiptTwo });",
            "  await transitionFailureConfirm;",
            "  const transitionFailureCalls = fetchCalls.slice(transitionFailureCallStart);",
            "  if (taskTransitionLastReceipt !== transitionReceiptTwo || transitionTarget.innerHTML !== 'transition-receipt:task-transition-two') {",
            "    throw new Error('transition receipt did not survive refresh failure');",
            "  }",
            "  if (oldTransitionFailureTarget.innerHTML === 'transition-receipt:task-transition-two') {",
            "    throw new Error('transition receipt rendered into detached target');",
            "  }",
            "  if (tasksDetails.innerHTML !== beforeTransitionFailureOverview) {",
            "    throw new Error('failed post-write refresh replaced the last-good Overview');",
            "  }",
            "  if (!statusText.textContent.includes('Task write succeeded: DOING -> DONE; Overview refresh failed. The receipt remains authoritative.')) {",
            "    throw new Error('transition write/refresh failure result was confused');",
            "  }",
            "  if (!nextActionText.textContent.includes('The Task write will not be repeated.')) {",
            "    throw new Error('transition refresh failure did not warn against repeating the write');",
            "  }",
            "  if (transitionFailureCalls.length !== 2 || transitionFailureCalls[0].url !== '/api/task-transition/confirm' || transitionFailureCalls[0].method !== 'POST' || transitionFailureCalls[1].url !== '/api/overview' || transitionFailureCalls[1].method !== 'GET') {",
            "    throw new Error('transition refresh-failure request contract changed');",
            "  }",
            "  const transitionFailureBody = JSON.parse(transitionFailureCalls[0].body);",
            "  if (JSON.stringify(Object.keys(transitionFailureBody).sort()) !== JSON.stringify(['confirmation', 'token']) || transitionFailureBody.token !== 'transition-token-two' || transitionFailureBody.confirmation !== 'COMPLETE TASK') {",
            "    throw new Error('transition refresh-failure confirm body changed');",
            "  }",
            "  const evidenceReceiptTwo = {",
            "    ok: true, result_type: 'recorded',",
            "    receipt: { task_id: 'task-evidence-two', recommendation: 'Review second evidence.' },",
            "  };",
            "  completionEvidenceToken = 'evidence-token-two';",
            "  completionEvidenceConfirmation = 'RECORD EVIDENCE';",
            "  completionEvidenceTaskId = 'task-evidence-two';",
            "  evidenceTarget = newTarget();",
            "  let settleOrderOverviewCount = 0;",
            "  let resolveOlderPostWriteOverview;",
            "  let resolveLatestManualOverview;",
            "  fetchHandler = (url) => {",
            "    if (url === '/api/completion-evidence/confirm') {",
            "      return jsonResponse(200, evidenceReceiptTwo);",
            "    }",
            "    settleOrderOverviewCount += 1;",
            "    if (settleOrderOverviewCount === 1) {",
            "      return new Promise((resolve) => { resolveOlderPostWriteOverview = resolve; });",
            "    }",
            "    return new Promise((resolve) => { resolveLatestManualOverview = resolve; });",
            "  };",
            "  const olderPostWriteConfirm = confirmCompletionEvidence();",
            "  for (let index = 0; index < 6 && typeof resolveOlderPostWriteOverview !== 'function'; index += 1) {",
            "    await Promise.resolve();",
            "  }",
            "  if (typeof resolveOlderPostWriteOverview !== 'function') {",
            "    throw new Error('older post-write Overview did not start');",
            "  }",
            "  const latestManualRetry = retryOverviewRefresh();",
            "  resolveLatestManualOverview({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'latest-manual-wins' }) });",
            "  if ((await latestManualRetry).result !== 'rendered') {",
            "    throw new Error('latest manual retry did not render');",
            "  }",
            "  const latestManualStatus = statusText.textContent;",
            "  resolveOlderPostWriteOverview({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'older-post-write' }) });",
            "  await olderPostWriteConfirm;",
            "  if (statusText.textContent !== latestManualStatus || !latestManualStatus.includes('Project Control overview refreshed')) {",
            "    throw new Error('stale post-write caller overwrote settled latest status');",
            "  }",
            "  if (completionEvidenceLastReceipt !== evidenceReceiptTwo || evidenceTarget.innerHTML !== 'evidence-receipt:task-evidence-two') {",
            "    throw new Error('second evidence receipt lost during settled-latest race');",
            "  }",
            "  if (fetchCalls.some((call) => call.url.includes('/preview'))) {",
            "    throw new Error('refresh path issued a new preview/token request');",
            "  }",
            "})().catch((error) => { console.error(error); process.exitCode = 1; });",
        )
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, (
        "Overview/write result harness failed: "
        f"{completed.stdout}\n{completed.stderr}"
    )


def _test_open_created_task_vertical_slice() -> None:
    """Verify the Voice Receipt-only, GET-only exact Task navigation contract."""

    app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(encoding="utf-8")

    def function_source(name: str, next_name: str) -> str:
        start = app_js.index(f"function {name}(")
        boundaries = [
            index
            for marker in (
                f"\nfunction {next_name}(",
                f"\nasync function {next_name}(",
            )
            if (index := app_js.find(marker, start)) >= 0
        ]
        end = min(boundaries)
        return app_js[start:end]

    preview_source = function_source(
        "renderCreateLocalTaskPreview",
        "createLocalTaskReceiptIsAuthoritative",
    )
    receipt_contract_source = function_source(
        "createLocalTaskReceiptIsAuthoritative",
        "renderCreateLocalTaskReceipt",
    )
    receipt_source = function_source(
        "renderCreateLocalTaskReceipt",
        "clearCreatedTaskFocus",
    )
    focus_source = function_source(
        "clearCreatedTaskFocus",
        "focusCreatedTaskCard",
    ) + "\n" + function_source(
        "focusCreatedTaskCard",
        "openCreatedTask",
    )
    open_source = app_js[
        app_js.index("async function openCreatedTask("):
        app_js.index("\nasync function previewCreateLocalTask(")
    ]
    activate_source = function_source("activateTab", "escapeHtml")
    actionable_source = function_source(
        "actionableTaskItemMarkup",
        "taskTransitionReceiptMarkup",
    )
    create_confirm_source = app_js[
        app_js.index("async function confirmCreateLocalTask("):
        app_js.index("\nfunction renderSkillCards(")
    ]

    assert "Open Created Task" not in preview_source
    assert "open-created-task" not in preview_source
    assert "Open Created Task" in receipt_source
    assert "open-created-task" in receipt_source
    assert 'data?.product_name === "Create Local Task"' in receipt_contract_source
    assert '["created", "already_created"].includes(data?.result_type)' in (
        receipt_contract_source
    )
    assert 'receipt.status === "TODO"' in receipt_contract_source
    assert "createLocalTaskLastReceipt?.receipt?.task_id" in open_source
    assert 'activateTab("tasks")' in open_source
    assert "fetch(" not in open_source
    assert "POST" not in open_source
    assert "/preview" not in open_source
    assert "/confirm" not in open_source
    assert "previewTaskTransition" not in open_source
    assert "confirmCreateLocalTask" not in open_source
    assert 'return loadOverview();' in activate_source
    assert 'card.dataset.taskCardId === taskId' in focus_source
    assert 'data-task-card-id="${escapeHtml(valid ? view.id : "")}"' in (
        actionable_source
    )
    assert 'tabindex="-1"' in actionable_source
    assert "scrollIntoView" in focus_source
    assert 'setAttribute("aria-current", "true")' in focus_source
    assert "Open Created Task" not in create_confirm_source
    assert "Start Task" in actionable_source
    assert "preview-task-transition" in actionable_source

    harness = "\n".join(
        (
            "function fakeClassList() {",
            "  const values = new Set();",
            "  return {",
            "    add: (name) => values.add(name),",
            "    remove: (name) => values.delete(name),",
            "    contains: (name) => values.has(name),",
            "    toggle: (name, enabled) => enabled ? values.add(name) : values.delete(name),",
            "  };",
            "}",
            "function fakeTaskCard(taskId) {",
            "  const attributes = {};",
            "  return {",
            "    dataset: { taskCardId: taskId },",
            "    classList: fakeClassList(),",
            "    style: {},",
            "    scrollCalls: 0,",
            "    focusCalls: 0,",
            "    setAttribute(name, value) { attributes[name] = value; },",
            "    removeAttribute(name) { delete attributes[name]; },",
            "    getAttribute(name) { return attributes[name]; },",
            "    scrollIntoView() { this.scrollCalls += 1; },",
            "    focus() { this.focusCalls += 1; },",
            "  };",
            "}",
            "const tabs = ['voice', 'tasks'].map((tab) => ({ dataset: { tab }, classList: fakeClassList() }));",
            "const panels = ['voice', 'tasks'].map((tab) => ({ id: `tab-${tab}`, classList: fakeClassList() }));",
            "const tasksDetails = {",
            "  innerHTML: 'initial overview',",
            "  cards: [],",
            "  querySelectorAll(selector) {",
            "    if (selector !== '[data-task-card-id]') { throw new Error(`unexpected selector: ${selector}`); }",
            "    return this.cards;",
            "  },",
            "};",
            "const receiptTarget = { innerHTML: '' };",
            "const voiceResultBox = { querySelector: (selector) => selector === '.create-local-task-result' ? receiptTarget : null };",
            "const statusText = { textContent: '' };",
            "const nextActionText = { textContent: '' };",
            "let recommendedSkillId = '';",
            "let createLocalTaskToken = '';",
            "let createLocalTaskConfirmation = '';",
            "let createLocalTaskLastReceipt = null;",
            "let overviewRequestGeneration = 0;",
            "let overviewSettledGeneration = 0;",
            "let overviewHasRendered = false;",
            "let startPreviewCalls = 0;",
            "function loadSkillDetail() {}",
            "function loadHistory() {}",
            "function previewTaskTransition() { startPreviewCalls += 1; }",
            "function escapeHtml(value) {",
            "  return String(value || '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('\"', '&quot;').replaceAll(\"'\", '&#039;');",
            "}",
            "function createLocalTaskResultElement() { return receiptTarget; }",
            "const fetchCalls = [];",
            "let fetchHandler = null;",
            "function fetch(url, options = {}) {",
            "  fetchCalls.push({ url, method: options.method || 'GET' });",
            "  return fetchHandler(url, options);",
            "}",
            "function jsonResponse(status, data) {",
            "  return Promise.resolve({ ok: status >= 200 && status < 300, status, json: async () => data });",
            "}",
            "function renderOverview(data) {",
            "  tasksDetails.innerHTML = `overview:${data.marker || ''}`;",
            "  tasksDetails.cards = (data.tasks || []).map((item) => fakeTaskCard(item.task_view.id));",
            "}",
            activate_source,
            preview_source,
            receipt_contract_source,
            receipt_source,
            focus_source,
            app_js[
                app_js.index("async function openCreatedTask("):
                app_js.index("\nasync function previewCreateLocalTask(")
            ],
            app_js[
                app_js.index("async function loadOverview("):
                app_js.index("\nfunction retryOverviewRefresh(")
            ],
            "(async () => {",
            "  const preview = { token: 'preview-token', confirmation_literal: 'CREATE LOCAL TASK', preview: { title: 'Draft', summary: 'Draft', status: 'TODO', local_destination: 'memory/tasks/task-0001-draft.md' } };",
            "  renderCreateLocalTaskPreview(preview);",
            "  if (receiptTarget.innerHTML.includes('Open Created Task') || createLocalTaskLastReceipt !== null) {",
            "    throw new Error('Create Preview exposed Open Created Task');",
            "  }",
            "  const nonAuthoritative = { ok: false, product_name: 'Create Local Task', result_type: 'created', receipt: { task_id: 'task-0001-created', status: 'TODO' } };",
            "  renderCreateLocalTaskReceipt(nonAuthoritative);",
            "  if (receiptTarget.innerHTML.includes('Open Created Task') || createLocalTaskLastReceipt !== null) {",
            "    throw new Error('non-authoritative state exposed Open Created Task');",
            "  }",
            "  const authoritative = {",
            "    ok: true, product_name: 'Create Local Task', result_type: 'created',",
            "    receipt: { task_id: 'task-0042-exact', title: 'Exact', status: 'TODO', storage_location: 'memory/tasks/task-0042-exact.md', created_at: '2026-07-31 00:00 UTC', next_recommended_action: 'Review then Start.' },",
            "  };",
            "  renderCreateLocalTaskReceipt(authoritative);",
            "  if (!receiptTarget.innerHTML.includes('Open Created Task') || createLocalTaskLastReceipt === authoritative) {",
            "    throw new Error('authoritative Receipt action or defensive copy is missing');",
            "  }",
            "  const authoritativeMarkup = receiptTarget.innerHTML;",
            "  fetchHandler = () => jsonResponse(200, { ok: true, marker: 'exact', tasks: [",
            "    { task_view: { id: 'task-9999-other' } },",
            "    { task_view: { id: 'task-0042-exact' } },",
            "  ] });",
            "  const firstCall = fetchCalls.length;",
            "  const focused = await openCreatedTask();",
            "  const exactCalls = fetchCalls.slice(firstCall);",
            "  const exactCard = tasksDetails.cards.find((card) => card.dataset.taskCardId === 'task-0042-exact');",
            "  const otherCard = tasksDetails.cards.find((card) => card.dataset.taskCardId === 'task-9999-other');",
            "  if (focused.result !== 'focused' || focused.taskId !== 'task-0042-exact') {",
            "    throw new Error('exact authoritative task was not focused');",
            "  }",
            "  if (exactCalls.length !== 1 || exactCalls[0].url !== '/api/overview' || exactCalls[0].method !== 'GET') {",
            "    throw new Error('Open Created Task did not use exactly one Overview GET');",
            "  }",
            "  if (!tabs.find((tab) => tab.dataset.tab === 'tasks').classList.contains('active')) {",
            "    throw new Error('Project Control was not activated');",
            "  }",
            "  if (!exactCard.classList.contains('created-task-focus') || exactCard.getAttribute('aria-current') !== 'true' || exactCard.scrollCalls !== 1 || exactCard.focusCalls !== 1) {",
            "    throw new Error('exact Task card was not visibly and accessibly focused');",
            "  }",
            "  if (otherCard.classList.contains('created-task-focus') || otherCard.scrollCalls || otherCard.focusCalls) {",
            "    throw new Error('a non-matching Task was focused');",
            "  }",
            "  if (startPreviewCalls !== 0 || !statusText.textContent.includes('No Task action was run')) {",
            "    throw new Error('Open Created Task triggered or implied Start Preview');",
            "  }",
            "  if (receiptTarget.innerHTML !== authoritativeMarkup) {",
            "    throw new Error('successful open replaced the authoritative Receipt');",
            "  }",
            "  fetchHandler = () => jsonResponse(200, { ok: true, marker: 'missing', tasks: [",
            "    { task_view: { id: 'task-9999-newest' } },",
            "  ] });",
            "  const missing = await openCreatedTask();",
            "  if (missing.result !== 'missing' || tasksDetails.cards.some((card) => card.classList.contains('created-task-focus'))) {",
            "    throw new Error('missing exact Task fell back to another Task');",
            "  }",
            "  if (receiptTarget.innerHTML !== authoritativeMarkup || !statusText.textContent.includes('was not found in the current Overview projection') || statusText.textContent.startsWith('Opened created Task')) {",
            "    throw new Error('missing Task outcome was not truthful or Receipt-safe');",
            "  }",
            "  fetchHandler = () => jsonResponse(500, { ok: false, error: 'overview unavailable' });",
            "  const failed = await openCreatedTask();",
            "  if (failed.result !== 'failed' || receiptTarget.innerHTML !== authoritativeMarkup || !statusText.textContent.includes('Overview refresh failed') || statusText.textContent.startsWith('Opened created Task')) {",
            "    throw new Error('Overview failure was not truthful or Receipt-safe');",
            "  }",
            "  let resolveOlder;",
            "  let resolveNewer;",
            "  let raceCount = 0;",
            "  fetchHandler = () => new Promise((resolve) => {",
            "    raceCount += 1;",
            "    if (raceCount === 1) { resolveOlder = resolve; } else { resolveNewer = resolve; }",
            "  });",
            "  const staleOpen = openCreatedTask();",
            "  const newerOverview = loadOverview();",
            "  resolveNewer({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'newer', tasks: [{ task_view: { id: 'task-1000-newer' } }] }) });",
            "  if ((await newerOverview).result !== 'rendered') { throw new Error('newer Overview did not render'); }",
            "  const newerStatus = statusText.textContent;",
            "  resolveOlder({ ok: true, status: 200, json: async () => ({ ok: true, marker: 'stale', tasks: [{ task_view: { id: 'task-0042-exact' } }] }) });",
            "  const stale = await staleOpen;",
            "  if (stale.result !== 'stale' || tasksDetails.innerHTML !== 'overview:newer' || statusText.textContent !== newerStatus) {",
            "    throw new Error('stale Overview focused or overwrote newer UI state');",
            "  }",
            "  if (tasksDetails.cards.some((card) => card.classList.contains('created-task-focus')) || receiptTarget.innerHTML !== authoritativeMarkup) {",
            "    throw new Error('stale Overview changed focus or authoritative Receipt');",
            "  }",
            "  if (fetchCalls.some((call) => call.method !== 'GET') || startPreviewCalls !== 0) {",
            "    throw new Error('Open Created Task performed a write or automatic Start');",
            "  }",
            "})().catch((error) => { console.error(error); process.exitCode = 1; });",
        )
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, (
        "Open Created Task harness failed: "
        f"{completed.stdout}\n{completed.stderr}"
    )


def _test_historical_evidence_uses_branch_ancestry() -> None:
    """Keep milestone evidence valid by history, not by how recent it is."""

    from hermes_manager_pilot import manager_reporting_data

    # task-0126: these cases use fixed answers instead of recomputing from the
    # live repository. The recomputing assertions elsewhere pass whether the
    # card is attention or observed, so they cannot pin either direction.
    healthy_live_git = {
        "branch": "main",
        "head": "c" * 40,
        "status": ["?? jarvis.bat"],
        "recent_commit_hashes": ["c" * 40],
        "historical_commit_ancestry": {"a" * 40: True, "b" * 40: True},
    }

    def snapshot_with(packages, verified_head="a" * 40):
        return {
            "source": "docs/master-plan.md",
            "known_protected_untracked_file": "jarvis.bat",
            "branch": "main",
            "verified_implementation_head": verified_head,
            "manager_reporting_milestone_id": "ancestry-v0.1",
            "manager_reporting_work_packages": packages,
        }

    def conflicts_for(snapshot, live_git):
        return manager_reporting_data._checkpoint_source_conflicts(
            snapshot,
            snapshot["manager_reporting_work_packages"],
            live_git,
        )

    package = {
        "work_package_id": "ancestry-v0.1a",
        "result_type": "implementation",
        "summary": "fixture package",
        "commit_hash": "b" * 40,
    }

    # Case 1 and Case 2: the recorded commits are branch history. Neither is in
    # the recent list, and that must not matter.
    assert "c" * 40 not in {"a" * 40, "b" * 40}
    assert conflicts_for(snapshot_with([package]), healthy_live_git) == ()

    # Case 7: changing the display list alone cannot change the verdict.
    moved_display = dict(healthy_live_git)
    moved_display["recent_commit_hashes"] = ["d" * 40, "e" * 40]
    moved_display["head"] = "d" * 40
    assert conflicts_for(snapshot_with([package]), moved_display) == ()

    # Case 5 and Case 6: evidence that is not branch history is refused, and the
    # refusal names the package rather than passing quietly.
    forged = dict(healthy_live_git)
    forged["historical_commit_ancestry"] = {"a" * 40: True, "b" * 40: False}
    forged_conflicts = conflicts_for(snapshot_with([package]), forged)
    assert any(
        "ancestry-v0.1a commit is absent" in conflict
        for conflict in forged_conflicts
    ), forged_conflicts

    # A verified HEAD outside branch history is refused the same way.
    unknown_head = dict(healthy_live_git)
    unknown_head["historical_commit_ancestry"] = {"a" * 40: False, "b" * 40: True}
    assert any(
        "Verified implementation HEAD is absent" in conflict
        for conflict in conflicts_for(snapshot_with([package]), unknown_head)
    )

    # Case 8: an unanswered commit fails closed rather than defaulting to valid.
    unanswered = dict(healthy_live_git)
    unanswered["historical_commit_ancestry"] = {"a" * 40: True}
    assert any(
        "ancestry-v0.1a commit is absent" in conflict
        for conflict in conflicts_for(snapshot_with([package]), unanswered)
    )

    # Case 3 and Case 4 stay current-state checks and keep blocking.
    wrong_branch = dict(healthy_live_git)
    wrong_branch["branch"] = "other"
    assert any(
        "Live Git branch differs" in conflict
        for conflict in conflicts_for(snapshot_with([package]), wrong_branch)
    )
    unprotected = dict(healthy_live_git)
    unprotected["status"] = []
    assert any(
        "protected untracked jarvis.bat" in conflict
        for conflict in conflicts_for(snapshot_with([package]), unprotected)
    )

    # The ancestry answer itself must be a boolean, so a truthy string cannot
    # stand in for a verified commit.
    loose = dict(healthy_live_git)
    loose["historical_commit_ancestry"] = {"a" * 40: True, "b" * 40: "yes"}
    try:
        conflicts_for(snapshot_with([package]), loose)
    except manager_reporting_data.ManagerReportingDataError:
        pass
    else:
        raise AssertionError("non-boolean ancestry answer was accepted")

    # The probe itself: real history passes, a well-formed but unknown hash does
    # not, and neither raises.
    head_hash = run_web_app.run_read_only_git(("rev-parse", "HEAD"))
    assert run_web_app.commit_is_branch_ancestor(head_hash) is True
    assert run_web_app.commit_is_branch_ancestor("d" * 40) is False
    assert run_web_app.commit_is_branch_ancestor("not-a-hash") is False
    assert run_web_app.commit_is_branch_ancestor("") is False

    # The allowlist accepts exactly one shape and nothing adjacent to it.
    run_web_app.validate_read_only_git_args(
        ("merge-base", "--is-ancestor", head_hash, "HEAD")
    )
    for rejected in (
        ("merge-base", "--is-ancestor", head_hash, "main"),
        ("merge-base", "--is-ancestor", head_hash),
        ("merge-base", "--is-ancestor", "../etc", "HEAD"),
        ("merge-base", "--is-ancestor", head_hash.upper(), "HEAD"),
        ("merge-base", "--independent", head_hash, "HEAD"),
        ("log", "-n", "500", "HEAD"),
    ):
        try:
            run_web_app.validate_read_only_git_args(rejected)
        except run_web_app.RegistryError:
            continue
        raise AssertionError(f"allowlist accepted {rejected!r}")

    # The exit-code contract, asserted directly because every commit in this
    # repository is an ancestor of HEAD, so code 1 cannot be produced from a
    # fixture. 0 is an ancestor, 1 is a commit on another line of history, 128
    # is a value Git cannot resolve, and anything else was never answered.
    class _FakeResult:
        def __init__(self, returncode):
            self.returncode = returncode

    def _runner(returncode):
        return lambda *args, **kwargs: _FakeResult(returncode)

    assert run_web_app.commit_is_branch_ancestor("a" * 40, _run=_runner(0)) is True
    assert run_web_app.commit_is_branch_ancestor("a" * 40, _run=_runner(1)) is False
    assert run_web_app.commit_is_branch_ancestor("a" * 40, _run=_runner(128)) is False
    for unanswered in (2, 129, -1):
        try:
            run_web_app.commit_is_branch_ancestor("a" * 40, _run=_runner(unanswered))
        except run_web_app.RegistryError:
            continue
        raise AssertionError(f"exit code {unanswered} was treated as an answer")

    # The live payload answers every commit it records, and answers them True.
    snapshot = run_web_app.read_master_plan_snapshot()
    recorded = [
        snapshot["verified_implementation_head"],
        *[
            package_row["commit_hash"]
            for package_row in snapshot["manager_reporting_work_packages"]
        ],
    ]
    answers = run_web_app.historical_commit_ancestry(recorded)
    assert set(answers) == set(recorded)
    assert all(answers[commit] is True for commit in recorded), answers

    # And the wiring actually carries those answers: every commit this
    # repository records is real branch history, so no historical conflict may
    # reach the live report. A dropped or unanswered commit shows up here.
    live_card = run_web_app.handle_get_api("/api/overview")[1]["project_control"][
        "project_cards"
    ][0]
    live_conflicts = live_card["manager_report"]["source_conflicts"]
    assert not [
        conflict for conflict in live_conflicts if "is absent" in conflict
    ], live_conflicts


def _master_plan_parser_fixture(live: str) -> str:
    """task-0228: the parts of the live master plan that read_master_plan_snapshot reads.

    The rejection cases below grow one value past its bound. Run on the whole
    live plan they also grew the file, so a plan close to MASTER_PLAN_MAX_BYTES
    failed the size check first and the case tested nothing it meant to. Each
    section is cut at the next heading the parser stops at, the same bounds as
    the parser's own regular expressions, so the fixture reads the same values
    as the live plan (checked by the caller) at a size that does not depend on
    how long the rest of the plan is.
    """

    lines = live.splitlines()

    def section(heading: str, stops: tuple[str, ...]) -> list[str]:
        start = lines.index(heading)
        end = next(
            (index for index in range(start + 1, len(lines)) if lines[index].startswith(stops)),
            len(lines),
        )
        return lines[start:end]

    parts = [lines[0], ""]
    parts += section("### Manager Reporting Workflow v0.1 package evidence", ("## ", "### "))
    parts += section("## 2. 현재 기준점", ("## ",))
    parts += section("## 5. 작업 축별 상태", ("## ",))
    return "\n".join(parts) + "\n"


def _test_master_plan_optional_selection_fields() -> None:
    """Let the plan declare a selection without making one mandatory."""

    optional_labels = set(run_web_app.MASTER_PLAN_OPTIONAL_FIELDS)
    assert optional_labels == {
        "Owner decision selected workstream",
        "Owner decision desired outcome",
    }
    # task-0127: the two tables must stay disjoint. Every entry in the required
    # table is mandatory, and a selection is absent for most of a project.
    assert not optional_labels & set(run_web_app.MASTER_PLAN_FIELDS)
    assert not set(run_web_app.MASTER_PLAN_OPTIONAL_FIELDS.values()) & set(
        run_web_app.MASTER_PLAN_FIELDS.values()
    )

    full_live = Path(run_web_app.MASTER_PLAN_PATH).read_text(encoding="utf-8")
    # task-0228: every case below runs on the parsed parts of the live plan, so
    # none of them depends on how much room the live plan leaves under the limit.
    live = _master_plan_parser_fixture(full_live)
    # Take the declared lines from the plan itself rather than restating the
    # outcome text here, so this test does not go stale when it is reworded.
    selected_line = next(
        line
        for line in live.splitlines()
        if line.startswith("- Owner decision selected workstream:")
    )
    outcome_line = next(
        line
        for line in live.splitlines()
        if line.startswith("- Owner decision desired outcome:")
    )
    outcome_value = outcome_line.split(":", 1)[1].strip()
    selection_lines = f"{selected_line}\n{outcome_line}\n"
    assert selection_lines in live

    with TemporaryDirectory() as raw_root:
        root = Path(raw_root).resolve()
        plan = root / "docs" / "master-plan.md"
        plan.parent.mkdir(parents=True)

        # Removing both lines must reproduce the pre-task-0127 reading exactly.
        without_selection = live.replace(selection_lines, "")
        assert without_selection != live
        plan.write_text(without_selection, encoding="utf-8")
        absent = run_web_app.read_master_plan_snapshot(plan, root)
        assert absent["owner_decision_selected_workstream_id"] is None
        assert absent["owner_decision_desired_outcome"] is None

        plan.write_text(live, encoding="utf-8")
        present = run_web_app.read_master_plan_snapshot(plan, root)
        assert present["owner_decision_selected_workstream_id"] == "jarvis-console"
        assert present["owner_decision_desired_outcome"]
        # task-0228: the fixture reads exactly what the live plan reads.
        full_snapshot = run_web_app.read_master_plan_snapshot()
        assert {key: value for key, value in present.items() if key != "source"} == {
            key: value for key, value in full_snapshot.items() if key != "source"
        }
        # And its size is fixed by the parsed parts alone: a long rest of the plan
        # leaves it unchanged, so the cases below keep their room under the limit.
        padded = full_live + "\n" + ("가" * 40_000) + "\n"
        assert _master_plan_parser_fixture(padded) == live
        assert (
            len(live.encode("utf-8"))
            + (run_web_app.MASTER_PLAN_VALUE_MAX_CHARS + 1)
            + live.count("\n")
            < run_web_app.MASTER_PLAN_MAX_BYTES
        )

        # Every other parsed field is identical, so adding the lines changed
        # nothing except the selection itself.
        assert {
            key: value
            for key, value in absent.items()
            if not key.startswith("owner_decision_selected")
            and key != "owner_decision_desired_outcome"
        } == {
            key: value
            for key, value in present.items()
            if not key.startswith("owner_decision_selected")
            and key != "owner_decision_desired_outcome"
        }

        def assert_plan_rejected(text: str, message: str) -> None:
            plan.write_text(text, encoding="utf-8")
            try:
                run_web_app.read_master_plan_snapshot(plan, root)
            except run_web_app.RegistryError as exc:
                assert message in str(exc), str(exc)
            else:
                raise AssertionError(f"master plan should fail closed: {message}")

        assert_plan_rejected(
            live.replace(
                selected_line,
                "- Owner decision selected workstream: Jarvis Console",
            ),
            "not a normalized ID: owner_decision_selected_workstream_id",
        )
        # The ID bound is 64 characters, so pin both sides of it.
        plan.write_text(
            live.replace(
                selected_line,
                "- Owner decision selected workstream: " + "a" * 64,
            ),
            encoding="utf-8",
        )
        assert run_web_app.read_master_plan_snapshot(plan, root)[
            "owner_decision_selected_workstream_id"
        ] == "a" * 64
        assert_plan_rejected(
            live.replace(
                selected_line,
                "- Owner decision selected workstream: " + "a" * 65,
            ),
            "not a normalized ID: owner_decision_selected_workstream_id",
        )
        assert_plan_rejected(
            live.replace(
                outcome_value,
                "x" * (run_web_app.MASTER_PLAN_VALUE_MAX_CHARS + 1),
            ),
            "empty or too long",
        )
        assert_plan_rejected(
            live.replace(
                f"{selected_line}\n",
                f"{selected_line}\n"
                "- Owner decision selected workstream: hermes-manager\n",
            ),
            "duplicated",
        )


def _test_recent_item_ordering() -> None:
    """Keep every Recent/History list newest-first across directories (task-0107).

    discover_recent_items and discover_history_items sort each directory, then
    combine. The combined list used to be returned in directory order, so the
    lists the UI labels "Recent" were not recency-ordered even though it prints
    each item's modified time, and the total cap dropped whatever came last
    rather than whatever was oldest. An early break could skip a whole
    directory before its items were ever compared.
    """

    def assert_newest_first(label: str, items: list[dict[str, Any]]) -> None:
        stamps = [item["modified"] for item in items]
        assert stamps == sorted(stamps, reverse=True), label

    overview_code, overview = run_web_app.handle_get_api("/api/overview")
    assert overview_code == HTTPStatus.OK
    for group in overview["recent_groups"]:
        assert_newest_first(group["title"], group["items"])
    # overview["tasks"] is deliberately excluded: it carries the Task View's
    # own display order (task_view_sort_key), not file recency.
    for key in ("reports", "checkpoints", "docs_examples"):
        assert_newest_first(key, overview[key])
    history_code, history = run_web_app.handle_get_api("/api/history")
    assert history_code == HTTPStatus.OK
    assert_newest_first("checkpoint_docs", history["checkpoint_docs"])
    assert_newest_first("related_items", history["related_items"])

    # Real repository data cannot prove the ordering rule: it only shows
    # whatever order the directories happen to produce. These fixtures put the
    # newest files in the last directory on purpose.
    fixture_root = run_web_app.REPO_ROOT / "recent-order-test-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    original_directory_lookup = run_web_app.overview_directory_by_key

    def build(dir_count: int, files_per_dir: int, stamp: Any) -> tuple[
        tuple[str, ...], dict[str, dict[str, str]]
    ]:
        mapping: dict[str, dict[str, str]] = {}
        for index in range(dir_count):
            key = f"orderfixture{index}"
            relative = f"recent-order-test-fixture/{key}"
            (run_web_app.REPO_ROOT / relative).mkdir(parents=True)
            mapping[key] = {
                "key": key,
                "label": f"Order fixture {index}",
                "path": relative,
            }
            for number in range(files_per_dir):
                path = run_web_app.REPO_ROOT / relative / f"note-{number:02d}.md"
                path.write_text(f"# fixture {index} {number}\n", encoding="utf-8")
                stamped = stamp(index, number)
                os.utime(path, (stamped, stamped))
        return tuple(mapping), mapping

    try:
        # three directories, deliberately time-inverted: 100, 300, 200
        inverted = {0: 100.0, 1: 300.0, 2: 200.0}
        keys, mapping = build(3, 1, lambda index, _number: inverted[index])
        run_web_app.overview_directory_by_key = lambda: mapping
        ordered = run_web_app.discover_recent_items(keys)
        assert [item["modified"] for item in ordered] == [300.0, 200.0, 100.0]
        assert [item["directory_key"] for item in ordered] == [
            "orderfixture1",
            "orderfixture2",
            "orderfixture0",
        ]

        run_web_app.overview_directory_by_key = original_directory_lookup
        shutil.rmtree(fixture_root)

        # the total cap must keep the newest, and the newest live in the last
        # directory - which the removed early break never reached. Each
        # directory holds more than the per-directory cap, so the per-directory
        # sort has to pick that directory's newest too.
        dir_count = 6
        files_per_dir = run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY + 2
        keys, mapping = build(
            dir_count,
            files_per_dir,
            lambda index, number: 1000.0 + index * 100 + number,
        )
        run_web_app.overview_directory_by_key = lambda: mapping
        capped = run_web_app.discover_recent_items(keys)
        assert len(capped) == run_web_app.OVERVIEW_MAX_TOTAL_ITEMS
        assert_newest_first("cap fixture", capped)
        newest_stamp = 1000.0 + (dir_count - 1) * 100 + files_per_dir - 1
        assert capped[0]["modified"] == newest_stamp
        assert capped[0]["directory_key"] == f"orderfixture{dir_count - 1}"
        # the oldest directory is the one the cap drops, not the last one
        present = {item["directory_key"] for item in capped}
        assert "orderfixture0" not in present
        assert f"orderfixture{dir_count - 1}" in present
        for index in range(dir_count):
            key = f"orderfixture{index}"
            kept = [
                item["modified"] for item in capped if item["directory_key"] == key
            ]
            dropped = [
                1000.0 + index * 100 + number
                for number in range(files_per_dir)
                if 1000.0 + index * 100 + number not in kept
            ]
            if kept and dropped:
                assert min(kept) > max(dropped), key
    finally:
        run_web_app.overview_directory_by_key = original_directory_lookup
        shutil.rmtree(fixture_root, ignore_errors=True)
    assert not fixture_root.exists()


def _test_reports_filter_before_cap() -> None:
    """Keep the reports type filter ahead of the per-directory cap (task-0109).

    A type filter applied after the cap lets non-matching files spend cap
    slots, so a directory holding more files than the cap hides real reports:
    ten reports on disk showed as eight. discover_recent_items now takes the
    filter itself, the way it already takes name_contains, so the cap only ever
    trims matches.
    """

    fixture_root = run_web_app.REPO_ROOT / "reports-filter-order-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    original_directory_lookup = run_web_app.overview_directory_by_key
    cap = run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY

    def build(key: str, names_newest_first: tuple[str, ...]) -> dict[str, dict[str, str]]:
        shutil.rmtree(fixture_root, ignore_errors=True)
        relative = f"reports-filter-order-fixture/{key}"
        (run_web_app.REPO_ROOT / relative).mkdir(parents=True)
        mapping = {key: {"key": key, "label": key, "path": relative}}
        for offset, name in enumerate(names_newest_first):
            path = run_web_app.REPO_ROOT / relative / name
            path.write_text("# fixture\n", encoding="utf-8")
            stamped = 900_000 - offset
            os.utime(path, (stamped, stamped))
        return mapping

    reports_only = tuple(f"generated-report-{index:02d}.md" for index in range(cap))
    try:
        # A - reports/ over the cap, with the two newest typed as checkpoints
        # because infer_item_type checks the stem before the directory key.
        mapping = build(
            "reports",
            tuple(f"weekly-checkpoint-{index}.md" for index in range(2)) + reports_only,
        )
        run_web_app.overview_directory_by_key = lambda: mapping
        found = run_web_app.discover_recent_items(("reports",), item_types={"report"})
        assert len(found) == cap
        assert all(item["item_type"] == "report" for item in found)
        assert len(found) <= cap
        stamps = [item["modified"] for item in found]
        assert stamps == sorted(stamps, reverse=True)
        # every report on disk survives; none was pushed out by a non-report
        assert {item["name"] for item in found} == set(reports_only)

        # the same directory read without the filter still shows the cap being
        # spent by the non-reports, which is what used to reach the payload
        unfiltered = run_web_app.discover_recent_items(("reports",))
        assert len(unfiltered) == cap
        assert sum(1 for item in unfiltered if item["item_type"] != "report") == 2

        # B - an example directory, where only "report" stems are reports
        mapping = build(
            "research_examples",
            tuple(f"sample-input-{index}.md" for index in range(2))
            + tuple(f"sample-report-{index:02d}.md" for index in range(cap)),
        )
        run_web_app.overview_directory_by_key = lambda: mapping
        found = run_web_app.discover_recent_items(
            ("research_examples",),
            item_types={"report"},
        )
        assert len(found) == cap
        assert all(item["item_type"] == "report" for item in found)

        # C - under the cap nothing changes
        mapping = build("reports", reports_only[: cap - 2])
        run_web_app.overview_directory_by_key = lambda: mapping
        found = run_web_app.discover_recent_items(("reports",), item_types={"report"})
        assert len(found) == cap - 2
        assert run_web_app.discover_recent_items(("reports",)) == found
    finally:
        run_web_app.overview_directory_by_key = original_directory_lookup
        shutil.rmtree(fixture_root, ignore_errors=True)
    assert not fixture_root.exists()

    # D - the other discovery paths keep their own contracts.
    overview_code, overview = run_web_app.handle_get_api("/api/overview")
    assert overview_code == HTTPStatus.OK
    assert all(item["item_type"] == "report" for item in overview["reports"])
    # checkpoints still filter by name inside discovery
    assert all(
        "checkpoint" in item["name"].lower() for item in overview["checkpoints"]
    )
    # docs_examples stays unfiltered by type
    assert len(overview["docs_examples"]) >= 1
    # tasks keep cap-then-validate: the recent group is the pre-validation
    # slice and the Task View projection is drawn from it, never wider.
    task_group = next(
        group for group in overview["recent_groups"] if group["group_id"] == "tasks"
    )
    assert len(task_group["items"]) <= cap
    assert len(overview["tasks"]) <= len(task_group["items"])
    assert all("task_view" not in item for item in task_group["items"])


def _test_task_view_hidden_counts_and_first_screen() -> None:
    """Report hidden Task counts read-only and open on Project Control (task-0162).

    The capped Task View can leave TODO and DOING records out, and those then
    cannot be started or completed here. task_view_counts says how many are
    left out per status without changing the selection, its order or the cap,
    and the shown and hidden counts add up to every projected Task. Project
    Control is the first active tab and loads on first entry.
    """

    cap = run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY
    fixture_root = run_web_app.REPO_ROOT / "hidden-counts-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    original_directory_lookup = run_web_app.overview_directory_by_key
    relative = "hidden-counts-fixture/tasks"
    baseline_keys = {
        "checkpoints", "discovery", "docs_examples", "mode", "notes", "ok",
        "project_control", "recent_groups", "repo", "reports", "skills", "tasks",
    }

    def build(records: tuple[tuple[str, str], ...]) -> dict:
        shutil.rmtree(fixture_root, ignore_errors=True)
        (run_web_app.REPO_ROOT / relative).mkdir(parents=True)
        for index, (task_id, status) in enumerate(records):
            path = run_web_app.REPO_ROOT / relative / f"{task_id}.md"
            path.write_text(
                f"# {task_id}\n\n"
                f"- id: `{task_id}`\n"
                f"- title: `fixture {status}`\n"
                f"- status: `{status}`\n"
                + ("- hold_from: `TODO`\n" if status == "ON_HOLD" else "")
                + ("- closed_reason: `fixture close`\n" if status == "CLOSED" else "")
                + "- repo: `jarvis-core`\n"
                "- created_at: `2026-10-17 09:00 UTC`\n"
                f"- updated_at: `2026-10-17 10:{index:02d} UTC`\n"
                f"- summary: `fixture record for {status}`\n",
                encoding="utf-8",
            )
        mapping = dict(original_directory_lookup())
        mapping["memory_tasks"] = {"key": "memory_tasks", "label": "Tasks", "path": relative}
        return mapping

    def overview(mapping) -> dict:
        run_web_app.overview_directory_by_key = lambda: mapping
        code, payload = run_web_app.handle_get_api("/api/overview")
        assert code == HTTPStatus.OK
        return payload

    def status_of(item) -> str:
        view = item["task_view"]
        return view["status"] if view["parse_state"] == "valid" else "METADATA_REVIEW"

    def check(records: tuple[tuple[str, str], ...], expected_hidden: dict) -> dict:
        mapping = build(records)
        payload = overview(mapping)
        counts = payload["task_view_counts"]
        view = payload["tasks"]
        # existing keys stay; exactly one read-only key is added
        assert set(payload) == baseline_keys | {"task_view_counts"}
        assert counts["read_only"] is True
        # selection, order and cap are unchanged (C1, C2)
        assert len(view) == min(cap, len(records))
        assert view == sorted(view, key=run_web_app.task_view_sort_key)
        # actionable scope is still exactly the displayed list (C3)
        assert run_web_app.selected_task_transition_items() == view
        # shown + hidden adds up to every projected Task, per status as well
        assert counts["total"] == len(records)
        assert counts["displayed"] == len(view)
        assert counts["displayed"] + counts["hidden"] == counts["total"]
        assert sum(counts["hidden_by_status"].values()) == counts["hidden"]
        assert counts["hidden_by_status"] == expected_hidden
        for status in {status for _, status in records} | set(expected_hidden):
            fixture_total = sum(1 for _, s in records if s == status)
            if status not in run_web_app.TASK_VIEW_STATUS_RULES:
                continue
            shown = sum(1 for item in view if status_of(item) == status)
            assert shown + counts["hidden_by_status"].get(status, 0) == fixture_total
        return payload

    try:
        # 1 - the shape of the real repository: held attention records fill
        # the front, so a TODO record is left out and only the count shows it
        records = (
            tuple((f"task-96{i:02d}-held", "NEEDS_APPROVAL") for i in range(5))
            + tuple((f"task-97{i:02d}-doing", "DOING") for i in range(5))
            + tuple((f"task-98{i:02d}-todo", "TODO") for i in range(2))
            + tuple((f"task-99{i:02d}-done", "DONE") for i in range(8))
        )
        payload = check(records, {"TODO": 2, "DONE": 8})
        assert not any(
            item["task_view"].get("status") == "TODO" for item in payload["tasks"]
        )
        # 2 - invalid records rank first; overflow counts as METADATA_REVIEW
        records = tuple(
            (f"task-95{i:02d}-broken", "WAITING") for i in range(cap + 2)
        ) + (("task-9499-done", "DONE"),)
        check(records, {"METADATA_REVIEW": 2, "DONE": 1})
        # 3 - everything fits: nothing hidden
        check(tuple((f"task-93{i:02d}-done", "DONE") for i in range(3)), {})
    finally:
        run_web_app.overview_directory_by_key = original_directory_lookup
        shutil.rmtree(fixture_root, ignore_errors=True)

    # the hidden-count line renders read-only, escaped, with no action control
    app_js = (Path(__file__).resolve().parent / "web" / "app.js").read_text(encoding="utf-8")
    escape_source = "function escapeHtml" + app_js.split("function escapeHtml", 1)[1].split(
        "function truncateText", 1
    )[0]
    counts_source = "function taskViewHiddenCountsMarkup" + app_js.split(
        "function taskViewHiddenCountsMarkup", 1
    )[1].split("\nfunction renderActionableTaskView(", 1)[0]
    harness = (
        f"{escape_source}\n{counts_source}\n"
        """
const shown = taskViewHiddenCountsMarkup({
  read_only: true, total: 21, displayed: 10, hidden: 11,
  hidden_by_status: { TODO: 2, "<b>": 1, DONE: 8 },
});
for (const part of ["Not shown:", "11 of 21 Tasks", "TODO 2", "DONE 8", "&lt;b&gt; 1"]) {
  if (!shown.includes(part)) throw new Error(`missing ${part}: ${shown}`);
}
for (const forbidden of ["<button", "<b>", "fetch(", "data-task-action"]) {
  if (shown.includes(forbidden)) throw new Error(`unexpected ${forbidden}`);
}
if (!taskViewHiddenCountsMarkup({ total: 3, displayed: 3, hidden: 0, hidden_by_status: {} }).includes("Not shown: none")) {
  throw new Error("zero hidden did not render none");
}
if (taskViewHiddenCountsMarkup(undefined) !== "") throw new Error("missing counts rendered");
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, (
        f"hidden counts renderer harness failed: {completed.stdout}\n{completed.stderr}"
    )
    assert "renderActionableTaskView(data.tasks, data.task_view_counts)" in app_js
    actionable_source = app_js.split("\nfunction renderActionableTaskView(", 1)[1].split(
        "\nfunction ", 1
    )[0]
    assert "taskViewHiddenCountsMarkup(counts)" in actionable_source

    # B - Project Control is the first active tab and loads on first entry
    index_html = (Path(__file__).resolve().parent / "web" / "index.html").read_text(encoding="utf-8")
    assert index_html.count("tab-button active") == 1
    assert '<button class="tab-button active" type="button" data-tab="tasks">' in index_html
    assert '<section class="tab-panel" id="tab-tasks">' in index_html
    assert '<section class="tab-panel hidden" id="tab-chat">' in index_html
    assert index_html.count('<section class="tab-panel" id=') == 1
    tail = app_js[app_js.index("registryLoadPromise = loadRegistryStatus();"):]
    assert 'activateTab("tasks");' in tail
    activate_source = app_js.split("\nfunction activateTab(", 1)[1].split("\nfunction ", 1)[0]
    assert 'if (tabId === "tasks") {\n    return loadOverview();' in activate_source


def _test_task_view_name_rule_excluded_count() -> None:
    """Count the Task records the secrets-like name rule skips (task-0214).

    The rule itself, the Task View, its counts and the actionable scope stay
    as they are; only a number is added, and no skipped name reaches the
    payload. Files skipped for another reason - extension or a hidden path -
    are not counted.
    """

    fixture_root = run_web_app.REPO_ROOT / "name-rule-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    original_directory_lookup = run_web_app.overview_directory_by_key
    relative = "name-rule-fixture/tasks"
    listed = ("task-9101-listed", "task-9102-listed")
    skipped_names = ("rotate-the-bot-token", "remove-password-field")

    def record(task_id: str) -> str:
        return (
            f"# {task_id}\n\n"
            f"- id: `{task_id}`\n"
            "- title: `fixture`\n"
            "- status: `TODO`\n"
            "- repo: `jarvis-core`\n"
            "- created_at: `2026-10-31 09:00 UTC`\n"
            "- updated_at: `2026-10-31 10:00 UTC`\n"
            "- summary: `fixture record`\n"
        )

    def overview(extra: dict[str, str]) -> dict:
        shutil.rmtree(fixture_root, ignore_errors=True)
        tasks_dir = run_web_app.REPO_ROOT / relative
        tasks_dir.mkdir(parents=True)
        for task_id in listed:
            (tasks_dir / f"{task_id}.md").write_text(record(task_id), encoding="utf-8")
        for name, task_id in extra.items():
            path = tasks_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(record(task_id), encoding="utf-8")
        mapping = dict(original_directory_lookup())
        mapping["memory_tasks"] = {"key": "memory_tasks", "label": "Tasks", "path": relative}
        run_web_app.overview_directory_by_key = lambda: mapping
        code, payload = run_web_app.handle_get_api("/api/overview")
        assert code == HTTPStatus.OK
        return payload

    try:
        # 0 - no skipped record: the field is present and zero
        counts = overview({})["task_view_counts"]
        assert counts["name_rule_excluded"] == 0
        assert counts["total"] == len(listed)
        # 2 - two skipped names count; files skipped for other reasons do not
        payload = overview(
            {
                f"task-9103-{skipped_names[0]}.md": f"task-9103-{skipped_names[0]}",
                f"task-9104-{skipped_names[1]}.md": f"task-9104-{skipped_names[1]}",
                "task-9105-token-notes.py": "task-9105-token-notes",
                ".hidden/task-9106-secret.md": "task-9106-secret",
                ".task-9107-token.md": "task-9107-token",
                ".env-task-9108-notes.md": "task-9108-notes",
                "token.txt": "stray-token",
                "notes-secret.md": "stray-notes",
            }
        )
        counts = payload["task_view_counts"]
        assert counts["name_rule_excluded"] == 2
        # the existing counts and the actionable scope are unchanged
        assert counts["total"] == len(listed)
        assert counts["displayed"] + counts["hidden"] == counts["total"]
        assert {item["path"].rsplit("/", 1)[-1] for item in payload["tasks"]} == {
            f"{task_id}.md" for task_id in listed
        }
        assert run_web_app.selected_task_transition_items() == payload["tasks"]
        # no skipped name or path reaches discovery; the existing git status
        # text in repo and project_control lists untracked paths as before
        text = json.dumps(
            {key: value for key, value in payload.items() if key not in {"repo", "project_control"}},
            ensure_ascii=False,
        )
        for name in (
            *skipped_names, "token-notes", "task-9106", "task-9107", "task-9108",
            "stray-token", "notes-secret",
        ):
            assert name not in text, name
    finally:
        run_web_app.overview_directory_by_key = original_directory_lookup
        shutil.rmtree(fixture_root, ignore_errors=True)

    # the real repository: same number as an independent count of memory/tasks
    tasks_root = run_web_app.REPO_ROOT / "memory" / "tasks"
    expected = sum(
        1
        for path in tasks_root.rglob("*")
        if path.is_file()
        and path.suffix.lower() in run_web_app.OVERVIEW_ALLOWED_EXTENSIONS
        and not any(part.startswith(".") for part in path.relative_to(tasks_root).parts)
        and path.name != "task-template.md"
        and run_web_app.TASK_FILE_PATTERN.fullmatch(path.name)
        and any(part in path.name.lower() for part in run_web_app.SECRET_LIKE_NAME_PARTS)
    )
    assert run_web_app.name_rule_excluded_count("memory_tasks") == expected

    # the line renders only for a positive number, with no action control
    app_js = (Path(__file__).resolve().parent / "web" / "app.js").read_text(encoding="utf-8")
    escape_source = "function escapeHtml" + app_js.split("function escapeHtml", 1)[1].split(
        "function truncateText", 1
    )[0]
    line_source = "function taskViewNameRuleExcludedMarkup" + app_js.split(
        "function taskViewNameRuleExcludedMarkup", 1
    )[1].split("\nfunction renderActionableTaskView(", 1)[0]
    harness = (
        f"{escape_source}\n{line_source}\n"
        """
const one = taskViewNameRuleExcludedMarkup({ total: 3, name_rule_excluded: 1 });
for (const part of ["Name rule:", "1 task record is not listed because its file name", "secret or token", "so it is not"]) {
  if (!one.includes(part)) throw new Error(`missing ${part}: ${one}`);
}
if (!taskViewNameRuleExcludedMarkup({ name_rule_excluded: 2 }).includes("2 task records are not listed because their file names")) {
  throw new Error("plural line missing");
}
for (const forbidden of ["<button", "fetch(", "data-task-action"]) {
  if (one.includes(forbidden)) throw new Error(`unexpected ${forbidden}`);
}
for (const counts of [undefined, {}, { name_rule_excluded: 0 }, { name_rule_excluded: "1" }]) {
  if (taskViewNameRuleExcludedMarkup(counts) !== "") throw new Error(`rendered for ${JSON.stringify(counts)}`);
}
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, (
        f"name rule line harness failed: {completed.stdout}\n{completed.stderr}"
    )
    actionable_source = app_js.split("\nfunction renderActionableTaskView(", 1)[1].split(
        "\nfunction ", 1
    )[0]
    assert "taskViewNameRuleExcludedMarkup(counts)" in actionable_source


def _test_task_view_attention_priority() -> None:
    """Select Task View items by display priority, not by file recency (task-0114).

    The discovery caps rank by file mtime and ran before any Task status was
    known, so an old NEEDS_APPROVAL record fell out of the view entirely - six
    of them plus a DOING record were invisible while the view showed ten DONE
    Tasks and "Needs attention: 0". The Task View now sees every candidate and
    caps its own projection, so selection follows task_view_sort_key. The
    displayed total is unchanged, and Recent Tasks keeps meaning "newest files".
    """

    cap = run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY
    fixture_root = run_web_app.REPO_ROOT / "attention-priority-fixture"
    assert fixture_root.resolve().parent == run_web_app.REPO_ROOT.resolve()
    shutil.rmtree(fixture_root, ignore_errors=True)
    original_directory_lookup = run_web_app.overview_directory_by_key

    def task_markdown(
        task_id: str,
        status: str,
        updated_at: str = "2026-07-23 10:00 UTC",
    ) -> str:
        return (
            f"# {task_id}\n\n"
            f"- id: `{task_id}`\n"
            f"- title: `fixture {status}`\n"
            f"- status: `{status}`\n"
            + ("- hold_from: `TODO`\n" if status == "ON_HOLD" else "")
            # task-0180: a valid CLOSED record carries closed_reason.
            + ("- closed_reason: `fixture close`\n" if status == "CLOSED" else "")
            + "- repo: `jarvis-core`\n"
            "- created_at: `2026-07-23 09:00 UTC`\n"
            f"- updated_at: `{updated_at}`\n"
            f"- summary: `fixture record for {status}`\n"
            "\n## Body\n\nprose\n"
        )

    def build(records: tuple[tuple[str, str, float], ...], updated_at: str = "") -> dict:
        """records: (task_id, status, mtime). Newest mtime wins recency."""
        shutil.rmtree(fixture_root, ignore_errors=True)
        relative = "attention-priority-fixture/tasks"
        (run_web_app.REPO_ROOT / relative).mkdir(parents=True)
        mapping = dict(original_directory_lookup())
        mapping["memory_tasks"] = {
            "key": "memory_tasks",
            "label": "Tasks",
            "path": relative,
        }
        for task_id, status, stamp in records:
            path = run_web_app.REPO_ROOT / relative / f"{task_id}.md"
            body = (
                task_markdown(task_id, status, updated_at)
                if updated_at
                else task_markdown(task_id, status)
            )
            path.write_text(body, encoding="utf-8")
            os.utime(path, (stamp, stamp))
        return mapping

    def selection(mapping):
        """Drive the real /api/overview wiring, not just the algorithm."""
        run_web_app.overview_directory_by_key = lambda: mapping
        candidates = run_web_app.discover_recent_items(
            ("memory_tasks",),
            apply_caps=False,
        )
        code, payload = run_web_app.handle_get_api("/api/overview")
        assert code == HTTPStatus.OK
        return candidates, payload["tasks"]

    try:
        # 1 - the exact shape of the bug: ten newer DONE records hid one older
        # NEEDS_APPROVAL record completely
        records = tuple(
            (f"task-90{index:02d}-recent-done", "DONE", 900_000 - index)
            for index in range(cap)
        ) + (("task-9099-owner-decision-waiting", "NEEDS_APPROVAL", 800_000),)
        mapping = build(records)
        candidates, view = selection(mapping)
        assert len(candidates) == cap + 1
        assert len(view) == cap
        assert view[0]["task_view"]["status"] == "NEEDS_APPROVAL"
        assert view[0]["task_view"]["group_id"] == "needs_attention"
        assert sum(
            1 for item in view if item["task_view"]["group_id"] == "needs_attention"
        ) == 1
        # the old selection would have kept ten DONE records and nothing else
        recency_only = run_web_app.project_task_view_items(candidates[:cap])
        assert all(
            item["task_view"]["status"] == "DONE" for item in recency_only
        )

        # 2 - more attention Tasks than the cap: the total stays capped and the
        # overflow is simply not shown
        records = tuple(
            (f"task-91{index:02d}-recent-done", "DONE", 900_000 - index)
            for index in range(cap)
        ) + tuple(
            (f"task-92{index:02d}-waiting", "NEEDS_APPROVAL", 800_000 - index)
            for index in range(cap + 2)
        )
        mapping = build(records)
        candidates, view = selection(mapping)
        assert len(candidates) == cap * 2 + 2
        assert len(view) == cap
        assert all(
            item["task_view"]["status"] == "NEEDS_APPROVAL" for item in view
        )
        shown = {Path(item["path"]).stem for item in view}
        assert len([r for r in records if r[1] == "NEEDS_APPROVAL"]) - len(shown) == 2

        # 3 - every status mixed: the order is exactly task_view_sort_key
        statuses = (
            "DONE",
            "TODO",
            "DOING",
            "FAILED",
            "ON_HOLD",
            "BLOCKED",
            "NEEDS_APPROVAL",
            "CLOSED",
        )
        assert set(statuses) == set(run_web_app.TASK_VIEW_STATUS_RULES)
        records = tuple(
            (f"task-93{index:02d}-mixed", status, 900_000 - index)
            for index, status in enumerate(statuses)
        )
        mapping = build(records)
        candidates, view = selection(mapping)
        assert len(view) == len(statuses)
        assert [item["task_view"]["status"] for item in view] == sorted(
            statuses,
            key=lambda status: run_web_app.TASK_VIEW_STATUS_RULES[status][1],
        )
        assert view == sorted(view, key=run_web_app.task_view_sort_key)

        # 4 - identical updated_at falls back to path ascending
        records = tuple(
            (f"task-94{index:02d}-tie", "TODO", 900_000 - index) for index in range(4)
        )
        mapping = build(records, updated_at="2026-07-23 10:00 UTC")
        candidates, view = selection(mapping)
        assert [item["path"] for item in view] == sorted(
            item["path"] for item in view
        )

        # 5 - invalid metadata keeps metadata_review at display_rank 0
        records = tuple(
            (f"task-95{index:02d}-recent-done", "DONE", 900_000 - index)
            for index in range(cap)
        ) + (("task-9599-broken-metadata", "DONE", 700_000),)
        mapping = build(records)
        broken = run_web_app.REPO_ROOT / mapping["memory_tasks"]["path"] / "task-9599-broken-metadata.md"
        broken.write_text(
            broken.read_text(encoding="utf-8").replace(
                "- repo: `jarvis-core`", "- repo: jarvis-core"
            ),
            encoding="utf-8",
        )
        os.utime(broken, (700_000, 700_000))
        candidates, view = selection(mapping)
        assert view[0]["task_view"]["parse_state"] == "invalid"
        assert view[0]["task_view"]["group_id"] == "metadata_review"
        assert view[0]["task_view"]["display_rank"] == 0
        assert view[0]["task_view"]["reason_code"] == "invalid_text"

        # 7 - the shape the live corpus actually had: the attention record sits
        # beyond OVERVIEW_MAX_TOTAL_ITEMS by mtime, so lifting only the
        # per-directory cap would still have lost it
        beyond = run_web_app.OVERVIEW_MAX_TOTAL_ITEMS + 5
        records = tuple(
            (f"task-97{index:02d}-recent-done", "DONE", 900_000 - index)
            for index in range(beyond)
        ) + (("task-9799-waiting-far-back", "NEEDS_APPROVAL", 100_000),)
        mapping = build(records)
        candidates, view = selection(mapping)
        assert len(candidates) == beyond + 1
        assert len(candidates) > run_web_app.OVERVIEW_MAX_TOTAL_ITEMS
        assert len(view) == cap
        assert view[0]["task_view"]["status"] == "NEEDS_APPROVAL"
        assert Path(view[0]["path"]).stem == "task-9799-waiting-far-back"

        # 6 - the secret-like filename rule still runs before any of this
        records = (("task-9600-recent-done", "DONE", 900_000),)
        mapping = build(records)
        secret_path = (
            run_web_app.REPO_ROOT
            / mapping["memory_tasks"]["path"]
            / "task-9601-no-secrets-here.md"
        )
        secret_path.write_text(
            task_markdown("task-9601-no-secrets-here", "NEEDS_APPROVAL"),
            encoding="utf-8",
        )
        os.utime(secret_path, (950_000, 950_000))
        candidates, view = selection(mapping)
        assert all("secret" not in Path(item["path"]).name for item in candidates)
        assert len(view) == 1
    finally:
        run_web_app.overview_directory_by_key = original_directory_lookup
        shutil.rmtree(fixture_root, ignore_errors=True)
    assert not fixture_root.exists()

    # --- the live payload keeps every neighbouring contract -----------------
    overview_code, overview = run_web_app.handle_get_api("/api/overview")
    assert overview_code == HTTPStatus.OK
    assert len(overview["tasks"]) <= cap
    assert overview["tasks"] == sorted(
        overview["tasks"], key=run_web_app.task_view_sort_key
    )

    # 11 - Recent Tasks keeps its own meaning: newest files, still capped, and
    # never the whole scan
    task_group = next(
        group for group in overview["recent_groups"] if group["group_id"] == "tasks"
    )
    assert len(task_group["items"]) <= cap
    stamps = [item["modified"] for item in task_group["items"]]
    assert stamps == sorted(stamps, reverse=True)
    assert all("task_view" not in item for item in task_group["items"])

    # 7 - the actionable surface selects exactly what the Task View shows
    assert run_web_app.selected_task_transition_items() == overview["tasks"]

    # 9 and 10 - the other discovery paths are untouched
    for key in ("reports", "checkpoints", "docs_examples"):
        group_stamps = [item["modified"] for item in overview[key]]
        assert group_stamps == sorted(group_stamps, reverse=True), key
    assert all(item["item_type"] == "report" for item in overview["reports"])
    assert all(
        "checkpoint" in item["name"].lower() for item in overview["checkpoints"]
    )


def _test_owner_decision_selected_visibility() -> None:
    """Show the Owner's selection apart from the recommendation, read-only."""

    app_js = Path(run_web_app.WEB_ROOT, "app.js").read_text(encoding="utf-8")
    overview_code, overview = run_web_app.handle_get_api("/api/overview")
    assert overview_code == HTTPStatus.OK
    _check_owner_decision_selected_visibility(
        app_js,
        overview["project_control"]["project_cards"][0],
    )


def _check_owner_decision_selected_visibility(
    app_js: str,
    live_card: dict[str, Any],
) -> None:
    # task-0128: the source is an argument so a mutation probe can feed an
    # edited copy without touching web/app.js.
    live_decision = live_card["owner_decision"]
    # This is a display change only; the payload keeps exactly its 13 keys.
    assert set(live_decision) == {
        "contract_type",
        "version",
        "project_id",
        "decision_kind",
        "status",
        "reason",
        "authority_boundary",
        "recommended_workstream_id",
        "candidates",
        "selected_workstream_id",
        "desired_outcome",
        "response_template",
        "read_only",
    }

    def js_function(name: str) -> str:
        body = app_js.split(f"function {name}(", 1)[1].split("\nfunction ", 1)[0]
        return f"function {name}({body}"

    renderer_names = (
        "isOwnerDecisionContract",
        "ownerDecisionSelection",
        "renderOwnerSelectionFact",
        "ownerDecisionCandidateBadges",
        "renderOwnerDecision",
    )
    # S7: every selection surface stays display-only.
    for name in renderer_names:
        source = js_function(name)
        for forbidden in (
            "<button",
            "<form",
            "<input",
            "fetch(",
            "navigator.clipboard",
            "addEventListener",
            "/api/",
        ):
            assert forbidden not in source, f"{name} must stay display-only: {forbidden}"
    assert "/api/owner-decision" not in app_js
    assert "/api/owner-decision" not in Path(run_web_app.__file__).read_text(
        encoding="utf-8"
    )

    # The fact sits in the top summary table and outside the owner_action gate,
    # which still hides only the Decision section.
    project_control_source = js_function("renderProjectControl")
    fact_call = "${renderOwnerSelectionFact(ownerDecision)}"
    facts_start = project_control_source.index(
        '<dl class="overview-facts owner-milestone-facts">'
    )
    facts_end = project_control_source.index("</dl>", facts_start)
    assert project_control_source.count(fact_call) == 1, "selection fact must render once, ungated"
    assert facts_start < project_control_source.index(fact_call) < facts_end
    assert (
        '${managerReport?.owner_action === "none" ? "" : renderOwnerDecision(ownerDecision)}'
        in project_control_source
    )

    names = {
        candidate["workstream_id"]: candidate["display_name"]
        for candidate in live_decision["candidates"]
    }
    outcome = "Use the Console as the Task lifecycle screen"
    hostile = "<img src=x onerror=alert(1)> & \"q\" 'q'"

    def decision(**changes: Any) -> dict[str, Any]:
        value = json.loads(json.dumps(live_decision))
        value.update(
            {
                "status": "selected_for_proposal",
                "recommended_workstream_id": "jarvis-console",
                "selected_workstream_id": "jarvis-console",
                "desired_outcome": outcome,
            }
        )
        value.update(changes)
        return value

    cases = {
        "s1": decision(),
        "s2": decision(selected_workstream_id="hermes-manager"),
        "s3": decision(
            status="selection_required",
            selected_workstream_id=None,
            desired_outcome=None,
        ),
        "s4": decision(status="superseded"),
        "s5_contract": decision(contract_type="jarvis_other_decision"),
        "s5_version": decision(version="0.2"),
        "s5_read_only": decision(read_only=False),
        "s5_missing": None,
        "s6": decision(desired_outcome=hostile),
        "s8": live_decision,
    }
    harness = (
        "\n".join(js_function(name) for name in ("escapeHtml", "listMarkup", *renderer_names))
        + f"\nconst cases = {json.dumps(cases, ensure_ascii=False)};\n"
        + r"""
const results = {};
for (const [name, decision] of Object.entries(cases)) {
  const section = renderOwnerDecision(decision);
  const badges = {};
  for (const card of section.matchAll(/<h5>([^<]*)<\/h5>\s*<div class="overview-badges">([\s\S]*?)<\/div>/g)) {
    badges[card[1]] = [...card[2].matchAll(/<span class="overview-badge[^"]*">([^<]*)<\/span>/g)].map((badge) => badge[1]);
  }
  const facts = {};
  for (const fact of section.matchAll(/<dt>([^<]*)<\/dt><dd>([\s\S]*?)<\/dd>/g)) {
    facts[fact[1]] = fact[2];
  }
  results[name] = {
    section,
    badges,
    facts,
    top: renderOwnerSelectionFact(decision),
    selection: ownerDecisionSelection(decision),
  };
}
process.stdout.write(JSON.stringify(results));
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, (
        "Owner selection renderer harness failed: "
        f"{completed.stdout}\n{completed.stderr}"
    )
    results = json.loads(completed.stdout)

    def js_escape(value: str) -> str:
        return (
            value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#039;")
        )

    def top_fact(value: str) -> str:
        return f"<div><dt>현재 선택 workstream</dt><dd>{value}</dd></div>"

    def assert_badges(result: dict[str, Any], expected: dict[str, list[str]]) -> None:
        assert set(result["badges"]) == set(names.values()), result["badges"]
        for workstream_id, display_name in names.items():
            assert result["badges"][display_name] == expected.get(
                workstream_id, ["Candidate"]
            ), (workstream_id, result["badges"][display_name])

    # S1: selected and recommended are the same workstream, so both badges show.
    s1 = results["s1"]
    assert_badges(s1, {"jarvis-console": ["Selected", "Recommended"]})
    assert s1["selection"] == {
        "workstreamId": "jarvis-console",
        "displayName": "Jarvis Console",
        "desiredOutcome": outcome,
    }
    assert s1["facts"]["현재 선택"] == "jarvis-console"
    assert s1["facts"]["원하는 결과"] == outcome
    assert s1["top"] == top_fact(f"Jarvis Console (jarvis-console) — {outcome}")

    # S2: each badge lands on its own card.
    s2 = results["s2"]
    assert_badges(s2, {"hermes-manager": ["Selected"], "jarvis-console": ["Recommended"]})
    assert s2["facts"]["현재 선택"] == "hermes-manager"
    assert s2["facts"]["추천 workstream"] == "<code>jarvis-console</code>"
    assert s2["top"] == top_fact(f"Hermes Manager (hermes-manager) — {outcome}")

    # S3 / S4: no current selection keeps the existing fallbacks.
    for name in ("s3", "s4"):
        result = results[name]
        assert_badges(result, {"jarvis-console": ["Recommended"]})
        assert result["selection"] is None, name
        assert ">Selected<" not in result["section"], name
        assert result["facts"]["현재 선택"] == "Not selected", name
        assert result["facts"]["원하는 결과"] == "Not provided", name
        assert result["top"] == top_fact("Not selected"), name

    # S5: a failed contract guard never guesses a selection.
    for name in ("s5_contract", "s5_version", "s5_read_only", "s5_missing"):
        result = results[name]
        assert "Unavailable" in result["section"], name
        assert ">Selected<" not in result["section"], name
        assert result["selection"] is None, name
        assert result["top"] == top_fact("Unavailable"), name

    # S6: the outcome is escaped in both places it appears.
    s6 = results["s6"]
    assert "<img" not in s6["section"]
    assert "<img" not in s6["top"]
    assert s6["facts"]["원하는 결과"] == js_escape(hostile)
    assert s6["top"] == top_fact(
        f"Jarvis Console (jarvis-console) — {js_escape(hostile)}"
    )

    # S8: the live payload renders what the master plan declares.
    snapshot = run_web_app.read_master_plan_snapshot()
    assert live_decision["status"] == snapshot["owner_decision_status"]
    recommended_id = snapshot["owner_decision_recommended_workstream_id"]
    expected: dict[str, list[str]] = {recommended_id: ["Recommended"]}
    live = results["s8"]
    if snapshot["owner_decision_status"] == "selected_for_proposal":
        selected_id = snapshot["owner_decision_selected_workstream_id"]
        expected[selected_id] = ["Selected", *expected.get(selected_id, [])]
        assert live["top"] == top_fact(
            f"{js_escape(names[selected_id])} ({selected_id}) — "
            f"{js_escape(snapshot['owner_decision_desired_outcome'])}"
        )
    else:
        assert ">Selected<" not in live["section"]
        assert live["top"] == top_fact("Not selected")
    assert_badges(live, expected)


def _test_task_report_view() -> None:
    """task-0205: Task View reads a read-only report Task's file, read-only."""

    report_summary = "read-only report of 12 chars, no files changed"

    def view(status: str, execution: dict[str, Any] | None, parse_state: str = "valid") -> dict[str, Any]:
        return {"parse_state": parse_state, "id": "task-0202-report", "status": status, "execution": execution}

    assert run_web_app.task_report_chars(view("DONE", {"status": "success", "summary": report_summary})) == 12
    for not_report in (
        view("DONE", None),
        view("DONE", {"status": "success", "summary": None}),
        view("FAILED", {"status": "failed", "summary": report_summary}),
        view("DONE", {"status": "not_executed", "summary": report_summary}),
        view("DONE", {"status": "success", "summary": "worker candidate 2fe5262 passed Reviewer and QA after 0 repair(s)"}),
        view("DONE", {"status": "success", "summary": report_summary + " extra"}),
        view("DONE", {"status": "success", "summary": report_summary}, parse_state="invalid"),
    ):
        assert run_web_app.task_report_chars(not_report) is None, not_report

    # Only the approved %LOCALAPPDATA%\jarvis-core\reports is read: the
    # Worker's JARVIS_REPORT_DIR override and home fallback are not followed,
    # and without LOCALAPPDATA no folder is read at all.
    saved_env = {name: os.environ.get(name) for name in ("JARVIS_REPORT_DIR", "LOCALAPPDATA")}
    try:
        os.environ["JARVIS_REPORT_DIR"] = "X:/custom/reports"
        os.environ["LOCALAPPDATA"] = "X:/local"
        assert run_web_app.task_report_dir() == Path("X:/local") / "jarvis-core" / "reports"
        del os.environ["JARVIS_REPORT_DIR"]
        assert run_web_app.task_report_dir() == Path("X:/local") / "jarvis-core" / "reports"
        os.environ["JARVIS_REPORT_DIR"] = "X:/custom/reports"
        for unset in ("", None):
            if unset is None:
                del os.environ["LOCALAPPDATA"]
            else:
                os.environ["LOCALAPPDATA"] = unset
            assert run_web_app.task_report_dir() is None
            result = run_web_app.read_task_report("task-0202-report", 5)
            assert result["state"] == "unavailable" and result["file_name"] is None
    finally:
        for name, value in saved_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    task_id = "task-0202-report"
    with TemporaryDirectory() as temp:
        root = Path(temp)
        reports = root / "reports"
        tasks = root / "tasks"
        reports.mkdir()
        tasks.mkdir()

        def read(chars: int) -> dict[str, Any]:
            return run_web_app.read_task_report(task_id, chars, report_dir=reports, tasks_dir=tasks)

        result = read(5)
        assert result == {
            "read_only": True,
            "label": "검증 안 된 Worker 답(Reviewer·QA 없음)",
            "state": "missing",
            "file_name": None,
            "text": None,
            "truncated": False,
        }
        assert run_web_app.read_task_report(task_id, 5, report_dir=root / "absent", tasks_dir=tasks)["state"] == "missing"

        # What the Worker writes on Windows: the answer and one newline, every
        # newline as CRLF. The recorded length is the answer's.
        answer = "첫 답\n둘째 줄\tTAB\x07‮끝"
        (reports / f"{task_id}.md").write_bytes((answer + "\n").replace("\n", "\r\n").encode("utf-8"))
        result = read(len(answer))
        assert result["state"] == "available" and result["file_name"] == f"{task_id}.md"
        assert result["text"] == "첫 답\n둘째 줄\tTAB끝\n", result["text"]
        assert result["truncated"] is False
        assert str(reports) not in json.dumps(result)
        # A file that does not fit the recorded length is not shown.
        for wrong in (len(answer) - 1, len(answer) + 1, len(answer) + 2):
            result = read(wrong)
            assert result["state"] == "mismatch" and result["text"] is None and result["file_name"] is None, wrong
        (reports / f"{task_id}.md").write_bytes(answer.encode("utf-8") + b"x")
        assert read(len(answer))["state"] == "mismatch"  # same length, no final newline
        (reports / f"{task_id}.md").write_bytes((answer + "\n").encode("utf-8"))
        assert read(len(answer))["state"] == "available"  # LF as written elsewhere

        # Only the attempt names the Worker makes count, and among them only the
        # file that fits the recorded length. Names it never makes (-r1, -r02,
        # other suffixes), folders and another Task's own id are skipped.
        (reports / f"{task_id}-r2.md").write_text("second\n", encoding="utf-8")
        (reports / f"{task_id}-r10.md").write_text("tenth!\n", encoding="utf-8")
        (reports / f"{task_id}-r9.md").write_text("ninth\n", encoding="utf-8")
        for skipped in (f"{task_id}-r1.md", f"{task_id}-r02.md", f"{task_id}-r11.txt", f"{task_id}-x.md", f"{task_id}-r11.md.bak"):
            (reports / skipped).write_text("fits!\n", encoding="utf-8")
        (reports / f"{task_id}-r11.md").mkdir()
        assert read(len("ninth"))["file_name"] == f"{task_id}-r9.md"
        assert read(len("ninth"))["text"] == "ninth\n"
        assert read(len("tenth!"))["state"] == "ambiguous"  # r10 and r2 both fit
        assert read(len("tenth!"))["text"] is None
        (tasks / f"{task_id}-r10.md").write_text("another task\n", encoding="utf-8")
        assert read(len("second"))["file_name"] == f"{task_id}-r2.md"
        assert read(len("four"))["state"] == "mismatch"
        try:
            (reports / f"{task_id}-r12.md").symlink_to(reports / f"{task_id}-r9.md")
        except (OSError, NotImplementedError):
            pass  # no symlink privilege here; the is_file(follow_symlinks=False) rule stays
        assert read(len("ninth"))["file_name"] == f"{task_id}-r9.md"

        before = sorted((path.name, path.stat().st_size, path.stat().st_mtime_ns) for path in reports.iterdir())
        read(len("ninth"))
        after = sorted((path.name, path.stat().st_size, path.stat().st_mtime_ns) for path in reports.iterdir())
        assert before == after

    with TemporaryDirectory() as temp:
        reports = Path(temp)
        target = reports / f"{task_id}.md"

        target.write_bytes(b"ok \xff bad\n")
        result = run_web_app.read_task_report(task_id, 7, report_dir=reports)
        assert result["state"] == "unreadable" and result["file_name"] == f"{task_id}.md"
        assert result["text"] is None

        # A cut inside a character leaves only that unfinished character out,
        # and a cut file fits only a recorded length longer than what was read.
        limit = run_web_app.TASK_REPORT_MAX_BYTES
        target.write_bytes(b"a" * (limit - 1) + "가".encode("utf-8") + b"tail\n")
        result = run_web_app.read_task_report(task_id, limit + 4, report_dir=reports)
        assert result["state"] == "available" and result["truncated"] is True
        assert result["text"] == "a" * (limit - 1)
        assert run_web_app.read_task_report(task_id, limit - 2, report_dir=reports)["state"] == "mismatch"
        target.write_bytes(b"b" * (limit - 1) + b"\n")
        result = run_web_app.read_task_report(task_id, limit - 1, report_dir=reports)
        assert result["state"] == "available" and result["truncated"] is False
        assert len(result["text"]) == limit

        original_scandir = run_web_app.os.scandir

        def failing_scandir(path: Any) -> Any:
            raise PermissionError("denied")

        run_web_app.os.scandir = failing_scandir
        try:
            assert run_web_app.read_task_report(task_id, limit - 1, report_dir=reports)["state"] == "unreadable"
        finally:
            run_web_app.os.scandir = original_scandir

    # A folder inside the repository is never read.
    for inside in (run_web_app.REPO_ROOT, run_web_app.REPO_ROOT / "memory" / "tasks"):
        result = run_web_app.read_task_report(task_id, 5, report_dir=inside)
        assert result["state"] == "unavailable" and result["file_name"] is None, inside

    # Only a successful report Task gets worker_report; nothing else changes.
    def record(name: str, status: str, summary: str | None, success: str = "true") -> str:
        lines = [
            f"# {name}",
            "",
            f"- id: `{name}`",
            "- title: `Title`",
            f"- status: `{status}`",
            "- repo: `jarvis-core`",
            "- created_at: `2026-10-27 10:00 UTC`",
            "- updated_at: `2026-10-27 10:00 UTC`",
            "- summary: `Summary`",
            "- executed: `true`",
            f"- success: `{success}`",
        ]
        if summary is not None:
            lines.append(f"- execution_summary: `{summary}`")
        return "\n".join(lines) + "\n"

    texts = {
        "task-0901-report": record("task-0901-report", "DONE", report_summary),
        "task-0902-worker": record("task-0902-worker", "DONE", "worker candidate 2fe5262 passed Reviewer and QA after 0 repair(s)"),
        "task-0903-failed": record("task-0903-failed", "FAILED", report_summary, success="false"),
        "task-0904-plain": "\n".join(record("task-0904-plain", "TODO", None).splitlines()[:9]) + "\n",
    }
    reader_calls: list[tuple[str, int]] = []

    def fake_report(task: str, chars: int) -> dict[str, Any]:
        reader_calls.append((task, chars))
        return {"state": "missing", "task": task}

    projected = run_web_app.project_task_view_items(
        [{"path": f"memory/tasks/{name}.md"} for name in texts],
        text_reader=lambda path: texts[path.stem],
        report_reader=fake_report,
    )
    by_id = {item["task_view"]["id"]: item for item in projected}
    assert reader_calls == [("task-0901-report", 12)]
    assert by_id["task-0901-report"]["worker_report"] == {"state": "missing", "task": "task-0901-report"}
    for other in ("task-0902-worker", "task-0903-failed", "task-0904-plain"):
        assert "worker_report" not in by_id[other], other
    assert all(item["task_view"]["parse_state"] == "valid" for item in projected)

    # Rendering: escaped, collapsed, labelled; the other states show one line.
    app_js = (Path(__file__).resolve().parent / "web" / "app.js").read_text(encoding="utf-8")
    escape_source = "function escapeHtml" + app_js.split("function escapeHtml", 1)[1].split("function truncateText", 1)[0]
    report_source = "const workerReportStateText" + app_js.split("const workerReportStateText", 1)[1].split(
        "function actionableTaskItemMarkup", 1
    )[0]
    item_source = "function actionableTaskItemMarkup" + app_js.split("function actionableTaskItemMarkup", 1)[1].split(
        "function taskTransitionReceiptMarkup", 1
    )[0]
    assert "worker_report" in item_source
    assert "<details class=\"worker-report\">" in report_source and "<details open" not in report_source
    assert "fetch(" not in report_source
    harness = (
        f"{escape_source}\n{report_source}\n"
        "const taskTransitionLastReceipt = null;\n"
        "const completionEvidenceLastReceipt = null;\n"
        "function taskTransitionReceiptMarkup() { return \"\"; }\n"
        "function completionEvidenceReceiptMarkup() { return \"\"; }\n"
        f"{item_source}\n"
        """
function item(report, parseState = "valid") {
  const valid = parseState === "valid";
  const result = {
    path: "memory/tasks/task-0202-report.md",
    task_view: valid
      ? { parse_state: "valid", id: "task-0202-report", title: "t", status: "DONE",
          updated_at: "2026-10-27 10:00 UTC", summary: "s", next_action: "n",
          execution: { status: "success", summary: "read-only report of 12 chars, no files changed" } }
      : { parse_state: "invalid", reason_code: "invalid_text", next_action: "n" },
  };
  if (report) result.worker_report = report;
  return result;
}
const available = actionableTaskItemMarkup(item({
  state: "available", label: "검증 안 된 Worker 답(Reviewer·QA 없음)",
  file_name: "task-0202-report.md", text: "line <b>&</b>\\nnext", truncated: false,
}));
for (const part of [
  "<dt>Read-only report</dt>",
  "<summary>검증 안 된 Worker 답(Reviewer·QA 없음): task-0202-report.md</summary>",
  "<pre>line &lt;b&gt;&amp;&lt;/b&gt;\\nnext</pre>",
]) {
  if (!available.includes(part)) throw new Error(`available report missing ${part}`);
}
if (available.includes("Only the first part")) throw new Error("untruncated report showed the cut note");
const truncated = actionableTaskItemMarkup(item({
  state: "available", label: "L", file_name: "f.md", text: "x", truncated: true,
}));
if (!truncated.includes("<p>Only the first part of the file is shown.</p>")) throw new Error("cut note missing");
for (const [state, text] of [
  ["missing", "Report file not found"],
  ["unreadable", "Report file could not be read"],
  ["unavailable", "Report folder unavailable"],
  ["mismatch", "No report file matches the recorded run"],
  ["ambiguous", "Several report files match the recorded run"],
]) {
  const html = actionableTaskItemMarkup(item({ state, label: "L", file_name: null, text: null, truncated: false }));
  if (!html.includes(`<dt>Read-only report</dt><dd>${text}</dd>`) || html.includes("<details")) {
    throw new Error(`${state} report rendered wrongly`);
  }
}
const plain = actionableTaskItemMarkup(item(null));
if (plain.includes("Read-only report")) throw new Error("plain Task rendered a report row");
const invalid = actionableTaskItemMarkup(item({ state: "missing" }, "invalid"));
if (invalid.includes("Read-only report")) throw new Error("metadata review rendered a report row");
const strip = (html) => html.replace(/<dt>Read-only report<\\/dt>[\\s\\S]*?<\\/dd>/, "").replace(/\\s+/g, " ");
if (strip(actionableTaskItemMarkup(item({ state: "missing" }))) !== strip(plain)) {
  throw new Error("report row changed other card markup");
}
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, f"report renderer harness failed: {completed.stdout}\n{completed.stderr}"


def _test_task_failure_guidance() -> None:
    """task-0207: a FAILED Task's recorded reason is explained, read-only."""

    task_id = "task-0910-failed"
    close = run_web_app.TASK_FAILURE_CLOSE_OPTION
    repo_root = Path(__file__).resolve().parents[2]
    worker_source = (repo_root / "orchestrator" / "worker" / "claude_worker.py").read_text(encoding="utf-8")
    bot_source = (repo_root / "adapters" / "discord" / "bot_minimal.py").read_text(encoding="utf-8")

    def view(
        status: str,
        summary: str | None,
        *,
        source_command: str | None = "/task",
        executed: bool = True,
        parse_state: str = "valid",
    ) -> dict[str, Any]:
        return {
            "parse_state": parse_state,
            "id": task_id,
            "status": status,
            "source_command": source_command,
            "execution": {"status": "failed", "summary": summary} if executed else None,
        }

    def retry_line() -> str:
        return run_web_app.task_failure_option_text(run_web_app.TASK_FAILURE_RETRY, task_id)

    def resume_line() -> str:
        return run_web_app.task_failure_option_text(run_web_app.TASK_FAILURE_RESUME, task_id)

    def accept_line() -> str:
        return run_web_app.task_failure_option_text(run_web_app.TASK_FAILURE_ACCEPT, task_id)

    assert retry_line() == f"/go {task_id}: 새 attempt로 처음부터 다시 실행한다."
    assert resume_line().startswith(f"/go {task_id} resume: ") and "읽기 전용 요청은 받지 않는다" in resume_line()
    assert accept_line().startswith(f"/go {task_id} accept: ")

    # A known reason on a Worker-path Task: its meaning, the fitting ways, then Close.
    no_changes = run_web_app.task_failure_guidance(view("FAILED", "scope:no_changes"))
    assert no_changes == {
        "code": "scope:no_changes",
        "known": True,
        "meaning": run_web_app.TASK_FAILURE_REASONS["no_changes"][0],
        "options": [retry_line(), close],
    }, no_changes
    timeout = run_web_app.task_failure_guidance(view("FAILED", "worker:worker_timeout"))
    assert timeout["options"] == [retry_line(), resume_line(), close], timeout
    # The Owner-review stop keeps its tail in the summary; accept comes first.
    owner_review = run_web_app.task_failure_guidance(
        view("FAILED", f"qa:qa_unverified_owner_review candidate={'a' * 40} baseline={'b' * 40} attempt=2")
    )
    assert owner_review["code"] == "qa:qa_unverified_owner_review" and owner_review["known"] is True
    assert owner_review["options"] == [accept_line(), retry_line(), close], owner_review
    # Without the exact record form /go accept refuses (accept_record_invalid), so no accept line.
    for broken in (
        "qa:qa_unverified_owner_review",
        f"qa:qa_unverified_owner_review candidate={'a' * 39} baseline={'b' * 40} attempt=2",
        f"qa:qa_unverified_owner_review candidate={'a' * 40} baseline={'b' * 40} attempt=0",
        f"qa:qa_unverified_owner_review candidate={'a' * 40} baseline={'b' * 40} attempt=2 extra",
    ):
        guidance = run_web_app.task_failure_guidance(view("FAILED", broken))
        assert guidance["known"] is True and guidance["options"] == [retry_line(), close], (broken, guidance)
    worker_pattern = 'r"qa:qa_unverified_owner_review candidate=([0-9a-f]{40}) baseline=([0-9a-f]{40}) attempt=([1-9][0-9]*)"'
    assert worker_pattern in worker_source and run_web_app.TASK_FAILURE_OWNER_REVIEW_PATTERN.pattern == worker_pattern[2:-1]
    recovered = run_web_app.task_failure_guidance(view("FAILED", "recover:stalled_doing"))
    assert recovered["known"] is True and recovered["options"] == [retry_line(), resume_line(), close]

    # A manual Task: /go never takes it, so only the note and Close.
    manual = run_web_app.task_failure_guidance(view("FAILED", "scope:no_changes", source_command=None))
    assert manual["known"] is True
    assert manual["options"] == [run_web_app.TASK_FAILURE_MANUAL_NOTE, close], manual

    # Unknown, malformed or missing reasons: the raw code if any, and look at the record.
    for summary, code in (
        ("scope:made_up_reason", "scope:made_up_reason"),
        ("read-only report of 12 chars, no files changed", None),
        ("Scope:no_changes", None),
        ("scope:no_changes\textra", None),
        (None, None),
    ):
        guidance = run_web_app.task_failure_guidance(view("FAILED", summary))
        assert guidance == {
            "code": code,
            "known": False,
            "meaning": run_web_app.TASK_FAILURE_UNKNOWN_MEANING,
            "options": ["task 기록과 Execution summary를 직접 확인한다.", close],
        }, (summary, guidance)
    assert run_web_app.task_failure_guidance(view("FAILED", None, executed=False))["known"] is False

    # Only a valid FAILED Task gets guidance.
    for status in ("TODO", "DOING", "DONE", "BLOCKED", "NEEDS_APPROVAL", "ON_HOLD", "CLOSED"):
        assert run_web_app.task_failure_guidance(view(status, "scope:no_changes")) is None, status
    assert run_web_app.task_failure_guidance(view("FAILED", "scope:no_changes", parse_state="invalid")) is None

    # Every reason in the table is one the Worker or the bot really records.
    assert 'f"reviewer_{verdict.lower()}"' in worker_source
    assert 'RECOVER_SUMMARY = "recover:stalled_doing"' in bot_source
    assert 'result.reason = "unexpected_error"' in worker_source
    for reason in run_web_app.TASK_FAILURE_REASONS:
        if reason in ("reviewer_findings", "reviewer_blocked", "reviewer_unknown", "stalled_doing", "unexpected_error"):
            continue
        assert f'"{reason}"' in worker_source, reason
    for reason, (meaning, recoveries) in run_web_app.TASK_FAILURE_REASONS.items():
        assert meaning and recoveries, reason
        assert set(recoveries) <= {
            run_web_app.TASK_FAILURE_RETRY,
            run_web_app.TASK_FAILURE_RESUME,
            run_web_app.TASK_FAILURE_ACCEPT,
        }, reason
        # accept only takes the Owner-review stop (SOP section 10 item 12).
        assert (run_web_app.TASK_FAILURE_ACCEPT in recoveries) == (reason == "qa_unverified_owner_review"), reason
    # An accept stopped before its approval transition leaves the record as it was.
    assert "accept_transition_failed" not in run_web_app.TASK_FAILURE_REASONS

    # Projection: only the FAILED item gets failure_guidance; the view itself is unchanged.
    def record(name: str, status: str, summary: str, success: str) -> str:
        return "\n".join(
            [
                f"# {name}",
                "",
                f"- id: `{name}`",
                "- title: `Title`",
                f"- status: `{status}`",
                "- repo: `jarvis-core`",
                "- created_at: `2026-10-29 10:00 UTC`",
                "- updated_at: `2026-10-29 10:00 UTC`",
                "- summary: `Summary`",
                "- source_command: `/task`",
                "- executed: `true`",
                f"- success: `{success}`",
                f"- execution_summary: `{summary}`",
            ]
        ) + "\n"

    texts = {
        "task-0911-failed": record("task-0911-failed", "FAILED", "tests:tests_failed", "false"),
        "task-0912-done": record("task-0912-done", "DONE", "worker candidate 2fe5262 passed Reviewer and QA after 0 repair(s)", "true"),
    }
    projected = run_web_app.project_task_view_items(
        [{"path": f"memory/tasks/{name}.md"} for name in texts],
        text_reader=lambda path: texts[path.stem],
        report_reader=lambda task, chars: {"state": "missing"},
    )
    by_id = {item["task_view"]["id"]: item for item in projected}
    failed_guidance = by_id["task-0911-failed"]["failure_guidance"]
    assert failed_guidance["code"] == "tests:tests_failed" and failed_guidance["known"] is True
    assert failed_guidance["options"][0] == "/go task-0911-failed: 새 attempt로 처음부터 다시 실행한다."
    assert "failure_guidance" not in by_id["task-0912-done"]
    assert "failure_guidance" not in by_id["task-0911-failed"]["task_view"]
    assert by_id["task-0911-failed"]["task_view"]["next_action"] == run_web_app.TASK_VIEW_STATUS_RULES["FAILED"][2]

    # Rendering: two escaped rows, a list, no button or fetch.
    app_js = (Path(__file__).resolve().parent / "web" / "app.js").read_text(encoding="utf-8")
    escape_source = "function escapeHtml" + app_js.split("function escapeHtml", 1)[1].split("function truncateText", 1)[0]
    guidance_source = "function failureGuidanceMarkup" + app_js.split("function failureGuidanceMarkup", 1)[1].split(
        "function actionableTaskItemMarkup", 1
    )[0]
    item_source = "function actionableTaskItemMarkup" + app_js.split("function actionableTaskItemMarkup", 1)[1].split(
        "function taskTransitionReceiptMarkup", 1
    )[0]
    assert "item.failure_guidance ? failureGuidanceMarkup(item.failure_guidance)" in item_source
    assert "fetch(" not in guidance_source and "<button" not in guidance_source
    harness = (
        f"{escape_source}\n{guidance_source}\n"
        """
const html = failureGuidanceMarkup({
  code: "scope:no_changes", known: true, meaning: "의미 <b>&</b>",
  options: ["/go task-0910-failed: 다시 <i>", "Console Close"],
});
for (const part of [
  "<dt>실패 의미</dt><dd>의미 &lt;b&gt;&amp;&lt;/b&gt;</dd>",
  "<dt>가능한 조치</dt>",
  "<li>/go task-0910-failed: 다시 &lt;i&gt;</li>",
  "<li>Console Close</li>",
]) {
  if (!html.includes(part)) throw new Error(`guidance missing ${part}`);
}
const empty = failureGuidanceMarkup({ meaning: null, options: "not a list" });
if (!empty.includes("<ul></ul>") || !empty.includes("<dt>실패 의미</dt><dd></dd>")) {
  throw new Error("malformed guidance rendered wrongly");
}
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, f"failure guidance harness failed: {completed.stdout}\n{completed.stderr}"


def _test_task_record_git_state() -> None:
    """task-0208: a Task record git does not hold yet is marked on its card, read-only."""

    labels = run_web_app.TASK_RECORD_GIT_LABELS
    assert set(labels) == {"untracked", "modified", "staged"}
    status = "\n".join(
        [
            " M jarvis.bat",
            "?? memory/tasks/task-0901-new.md",
            " M memory/tasks/task-0902-edited.md",
            "M  memory/tasks/task-0903-staged.md",
            "MM memory/tasks/task-0904-both.md",
            "A  memory/tasks/task-0905-added.md",
            "AM memory/tasks/task-0906-added-edited.md",
            "R  memory/tasks/task-0907-old.md -> memory/tasks/task-0908-renamed.md",
            '?? "memory/tasks/task-0909-\\354\\235\\264.md"',
            "?? docs/memory/tasks/task-0910-elsewhere.md",
            "?? memory/tasks-old/task-0911.md",
            "?? memory/tasks/",
            "garbage",
            "",
        ]
    )
    states = run_web_app.task_record_git_states(status)
    assert states == {
        "memory/tasks/task-0901-new.md": "untracked",
        "memory/tasks/task-0902-edited.md": "modified",
        "memory/tasks/task-0903-staged.md": "staged",
        "memory/tasks/task-0904-both.md": "modified",
        "memory/tasks/task-0905-added.md": "staged",
        "memory/tasks/task-0906-added-edited.md": "modified",
        "memory/tasks/task-0908-renamed.md": "staged",
        "memory/tasks/": "untracked",
    }, states
    assert run_web_app.task_record_git_states("clean") == {}
    assert run_web_app.task_record_git_states("") == {}

    # Projection: only listed paths get git_state; the view itself is unchanged.
    def record(name: str) -> str:
        return "\n".join(
            [
                f"# {name}",
                "",
                f"- id: `{name}`",
                "- title: `Title`",
                "- status: `DOING`",
                "- repo: `jarvis-core`",
                "- created_at: `2026-10-29 10:00 UTC`",
                "- updated_at: `2026-10-29 10:00 UTC`",
                "- summary: `Summary`",
            ]
        ) + "\n"

    names = ("task-0901-new", "task-0902-edited", "task-0903-staged", "task-0912-committed")
    items = [{"path": f"memory/tasks/{name}.md"} for name in names]
    plain = run_web_app.project_task_view_items(
        items, text_reader=lambda path: record(path.stem)
    )
    marked = run_web_app.project_task_view_items(
        items, text_reader=lambda path: record(path.stem), git_states=states
    )
    by_id = {item["task_view"]["id"]: item for item in marked}
    assert by_id["task-0901-new"]["git_state"] == {"kind": "untracked", "label": labels["untracked"]}
    assert by_id["task-0902-edited"]["git_state"] == {"kind": "modified", "label": labels["modified"]}
    assert by_id["task-0903-staged"]["git_state"] == {"kind": "staged", "label": labels["staged"]}
    assert "git_state" not in by_id["task-0912-committed"]
    assert all("git_state" not in item for item in plain)
    assert [{k: v for k, v in item.items() if k != "git_state"} for item in marked] == plain

    # The overview passes the status it already read; no git command is added.
    git_calls: list[tuple[str, ...]] = []
    real_git = run_web_app.run_read_only_git
    real_repo_status = run_web_app.repo_status_payload
    first_path = run_web_app.overview_payload()["tasks"][0]["path"]

    def counting_git(args: tuple[str, ...], **kwargs: Any) -> str:
        git_calls.append(tuple(args))
        return real_git(args, **kwargs)

    def fake_repo_status() -> dict[str, Any]:
        repo = real_repo_status()
        repo["working_tree_status"] = f"?? {first_path}"
        return repo

    run_web_app.run_read_only_git = counting_git
    try:
        run_web_app.overview_payload()
        assert git_calls.count(("status", "--short", "--untracked-files=all")) == 1, git_calls
        assert all(call in run_web_app.READ_ONLY_GIT_COMMANDS for call in git_calls), git_calls
        run_web_app.repo_status_payload = fake_repo_status
        overview = run_web_app.overview_payload()
    finally:
        run_web_app.run_read_only_git = real_git
        run_web_app.repo_status_payload = real_repo_status
    first = next(item for item in overview["tasks"] if item["path"] == first_path)
    assert first["git_state"]["kind"] == "untracked", first
    assert all("git_state" not in item for item in overview["tasks"] if item["path"] != first_path)

    # Rendering: one escaped row after Path, only with git_state.
    app_js = (Path(__file__).resolve().parent / "web" / "app.js").read_text(encoding="utf-8")
    item_source = "function actionableTaskItemMarkup" + app_js.split("function actionableTaskItemMarkup", 1)[1].split(
        "function taskTransitionReceiptMarkup", 1
    )[0]
    row = '${item.git_state ? `<dt>Git 상태</dt><dd>${escapeHtml(item.git_state.label || "")}</dd>` : ""}'
    assert row in item_source
    assert item_source.index("<dt>Path</dt>") < item_source.index(row)
    escape_source = "function escapeHtml" + app_js.split("function escapeHtml", 1)[1].split("function truncateText", 1)[0]
    helper_source = "const workerReportStateText" + app_js.split("const workerReportStateText", 1)[1].split(
        "function actionableTaskItemMarkup", 1
    )[0]
    harness = (
        f"{escape_source}\n{helper_source}\n"
        "const taskTransitionLastReceipt = null;\n"
        "const completionEvidenceLastReceipt = null;\n"
        "function taskTransitionReceiptMarkup() { return \"\"; }\n"
        "function completionEvidenceReceiptMarkup() { return \"\"; }\n"
        f"{item_source}\n"
        """
function item(gitState) {
  const result = {
    path: "memory/tasks/task-0901-new.md",
    task_view: { parse_state: "valid", id: "task-0901-new", title: "t", status: "DOING",
      updated_at: "2026-10-29 10:00 UTC", summary: "s", next_action: "n" },
  };
  if (gitState) result.git_state = gitState;
  return result;
}
const marked = actionableTaskItemMarkup(item({ kind: "untracked", label: "미추적 <b>&</b>" }));
if (!marked.includes("<dt>Git 상태</dt><dd>미추적 &lt;b&gt;&amp;&lt;/b&gt;</dd>")) throw new Error("git row missing");
const plain = actionableTaskItemMarkup(item(null));
if (plain.includes("Git 상태")) throw new Error("committed record rendered a git row");
const strip = (html) => html.replace(/<dt>Git 상태<\\/dt><dd>[\\s\\S]*?<\\/dd>/, "").replace(/\\s+/g, " ");
if (strip(marked) !== strip(plain)) throw new Error("git row changed other card markup");
"""
    )
    completed = subprocess.run(
        ("node", "-"),
        cwd=Path(__file__).resolve().parent,
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, f"git state harness failed: {completed.stdout}\n{completed.stderr}"


class _FakeS1Stream:
    """task-0250: a stand-in for the bot's S1 listener on an ephemeral port."""

    def __init__(
        self,
        script: bytes = b"",
        *,
        status: int = 200,
        content_type: str = "text/event-stream; charset=utf-8",
        hold: bool = False,
    ) -> None:
        self.script = script
        self.status = status
        self.content_type = content_type
        self.release = threading.Event()
        self.hold = hold
        self.requests: list[dict[str, str]] = []
        fake = self

        class Handler(run_web_app.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                fake.requests.append({key.lower(): value for key, value in self.headers.items()})
                self.send_response(fake.status)
                self.send_header("Content-Type", fake.content_type)
                self.end_headers()
                self.wfile.write(fake.script)
                self.wfile.flush()
                if fake.hold:
                    fake.release.wait(10)

            def log_message(self, format: str, *args: Any) -> None:
                return

        self.server = run_web_app.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.release.set()
        self.server.shutdown()
        self.server.server_close()


class _RelayConsole:
    """A Console server whose relay points at a fake S1 port."""

    def __init__(self, relay: Any) -> None:
        self.saved = run_web_app.EVENT_RELAY
        run_web_app.EVENT_RELAY = relay
        self.server = run_web_app.ThreadingHTTPServer(("127.0.0.1", 0), run_web_app.JarvisConsoleHandler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def open(self, method: str = "GET", headers: dict[str, str] | None = None) -> tuple[HTTPConnection, Any]:
        conn = HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, run_web_app.EVENT_RELAY_ENDPOINT, headers=headers or {})
        return conn, conn.getresponse()

    def body(self, headers: dict[str, str] | None = None) -> tuple[Any, bytes]:
        conn, response = self.open(headers=headers)
        try:
            return response, response.read()
        finally:
            conn.close()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        run_web_app.EVENT_RELAY = self.saved


def _s1_event(seq: int, kind: str, payload: str) -> bytes:
    data = (
        f'{{"seq":{seq},"at":"2026-11-27T07:41:0{seq}Z","kind":"{kind}",'
        f'"task_id":"task-0249-x","payload":{payload}}}'
    )
    return f"id: {seq}\nevent: {kind}\ndata: {data}\n\n".encode("ascii")


def _test_event_relay() -> None:
    """task-0250 (S2a): the Console relay of the S1 stream (C-1 to C-3)."""

    online = run_web_app.relay_status_block("online")
    keepalive = b": keep-alive\n\n"
    accepted = _s1_event(1, "job.accepted", '{"work_kind":"studyroom_content","mode":"","retry":false,"resume":false,"read_only":true}')
    progress = _s1_event(2, "job.progress", '{"stage":"worker","repairs":0}')
    finished = _s1_event(3, "job.finished", '{"result_type":"work_result","stage":"done","reason":"","ok":true}')
    dropped = (
        b"id: 4\nevent: task.changed\ndata: {}\n\n"  # kind outside the three
        + b": other comment\n\n"  # comment other than the keep-alive
        + b"id: 5\n: inline\nevent: job.progress\ndata: {}\n\n"  # comment inside an event block
        + b"id: 6\ndata: {}\n\n"  # no event line
        + b"retry: 1\nevent: job.progress\ndata: {}\n\n"  # another field
        + b"event: job.progress\nevent: job.finished\ndata: {}\n\n"  # two event lines
    )

    # The real relay points at the S1 listener on loopback port 8792.
    assert run_web_app.EVENT_RELAY_UPSTREAM_HOST == "127.0.0.1"
    assert run_web_app.EVENT_RELAY_UPSTREAM_PORT == 8792
    assert run_web_app.EventRelay().upstream_port == 8792
    assert run_web_app.EVENT_RELAY.upstream_port == 8792

    # Byte preservation: allowed blocks and the keep-alive arrive unchanged and in order.
    fake = _FakeS1Stream(keepalive + accepted + dropped + progress + keepalive + finished)
    console = _RelayConsole(run_web_app.EventRelay(upstream_port=fake.port))
    try:
        response, body = console.body()
        assert response.status == HTTPStatus.OK
        assert response.getheader("Content-Type", "").startswith("text/event-stream")
        assert body == (
            online + keepalive + accepted + progress + keepalive + finished
            + run_web_app.relay_status_block("offline", "ended")
        ), body
        request = fake.requests[0]
        assert request["host"] == f"127.0.0.1:{fake.port}"
        assert "origin" not in request
        assert "last-event-id" not in request
        assert run_web_app.EVENT_RELAY.active() == 0

        # Last-Event-ID goes upstream only as a decimal integer.
        console.body({"Last-Event-ID": "7"})
        assert fake.requests[-1].get("last-event-id") == "7"
        for bad in ("abc", "-1", "7 8", "1" * 19):
            console.body({"Last-Event-ID": bad})
            assert "last-event-id" not in fake.requests[-1], bad

        # Methods other than GET are refused.
        conn, post = console.open("POST")
        post.read()
        conn.close()
        assert post.status == HTTPStatus.METHOD_NOT_ALLOWED and post.getheader("Allow") == "GET"
        conn, put = console.open("PUT")
        put.read()
        conn.close()
        assert put.status == HTTPStatus.NOT_IMPLEMENTED
    finally:
        console.close()
        fake.close()

    # Line length: 4,096 bytes pass unchanged, one more closes the relay without cutting.
    limit = run_web_app.EVENT_RELAY_MAX_LINE_BYTES
    exact = b"id: 9\nevent: job.progress\ndata: " + b"x" * (limit - len(b"data: ")) + b"\n\n"
    too_long = b"id: 10\nevent: job.progress\ndata: " + b"x" * (limit + 1 - len(b"data: ")) + b"\n\n"
    fake = _FakeS1Stream(exact + too_long + finished)
    console = _RelayConsole(run_web_app.EventRelay(upstream_port=fake.port))
    try:
        _, body = console.body()
        assert body == online + exact + run_web_app.relay_status_block("offline", "line_too_long")
    finally:
        console.close()
        fake.close()

    # A block longer than the line cap is refused too.
    fake = _FakeS1Stream(b"event: job.progress\n" + b"data: {}\n" * 20 + b"\n")
    console = _RelayConsole(run_web_app.EventRelay(upstream_port=fake.port))
    try:
        _, body = console.body()
        assert body == online + run_web_app.relay_status_block("offline", "block_too_long")
    finally:
        console.close()
        fake.close()

    # C-3: S1 off, refusing, or silent gives a stream-off event, not an error.
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    closed_port = closed.getsockname()[1]
    closed.close()
    console = _RelayConsole(run_web_app.EventRelay(upstream_port=closed_port, connect_timeout=1.0))
    try:
        response, body = console.body()
        assert response.status == HTTPStatus.OK
        assert body == run_web_app.relay_status_block("offline", "unavailable")
        assert b"retry: 5000\n" in body
    finally:
        console.close()
    for fake in (
        _FakeS1Stream(b'{"ok":false}', status=503, content_type="application/json"),
        _FakeS1Stream(b"<html>", content_type="text/html"),
    ):
        console = _RelayConsole(run_web_app.EventRelay(upstream_port=fake.port))
        try:
            _, body = console.body()
            assert body == run_web_app.relay_status_block("offline", "unavailable")
        finally:
            console.close()
            fake.close()
    fake = _FakeS1Stream(hold=True)
    console = _RelayConsole(run_web_app.EventRelay(upstream_port=fake.port, read_timeout=0.3))
    try:
        _, body = console.body()
        assert body == online + run_web_app.relay_status_block("offline", "timeout")
    finally:
        console.close()
        fake.close()

    # C-1: a third relay gets 503 and Retry-After; the first two stay open.
    fake = _FakeS1Stream(keepalive, hold=True)
    relay = run_web_app.EventRelay(upstream_port=fake.port)
    console = _RelayConsole(relay)
    held = []
    try:
        for _ in range(2):
            conn, response = console.open()
            assert response.read(len(online + keepalive)) == online + keepalive
            held.append((conn, response))
        assert relay.active() == 2
        conn, third = console.open()
        third.read()
        conn.close()
        assert third.status == HTTPStatus.SERVICE_UNAVAILABLE
        assert third.getheader("Retry-After") == str(run_web_app.EVENT_RELAY_RETRY_AFTER_SECONDS)
        assert relay.active() == 2
        fake.release.set()
        for conn, response in held:
            assert response.read() == run_web_app.relay_status_block("offline", "ended")
            conn.close()
        assert relay.active() == 0
    finally:
        for conn, _ in held:
            conn.close()
        console.close()
        fake.close()

    # A client that is not loopback is refused before any relay is taken.
    relay = run_web_app.EventRelay(upstream_port=closed_port)
    saved = run_web_app.EVENT_RELAY
    run_web_app.EVENT_RELAY = relay
    try:
        handler = run_web_app.JarvisConsoleHandler.__new__(run_web_app.JarvisConsoleHandler)
        handler.client_address = ("10.0.0.5", 50000)
        handler.path = run_web_app.EVENT_RELAY_ENDPOINT
        sent: list[tuple[int, dict[str, Any]]] = []
        handler._send_json = lambda status, payload, extra_headers=None: sent.append((status, payload))
        handler.do_GET()
        assert sent == [(HTTPStatus.FORBIDDEN, {"ok": False, "error": "local_clients_only"})]
        assert relay.active() == 0
    finally:
        run_web_app.EVENT_RELAY = saved

    # Status events carry only fixed values.
    assert run_web_app.relay_status_block("offline", "<script>") == run_web_app.relay_status_block("offline", "unavailable")
    assert run_web_app.relay_status_block("weird") == run_web_app.relay_status_block("offline", "unavailable")

    # The Progress tab writes text only and sends no other request.
    web_root = Path(run_web_app.__file__).resolve().parent / "web"
    app_js = (web_root / "app.js").read_text(encoding="utf-8")
    start = app_js.index("// task-0250 (S2a)")
    end = app_js.index("registryLoadPromise = loadRegistryStatus();", start)
    progress_js = app_js[start:end]
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "fetch(", "XMLHttpRequest", "method:"):
        assert banned not in progress_js, banned
    assert 'new EventSource(PROGRESS_STREAM_URL)' in progress_js
    assert 'PROGRESS_STREAM_URL = "/api/events/stream"' in progress_js
    # S1 may leave repairs out (progress_payload), so it is shown only when it is a number.
    assert 'typeof entry.progress.repairs === "number"' in progress_js
    assert "(repairs ${entry.progress.repairs})`));" not in progress_js
    index_html = (web_root / "index.html").read_text(encoding="utf-8")
    assert 'data-tab="progress"' in index_html and 'id="tab-progress"' in index_html


def main() -> None:
    _test_event_relay()
    _test_task_report_view()
    _test_task_failure_guidance()
    _test_task_record_git_state()
    _test_tasks_reports_registry_copy()
    _test_recent_item_ordering()
    _test_reports_filter_before_cap()
    _test_task_view_attention_priority()
    _test_task_hold_resume()
    _test_task_close()
    _test_task_view_hidden_counts_and_first_screen()
    _test_task_view_name_rule_excluded_count()
    _test_actionable_task_view_vertical_slice()
    _test_director_renderer_fails_closed_on_malformed_nested_data()
    _test_read_only_git_preserves_porcelain_status()
    _test_project_control_snapshot()
    _test_project_control_reporting_state_invariants()
    _test_owner_decision_contract()
    _test_project_control_registry_primitives()
    _test_recent_milestone_evidence_contract()
    _test_master_plan_optional_selection_fields()
    _test_owner_decision_selected_visibility()
    _test_historical_evidence_uses_branch_ancestry()
    _test_overview_refresh_write_receipt_separation()
    _test_open_created_task_vertical_slice()
    run_web_app.run_self_test()
    _test_create_local_task_vertical_slice()

    status_code, status = run_web_app.handle_get_api("/api/status")
    assert status_code == HTTPStatus.OK
    assert status["ok"] is True
    assert status["console"] == "jarvis-console"
    assert status["mode"] == "local-only"
    assert status["registry_read_only"] is True
    assert len(status["skills"]) == 5
    assert {skill["skill_id"] for skill in status["skills"]}.issuperset(
        {"research_council", "daily_ai_radar", "hermes_manager"}
    )
    assert all({"docs", "tests", "examples", "action_guide", "when_to_use"}.issubset(skill) for skill in status["skills"])

    skill_code, skill_detail = run_web_app.handle_get_api("/api/skill", "skill_id=hermes_manager")
    assert skill_code == HTTPStatus.OK
    assert skill_detail["ok"] is True
    assert skill_detail["skill"]["skill_id"] == "hermes_manager"
    assert skill_detail["skill"]["docs"]
    assert skill_detail["skill"]["tests"]
    assert skill_detail["skill"]["action_guide"]
    assert skill_detail["skill"]["primary_next_action_label"] == "Open Hermes Manager"

    research_code, research_detail = run_web_app.handle_get_api("/api/skill", "skill_id=research_council")
    assert research_code == HTTPStatus.OK
    assert research_detail["skill"]["handoff_steps"][2] == "In the launcher, paste your idea, click Idea \uad6c\uccb4\ud654, then run the report."
    daily_code, daily_detail = run_web_app.handle_get_api("/api/skill", "skill_id=daily_ai_radar")
    assert daily_code == HTTPStatus.OK
    assert daily_detail["skill"]["handoff_steps"][2] == (
        "Read the generated radar report and review Executive Summary, Candidate Highlights, and Governance Notes."
    )
    assert "Radar recommendations are candidates, not implementation approval." in daily_detail["skill"]["safety_notes"]

    missing_skill_code, missing_skill = run_web_app.handle_get_api("/api/skill", "skill_id=missing")
    assert missing_skill_code == HTTPStatus.NOT_FOUND
    assert missing_skill["error"] == "unknown_skill"

    overview_code, overview = run_web_app.handle_get_api("/api/overview")
    assert overview_code == HTTPStatus.OK
    assert overview["ok"] is True
    assert overview["mode"] == "read-only"
    project_control = overview["project_control"]
    assert project_control["version"] == "project_control.v0.1F"
    assert project_control["mode"] == "read-only"
    assert project_control["source"] == "docs/master-plan.md"
    assert len(project_control["project_cards"]) == 1
    project_card = project_control["project_cards"][0]
    assert project_card["project_id"] == "jarvis-core"
    assert project_card["branch"] == overview["repo"]["branch"]
    assert project_card["live_head"] == overview["repo"]["head_short"]
    assert project_card["known_protected_untracked"] == ["jarvis.bat"]
    assert project_card["validation_commands"] == ["git status --short", "git diff --check"]
    owner_summary = project_card["owner_summary"]
    assert owner_summary["current_reason"]
    assert owner_summary["owner_outcome"]
    assert owner_summary["recent_completed"]
    assert owner_summary["approval_state"] in run_web_app.MASTER_PLAN_APPROVAL_STATES
    assert len(project_card["workstreams"]) == 6
    assert [item["workstream_id"] for item in project_card["workstreams"]] == [
        "hermes-manager",
        "memory-skills",
        "jarvis-console",
        "research-council",
        "daily-ai-radar",
        "task-discord-dashboard",
    ]
    assert all(item["read_only"] is True for item in project_card["workstreams"])
    director_report_payload = project_card["director_report"]
    assert director_report_payload["contract_type"] == DIRECTOR_CONTRACT_TYPE
    assert director_report_payload["version"] == DIRECTOR_VERSION
    assert director_report_payload["source_contract_type"] == MANAGER_CONTRACT_TYPE
    assert director_report_payload["derived_view"] is True
    assert director_report_payload["read_only"] is True
    assert director_report_payload["authority_boundary"] == DIRECTOR_AUTHORITY_BOUNDARY
    assert director_report_payload["completed_packages"]
    assert "evidence_summary" not in director_report_payload
    assert "source_conflicts" not in director_report_payload
    normalized_director_payload = dict(director_report_payload)
    normalized_director_payload.pop("read_only")
    assert normalize_director_report(normalized_director_payload)
    manager_report_payload = project_card["manager_report"]
    assert manager_report_payload["contract_type"] == MANAGER_CONTRACT_TYPE
    assert manager_report_payload["version"] == MANAGER_REPORTING_VERSION
    assert manager_report_payload["source_of_truth"] == "master_plan"
    assert manager_report_payload["derived_view"] is True
    assert manager_report_payload["read_only"] is True
    assert manager_report_payload["authority_boundary"] == "derived_reporting_only"
    assert manager_report_payload["completed_work_packages"]
    assert all(
        item["commit_hash"]
        for item in manager_report_payload["completed_work_packages"]
    )
    normalized_manager_payload = dict(manager_report_payload)
    normalized_manager_payload.pop("read_only")
    normalized_manager_payload.pop("authority_boundary")
    assert normalize_manager_report(normalized_manager_payload)
    assert director_report_payload["status"] == manager_report_payload["status"]
    assert (
        director_report_payload["owner_action"]
        == manager_report_payload["owner_action"]
    )
    assert (
        director_report_payload["owner_decision"]
        == manager_report_payload["owner_decision"]
    )
    current_snapshot = run_web_app.read_master_plan_snapshot()
    reporting_evidence = project_card["recent_milestone_evidence"]
    available_hashes = {
        overview["repo"]["head"],
        *[commit["hash"] for commit in reporting_evidence["commits"]],
    }
    # task-0126: historical evidence is verified by branch ancestry, so the
    # expectation no longer depends on which commits happen to be recent.
    expected_missing_references = []
    verified_head = current_snapshot["verified_implementation_head"]
    if not run_web_app.commit_is_branch_ancestor(verified_head):
        expected_missing_references.append(
            "Verified implementation HEAD is absent from live Git evidence"
        )
    expected_missing_references.extend(
        (
            f"Checkpoint package {package['work_package_id']} commit is absent "
            "from Git evidence"
        )
        for package in current_snapshot["manager_reporting_work_packages"]
        if not run_web_app.commit_is_branch_ancestor(package["commit_hash"])
    )
    if expected_missing_references:
        assert manager_report_payload["source_conflicts"]
        assert manager_report_payload["status"] == "blocked"
        assert manager_report_payload["owner_action"] == "decision_required"
        assert manager_report_payload["owner_decision"]
        assert project_card["status"] == "attention"
        assert all(
            conflict in manager_report_payload["source_conflicts"]
            for conflict in expected_missing_references
        )
        assert all(
            conflict in project_card["attention_reasons"]
            for conflict in manager_report_payload["source_conflicts"]
        )
    elif current_snapshot["approval_state"] == "none":
        assert manager_report_payload["source_conflicts"] == []
        assert manager_report_payload["owner_action"] == "none"
        assert manager_report_payload["owner_decision"] == ""
        assert project_card["status"] == "observed"
        assert project_card["attention_reasons"] == []
    owner_decision_payload = project_card["owner_decision"]
    assert owner_decision_payload["contract_type"] == CONTRACT_TYPE
    assert owner_decision_payload["version"] == OWNER_DECISION_VERSION
    assert owner_decision_payload["project_id"] == PROJECT_ID
    # task-0127: the plan may or may not record a selection, so this pins the
    # payload against the plan rather than against one frozen status. A status
    # that carries a selection must show both values; every other status must
    # show neither.
    assert owner_decision_payload["status"] == run_web_app.read_master_plan_snapshot()["owner_decision_status"]
    assert owner_decision_payload["selected_workstream_id"] == (
        run_web_app.read_master_plan_snapshot()["owner_decision_selected_workstream_id"]
    )
    assert owner_decision_payload["desired_outcome"] == (
        run_web_app.read_master_plan_snapshot()["owner_decision_desired_outcome"]
    )
    if owner_decision_payload["status"] in STATUSES_WITH_SELECTION:
        assert owner_decision_payload["selected_workstream_id"] in {
            candidate["workstream_id"]
            for candidate in owner_decision_payload["candidates"]
        }
        assert owner_decision_payload["desired_outcome"]
    else:
        assert owner_decision_payload["selected_workstream_id"] is None
        assert owner_decision_payload["desired_outcome"] is None
    assert owner_decision_payload["authority_boundary"] == AUTHORITY_BOUNDARY
    assert owner_decision_payload["recommended_workstream_id"] == run_web_app.read_master_plan_snapshot()[
        "owner_decision_recommended_workstream_id"
    ]
    assert owner_decision_payload["response_template"] == RESPONSE_TEMPLATE
    assert owner_decision_payload["read_only"] is True
    assert len(owner_decision_payload["candidates"]) == 6
    assert normalize_owner_decision(owner_decision_payload) == build_owner_decision_from_snapshot(
        run_web_app.read_master_plan_snapshot()
    )
    recent_evidence = project_card["recent_milestone_evidence"]
    assert recent_evidence["contract_type"] == RECENT_MILESTONE_CONTRACT_TYPE
    assert recent_evidence["version"] == RECENT_MILESTONE_VERSION
    assert recent_evidence["observed_head"] == overview["repo"]["head"]
    assert recent_evidence["head_matches_latest_commit"] is True
    assert 1 <= len(recent_evidence["commits"]) <= 5
    assert recent_evidence["commits"][0]["is_head"] is True
    assert all(commit["read_only"] is True for commit in recent_evidence["commits"])
    assert all(not commit["protected_path_present"] for commit in recent_evidence["commits"])
    assert project_card["locked_capabilities"] == project_card["forbidden_actions"]
    assert any("commit" in item.lower() for item in project_card["forbidden_actions"])
    assert overview["repo"]["head_short"]
    assert "jarvis.bat" in overview["repo"]["protected_path_note"]
    assert len(overview["tasks"]) <= run_web_app.OVERVIEW_MAX_TOTAL_ITEMS
    assert len(overview["reports"]) <= run_web_app.OVERVIEW_MAX_TOTAL_ITEMS
    assert len(overview["checkpoints"]) <= run_web_app.OVERVIEW_MAX_TOTAL_ITEMS
    assert len(overview["docs_examples"]) <= run_web_app.OVERVIEW_MAX_TOTAL_ITEMS
    assert [group["group_id"] for group in overview["recent_groups"]] == [
        "tasks",
        "reports",
        "checkpoints",
        "docs_examples",
    ]
    assert [group["title"] for group in overview["recent_groups"]] == [
        "Recent Tasks",
        "Recent Reports",
        "Recent Checkpoints",
        "Recent Docs / Examples",
    ]
    assert all(group["read_only"] is True for group in overview["recent_groups"])
    assert overview["discovery"]["max_items_per_directory"] == run_web_app.OVERVIEW_MAX_ITEMS_PER_DIRECTORY
    assert overview["discovery"]["allowed_extensions"] == sorted(run_web_app.OVERVIEW_ALLOWED_EXTENSIONS)
    assert ".git" in overview["discovery"]["excluded"]
    assert "__pycache__" in overview["discovery"]["excluded"]
    assert any(skill["skill_id"] == "daily_ai_radar" for skill in overview["skills"])
    overview_items = [
        item
        for section in ("tasks", "reports", "checkpoints", "docs_examples")
        for item in overview[section]
    ]
    overview_items.extend(item for group in overview["recent_groups"] for item in group["items"])
    overview_items.extend(item for skill in overview["skills"] for item in skill["recent_items"])
    assert overview_items
    for item in overview_items:
        run_web_app.assert_overview_item_safety(item)
    assert any(item["source_area"] == "jarvis_console" for item in overview["checkpoints"] + overview["docs_examples"])
    assert any(item["item_type"] == "checkpoint" for item in overview["checkpoints"])
    assert all(item["item_type"] == "task" for item in overview["tasks"])
    assert all(item["item_type"] == "report" for item in overview["reports"])
    assert run_web_app.is_overview_candidate_path(run_web_app.REPO_ROOT / "docs" / "sample.md") is True
    assert run_web_app.is_overview_candidate_path(run_web_app.REPO_ROOT / "docs" / "sample.py") is False
    assert run_web_app.is_overview_candidate_path(run_web_app.REPO_ROOT / ".git" / "config.txt") is False
    assert run_web_app.is_overview_candidate_path(run_web_app.REPO_ROOT / "docs" / "__pycache__" / "sample.md") is False
    assert run_web_app.is_overview_candidate_path(run_web_app.REPO_ROOT / "docs" / ".hidden.md") is False
    assert run_web_app.is_overview_candidate_path(run_web_app.REPO_ROOT / "docs" / "secret-plan.md") is False
    assert run_web_app.is_overview_candidate_path(
        run_web_app.REPO_ROOT / "docs" / "sample.md",
        run_web_app.REPO_ROOT / "reports",
    ) is False
    # task-0099: this filter runs inside discover_recent_items before anything
    # looks at TASK_FILE_PATTERN, so it covers memory/tasks too. Recent Tasks
    # renders a title and summary read from the file itself and that list is
    # not pattern-filtered, so a stray token.txt dropped there would otherwise
    # have its content shown. A Task record whose slug happens to carry one of
    # the words is excluded by the same rule; that over-exclusion is the
    # accepted cost, and /api/overview discloses it as "secrets-like file
    # names". The third case keeps the first two honest - the exclusion is
    # driven by the name, not by the directory.
    tasks_root = run_web_app.REPO_ROOT / "memory" / "tasks"
    assert run_web_app.is_overview_candidate_path(
        tasks_root / "task-0043-no-secrets-enforcement.md", tasks_root
    ) is False
    assert run_web_app.is_overview_candidate_path(
        tasks_root / "token.txt", tasks_root
    ) is False
    assert run_web_app.is_overview_candidate_path(
        tasks_root / "task-0500-ordinary-record.md", tasks_root
    ) is True
    history_code, history = run_web_app.handle_get_api("/api/history")
    assert history_code == HTTPStatus.OK
    assert history["ok"] is True
    assert history["mode"] == "read-only"
    assert history["repo"]["head_short"]
    assert "root" not in history["repo"]
    assert "jarvis.bat" in history["repo"]["protected_path_note"]
    assert history["recent_commits"]
    assert len(history["recent_commits"]) <= run_web_app.HISTORY_MAX_COMMITS
    for commit in history["recent_commits"]:
        run_web_app.assert_history_commit_safety(commit)
    history_items = history["checkpoint_docs"] + history["related_items"]
    assert history_items
    for item in history_items:
        run_web_app.assert_overview_item_safety(item)
        assert run_web_app.is_history_candidate_name(Path(item["path"]))
    assert any(item["path"] == "docs/jarvis-console-v0.1-checkpoint.md" for item in history["checkpoint_docs"])
    assert [item["path"] for item in history["discovery"]["safe_directories"]] == [
        "docs",
        "apps/jarvis-console",
        "apps/hermes-manager-pilot/examples",
        "apps/daily-ai-radar/examples",
    ]
    assert ".git" in history["discovery"]["excluded"]
    assert "__pycache__" in history["discovery"]["excluded"]
    assert "This view is read-only." in history["notes"]
    assert "It does not create commits or checkpoints." in history["notes"]

    assert run_web_app.parse_json_body(b"{not json")[0] == HTTPStatus.BAD_REQUEST

    assert not run_web_app.REPO_ROOT.joinpath(".jarvis-local").exists()
    assert not run_web_app.APP_ROOT.joinpath("state").exists()
    assert not run_web_app.APP_ROOT.joinpath("examples", "memory-skills-sample.json").exists()
    assert not run_web_app.REPO_ROOT.joinpath("memory", "skills").exists()
    for args in (
        ("add", "."),
        ("commit", "-m", "test"),
        ("push",),
        ("reset", "--hard"),
        ("tag", "v0.1"),
        ("merge", "main"),
        ("rebase", "main"),
    ):
        try:
            run_web_app.validate_read_only_git_args(args)
        except run_web_app.RegistryError:
            pass
        else:
            raise AssertionError(f"unsafe git args were not rejected: {args}")

    suggestion_code, suggestion = run_web_app.handle_post_api(
        "/api/suggest-skill",
        {"message": "I need Codex to review a repo README before commit."},
    )
    assert suggestion_code == HTTPStatus.OK
    assert suggestion["ok"] is True
    assert suggestion["recommended_skill"] == "hermes_manager"
    assert "git_bash" in suggestion["commands"]
    assert "powershell" in suggestion["commands"]

    assert run_web_app.suggest_skill("\uc81c\uc870\uc7a5\ube44 \uc2dc\ubbac\ub808\uc774\uc158 \uc544\uc774\ub514\uc5b4 \uac80\uc99d\ud574\uc918")["recommended_skill"] == "research_council"
    assert run_web_app.suggest_skill("\ucc3d\uc5c5 \uc544\uc774\ub514\uc5b4 \uc0ac\uc5c5\uc131 \uac80\ud1a0\ud574\uc918")["recommended_skill"] == "research_council"
    assert run_web_app.suggest_skill("\uac04\ubcd1 \uc571 \uc544\uc774\ub514\uc5b4 MVP \uac80\uc99d\ud574\uc918")["recommended_skill"] == "research_council"
    assert run_web_app.suggest_skill("Codex \ucee4\ubc0b \ub9ac\ubdf0 \ub3c4\uc640\uc918")["recommended_skill"] == "hermes_manager"
    assert run_web_app.suggest_skill("MCP Agent Skills \uc0c8 \uae30\uc220 \ucc3e\uc544\ubd10")["recommended_skill"] == "daily_ai_radar"
    assert run_web_app.suggest_skill("\ubc18\ubcf5 \uc791\uc5c5 skill\ub85c \uae30\uc5b5\ud574\uc918")["recommended_skill"] == "tasks_reports"
    assert run_web_app.suggest_skill("\uc624\ub298 \ubb50\ud558\uc9c0")["recommended_skill"] == "unknown"
    assert run_web_app.suggest_skill("\uc2dc\ubbac\ub808\uc774\uc158 \uac8c\uc784 \ucd94\ucc9c\ud574\uc918")["recommended_skill"] == "unknown"

    # task-0093 regression: substring keyword hits used to beat exact hits.
    for routing_message, expected_skill in (
        ("git", "hermes_manager"),
        ("pr", "hermes_manager"),
        ("repo", "hermes_manager"),
        ("review", "hermes_manager"),
        ("리뷰", "hermes_manager"),
        ("repository", "hermes_manager"),
        ("report", "tasks_reports"),
        ("approval", "tasks_reports"),
        ("preview", "unknown"),
        ("prepare", "unknown"),
        ("process", "unknown"),
        ("progress", "unknown"),
        ("priority", "unknown"),
        ("print", "unknown"),
        ("ideal", "unknown"),
        ("multitask", "unknown"),
        ("reproduce", "unknown"),
    ):
        assert run_web_app.suggest_skill(
            routing_message
        )["recommended_skill"] == expected_skill

    for voice_message, expected_voice_skill in (
        ("review", "unknown"),
        ("리뷰", "unknown"),
        ("git", "hermes_manager"),
        ("pr", "hermes_manager"),
        ("repo", "hermes_manager"),
        ("Codex 커밋 리뷰", "hermes_manager"),
    ):
        assert run_web_app.voice_suggest_skill(
            voice_message
        )["recommended_skill"] == expected_voice_skill

    assert run_web_app.clean_voice_transcript("코덱스 케어노트 헤르메스") == "Codex CareNote Hermes"
    assert run_web_app.clean_voice_transcript("엠씨피 에이전트 스킬 데일리 레이더") == "MCP Agent Skills Daily AI Radar"
    assert run_web_app.clean_voice_transcript("고깃집 리뷰 정리해줘") == "고깃집 리뷰 정리해줘"
    assert run_web_app.clean_voice_transcript("영화 리뷰 정리해줘") == "영화 리뷰 정리해줘"
    assert run_web_app.clean_voice_transcript("영화 리뷰 수정해줘") == "영화 리뷰 수정해줘"
    assert run_web_app.clean_voice_transcript("프리뷰 화면 확인") == "프리뷰 화면 확인"
    voice_empty_code, voice_empty = run_web_app.handle_post_api("/api/voice-inbox/prepare", {"transcript": ""})
    assert voice_empty_code == HTTPStatus.BAD_REQUEST
    assert voice_empty["error"] == "empty_transcript"
    voice_missing_code, voice_missing = run_web_app.handle_post_api("/api/voice-inbox/prepare", {})
    assert voice_missing_code == HTTPStatus.BAD_REQUEST
    assert voice_missing["error"] == "missing_transcript"
    voice_type_code, voice_type = run_web_app.handle_post_api("/api/voice-inbox/prepare", {"transcript": 123})
    assert voice_type_code == HTTPStatus.BAD_REQUEST
    assert voice_type["error"] == "transcript_must_be_string"
    voice_long_code, voice_long = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "a" * (run_web_app.VOICE_INBOX_MAX_TRANSCRIPT_CHARS + 1)},
    )
    assert voice_long_code == HTTPStatus.BAD_REQUEST
    assert voice_long["error"] == "transcript_too_long"
    voice_research_code, voice_research = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "Jarvis, CareNote 복약 기록 UX 리스크를 Research Council로 검증해줘"},
    )
    assert voice_research_code == HTTPStatus.OK
    assert voice_research["task_candidate"]["suggested_skill"] == "research_council"
    assert voice_research["task_candidate"]["confidence"] == "high"
    assert voice_research["task_candidate"]["needs_confirmation"] is True
    assert "CareNote" in voice_research["cleaned_transcript"]
    assert "Research Council" in voice_research["cleaned_transcript"]
    voice_hermes_code, voice_hermes = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "코덱스한테 README 수정하고 커밋 리뷰 프롬프트 만들어줘"},
    )
    assert voice_hermes_code == HTTPStatus.OK
    assert voice_hermes["task_candidate"]["suggested_skill"] == "hermes_manager"
    assert "Codex" in voice_hermes["cleaned_transcript"]
    assert "commit" in voice_hermes["cleaned_transcript"]
    assert "review" in voice_hermes["cleaned_transcript"]
    voice_radar_code, voice_radar = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "MCP Agent Skills 새 기술 Daily Radar로 확인해줘"},
    )
    assert voice_radar_code == HTTPStatus.OK
    assert voice_radar["task_candidate"]["suggested_skill"] == "daily_ai_radar"
    voice_memory_code, voice_memory = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "이 반복 작업 skill 후보로 기억해줘"},
    )
    assert voice_memory_code == HTTPStatus.OK
    assert voice_memory["task_candidate"]["suggested_skill"] == "tasks_reports"
    assert voice_memory["task_candidate"]["needs_confirmation"] is True
    assert "saved" not in voice_memory
    voice_unknown_code, voice_unknown = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "오늘 뭐하지"},
    )
    assert voice_unknown_code == HTTPStatus.OK
    assert voice_unknown["task_candidate"]["suggested_skill"] == "unknown"
    assert voice_unknown["task_candidate"]["confidence"] == "low"
    voice_restaurant_code, voice_restaurant = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "고깃집 리뷰 정리해줘"},
    )
    assert voice_restaurant_code == HTTPStatus.OK
    assert voice_restaurant["task_candidate"]["suggested_skill"] == "unknown"
    assert voice_restaurant["cleaned_transcript"] == "고깃집 리뷰 정리해줘"
    assert "고git" not in voice_restaurant["cleaned_transcript"]
    voice_movie_code, voice_movie = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "영화 리뷰 정리해줘"},
    )
    assert voice_movie_code == HTTPStatus.OK
    assert voice_movie["task_candidate"]["suggested_skill"] == "unknown"
    assert voice_movie["cleaned_transcript"] == "영화 리뷰 정리해줘"
    voice_movie_edit_code, voice_movie_edit = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "영화 리뷰 수정해줘"},
    )
    assert voice_movie_edit_code == HTTPStatus.OK
    assert voice_movie_edit["task_candidate"]["suggested_skill"] == "unknown"
    assert voice_movie_edit["cleaned_transcript"] == "영화 리뷰 수정해줘"
    voice_preview_code, voice_preview = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "프리뷰 화면 확인"},
    )
    assert voice_preview_code == HTTPStatus.OK
    assert voice_preview["task_candidate"]["suggested_skill"] == "unknown"
    assert voice_preview["cleaned_transcript"] == "프리뷰 화면 확인"
    voice_report_review_code, voice_report_review = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "report review draft"},
    )
    assert voice_report_review_code == HTTPStatus.OK
    assert voice_report_review["task_candidate"]["suggested_skill"] == "unknown"
    voice_daily_routine_code, voice_daily_routine = run_web_app.handle_post_api(
        "/api/voice-inbox/prepare",
        {"transcript": "데일리 루틴 정리"},
    )
    assert voice_daily_routine_code == HTTPStatus.OK
    assert voice_daily_routine["task_candidate"]["suggested_skill"] == "unknown"
    assert "This is a task candidate, not an execution." in voice_research["safety_notes"]

    print("Jarvis Console smoke tests passed")


if __name__ == "__main__":
    main()
