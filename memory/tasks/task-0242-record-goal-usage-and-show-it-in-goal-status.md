# task-0242-record-goal-usage-and-show-it-in-goal-status

- id: `task-0242-record-goal-usage-and-show-it-in-goal-status`
- title: `Record goal usage and show it in goal status`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-23 04:43 UTC`
- updated_at: `2026-11-23 13:31 UTC`
- summary: `목표에 쓴 AI 사용량을 한곳에서 볼 수 없었다. Worker·Reviewer 사용량 줄에 goal_id를 더하고 팀장 /goal·/work 호출과 시간 초과 호출도 같은 사용량 기록에 남기며, /goal <goal-id> status가 목표 합계와 단계별·task별 사용량(API 환산 추정)을 보인다. 예산, 실행 차단, 승인 정책 변경은 없다.`
- completion_evidence: `candidate 7c4cd0cd8a836d2e464be514e60910c92fc5e998 (repair 3): Reviewer PASS (no findings); QA PASS in a fresh detached worktree (diff check, preflight, SOP validator, Console self-test and smoke, intake smoke, Discord self-check suite, Radar, Studyroom and Research Council smoke, no-secrets, Worker smoke 874/0 with a temporary report folder and usage log); Owner final approval`
- source_command: `Owner 지시: 로드맵 3단계 중 1~2단계(사용량 기록 통합·목표별 조회) 제안 범위로 진행 (Claude Code 세션)`

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `8fe6f805875d0a89c4ceeaca5e30497e12c6f11d` (등록 시점 main HEAD = origin/main) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=1`, `repair_count=0` (SOP §5 기본값) |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0242-goal-usage`, 브랜치 `work/task-0242-goal-usage`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 구현 승인)

```text
[Manager 질문]
이 범위로 목표 사용량 기록·조회 task를 진행할까요?

[Owner 답]
진행해
```

질문 바로 앞의 보고는 로드맵 3단계(목표별 사용량 상한) 중 1~2단계로 사용량 기록 통합과 목표별 사용량 조회를 제안했다. 그 범위는 Owner가 붙여 준 판단(팀장 `/goal` 계획 비용·실패한 계획 비용·Worker·Reviewer 비용 포함, `/work` 비용은 기록하되 목표 예산에는 넣지 않음, 기존 로그와 하위 호환, 실행 동작과 승인 정책은 바꾸지 않음)을 받아 정리한 것이다. 목표에서 만든 task의 Worker·Reviewer 실행은 `agent-usage.jsonl` 한 줄에 `goal_id`와 `goal_task`를 더한다. 팀장 `/goal` 계획 호출(실패한 계획 포함)은 같은 로그에 `stage=lead_goal`과 goal id로 남기고, 계획 파일의 `usage`는 그대로 둔다. 팀장 `/work` 계획 호출은 `stage=lead_work`와 만든 task id로 기록하되 목표 합계에는 넣지 않는다. Worker·Reviewer가 시간 초과로 끝나면 `cost_usd=null`, `is_error=true`, 사유 `timeout`으로 한 줄 남긴다. 기존 줄과 필드 순서는 그대로 두고 새 필드는 선택 필드로만 더한다. `/goal <id> status`는 목표 합계와 팀장·Worker·Reviewer별 호출 수와 비용, 하위 작업 행마다 그 task의 사용액을 보인다. 한 줄은 한 번만 세고, goal_id가 있는 줄은 그대로, 없는 예전 줄은 task 기록의 goal_id로 이으며, 로그에 lead_goal 줄이 없을 때만 계획 파일의 팀장 비용을 쓴다. 비용 정보가 없으면 0으로 세지 않고 '비용 정보 없음 n건'으로 따로 보이며, 로그가 없거나 읽을 수 없으면 '사용량 확인 불가'로 보인다. 실패한 계획의 status 거절 사유는 그대로 두고 팀장 사용액 한 줄만 함께 보인다. 실행 차단, 예산 설정, 승인 정책, Policy Gate 판정, `/go` 동작, Console은 바꾸지 않고, 기존 smoke·self-check 검사는 그대로 두고 검사만 더하며, push, 봇 재시작, `jarvis.bat`는 하지 않는다. 예상 변경 파일은 `orchestrator/worker/claude_worker.py`, `orchestrator/worker/claude_lead.py`, `adapters/discord/bot_minimal.py`, `orchestrator/worker/run_smoke_tests.py`, SOP §10.1의 사용량 관련 문단, task 기록이다. `claude_worker.py`와 `bot_minimal.py`가 안전 핵심 경로라서 수동 SOP로 진행하고, 3~5단계(예산 설정, 실행 전 차단, 실행 중 차단)는 별도 task로 남긴다.

## Owner 결정 (원문, repair 예산 증액)

```text
[Manager 질문]
repair 예산을 1회 늘려 문서만 고칠까요?

[Owner 답]
예산 늘려 고쳐
```

질문 바로 앞의 보고는 repair 1 candidate의 Reviewer minor 지적 1건(SOP와 task 기록이 recheck 줄에 goal id가 없다고 적었지만 실제로는 recheck도 지시 묶음을 넘겨 goal id가 붙음)과 repair 예산(1회) 소진을 알리고, SOP 한 문장과 task 기록 두 줄만 고치며 코드는 바꾸지 않는다고 제안했다.

## Owner 결정 (원문, repair 예산 재증액)

```text
[Manager 질문]
예산을 1회 더 늘려 요약 행(A23)만 더할까요?

[Owner 답]
한 번 더 늘려
```

질문 바로 앞의 보고는 repair 2 candidate의 Reviewer minor 지적 1건(repair 예산 증액 블록의 맥락 문장을 인용한 Manager 요약 행이 없음)과 repair 예산(2회) 소진을 알리고, task 기록에 그 요약 행(A23) 하나와 이 결정의 기록만 더하며 코드와 SOP는 바꾸지 않는다고 제안했다.

## 조사 (baseline 기준)

- `claude_worker._note_usage`는 run 안의 Worker·Reviewer 호출만 `agent-usage.jsonl`에 `task_id`와 함께 적었다. run 밖 호출(팀장)은 적지 않았다.
- `claude_lead.run_goal_plan`의 사용량은 계획 파일의 `usage`에만 있었고, `run_lead`(`/work`)는 사용량을 돌려주지 않았다. `_consult`는 0이 아닌 종료와 시간 초과에서 사용량을 버렸다.
- Worker·Reviewer 시간 초과는 `StageFailure`가 먼저 나서 `_note_usage`에 닿지 않아 아무 줄도 남지 않았다.
- 목표 task의 실행에는 `_ACTIVE_GOAL_BRIEF`(goal_id, goal_task)가 있고, task 기록에는 `goal_id` 필드가 있다(task-0229). accept는 지시 묶음 없이 돈다(recheck는 지시 묶음을 넘긴다, repair 2에서 바로잡음).
- 실제 기록(읽기만 함): 2026-10-27~2026-11-20 24줄, 목표 `goal-20261114-051510-601`의 task-0231 $0.44, task-0232 $0.77, 계획 파일 팀장 $0.26.

## 범위

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/claude_worker.py`(사용량 줄의 goal 필드, run 밖 기록 함수, 시간 초과 줄), `orchestrator/worker/claude_lead.py`(팀장 사용량을 호출한 쪽에 돌려줌), `adapters/discord/bot_minimal.py`(팀장 호출 기록, status 사용량 줄과 집계, 실패한 계획 거절의 사용량 줄, 도움말 한 줄, self-check 검사 하나), `orchestrator/worker/run_smoke_tests.py`(새 검사만), `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1 목표 진행 상황 문단의 읽는 범위와 보이는 내용, 새 목표 사용량 문단), 이 task 기록 |
| deny | 목표 예산·실행 전 차단·실행 중 차단, 승인 정책, Policy Gate 판정, `/go`·approve 동작, run 결과의 Discord 사용량 줄, Console, 기존 smoke·self-check 검사 수정·삭제, master-plan, `docs/master-plan-history.md`, 다른 task 기록, 실제 `agent-usage.jsonl`, `jarvis.bat`, `.env`, push, 봇 재시작 |

## Start

Console의 Create Local Task Preview를 확인하고 Confirm해 TODO 기록을 만들었고, Start Preview(TODO → DOING, 실행 없음)를 확인한 뒤 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수(`preview_create_local_task`·`confirm_create_local_task`, `preview_task_transition`·`confirm_task_transition`)를 불렀다. 그 뒤 summary와 source_command를 이 task에 맞게 고치고 본문을 적었다.

## 구현

- `claude_worker.py`
  - `_note_usage`: 목표 task의 실행이면 줄에 `goal_id`·`goal_task`를 더한다(`_goal_usage_fields`, `_ACTIVE_GOAL_BRIEF`에서 읽음). run의 사용량 목록(`usage_of` 결과)은 그대로다.
  - `_note_timeout(stage)`: Worker 시간 초과(Worker 실행과 읽기 전용 보고 실행 두 곳)와 Reviewer 시간 초과에서 `timeout_usage(stage)`(비용 `None`, `is_error` true, `reason` timeout) 한 줄을 남긴다. run의 사용량 목록에는 넣지 않는다.
  - `safe_usage_of`(예외 없이 읽음), `timeout_usage`, `record_usage(entry, task_id=, goal_id=)`(run 밖 호출의 줄, 빈 entry는 쓰지 않음), `_append_usage_line`(기존 쓰기 코드를 옮김, 실패해도 계속).
- `claude_lead.py`
  - `_consult`가 `(completed, reason, usage)`를 돌려준다. 호출이 끝났으면 0이 아닌 종료도 그 사용량, 시간 초과면 `timeout_usage`, 호출이 없었으면(`lead_busy`, worktree 실패, `StageFailure`, 다른 예외) `{}`.
  - `LeadResult.usage`를 더하고 `run_lead`는 `stage=lead_work`로, `run_goal_plan`은 `stage=lead_goal`로 사용량을 돌려준다. `run_goal_plan`은 `_consult`의 사용량을 새 필드 `GoalPlanResult.call_usage`(로그용)에 담고, 기존 `usage`는 baseline과 같이 끝난 호출에서만 guard 안의 `usage_of`로 채운다(self-review 1).
- `bot_minimal.py`
  - `_run_lead_job`: 팀장 호출 뒤 `record_usage(lead.usage, task_id=만든 task 또는 "")`. 기록 시점에 만든 task id가 필요해 기존 본문을 `_lead_job_result`로 옮겼다(동작은 같다).
  - `_run_goal_job`: `record_usage(planned.call_usage, goal_id=goal_id)`(실패한 계획 포함). 계획 파일·실패 기록의 `usage`와 답장은 baseline 그대로 `planned.usage`다.
  - `_goal_usage(goal_id, task_ids)`: 사용량 기록을 읽어(20MB 넘으면 읽지 않음) 그 goal id 줄과 goal id 없는 연결 task 줄을 한 번씩 세고, `lead_goal` 줄이 없으면 `_goal_plan_file_usage`(계획 파일·실패 기록의 `usage`)를 쓴다. 비용 없는 호출은 `unknown`, 읽지 못한 줄은 `unreadable_lines`, 기록이 없거나 읽을 수 없으면 `available` false.
  - `_goal_usage_lines`와 status 답장: 다음 명령 줄 앞에 사용량 줄(잘리지 않는 쪽), 연결된 task 행 끝에 그 task의 사용액(기록된 호출이 없으면 사용량 기록을 읽었을 때만 '기록된 호출 없음', self-review 5). 실패한 계획 기록의 거절은 `❌ error: \`goal_plan_failed_record\`` 다음에 사용량 줄을 붙인다(사유 코드는 그대로).
  - 도움말의 status 줄에 "목표 사용량(API 환산 추정)"을 더했다. self-check suite에 `goal_usage_lines` 검사 하나(확인 불가, 비용 없음과 읽지 못한 줄, 호출 없음)를 더했다.
  - 쓰기, 잠금, 상태 전이, 팀장·Worker 호출은 status에 없다. 실행 동작은 바뀌지 않는다.
- `run_smoke_tests.py`: 새 검사 18개(아래 Implementer 검증, self-review에서 2개 더함). goal 흐름은 자기 사용량 기록 파일을 따로 써서 합계를 정확히 비교하고 끝나면 되돌린다. 기존 검사는 바꾸지 않았다.
- SOP §10.1: 목표 진행 상황 문단에 사용량 기록을 읽는다는 것, 목표 사용량을 보인다는 것, 실패한 계획 거절의 사용량 줄을 더하고, 그 다음에 "목표 사용량(task-0242)" 문단을 더했다.
- Manager 해석
  - 팀장 시간 초과와 0이 아닌 종료도 같은 규칙(비용을 알면 그 값, 시간 초과면 `null`과 `timeout`)으로 사용량 로그에 남긴다. 승인 문구의 "실패한 계획 포함"에 들어가는 팀장 호출이라 범위 안으로 보았다. 호출이 없던 `lead_busy`는 남기지 않는다. 계획 파일·실패 기록의 `usage`와 `/goal` 답장은 "계획 파일의 `usage`는 그대로 둔다"에 따라 바꾸지 않는다(self-review 1).
  - 시간 초과 줄은 로그에만 넣고 run의 사용량 목록에는 넣지 않았다. run 결과의 Discord 사용량 줄을 바꾸지 않기 위해서다(승인 문구의 "실행 동작 변경 없음"과 deny 행).
  - accept 실행은 지시 묶음이 없어 그 줄에 goal id가 없다. 이 줄은 연결된 task로 목표에 들어간다(goal id 없는 줄의 규칙). recheck는 지시 묶음을 넘겨 그 줄에 goal id가 붙는다(repair 2).

## Implementer 검증 (작업 트리, candidate 전)

- SOP validator PASS(negative_failures=0), Discord `--self-check-suite` rc=0(`goal_usage_lines` ok, total 111), `git diff --check` 통과.
- Worker smoke: `total=871 failed=0`(이 task의 새 검사 16개와, 새 시간 초과 실행 `run_case`의 공통 검사 2개). `JARVIS_REPORT_DIR`와 `JARVIS_USAGE_LOG`를 46자 임시 경로로 돌려 실행했고, 실제 reports 폴더 140개와 실제 사용량 기록 24줄은 실행 전후 같았으며 임시 폴더는 지웠다.
- Console self-test·smoke, intake·Radar·Studyroom·Research Council smoke, `check_no_secrets.py`는 QA에서 fresh worktree로 돌린다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 구현 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A2 | Owner 결정 (원문, 구현 승인) | "이 범위로 목표 사용량 기록·조회 task를 진행할까요?" | A4 답의 질문. 범위는 구현 승인 블록 아래 문단(A5~A18) |
| A3 | Owner 결정 (원문, 구현 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A4 | Owner 결정 (원문, 구현 승인) | "진행해" | 구현 승인. 범위는 A5~A18의 제안 그대로이며 push, 봇 재시작은 포함하지 않는다 |
| A5 | Owner 결정 (원문, 구현 승인) | "질문 바로 앞의 보고는 로드맵 3단계(목표별 사용량 상한) 중 1~2단계로 사용량 기록 통합과 목표별 사용량 조회를 제안했다." | 1~2단계만 했다. 예산 설정과 차단(3~5단계)은 없다 |
| A6 | Owner 결정 (원문, 구현 승인) | "그 범위는 Owner가 붙여 준 판단(팀장 `/goal` 계획 비용·실패한 계획 비용·Worker·Reviewer 비용 포함, `/work` 비용은 기록하되 목표 예산에는 넣지 않음, 기존 로그와 하위 호환, 실행 동작과 승인 정책은 바꾸지 않음)을 받아 정리한 것이다." | 네 비용은 목표 합계에 들어가고 `lead_work`는 기록만 된다. 하위 호환은 A11, 실행 동작·승인 정책은 A16 |
| A7 | Owner 결정 (원문, 구현 승인) | "목표에서 만든 task의 Worker·Reviewer 실행은 `agent-usage.jsonl` 한 줄에 `goal_id`와 `goal_task`를 더한다." | `_note_usage`가 `_ACTIVE_GOAL_BRIEF`의 두 값을 더한다. smoke "goal usage: a goal run's lines carry the goal id and its sub-task" |
| A8 | Owner 결정 (원문, 구현 승인) | "팀장 `/goal` 계획 호출(실패한 계획 포함)은 같은 로그에 `stage=lead_goal`과 goal id로 남기고, 계획 파일의 `usage`는 그대로 둔다." | `_run_goal_job`이 실패 여부와 관계없이 `record_usage(planned.call_usage)`를 부른다. 계획 파일·실패 기록의 `usage`와 `/goal` 답장은 baseline과 같은 `planned.usage`다(0이 아닌 종료·시간 초과면 baseline처럼 비어 있다). smoke "goal usage: the plan call is logged once under the goal id", "goal lead: a failed exit and a timeout are logged, the plan file's usage stays empty" |
| A9 | Owner 결정 (원문, 구현 승인) | "팀장 `/work` 계획 호출은 `stage=lead_work`와 만든 task id로 기록하되 목표 합계에는 넣지 않는다." | `_run_lead_job`이 만든 task id(없으면 "")로 기록한다. `/work` task에는 goal 연결이 없어 합계에 들어가지 않는다. smoke "lead job: the /work lead call is logged ..."와 "goal usage: ... a /work lead call never count ..." |
| A10 | Owner 결정 (원문, 구현 승인) | "Worker·Reviewer가 시간 초과로 끝나면 `cost_usd=null`, `is_error=true`, 사유 `timeout`으로 한 줄 남긴다." | `_note_timeout`이 Worker 두 곳과 Reviewer에서 남긴다. 팀장 시간 초과도 같은 형식이다(구현 절 Manager 해석). smoke "usage: a Worker that runs out of time leaves a timeout line ..." |
| A11 | Owner 결정 (원문, 구현 승인) | "기존 줄과 필드 순서는 그대로 두고 새 필드는 선택 필드로만 더한다." | 기존 필드 순서 뒤에 `goal_id`·`goal_task`(목표 task일 때), `reason`(시간 초과일 때)만 붙는다. goal 없는 줄은 이전과 같다. smoke "usage: a task's line without a goal link carries no goal fields" |
| A12 | Owner 결정 (원문, 구현 승인) | "`/goal <id> status`는 목표 합계와 팀장·Worker·Reviewer별 호출 수와 비용, 하위 작업 행마다 그 task의 사용액을 보인다." | `_goal_usage_lines`와 행 끝 사용액. 기록된 호출이 없는 연결 task 행은 0으로 보이지 않도록 '기록된 호출 없음'을 붙이고, 사용량 기록을 읽지 못했으면 행에는 붙이지 않는다(확인 불가 줄이 대신한다). smoke "goal usage: the total is the lead and every linked task's calls, each once", "goal usage: a linked task without a recorded call says so; ..." |
| A13 | Owner 결정 (원문, 구현 승인) | "한 줄은 한 번만 세고, goal_id가 있는 줄은 그대로, 없는 예전 줄은 task 기록의 goal_id로 이으며, 로그에 lead_goal 줄이 없을 때만 계획 파일의 팀장 비용을 쓴다." | `_goal_usage`의 조건이 그대로다. 다른 goal id를 담은 줄은 연결된 task여도 세지 않는다. smoke "goal usage: a line without the goal id still counts ...", "goal usage: another goal's line ...", 실패한 계획의 계획 파일 비용 검사 |
| A14 | Owner 결정 (원문, 구현 승인) | "비용 정보가 없으면 0으로 세지 않고 '비용 정보 없음 n건'으로 따로 보이며, 로그가 없거나 읽을 수 없으면 '사용량 확인 불가'로 보인다." | 답장 문구는 "비용 정보 없음 n건(합계에 넣지 않음)"과 "사용량: 확인 불가(`사유`). 0으로 보지 않습니다."다. 읽지 못한 줄은 경고로 보인다. smoke "goal usage: without the usage log ..."와 self-check `goal_usage_lines` |
| A15 | Owner 결정 (원문, 구현 승인) | "실패한 계획의 status 거절 사유는 그대로 두고 팀장 사용액 한 줄만 함께 보인다." | 결과는 그대로 `reason=goal_plan_failed_record`이고 답장에 사용량 줄 한 줄이 붙는다. 사용량 기록에 읽지 못한 줄이 있으면 A14의 경고 규칙에 따라 경고 한 줄이 더 붙는다(읽지 못한 줄을 숨기지 않기 위해서다). smoke "goal usage: a failed plan is still refused, with what its plan call cost" |
| A16 | Owner 결정 (원문, 구현 승인) | "실행 차단, 예산 설정, 승인 정책, Policy Gate 판정, `/go` 동작, Console은 바꾸지 않고, 기존 smoke·self-check 검사는 그대로 두고 검사만 더하며, push, 봇 재시작, `jarvis.bat`는 하지 않는다." | 모두 지켰다. `policy_gate.py`, `/go`·approve 코드, Console은 바뀌지 않았다. `_lead_job_result`는 기존 본문을 옮긴 것이다 |
| A17 | Owner 결정 (원문, 구현 승인) | "예상 변경 파일은 `orchestrator/worker/claude_worker.py`, `orchestrator/worker/claude_lead.py`, `adapters/discord/bot_minimal.py`, `orchestrator/worker/run_smoke_tests.py`, SOP §10.1의 사용량 관련 문단, task 기록이다." | 변경 파일은 이 여섯뿐이다. SOP는 목표 진행 상황 문단의 두 문장(읽는 범위·보이는 내용, 실패한 계획 거절의 사용량)과 새 목표 사용량 문단이다 |
| A18 | Owner 결정 (원문, 구현 승인) | "`claude_worker.py`와 `bot_minimal.py`가 안전 핵심 경로라서 수동 SOP로 진행하고, 3~5단계(예산 설정, 실행 전 차단, 실행 중 차단)는 별도 task로 남긴다." | self-review → candidate → Reviewer → QA → Owner 최종 승인 순서로 진행한다. 3~5단계는 하지 않았다 |
| A19 | Owner 결정 (원문, repair 예산 증액) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A20 | Owner 결정 (원문, repair 예산 증액) | "repair 예산을 1회 늘려 문서만 고칠까요?" | A22 답의 질문. 대상은 repair 1 candidate의 Reviewer 지적(recheck 줄의 goal id) |
| A21 | Owner 결정 (원문, repair 예산 증액) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A22 | Owner 결정 (원문, repair 예산 증액) | "예산 늘려 고쳐" | `repair_budget`을 2로 늘린다. repair 2는 SOP 한 문장과 task 기록만 고치고 코드는 바꾸지 않는다 |
| A23 | Owner 결정 (원문, repair 예산 증액) | "질문 바로 앞의 보고는 repair 1 candidate의 Reviewer minor 지적 1건(SOP와 task 기록이 recheck 줄에 goal id가 없다고 적었지만 실제로는 recheck도 지시 묶음을 넘겨 goal id가 붙음)과 repair 예산(1회) 소진을 알리고, SOP 한 문장과 task 기록 두 줄만 고치며 코드는 바꾸지 않는다고 제안했다." | repair 2는 SOP 목표 사용량 문단의 한 문장과 task 기록의 두 줄(조사 절, 구현 절 Manager 해석)만 고쳤고 코드와 smoke는 바꾸지 않았다. 그 밖에 기록 관리 내용(이 결정 블록, A19~A22, Reviewer 절, Repair 2 절, updated_at)을 더했다 |
| A24 | Owner 결정 (원문, repair 예산 재증액) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A25 | Owner 결정 (원문, repair 예산 재증액) | "예산을 1회 더 늘려 요약 행(A23)만 더할까요?" | A27 답의 질문. 대상은 repair 2 candidate의 Reviewer 지적(예산 증액 블록 맥락 문장의 인용 행 누락) |
| A26 | Owner 결정 (원문, repair 예산 재증액) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A27 | Owner 결정 (원문, repair 예산 재증액) | "한 번 더 늘려" | `repair_budget`을 3으로 늘린다 |
| A28 | Owner 결정 (원문, repair 예산 재증액) | "질문 바로 앞의 보고는 repair 2 candidate의 Reviewer minor 지적 1건(repair 예산 증액 블록의 맥락 문장을 인용한 Manager 요약 행이 없음)과 repair 예산(2회) 소진을 알리고, task 기록에 그 요약 행(A23) 하나와 이 결정의 기록만 더하며 코드와 SOP는 바꾸지 않는다고 제안했다." | repair 3은 task 기록만 고쳤다: A23 행과 이 결정의 기록(이 블록, A24~A28, Reviewer 절, Repair 3 절, updated_at). 코드, smoke, SOP는 바꾸지 않았다 |
| A29 | Owner 결정 (원문, 최종 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A30 | Owner 결정 (원문, 최종 승인) | "task-0242를 최종 승인할까요?" | A32 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A31 | Owner 결정 (원문, 최종 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A32 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. DONE 처리와 main ff-only 반영을 한다. history 한 줄, push, 봇 재시작은 포함하지 않는다 |

## Self-review

Owner가 worktree에서 `/jarvis-self-review task-0242-record-goal-usage-and-show-it-in-goal-status 8fe6f805875d0a89c4ceeaca5e30497e12c6f11d`를 실행했다. 사전 조건 3개는 통과했고(preflight exit 0, 작업 트리와 index 같음, Self-review 절 없음) 지적은 minor 5건이었다. 모두 candidate 전에 처리했다.

1. (minor) `_consult`가 0이 아닌 종료·시간 초과에도 사용량을 돌려주어, 실패한 `/goal` 계획의 실패 기록 `usage`와 실패 답장의 팀장 사용량 줄이 baseline과 달라졌다. 승인 원문은 "계획 파일의 `usage`는 그대로 둔다"이다. 고침: 기록 대신 동작을 되돌렸다. `GoalPlanResult.call_usage`(로그용)를 더하고, `usage`는 baseline처럼 끝난 호출에서만 guard 안의 `usage_of`로 채운다. `_run_goal_job`은 `call_usage`를 로그에 남기고 계획 파일·실패 기록·답장에는 그대로 `usage`를 쓴다. smoke 검사 1개를 더했다.
2. (minor) 실패한 계획의 status 거절에 사용량 기록의 읽지 못한 줄 경고가 붙으면 두 줄이 된다. 고침: 동작은 두고 A15 해석에 그 경우와 근거(A14의 경고 규칙)를 적었다.
3. (minor) SOP 목표 사용량 문단이 목표 task의 모든 실행 줄에 goal id가 있다고 읽혔다. 고침: "지시 묶음이 있는 실행(accept·recheck 제외)"으로 좁히고 accept·recheck 줄은 연결된 task로 들어간다고 적었다. 계획 파일·실패 기록의 `usage`와 `/goal` 답장이 그대로라는 문장도 더했다.
4. (minor) A17이 SOP 목표 진행 상황 문단의 바뀐 문장을 "세 문장"이라 적었다. 고침: "두 문장(읽는 범위·보이는 내용, 실패한 계획 거절의 사용량)"으로 고쳤다.
5. (minor) 기록된 호출이 없는 연결 task 행에는 아무것도 붙지 않아 비용 0인지 누락인지 구분할 수 없었다. 고침: 사용량 기록을 읽었으면 그런 행에 '기록된 호출 없음'을 붙인다(읽지 못했으면 확인 불가 줄이 대신한다). A12 해석과 SOP에 적고 smoke 검사 1개를 더했다.

고친 뒤 SOP validator PASS(negative_failures=0), Discord `--self-check-suite` rc=0(total 111), Worker smoke `total=873 failed=0`(새 검사 2개 더함, 같은 46자 임시 경로, 실제 reports 폴더 140개와 실제 사용량 기록 24줄 그대로, 임시 폴더는 지움), preflight `--require-quotes` PASS였다.

## Reviewer (candidate `f76bd68a70d32ff0e444e806c73ed84c171e32ea`)

FINDINGS(minor 1):

1. `_goal_usage`가 사용량 기록 줄의 `task_id`를 형식 확인 없이 연결 task 집합에 넣어 보았다. JSON 객체이지만 `task_id`가 목록이나 객체인 줄(예: `{"task_id": [1]}`)이 있으면 TypeError로 `/goal <goal-id> status`가 실패해, 읽지 못한 줄은 경고로 보인다는 규칙(A14)과 어긋났다. 처리: repair 1에서 고쳤다.

## Repair 1

- `bot_minimal.py` `_goal_usage`: `goal_id`나 `task_id`가 문자열도 빈 값도 아닌 줄은 읽지 못한 줄로 세고 건너뛴다. 계획 파일에서 온 항목도 `task_id`가 문자열일 때만 task별로 센다.
- `run_smoke_tests.py`: 검사 1개를 더했다("goal usage: a line whose task_id or goal_id is not text is counted as unreadable instead of raising"). 기존 검사는 바꾸지 않았다.
- `repair_count=1`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 SOP validator PASS, Discord `--self-check-suite` rc=0, Worker smoke `total=874 failed=0`(같은 46자 임시 경로, 실제 reports 폴더 140개와 실제 사용량 기록 24줄 그대로, 임시 폴더는 지움).

## Reviewer (candidate `a8bb5da8522e8d99a91738f9a1014dc7432f5f25`)

FINDINGS(minor 1):

1. SOP 목표 사용량 문단과 이 기록(조사 절, 구현 절 Manager 해석)이 accept·recheck 줄에 goal id가 없다고 적었다. 실제로는 `/go <task> recheck`가 목표의 지시 묶음을 넘기고 `recheck_candidate`가 `_ACTIVE_GOAL_BRIEF`를 세워 그 줄에 `goal_id`·`goal_task`가 붙는다. goal id가 없는 것은 accept뿐이다. 처리: repair 예산이 소진되어 Owner에게 물었고 Owner가 "예산 늘려 고쳐"로 답했다(위 repair 예산 증액 블록, A19~A22). repair 2에서 고쳤다.

## Repair 2

- SOP 목표 사용량 문단: "(accept·recheck 제외)"를 "(recheck 포함, accept 제외)"로, accept 줄만 연결된 task로 들어간다고 고쳤다.
- 이 기록: 조사 절과 구현 절 Manager 해석의 같은 서술을 고쳤다. Self-review 절 3번은 그때 한 일의 기록이라 그대로 두었다.
- 코드와 smoke는 바꾸지 않았다. `repair_budget=2`(Owner 결정), `repair_count=2`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 SOP validator PASS, preflight `--require-quotes` PASS. 코드 변경이 없어 Worker smoke는 다시 돌리지 않았고 QA에서 돈다.

## Reviewer (candidate `f82e40a0157bca3e6efe071a1ec782ec155a05da`)

FINDINGS(minor 1):

1. Manager 요약에 repair 예산 증액 블록의 맥락 문장("질문 바로 앞의 보고는 … 코드는 바꾸지 않는다고 제안했다.")을 인용한 행이 없었다. repair 2 자체는 그 범위와 맞는다고 했다. 처리: repair 예산이 다시 소진되어 Owner에게 물었고 Owner가 "한 번 더 늘려"로 답했다(위 repair 예산 재증액 블록, A24~A28). repair 3에서 고쳤다.

## Repair 3

- 이 기록: Manager 요약에 A23(예산 증액 블록의 맥락 문장)을 더하고, 재증액 결정 블록과 A24~A28을 더했다.
- 코드, smoke, SOP는 바꾸지 않았다. `repair_budget=3`(Owner 결정), `repair_count=3`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 preflight `--require-quotes` PASS. 코드 변경이 없어 Worker smoke는 다시 돌리지 않았고 QA에서 돈다.

## Reviewer 결과 (candidate `7c4cd0cd8a836d2e464be514e60910c92fc5e998`)

verdict PASS, findings 없음, self_deviations 없음. 이 절부터 아래 Complete 절까지는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer unverified(Worker smoke, Discord self-check, SOP validator, preflight, Console·앱 smoke와 check_no_secrets, 실제 reports 폴더와 사용량 기록이 그대로인지)는 아래 QA에서 실행해 확인했다.

## QA 결과 (candidate `7c4cd0cd8a836d2e464be514e60910c92fc5e998`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전 작업 트리 깨끗(ignored 포함), baseline 대비 변경 파일 6개(범위 owned 행 안), `jarvis.bat` 트리에 없음. QA worktree는 지웠다.
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0, `check_no_secrets.py` PASS, Worker smoke `total=874 failed=0`.
- Worker smoke는 `JARVIS_REPORT_DIR`와 `JARVIS_USAGE_LOG`를 46자 임시 경로로 돌려 실행했다. 실제 reports 폴더 140개와 실제 사용량 기록 24줄은 실행 전후 같았고 임시 폴더는 지웠다.
- 실행 뒤 QA worktree에 ignored `apps/research-council/artifacts/`(Research Council smoke 산출물)만 생겼고 worktree와 함께 지웠다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(SOP §10.1 변경이 candidate에 들어 있다).
- 확인하지 못한 것: 실제 봇에서의 `/goal <goal-id> status` 사용량 줄과 실제 실행이 남기는 goal id 줄(봇 재시작 뒤 적용된다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0242를 최종 승인할까요?

[Owner 답]
승인
```

history 한 줄은 승인 범위에 없어 넣지 않았다.

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. `docs/master-plan-history.md`는 바꾸지 않았다. push와 봇 재시작은 하지 않는다.

## 실사용 확인 (실제 봇, 2026-11-23)

Owner의 "봇 재시작해" 지시로, 진행 중인 Worker가 없음을 확인한 뒤 감시 스크립트(`scripts/discord_bot_service.ps1 -Run`)는 그대로 두고 봇 프로세스만 끝냈다. 감시 스크립트가 10초 뒤 main 체크아웃에서 봇(`bot_minimal.py`, PID 39980)을 `2026-11-23 12:44:39 UTC`에 다시 띄웠고, 그 시점 main HEAD는 이 task의 DONE checkpoint `161dbc0db67c6f2bda65ff17c6a45815a0746f34`이다. 봇은 Discord에 다시 연결했고 시작 점검은 `worker_running=False stalled=0 orphaned=0 other_doing=0`이었다. `jarvis.bat`는 쓰지 않았다.

- 명령: Owner가 Discord에서 `/goal goal-20261121-041038-712 status`를 보냈다(task-0240 실사용 확인에서 만든 dry-run 목표, 승인하지 않음, task-0242 전에 세운 계획).
- Discord 메시지(Owner가 붙여 준 원문): task-0241 실사용 확인과 같은 머리줄, 목표, "승인: 승인 전", 하위 작업 2개(T1 `[needs_owner]` → task 없음, T2 `[forbidden]` → task 없음) 다음에 "사용량(API 환산 추정): 합계 $0.21 · 팀장 1회 $0.21" 줄이 붙었고, 다음 명령 줄과 읽기만 했다는 마지막 줄은 그대로였다.
- 대조: 실제 사용량 기록(24줄)에는 이 goal id의 줄이 없고, 계획 파일의 `usage`는 `stage=lead_goal`, `cost_usd=0.2091312`다. 기록에 팀장 계획 줄이 없을 때 계획 파일의 비용을 쓰는 규칙(A13)대로 팀장 1회 $0.21이 보였다. 연결된 task가 없어 행 끝 사용액은 없다.
- 실행 뒤 계획 파일은 5319바이트, 수정 시각 `2026-11-21 13:11:17 +0900` 그대로이고, 실제 사용량 기록은 24줄, reports 폴더는 140개 그대로이며 main 작업 트리도 그대로다(`jarvis.bat`만 untracked).
- 확인한 것: 실제 봇에서 status가 task-0242 전에 세운 목표의 팀장 비용을 계획 파일에서 읽어 목표 사용량으로 보이고, 아무것도 쓰지 않는다.
- 확인하지 못한 것: 실제 실행이 남기는 `goal_id`·`goal_task` 줄, `lead_goal`·`lead_work` 기록 줄, 시간 초과 줄, 연결된 task 행의 사용액과 '기록된 호출 없음', 비용 정보 없음·확인 불가 표시(실제 `/goal`·`/work`·목표 task 실행이 없었다. smoke와 self-check가 대신한다).
