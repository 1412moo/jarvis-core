# Jarvis Console

**[2026-08-27 방향 전환, task-0038 승인]** Jarvis Console의 장기 목표는 더 이상
"Jarvis-Core의 메인 UI"가 아니다. task-0038(Buzz/AI-agent 협업 플랫폼 생태계
조사) 결과, 채널/DM/스레드/에이전트 프레즌스 같은 협업 표면은 Buzz 같은 외부
프로젝트에서 빌려오는 것이 낫다고 판단되어 Owner가 방향 전환을 승인했다.
Console의 새 장기 목표는 **Jarvis 전용 승인 화면**(승인 대기 항목 확인·승인/거절)
으로 축소하는 것이다. 이 문서의 아래 설명은 v0.1 당시 목표를 기록으로 남긴
것이며, 실제 축소 작업은 별도 task로 진행한다. 근거: `reports/task-0038-ai-agent-collaboration-platform-buzz-research.md`,
`memory/tasks/task-0038-ai-agent-collaboration-platform-buzz-research.md`.

---

Jarvis Console v0.1 is a local-only browser shell for the long-term Jarvis-Core
main UI. It is meant to feel closer to a ChatGPT/Codex-style command surface
than a collection of separate files, CLI commands, and JSON fixtures.

v0.1 is intentionally small. It shows the future console shape, skill tabs,
deterministic skill suggestions, usage-card skill details, a fresh read-only
Codex work review, a master-plan-driven read-only Project Control card, and
safety boundaries. It does not run the other Jarvis apps automatically.

Skill cards, usage guides, and command suggestions are loaded from the read-only
`skills.json` registry. The registry is display and routing metadata only; it
does not grant execution permission. Copy command buttons copy text to the
clipboard only.

## Run

Start the local browser shell:

```bash
python -B apps/jarvis-console/run_web_app.py
```

PowerShell:

```powershell
python -B apps\jarvis-console\run_web_app.py
```

Run without opening a browser automatically:

```bash
python -B apps/jarvis-console/run_web_app.py --no-browser
```

Choose a local port:

```powershell
python -B apps\jarvis-console\run_web_app.py --port 8791
```

Default URL:

```text
http://127.0.0.1:8790/
```

Run the self-test:

```powershell
python -B apps\jarvis-console\run_web_app.py --self-test
```

Run the smoke test:

```powershell
python -B apps\jarvis-console\run_smoke_tests.py
```

## v0.1 Scope

Included:

- Local HTTP server bound to `127.0.0.1`.
- Browser UI with sidebar tabs.
- Chat / Command input.
- Voice Inbox rough-thought capture with the explicit **Create Local Task**
  Preview → Confirm → Receipt flow.
- One create-only local `TODO` Task under fixed `memory/tasks`; no raw transcript,
  arbitrary path, execution, or automatic save.
- Explicit Preview + Confirm for `TODO → DOING` Start and `DOING → DONE`
  Complete, changing only `status` and `updated_at`.
- Explicit Preview + Confirm for **Hold** (`TODO` or `NEEDS_APPROVAL` →
  `ON_HOLD`) and **Resume** (`ON_HOLD` → the status recorded in `hold_from`),
  changing only `status`, `updated_at` and `hold_from`.
- Explicit Preview + Confirm for **Close** (a manual `DOING` Task, any
  `FAILED` Task or any `ON_HOLD` Task → `CLOSED`, task-0180·task-0206·task-0218),
  changing only `status`, `updated_at` and `closed_reason` (and removing
  `hold_from` from an `ON_HOLD` Task).
- Explicit **Record Completion Evidence** Preview + Confirm for a valid `DOING`
  Task without evidence, appending one `completion_evidence` value and changing
  only `updated_at`.
- Deterministic keyword-based skill suggestion.
- Skill cards loaded from `skills.json`.
- Skill detail usage cards for what it does, when to use it, next action,
  commands, docs, safety notes, and non-goals.
- Copy command buttons that never execute commands.
- A `Project Control` tab that combines bounded master-plan fields with fixed
  read-only Git metadata for one trusted Jarvis-Core owner card. It is the first
  active tab and loads on first entry (task-0162).
- A read-only `task_view_counts` field in `GET /api/overview` and one line in
  the Actionable Task View: how many Tasks the 10-item view leaves out, by
  status. Those Tasks cannot be started or completed until they are displayed;
  the selection, its order and the cap are unchanged.
- A read-only `name_rule_excluded` number in `task_view_counts` and, when it is
  above zero, one more line in the Actionable Task View (task-0214): how many
  task records discovery skips because the file name contains a word such as
  secret or token. Those records are not in the other counts and cannot be
  changed here. No file name or content is shown, and the name rule itself is
  unchanged.
- A single-repo `project_control.v0.1E` payload inside the existing
  `GET /api/overview` response; no new action route or persistence.
- Read-only skill registry validation.
- Local-only safety banner.
- Status, skill detail, and suggestion API endpoints.
- Self-test and smoke test.

## Non-Goals

Out of scope for v0.1:

- No Codex automatic invocation.
- No ChatGPT automatic invocation.
- No Hermes automatic invocation.
- No Research Council automatic execution.
- No Daily AI Radar automatic execution.
- No git add, commit, or push.
- No repository auto-modification.
- No external network, API, or LLM calls.
- No scheduler.
- No database.
- No Discord command.
- No MCP or A2A integration.
- No auth or user accounts.

## Create Local Task

Create Local Task is one bounded write capability in this Console milestone.
The user first prepares a Voice Inbox candidate
Idea, edits the resulting Draft, and requests **Final Preview**, then reviews
the Create Local Task Preview.
The server recomputes and holds the canonical normalized Title and Summary in
process memory, shows every persisted field with status `TODO` and a provisional
local destination, and issues a short-lived one-use token. Nothing is created
until the user selects **Confirm Create Local Task**.

Confirm accepts only the token and exact confirmation literal. It does not
accept a client path, repo, title, summary, or status. The writer uses the fixed
trusted `REPO_ROOT/memory/tasks` directory, preserves a Unicode title, uses an
ASCII `task` fallback slug when needed, creates without overwrite, and returns a
receipt with Task ID, Title, status, storage location, `created_at`, and the next
recommended action. Reusing a successfully confirmed token returns the same
receipt and never creates a second Task.

Create Local Task does not:

- auto-save on Voice Inbox preparation or Preview;
- save the raw transcript;
- accept a client-authored decision, next step, path, ID, status,
  repo, source, timestamp, completion evidence, or execution metadata;
- edit a Task after Confirm or restore superseded/invalidated Create authority;
- approve, start, run, retry, or change Task status;
- write Memory / Skills candidates;
- run git commands, commit, push, or call an external service.

## Start / Complete Task

Start and Complete are separate, explicitly confirmed status transitions for
valid direct-child Tasks selected by Actionable Task View. Start permits only
`TODO → DOING`; Complete permits only `DOING → DONE`. Preview reads one
authoritative snapshot and issues a short-lived process-local token. Confirm
rechecks the path, grammar, status, and snapshot digest under a feature-local
lock, then atomically changes only `status` and `updated_at`.

These transitions do not execute Task work. Complete does not infer or validate
verification evidence.

Complete Preview shows the `completion_evidence` value recorded in the same
digest-bound snapshot, or `Not recorded` when none is recorded (payload `null`).
Showing it is not an evaluation: Jarvis does not judge whether the evidence
exists or is valid, a recorded value does not approve Complete, and a missing
value does not block it. The Owner reads the value and decides. Start Preview
does not carry the field.

## Hold / Resume Task

Hold and Resume (task-0173) use the same Preview + Confirm flow, token, digest
check and Actionable Task View selection as Start / Complete.

- **Hold** (`HOLD TASK`) accepts only a `TODO` or `NEEDS_APPROVAL` Task. It sets
  `status` to `ON_HOLD`, updates `updated_at` and records the status it left as
  `hold_from`, in one atomic replace. A `DOING` Task cannot be held: a run may
  still be working on it and the console cannot tell, so Preview and the writer
  both refuse it.
- **Resume** (`RESUME TASK`) accepts only an `ON_HOLD` Task. It returns the Task
  to exactly the status in `hold_from` and removes that line. The request cannot
  choose the target. An `ON_HOLD` Task without a valid `hold_from` is shown under
  metadata review and cannot be resumed.
- The hold reason is written in the summary before Hold
  (`docs/task-model.md` section 9). Hold Preview shows the summary and asks the
  Owner to cancel if the reason is missing; Jarvis does not check it.

**D1 (amended, task-0173)**: Jarvis Console is not an approval screen. It has no
approve or reject action and no approval queue. Its only transitions that touch
`NEEDS_APPROVAL` are Hold (`NEEDS_APPROVAL → ON_HOLD`) and the Resume that returns
a Task whose `hold_from` is `NEEDS_APPROVAL` to that status. Neither approves,
rejects, executes or changes the summary, so a Task that waited for approval
still reaches execution only through Discord `/approve` (a Worker result waiting
for final approval, or on the Owner-review record of task-0233: `/go <task-id> accept`
or `reject`, task-0220/task-0236). Hold and Resume are
general transitions (G in `docs/task-0044-audit-hash-chain-design.md` section 3.1),
not approval transitions, and write no audit entry.

## Close Task

Close (task-0180) uses the same Preview + Confirm flow, token, digest check and
Actionable Task View selection as Start / Complete. It is how the Owner ends a
manual Task, a FAILED Task that will not be retried, or an ON_HOLD Task that
will not be resumed, without the completion conditions (`docs/task-model.md` sections 2, 5-1 and 13).

- **Close** (`CLOSE TASK`) accepts a `DOING` Task whose `source_command` is
  not `/task` (a record without the field counts as manual). A `DOING`
  Worker-path Task is refused by Preview and by the writer; `/go <task-id>
  recover` closes those out. It also accepts any `FAILED` Task, Worker path
  included (task-0206). Closing one leaves any kept Worker attempt worktrees
  in place, and Preview warns that `/go` retry, resume and accept no longer
  take it. It also accepts any `ON_HOLD` Task (task-0218); Confirm removes its
  `hold_from` line in the same replace, and Preview warns that Resume can no
  longer return it. The Preview request carries the Owner's `closed_reason`, normalized by the
  completion evidence rules; no other action accepts that field.
- Confirm sets `status` to `CLOSED`, updates `updated_at` and writes
  `closed_reason` right after the status line, in one atomic replace. The
  receipt repeats the reason. Jarvis does not judge the reason.
- `CLOSED` is final: nothing leaves it, and Discord `/go`, `/go <id> accept` and
  `/go <id> recover` never take it, so a closed Task cannot run again. Preview
  says it cannot be reopened. A `CLOSED` Task is listed under Closed, after
  Completed. Close writes no audit entry, like Hold and Resume.

## Record Completion Evidence

Record Completion Evidence is a separate append-once flow for a valid
direct-child `DOING` Task selected by Actionable Task View. Preview accepts only
`task_id` and `completion_evidence`. The value must be a safe one-line string;
it is normalized to NFC, trimmed, has remaining whitespace collapsed to ASCII
spaces, and is limited to 1–500 Unicode code points. An empty or
whitespace-only input is not sent: the browser shows local guidance, clears any
held Evidence Preview, and records nothing. The server remains the validator for
every value it receives.

Confirm accepts only the server-held token and exact `RECORD EVIDENCE` literal.
Under a feature-local lock it rechecks path, Task grammar, `DOING` status,
evidence absence, and snapshot digest. The atomic writer repeats the digest
check immediately before replace, inserts exactly one
``- completion_evidence: `VALUE` `` line after `summary`, and changes only
`updated_at`. A successful token replay returns the same receipt without another
write. Tokens and compare-and-swap protection are process-local.

This flow does not validate evidence, overwrite or delete evidence, change
status, invoke AI or external services, execute Task work, or automatically run
Complete. Complete remains a separate Preview + Confirm action.

## Progress (read-only, task-0250)

The Progress tab shows Worker progress from the Discord bot's S1 event stream
(`127.0.0.1:8792`). The browser cannot reach that stream directly because S1
accepts only its own Origin, so the Console server relays it at
`GET /api/events/stream`: it connects on loopback without an Origin header and
copies the `job.accepted`, `job.progress` and `job.finished` blocks and the
`: keep-alive` lines byte for byte. It drops any other block, never parses or
stores event data, and passes `Last-Event-ID` only as a decimal integer of 1 to
18 digits. A line over 4,096 bytes closes the relay instead of being cut. Because
that event's id never reaches the browser, the next reconnect asks S1 for the same
event again and the relay closes again until the event leaves the S1 buffer; S1
event lines carry only allow-listed fields and stay a few hundred bytes, so this
is not expected in practice. At most two relays run at
once; a third gets `503` with `Retry-After`. When the bot is off or the stream
ends, the relay sends a `relay.status` event with a fixed reason and the browser's
`EventSource` reconnects on its own; a refused relay waits for Reconnect. Other
methods than `GET` are refused. The tab only reads: it cannot start, approve, or
change a Task, and it calls no AI.

## Available Skills

Skill metadata is defined in `skills.json`. The console reads that file at
runtime and renders cards, commands, and deterministic route keywords from it.
Skill Detail uses action guide metadata to show a short human workflow. Those
steps are instructions for the user, not actions that Jarvis Console runs.

### Hermes Manager

Purpose: manage Codex/ChatGPT workflow prompts, reviews, commit prompts, and
checkpoints.

Manual command:

```bash
python -B apps/hermes-manager-pilot/run_web_app.py
```

PowerShell:

```powershell
python -B apps\hermes-manager-pilot\run_web_app.py
```

Local URL when run separately:

```text
http://127.0.0.1:8787/
```

Jarvis Console does not start Hermes Manager automatically.

### Tasks / Reports

Registry id `tasks_reports`, status `available`. The browser tab is labelled
**Project Control**; both names refer to this one surface, rendered from a single
`GET /api/overview` response.

Purpose: show task status, reports, checkpoints, and items needing attention.

This is the console's Task lifecycle surface. Discovery and detail are read-only.
Start / Complete, Hold / Resume, Close and Record Completion Evidence each need
Preview and an explicit Confirm, and change only `status`, `updated_at`,
`hold_from`, `closed_reason`, and one `completion_evidence` value.

A Task with status `NEEDS_APPROVAL` is listed under Needs attention so the owner
can see it. Jarvis Console shows that state; it does not approve, run, or
complete Task work, and it has no approval queue. The decision is made outside
the console. The console may only Hold it (D1 as amended by task-0173). An
`ON_HOLD` Task is listed under On hold, after Ready and before Completed. A
`CLOSED` Task is listed under Closed, after Completed (task-0180).

A Worker run that waits for the Owner's final approval (task-0220) is a `NEEDS_APPROVAL` Task whose Next action names `/go <task-id> accept`, `reject`, `revise <instruction>` and `recheck`; all are sent in Discord.

A Worker run that stopped on Reviewer items QA cannot verify waits in `NEEDS_APPROVAL` too (task-0233), with `executed: true`, `success: false` and the exact `qa:qa_unverified_owner_review candidate=<40hex> baseline=<40hex> attempt=<N>` record as its execution summary. Its card (task-0236) keeps **Execution result** `failed`, adds a **Waiting for** row that names the Owner-review wait, and its Next action (in Korean) names only `/go <task-id> accept` and `/go <task-id> reject` (after a reject, `/go <task-id>` or `resume`); `/approve`, `revise` and `recheck` are not used for this wait. Hold Preview names the same two commands instead of `/approve`.

A Task run by the Worker pipeline also shows its recorded result read-only:
**Execution result** (`success`, `failed` or `not_executed`, derived from
`executed` and `success` as `docs/task-model.md` section 10 describes) and
**Execution summary** (`execution_summary`, or `Not recorded`). A Task without
execution metadata shows neither row. Jarvis Console only reads these values;
it does not run, retry or change the execution.

A `FAILED` Task also shows **실패 의미** and **가능한 조치** rows (task-0207,
kept in Korean by the Owner's choice). The console reads the reason code from
the recorded `<stage>:<reason>` execution summary (an Owner-review stop keeps
its `candidate=… baseline=… attempt=…` tail) and, for a reason it knows,
explains it and lists the existing ways out that fit: `/go <task-id>` (a new
attempt), `/go <task-id> resume` (not for a read-only request) and, only for
`qa_unverified_owner_review` recorded in the exact
`candidate=<40hex> baseline=<40hex> attempt=<N>` form, `/go <task-id> accept`
(the bot still checks the rest of the record itself). A manual Task gets a note
that `/go` takes only a Task `/work` made instead. Every `FAILED` Task ends with
Console Close. An unknown, malformed or missing reason shows a note to read the
Task record. These rows are text only: they add no button and run nothing, and
the Task's status, next action and record stay as they are.

A Task card whose record git does not hold as committed also shows a **Git
상태** row after Path (task-0208, Korean by the Owner's choice): 미추적 (`??`,
not in git at all), 커밋 안 된 수정 (a working-tree change, staged or not), or
stage됨 (a change only in the index). The console takes this from the
`git status --short --untracked-files=all` output the overview already reads
with its allowlisted read-only Git command, so no Git command is added. Only
`memory/tasks/` paths are matched; a rename shows on the new path, and a quoted
path is skipped. A committed record shows no row. Groups, order, counts and
next action are unchanged, and nothing is staged or committed.

A read-only report Task (task-0201: a successful run whose execution summary
is `read-only report of <N> chars, no files changed`) also shows a
**Read-only report** row (task-0205). Its full answer lives only in the
Worker's report folder outside the repository. The console reads only
`%LOCALAPPDATA%\jarvis-core\reports`, the one folder the Owner approved: it
does not follow the Worker's `JARVIS_REPORT_DIR` override or home-folder
fallback (a report written there shows as not found), and without
`LOCALAPPDATA` it reads no folder (the folder shows as unavailable). The
console looks at the Task's attempt files (`<task-id>.md`,
`<task-id>-r<N>.md`), reads each up to 64 KiB as strict UTF-8, and shows the
one whose length fits the `<N> chars` the Task recorded (the Worker writes the
answer plus one newline). The attempt number alone does not tell which run a
file belongs to. The text is shown collapsed and escaped, with line endings
made LF, NFC normalization, and control and format characters other than line
breaks and tabs removed, always labelled **검증 안 된 Worker 답(Reviewer·QA
없음)** (the Owner's wording, kept in Korean; "unverified Worker answer, no
Reviewer or QA"). No file, a failed read, no fitting file, several fitting
files, and a folder inside the repository (never read) each show one status
line instead. The console writes, creates and removes nothing in that folder,
and the full path does not appear in the page.

The same tab also carries the owner project card. It lets the owner see why the
current work exists, where it sits in the master plan, what the live repository
reports, and what user-visible result is next before reading detailed task/report
metadata.

Project Control v0.1A reads required fields only from the tracked
`docs/master-plan.md` current-baseline section. The source must remain a regular
UTF-8 file inside the trusted repository root, is limited to 128KB, and fails
closed on missing, duplicated, empty, or oversized fields. Fixed read-only Git
commands provide the live branch, HEAD, and working-tree status.

The browser shows one Jarvis-Core card with the current goal, workstream,
milestone, next user-visible result, known protected/untracked path, validation
commands, and forbidden Jarvis Console actions. The list-shaped payload is an
implementation detail; the current product scope remains one Jarvis-Core
repository and does not accept arbitrary repo paths or discover other repos.

This view reuses `GET /api/overview`. It creates no task, approval, prompt,
runtime state, commit, cross-app call, or external request.

Project Control v0.1B and the v0.1C route-free internal normalizer are retained
as dormant foundations, not as the current integration roadmap. Browser-supplied
paths, parent-directory scans, automatic repo discovery, a second-repo
connection, route/UI wiring, and persistence remain absent. See
[`../../docs/project-control-multi-project-source-v0.1-design.md`](../../docs/project-control-multi-project-source-v0.1-design.md).

Project Control v0.1C implements only the route-free internal registry
normalizer and bounded blocking decision. It validates one/two-project fixtures,
trusted root/command IDs, field and list bounds, duplicate values, portable
relative paths, branch names, Unicode controls, and Windows path hazards. It
does not read a registry file, open a repo, run Git, or connect to overview/UI.

Project Control v0.1D implements a single-repo owner dashboard that makes
Jarvis-Core's internal workstreams visible. Jarvis Console, Hermes Manager,
Memory / Skills, Research Council, and Daily AI Radar are workstreams, apps, or
capabilities inside Jarvis-Core, not separate projects. The read-only view puts
why the current work exists and what the owner gains when it is complete ahead
of technical codes, then summarizes recent completion, current milestone, next
step, locked features, and whether approval is needed. Its bounded parser
accepts the fixed six-row workstream table and fails closed on missing, extra,
duplicate, unknown, controlled, empty, or oversized values. See
[`../../docs/project-control-single-repo-workstreams-v0.1-design.md`](../../docs/project-control-single-repo-workstreams-v0.1-design.md).

Owner Decision Contract v0.1A implements the transport-neutral core before any
Console integration. Frozen `OwnerDecision` and candidate contracts normalize
the exact six Jarvis-Core workstreams, fail closed on malformed or ambiguous
state, serialize to stable JSON, and render deterministic Markdown without
mutating input. The local CLI accepts bounded JSON only from stdin and writes
Markdown or canonical JSON only to stdout:

```powershell
$decisionJson | python -B apps\jarvis-console\render_owner_decision.py --format markdown
```

The core is not connected to `run_web_app.py`, `GET /api/overview`, or the
browser by itself. Owner Decision v0.1B adds a separate pure adapter that
normalizes the bounded master-plan snapshot with the core contract, serializes
it into the existing Project Control payload, and renders it in the current
single-repo card. It adds no new route, action button, form, persistence, or
runtime state.
Product workstream selection remains separate from work-package approval,
Prompt Queue metadata, task `/approve`, and Memory confirmation. See
[`../../docs/project-control-owner-decision-workflow-v0.1-design.md`](../../docs/project-control-owner-decision-workflow-v0.1-design.md).

Project Control v0.1E adds Recent Milestone Evidence as a complete read-only
vertical slice. An immutable transport-neutral core parses one bounded,
separator-based local Git log observation, validates full hashes and relative
display paths, and serializes stable JSON without performing IO. The Console
adapter runs one fixed allowlisted `git log -n 5` command and adds the evidence
to the existing `GET /api/overview` payload.

The owner card shows five recent commit subjects, short hashes, bounded changed
file names, and whether the first item matches the live HEAD. A mismatch or a
recent commit containing protected `jarvis.bat` raises Attention. Commit titles
remain evidence summaries, not validation or approval. The section has no action
button and adds no route, persistence, second repository, execution, stage,
commit, push, PR, external call, or Memory Save authority. See
[`../../docs/project-control-recent-milestone-evidence-v0.1.md`](../../docs/project-control-recent-milestone-evidence-v0.1.md).

### Research Council

Purpose: evaluate ideas, MVP assumptions, risks, evidence gaps, and experiment
plans.

Manual command:

```bash
python -B apps/research-council/run_local_app.py
```

PowerShell:

```powershell
python -B apps\research-council\run_local_app.py
```

Jarvis Console does not run Research Council. Use the Research Council app
directly for idea evaluation; the console keeps no evaluation state.

### Daily AI Radar

Purpose: turn curated AI and agent technology metadata into a Jarvis improvement
candidate report.

Manual sample command:

```bash
python -B apps/daily-ai-radar/run_demo.py --input apps/daily-ai-radar/examples/sample-input.json
```

PowerShell:

```powershell
python -B apps\daily-ai-radar\run_demo.py --input apps\daily-ai-radar\examples\sample-input.json
```

Jarvis Console does not fetch sources or run Daily AI Radar automatically.

## Memory / Skills (Historical)

This is not an entry in `skills.json` and not a console skill. It is kept here as
a pointer to a separate Jarvis-Core workstream.

Removed from Jarvis Console in task-0071. The candidate inbox, write-free
preview, and every route-free save/session primitive were deleted; no
`memory_skills` entry remains in `skills.json`. Memory / Skills continues as a
Jarvis-Core workstream with its live save `keep locked`, tracked in
[`../../docs/master-plan.md`](../../docs/master-plan.md). The design and
readiness records are kept for history:
[`../../docs/memory-skills-v0.1-design.md`](../../docs/memory-skills-v0.1-design.md),
[`../../docs/memory-skills-session-bootstrap-v0.1-design.md`](../../docs/memory-skills-session-bootstrap-v0.1-design.md),
[`../../docs/memory-skills-live-integration-readiness-v0.1.md`](../../docs/memory-skills-live-integration-readiness-v0.1.md).

## Safety Boundary

Jarvis Console v0.1 is a shell, not an autonomous executor.

- It is local-only.
- It binds to `127.0.0.1` only.
- It does not launch Codex, ChatGPT, Hermes, Research Council, or Daily AI
  Radar.
- It does not run git write commands.
- Its only repository writes are explicitly confirmed bounded Task operations
  under fixed `memory/tasks`: create one Task, transition status, or append
  completion evidence once. Every other Console surface remains read-only or
  write-free.
- It does not store secrets, credentials, tokens, private messages, or hidden
  reasoning.
- It treats Daily AI Radar recommendations as scouting output, not implementation
  approval.
- It treats Research Council reports as decision support, not final proof.
- It treats Hermes Manager as workflow coordination, not a Codex replacement.
- Jarvis Console itself has no implementation, commit, push, or external-action
  authority.

Protected path shown by default:

- `jarvis.bat`

## Future Phases

Possible later phases:

1. Use the completed v0.1B read-only Owner Decision view for one explicit owner
   workstream selection, then propose a separate bounded work package. Selection
   does not authorize implementation.
2. Add richer registry metadata such as icons, examples, and handoff contracts.
3. Add local report preview forms for existing deterministic renderers.
4. Refine the read-only review surface only from repeated local-use feedback.
5. Treat human approval as a separate system, not a later console phase.
   Jarvis Console stays a Task lifecycle screen and adds no approval queue or
   approval action. Its only `NEEDS_APPROVAL` transitions are Hold and the
   matching Resume (task-0173).
6. Consider deeper worker handoff integration only after separate design and
   review.

See also [../../docs/jarvis-console.md](../../docs/jarvis-console.md).
See the registry contract at
[contracts/skill-registry-v0.1.md](contracts/skill-registry-v0.1.md).
