# task-0244-goal-budget-call-reserve-settle

- id: `task-0244-goal-budget-call-reserve-settle`
- title: `Goal budget call reserve, settle and block between calls (goal budget stage 2)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-24 04:49 UTC`
- updated_at: `2026-11-24 04:49 UTC`
- summary: `목표 예산 통제 2단계. 목표 task 실행의 Worker·Reviewer·읽기 전용 보고 호출마다 직전에 예산 장부에 예약(reserve)을, 끝나면 정산(settle, usage_logged 포함)을 남기고, 매 호출 직전에 장부와 실제 사용량 기록을 다시 읽어 예산 부족, 사용량 기록 실패, 미정산 예약, 사용량 기록 불일치가 있으면 호출을 막는다. 차단은 새 실행과 봇 재시작 뒤에도 유지되고 자동 복구는 없다. 실행 전 차단(_run_go), /work, 팀장 호출, 사용량 기록 형식은 바꾸지 않는다. 지금은 TODO 등록만 했고 구현은 별도의 범위 승인 뒤에 시작한다.`
- source_command: `Owner 지시: 목표 예산 2단계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `419a7e9` (등록 시점 main HEAD = origin/main) |
| 선행 task | task-0243(목표 예산 1단계) DONE, main 반영과 push 완료 |
| 중복 task | `memory/tasks/`에서 `reserve/settle`, `goal_budget_unsettled`, `usage_logged`를 검색해 task-0243 기록(비범위로 언급) 외에는 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL` 상태 task 없음 |
| 승인 범위 | TODO 등록만. 구현, 브랜치·worktree, Start, 봇 재시작, push는 승인되지 않았다 |

## Owner 결정 (원문, task 등록 승인)

```text
[Manager 질문]
이 보완본으로 task-0244를 등록할까요?

[Owner 답]
task 등록 승인해
```

질문 바로 앞의 보고는 사용량 기록 대조 조건을 "첫 예약 이후 이 목표의 Worker·Reviewer 사용량 줄 수가 usage_logged=true 정산 수와 정확히 같을 때만 통과"로 바꾸고, 호출 id가 없어 개수만 비교한다는 한계를 문서에 적겠다고 한 2단계 등록안 보완본이었다. 등록 승인을 받으면 task 기록만 만들고 구현은 별도의 범위 승인 뒤에 시작한다고 했다.

## Owner 결정 (원문, 2단계 정책)

목표 예산 2단계 범위안과 등록안을 다듬는 중 Owner가 정한 결정이다. 모두 이 세션 대화에 Owner가 보낸 원문이다.

```text
추천대로 1~6 확정, 등록안 작성해
```

위 "1~6"은 그 앞 범위안의 추가 결정 항목이며, 추천은 다음과 같았다: 1 호출 비용은 센트로 올림해 정수 센트로 확정, 2 실제 비용이 예약액보다 크면 실제 비용으로 확정하고 초과분은 status에 보임, 3 장부가 없는 목표 task는 첫 호출 전에 `goal_budget_required`로 막음, 4 사용량 기록 실패 차단은 목표 task에만 적용, 5 실행 중 장부 잠금 대기는 최대 5초, 6 이번 단계에서 status 예산 줄을 실제 사용액으로 바꿈.

```text
1. 사용량 기록 실패가 발생하면 해당 실행의 다음 AI 호출을 차단합니다.
2. `/go resume` 등으로 새 실행이 시작되더라도, 이전 실행의 사용량 기록 실패가 해결되지 않았다면 AI 호출을 허용하면 안 됩니다.
3. 봇이 재시작되어도 동일한 안전성이 유지되어야 합니다.
4. settle 기록 실패로 미정산 reserve가 남은 경우에는 기존 정책대로 예약액을 사용액으로 계산해야 합니다.
5. 기록 실패를 단순히 메모리상의 `RunGate` 상태로만 관리해서는 안 됩니다. 재시작 후에도 확인할 수 있는 영속적인 처리 방법을 검토해 주세요.
6. 실제 사용량 기록과 예산 장부의 정합성이 확인되지 않는 경우에는 안전하게 호출을 차단해야 합니다.
7. 자동으로 장부를 수정하거나 실패 기록을 삭제하는 복구 기능은 추가하지 마세요. 복구는 별도 Owner 판단으로 진행합니다.
```

```text
단, 이번 task의 기존 범위와 변경 파일을 불필요하게 확대하지 마세요. 기존 사용량 기록 형식도 변경하지 마세요.
```

```text
따라서 첫 예약 시각 이후 해당 목표의 Worker·Reviewer 사용량 줄 수와 `usage_logged=true` 정산 수가 정확히 같아야 통과하도록 하는 것이 더 안전합니다.
다만 기존 사용량 기록 형식에 호출 ID가 없으므로 완벽한 개별 호출 대조는 아닙니다. 이 한계는 문서에 명시해야 합니다.
```

이전에 확정한 목표 예산 정책(task-0243 기록의 "Owner 결정 (원문, 목표 예산 정책)" 블록: 호출 사이 검사, 이미 시작한 호출은 완료, reserve/settle 기준 사용액, Worker $0.60·Reviewer $0.35, timeout·비용 미확정은 예약액 확정, 사용량 기록 실패 시 다음 호출 차단, 자동 재개 없음, 우회 명령 없음, `/work` 제외)은 그대로 적용한다.

## 범위안 (등록 시점, 구현 전 범위 승인 필요)

### A. 장부 이벤트 (`orchestrator/worker/goal_budget.py`)

- `reserve`: `call_id`(uuid4 hex), `task_id`, `stage`(worker 또는 reviewer), `amount_cents`(60 또는 35).
- `settle`: `call_id`, `outcome`(ok, error, timeout, unknown), `cost_usd`(원래 값 또는 null), `charged_cents`, `usage_logged`(true/false). 비용이 있으면 센트로 올림해 확정하고, null·시간 초과·unknown이면 예약액으로 확정한다. 실제 비용이 예약액보다 크면 실제 비용으로 확정한다.
- 읽기 검사: settle은 정산되지 않은 reserve 하나만 가리킨다. 같은 call_id의 reserve나 settle이 두 번이면, 또는 정해진 키·범위를 벗어나면 손상이다.
- 사용액 = settle의 `charged_cents` 합 + 정산 없는 reserve의 `amount_cents` 합. 잔여 = 예산 − 사용액.

### B. 실행 검사 객체 (`goal_budget.RunGate`)

- `before(stage)`: 장부 잠금을 0.2초 간격으로 최대 5초 기다린다(못 잡으면 `goal_budget_busy`). 잠근 채로 장부와 실제 사용량 기록을 다시 읽고 이 순서로 검사한다: 장부 없음 `goal_budget_required`, 장부 손상 `goal_budget_ledger_invalid`, `usage_logged=false` 정산이 있음 `goal_budget_usage_log_failed`, 정산 없는 예약이 있음 `goal_budget_unsettled_call`, 사용량 기록 대조 불가·불일치 `goal_budget_usage_unverified`, 사용액 + 이번 예약액 > 예산 `goal_budget_exhausted`, reserve 쓰기 확인 실패 `goal_budget_ledger_write_failed`(호출 안 함). 통과하면 reserve를 쓴다.
- 사용량 기록 대조: 사용량 기록 파일이 없거나 읽을 수 없거나 너무 크면, 또는 읽지 못한 줄이 있으면 대조 불가다. 첫 예약 시각 이후 `goal_id`가 이 목표이고 `stage`가 worker 또는 reviewer인 줄(시간 초과 줄 포함, 팀장 줄 제외) 수가 `usage_logged=true` 정산 수와 정확히 같을 때만 통과한다. 사용량 기록에 호출 id가 없어 줄과 예약을 하나하나 짝짓지 못하고 개수만 비교한다는 한계를 SOP와 이 기록에 적는다.
- `after(ticket, cost, timed_out, usage_logged)`: 호출 함수의 `finally`에서 불러 settle을 쓴다. 예외로 끝난 호출은 `outcome=unknown`, `usage_logged=false`. settle 쓰기가 실패하면 예약만 남아 다음 `before`가 `goal_budget_unsettled_call`로 막는다. 같은 실행 안의 메모리 표시는 보조로만 쓴다.
- 차단을 풀거나 장부·사용량 기록을 고치는 기능은 없다. 증액과 approve는 그대로 동작하고 차단은 AI 호출에만 적용된다.

### C. `orchestrator/worker/claude_worker.py` (`goal_budget`을 import하지 않음)

- contextvar `_ACTIVE_CALL_GATE`, 진입점 `run_pipeline`·`revise_candidate`·`recheck_candidate`·`run_report`의 `call_gate=None` 인자.
- `_run_worker`·`_run_reviewer`·`_run_report_worker`: 호출 직전 `before`, 거절되면 `StageFailure(stage, 사유)`, 호출 뒤 `finally`에서 `after`.
- `_append_usage_line`·`_note_usage`·`_note_timeout`이 줄을 끝까지 썼는지 돌려준다(예외도 실패). 사용량 기록 형식은 그대로다.
- gate가 없으면 지금 동작과 같다.

### D. `adapters/discord/bot_minimal.py`

- `_run_worker_job`: `goal_brief`가 있을 때만 `RunGate(GOAL_BUDGET_DIR, goal_id, task_id, REPO_ROOT, claude_worker.USAGE_LOG)`를 넘긴다. accept와 목표 없는 task에는 넘기지 않는다.
- 실패 응답 안내: 예산 부족은 증액 뒤 수정 task는 `/go <task> resume`, 읽기 전용은 `/go <task>`, recheck는 `/go <task> recheck`. 사용량 기록 실패·미정산 예약·대조 불일치는 "자동 복구 없음 · Owner 판단 필요"이며 다음 명령 안내가 없다.
- status 예산 줄: "사용 $x(정산 $a, 미확정 n회 $b) · 남음 $c", 예약액 초과분, 차단 사유. 팀장 비용 제외 문구는 그대로다.

### E. 상태

새 상태 없음. 일반 실행·revise·읽기 전용 보고는 FAILED(기록 `stage:사유`), recheck는 NEEDS_APPROVAL 유지. candidate, worktree, revise 지시는 지금 실패 처리대로 보존된다.

### F. 바꾸지 않는 것

`_run_go`와 실행 전 차단(3단계), `/work`, 팀장 호출(`claude_lead.py`), 사용량 기록 형식과 `_goal_usage`, approve·budget 명령의 동작, task 모델, Console, master-plan.

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/goal_budget.py`(reserve·settle, 사용액, RunGate, 사용량 기록 대조, 잠금 대기), `orchestrator/worker/claude_worker.py`(gate contextvar와 진입점 인자, 세 호출 함수의 before·after, 사용량 쓰기 결과 반환만), `adapters/discord/bot_minimal.py`(`_run_worker_job`의 gate, 실패 안내, status 예산 줄), `orchestrator/worker/run_smoke_tests.py`, `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1 목표 예산 문단), 이 task 기록 |
| deny | `_run_go`, 실행 전 차단, `orchestrator/worker/claude_lead.py`, `/work`, 사용량 기록 형식, task 모델, Console, master-plan, `docs/master-plan-history.md`, 다른 task 기록, 실제 사용량 기록·reports·계획 파일·운영 예산 장부, `jarvis.bat`, `.env`, push, 봇 재시작 |

## 테스트 항목 (등록 시점)

- 정상: 모든 호출이 reserve→settle 짝이고 사용액이 비용 올림 센트 합과 같다.
- 경계: 잔여 $0.60이면 Worker 통과·$0.59면 `goal_budget_exhausted`, Reviewer는 $0.35·$0.34.
- 호출 사이 차단: Reviewer 직전, repair Worker 직전, 무효 리뷰 재시도 직전에 멈추면 직전 결과가 보존되고 FAILED. 증액 뒤 resume으로 이어가고 자동 재개 없음.
- 비용: null·시간 초과·예외는 예약액 확정, 예약액보다 큰 실제 비용은 그대로 확정하고 초과분 표시, 정산 없는 예약은 예약액으로 계산.
- 사용량 기록 실패의 영속 차단: 사용량 쓰기 실패 뒤 다음 호출이 막히고, 새 bot 모듈 상태(메모리 표시 없음)의 새 실행과 resume도 첫 호출 전에 `goal_budget_usage_log_failed`. 사용량 응답 파싱 예외 호출도 `usage_logged=false` 정산과 차단.
- 정산 실패: 예약만 남고 다음 실행이 `goal_budget_unsettled_call`로 막히며 예약액이 사용액에 들어간다.
- 대조: 줄 수가 정산 수와 같으면 통과, 한 줄 적거나 많으면(같은 줄 중복, 같은 goal id 줄 추가) `goal_budget_usage_unverified`, 사용량 기록 없음·읽지 못한 줄도 같은 사유, 첫 예약 시각 앞의 줄은 세지 않음.
- 차단된 목표에서 증액은 기록되지만 차단은 유지되고, 장부와 사용량 기록은 바뀌지 않는다.
- 장부: reserve 쓰기 실패면 호출 0회, 중복 settle·짝 없는 settle·같은 call_id 두 번은 손상, 잠금이 5초 안에 풀리면 계속·아니면 `goal_budget_busy`.
- 실행 종류: recheck는 대기 유지, revise는 지시 보존, 읽기 전용은 FAILED, 장부 없는 목표 task는 첫 호출 전 거절.
- 영향 없음: 목표 없는 task와 `/work`는 장부를 쓰지 않고 사용량 기록 실패에도 지금처럼 진행, accept는 장부를 쓰지 않음, `claude_worker.py`와 `_run_go`에 `goal_budget`이 없다는 정적 검사 유지.
- status: 사용액·정산·미확정·잔여·초과분·차단 사유 표시, 쓰기 없음.
- 격리: 실제 사용량 기록, reports, 계획 파일, 운영 예산 장부가 전후 같다.

## 완료 조건 (등록 시점)

- 위 테스트를 포함해 Worker smoke, Discord self-check, SOP validator, preflight `--require-quotes`, Console·앱 smoke, `check_no_secrets` 통과.
- self-review → Reviewer PASS → QA PASS → Owner 최종 승인 → DONE → main ff-only 반영.
- 운영 데이터 불변을 숫자로 기록. 실제 봇 확인은 Owner의 재시작 승인 뒤 따로 하고, 그 전에는 확인하지 못한 것으로 남긴다.

## 예상 위험 (등록 시점)

- `claude_worker.py`는 안전 핵심 경로이고 모든 Worker·Reviewer 호출이 바뀐 함수를 지난다. gate가 없으면 지금과 같다는 것을 smoke로 고정한다.
- 실제 비용이 예약액보다 크면 호출 1회 몫만큼 예산을 넘을 수 있다.
- 예산 부족 뒤 resume은 Reviewer부터 다시 해 비용이 겹친다.
- 호출 도중 봇이 꺼지면 그 목표는 Owner 복구 전까지 `goal_budget_unsettled_call`로 막힌다.
- 사용량 기록에 읽지 못한 줄이 생기거나 파일이 읽기 상한(20MB)을 넘으면, 장부가 있는 모든 목표의 AI 호출이 막힌다(Owner 복구 필요).
- 같은 목표에 사용량 줄을 쓰는 다른 경로가 생기면 줄이 많아져 막힌다. 지금은 그런 경로가 없다.
- 개수만 비교하므로, 한 호출의 줄이 빠지고 같은 목표의 다른 줄이 더해져 개수가 우연히 맞는 경우는 잡지 못한다(호출 id 없음).
- 실행 중 기록이 잠금을 잡는 동안 budget 명령이 잠깐 `goal_budget_busy`가 될 수 있다.

## 다음 단계

Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다. 그 전에는 Start, 코드 변경, 브랜치·worktree 생성을 하지 않는다.
