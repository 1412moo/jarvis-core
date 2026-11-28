# task-0252-goal-budget-run-check-before-go

- id: `task-0252-goal-budget-run-check-before-go`
- title: `Goal budget check before a run starts in /go (goal budget stage 3)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-28 05:27 UTC`
- updated_at: `2026-11-28 05:27 UTC`
- summary: `목표 예산 통제 3단계. 목표 task의 /go(일반, resume, revise, recheck, 읽기 전용)가 Worker 잠금, 상태 전이, worktree 생성 전에 예산 장부와 사용량 기록을 읽기만 해 검사하고, 2단계의 영속 차단 5종이 있거나 남은 예산이 실행 유형별 최소액(첫 리뷰 결과까지의 예약액 합)보다 적으면 아무것도 바꾸지 않고 거절하며, status의 다음 명령도 같은 판정을 따른다. 2단계 호출별 검사, reserve/settle 정책, 사용량 기록 형식, /work는 바꾸지 않는다. 지금은 TODO 등록만 했고 구현은 별도의 범위 승인 뒤에 시작한다.`
- source_command: `Owner 지시: 목표 예산 3단계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `7c2ae36` (등록 시점 main HEAD. origin/main보다 23커밋 앞, 모두 task-0245~0250 기록과 코드) |
| 선행 task | task-0243(1단계) DONE, DONE checkpoint `f4f9399`가 main과 origin/main에 있음. task-0244(2단계) DONE, DONE checkpoint `50cb38f`가 main과 origin/main에 있음 |
| 대기 중인 Worker task | `memory/tasks/`에 `NEEDS_APPROVAL`·`DOING` 상태 task 없음 |
| main 추적 파일 | 변경 없음. untracked는 `jarvis.bat`, `memory/tasks/task-0251-studyroom-task-change-run-owner-approval.md` 두 개이며 그대로 둔다 |
| 중복 task | `memory/tasks/`에 task-0252 없음. 3단계를 맡은 task 없음(task-0243·0244 기록에 비범위로만 언급) |
| 승인 범위 | TODO 등록과 이 파일 하나의 main 로컬 커밋만. 구현, worktree, Start·Confirm, 봇 실행·재시작, 실제 AI 호출, push는 승인되지 않았다 |

## Owner 결정 (원문, task 등록 승인)

```text
task-0252 등록안을 승인합니다. 단, 아래 문구 한 곳만 수정한 뒤 등록해 주세요.
수정 사항
현재:
revise·recheck가 거절되면 accept·reject를 남깁니다.
수정:
revise·recheck가 예산 검사에서 거절되어도 기존 NEEDS_APPROVAL 상태와 Owner의 accept·reject 가능 여부는 유지합니다. 거절 과정에서 새로운 승인·거절 감사 기록은 작성하지 않습니다.
등록 작업 승인 범위

1. 수정된 내용을 반영해 `memory/tasks/task-0252-goal-budget-run-check-before-go.md`를 TODO로 등록합니다.
2. 등록 직전에 선행 조건을 다시 확인합니다.
   * task-0243, task-0244 DONE 및 main 반영 여부
   * NEEDS_APPROVAL 또는 DOING task 존재 여부
   * main 추적 파일의 변경 여부
3. task 기록 파일 하나만 main에 로컬 커밋합니다.
4. push하지 않습니다.
5. 구현, worktree 생성, Start/Confirm, 봇 실행·재시작, 실제 AI 호출은 하지 않습니다.
6. `jarvis.bat`과 task-0251 기록은 수정·삭제하지 않고 기존 untracked 상태를 유지합니다.

중요: 이번 승인은 task-0252의 TODO 등록만 승인한 것입니다. 구현 승인은 아닙니다.
```

질문 바로 앞의 보고는 task-0252 등록안(메타데이터, 목표, 범위안 A~E, 범위 표, 예상 변경 파일 5개, 테스트와 QA, 최종 통과 기준, 선행 조건과 별도 승인 사항, 완료와 main 반영 절차, 예상 위험)이었다. 위 수정 문구는 범위안 B의 응답 항목에 반영했다.

## Owner 결정 (원문, 3단계 정책)

목표 예산 3단계 범위안을 다듬는 중 Owner가 정한 결정이다. 모두 이 세션 대화에 Owner가 보낸 원문이다.

```text
D3-1~D3-9를 다음과 같이 결정합니다.

* D3-1: B 승인
* D3-2: B 승인
* D3-3: A 승인
* D3-4: A 승인
* D3-5: A 승인
* D3-6: A 승인
* D3-7: A 승인
* D3-8: B로 변경
   * 기존 2단계 RunGate 단위 테스트는 유지합니다.
   * `/go` 통합 테스트는 3단계의 조기 차단 결과에 맞춰 수정합니다.
   * 테스트를 위해 사전 검사를 끄는 별도 우회 경로는 만들지 않습니다.
* D3-9: A 권장. 단, 실제 봇 검증은 비용과 실행 대상에 대한 Owner의 별도 승인을 받은 후 진행합니다. 이번 결정만으로 실제 봇 실행이나 재시작을 승인하는 것은 아닙니다.
```

위 D3 항목의 선택지는 그 앞 범위안의 Owner 결정 목록이며 다음과 같았다: D3-1 사전 검사 기준 금액(A 첫 호출 예약액, B 첫 리뷰 결과까지 가는 최소액, C 최대 경로), D3-2 검사 항목(A 금액만, B 2단계 영속 차단 5종과 금액), D3-3 대상 실행 유형(A 일반·resume·revise·recheck·읽기 전용 전부, B recheck 제외), D3-4 검사 위치(A Worker 잠금 전, B 잠금 뒤), D3-5 장부 읽기(A 잠금 없이, B 장부 잠금 대기 후), D3-6 거절 사유 코드(A 영속 차단은 2단계 코드, 금액 부족만 새 코드 하나), D3-7 status 다음 명령(A 3단계에서 사전 검사와 같은 판정으로 맞춤, B 4단계로 미룸), D3-8 기존 2단계 smoke(A 사전 검사를 끈 채 유지, B 기대값을 3단계 결과로 고침), D3-9 2단계 실제 봇 확인 시점(A 3단계 구현 전 별도, B 4단계, C 생략).

```text
* D3-10: A 승인. FAILED 읽기 전용 task의 resume 안내 불일치는 3단계에서 제외하고 별도 task로 남깁니다.
* 새 금액 부족 사유 코드는 `goal_budget_run_short`로 확정합니다.
* `jarvis.bat`과 task-0251 기록은 이번 작업에서 수정·삭제하지 않습니다. 기존 untracked 상태를 유지합니다.
* task-0244의 실제 봇 검증은 별도 Owner 승인 전까지 실행하지 않습니다. task-0252 등록과 구현은 분리합니다.
```

D3-10은 status가 FAILED 읽기 전용 task에도 `/go <task-id> resume`을 보이지만 `/go`는 `resume_not_for_read_only`로 거절하는 기존 불일치(예산과 무관)를 3단계 범위에 넣을지에 대한 결정이었다(A 비범위, B 포함).

이전에 확정한 목표 예산 정책(task-0243 기록의 "Owner 결정 (원문, 목표 예산 정책)" 블록의 D-1 단계 순서, 자동 재개 없음과 Owner의 `/go <task> resume`, 우회 명령 없음, `/work` 제외, 팀장 비용 제외, 자동 복구 없음, 단계마다 별도 범위 승인)과 task-0244 기록의 "Owner 결정 (원문, 2단계 정책)" 블록(reserve/settle, 예약액 Worker $0.60·Reviewer $0.35, 영속 차단, 자동 복구 금지)은 그대로 적용한다.

## 등록 전 조사 (코드 확인, baseline `7c2ae36`)

- AI 호출은 `claude_worker`의 `_run_worker`, `_run_reviewer`, `_run_report_worker` 세 곳뿐이고 모두 `_gated_call`을 지난다. `/go`는 팀장을 부르지 않는다.
- 실행 유형별 호출 순서(W = Worker $0.60, R = Reviewer $0.35):

| 유형 | 순서 | 첫 호출 | 첫 리뷰 결과까지(D3-1 B) | 최대 경로 |
| --- | --- | --- | --- | --- |
| 일반 `/go` (TODO, FAILED 재시도) | preflight → worktree → W → scope·tests·candidate → R | W | W+R = $0.95 | W 2회 + R 4회 = $2.60 (W → R → 무효 리뷰 재시도 R → repair W → R → 재시도 R) |
| resume | 이전 변경 복사(W 없음) → R | R | R = $0.35 | W 1회 + R 4회 = $2.00 |
| revise | 승인 전이(NEEDS_APPROVAL→DOING) → W → R | W | W+R = $0.95 | W 2회 + R 4회 = $2.60 |
| recheck | R | R | R = $0.35 | R 2회 = $0.70 |
| 읽기 전용 | worktree → 보고 W 1회 | W | W = $0.60 | W 1회 = $0.60 |

  repair는 `REPAIR_BUDGET` 상한 1, 무효 리뷰 재시도는 candidate마다 1회다. `JARVIS_REPAIR_BUDGET=0`이면 일반·revise 최대는 $1.30이며 D3-1 B 기준값은 repair 설정과 관계없다.
- 지금 예산이 부족한 목표 task의 `/go`는 Worker 잠금, (FAILED→)TODO→DOING 전이와 감사, 새 attempt worktree·브랜치를 만든 뒤 첫 호출에서 FAILED가 되고, revise는 NEEDS_APPROVAL→DOING 뒤 FAILED가 되어 최종 승인 대기가 사라진다.
- `_run_go`에서 AI 호출로 이어지는 반환은 revise·recheck의 `work_started`(잠금 `bot_minimal.py:3150`)와 TODO·FAILED의 일반·resume·읽기 전용 `work_started`(잠금 `:3208`) 두 곳이다. accept는 AI 호출과 gate가 없고, reject·recover는 AI 호출이 없으며, DOING은 모든 하위 경로가 오류로 끝난다. `_run_worker_job`은 봇의 `work_started` 처리에서만 불린다(smoke 제외). `claude_worker.py`의 직접 CLI 실행은 지금도 gate가 없는 수동 경로이며 이 task의 범위가 아니다.
- `_run_go`의 오류 반환은 job 이벤트(S1)를 내지 않는다(`bot_minimal.py:6741` 부근은 `work_started`일 때만 발행).

## 범위안 (등록 시점, 구현 전 범위 승인 필요)

### A. 장부 모듈 (`orchestrator/worker/goal_budget.py`)

- 읽기 전용 `run_check(budget_dir, goal_id, repo_root, usage_log, run_kind)`: `read_ledger` → `call_block` → `budget − spent_cents`와 필요액 비교. (사유, 상세, 필요액, 남은 예산)을 돌려준다. 쓰기, 잠금, 폴더 생성이 없고 예외를 던지지 않는다(검사할 수 없으면 거절).
- 실행 유형별 단계: `modify`·`revise` = worker+reviewer($0.95), `resume`·`recheck` = reviewer($0.35), `report` = worker($0.60). 필요액은 `RESERVE_CENTS`의 합이며 새 금액 상수는 없다.
- 금액 부족은 `goal_budget_run_short`. 영속 차단은 2단계 코드 `goal_budget_required`, `goal_budget_ledger_invalid`, `goal_budget_usage_log_failed`, `goal_budget_unsettled_call`, `goal_budget_usage_unverified`를 그대로 쓴다.
- `RunGate`, reserve/settle, 읽기 규칙, 2단계 사유 코드의 의미는 바꾸지 않는다.

### B. `/go` (`adapters/discord/bot_minimal.py`의 `_run_go`)

- 지점 A: 일반, resume, 읽기 전용. 선행 task 검사 뒤, `_acquire_worker_locks()` 전. 지점 B: revise, recheck. `goal_error` 검사 뒤, 잠금 전. goal brief가 있을 때만 검사한다.
- 유형 판정 순서는 mode → 읽기 전용(제목) → resume → 일반(`_run_worker_job`과 같음). 기존 거절 코드의 우선순위는 그대로다.
- 거절은 오류 payload(사유, goal_id, 필요액, 남은 예산)뿐이다. 상태 전이, Worker 잠금, worktree·브랜치·attempt 번호, 실행 표지, 감사 기록, S1 이벤트, AI 호출이 없다.
- 응답: 금액 부족이면 증액 명령과 "Owner가 같은 `/go` 명령을 다시 보냄"(자동 재개 없음). 영속 차단이면 "자동 복구 없음 · Owner 판단 필요"이며 AI 호출을 하는 다음 명령을 보이지 않는다. revise·recheck가 예산 검사에서 거절되어도 기존 NEEDS_APPROVAL 상태와 Owner의 accept·reject 가능 여부는 유지한다. 거절 과정에서 새로운 승인·거절 감사 기록은 작성하지 않는다.

### C. status (`_goal_budget_next` 주변)

- TODO(선행 task 모두 DONE)는 제목으로 유형(일반 $0.95, 읽기 전용 $0.60)을 판정해 `run_check`로 검사한다.
- FAILED는 `/go <task-id>`와 `/go <task-id> resume`을 따로 판정한다. 둘 다 통과하면 지금처럼 둘 다, resume만 통과하면 resume만 보이고 "다시 실행은 $0.95 필요"를 적고, 둘 다 거절되면 증액 명령을 먼저 보인다.
- 차단, 장부 없음, 손상은 지금 규칙 그대로다. NEEDS_APPROVAL(accept·reject)과 DOING(기다림·recover)은 AI 호출이 없어 그대로다. 새 표시 줄은 없다.
- status와 `/go`는 같은 유형 판정 helper와 `run_check`를 쓴다. 읽는 시점이 달라 결과가 다르면 `/go`의 판정이 우선한다.
- FAILED 읽기 전용 task의 resume 안내 불일치는 바꾸지 않는다(D3-10, 별도 task).

### D. SOP §10.1

- "실행 전 예산(task-0252, 3단계)" 문단을 더하고, 1단계 문단의 "실행 전 차단은 3단계다"를 현재형으로 고친다.

### E. 바꾸지 않는 것

아래 범위 표의 deny 행.

## 범위 (등록 시점, 구현 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/goal_budget.py`, `adapters/discord/bot_minimal.py`, `orchestrator/worker/run_smoke_tests.py`, `docs/jarvis-multi-agent-sop-v0.1.md`, `memory/tasks/task-0252-goal-budget-run-check-before-go.md` |
| deny | `orchestrator/worker/claude_worker.py`, `RunGate`·reserve/settle·2단계 사유 코드의 의미, 사용량 기록 형식, `orchestrator/worker/claude_lead.py`, `/work`, accept·reject·recover, FAILED 읽기 전용 resume 안내(D3-10), task 모델, Console, `orchestrator/core-daemon/`, master-plan, `docs/master-plan-history.md`, 다른 task 기록(task-0244 실사용 절 포함), 실제 사용량 기록·reports·계획 파일·운영 예산 장부, `jarvis.bat`, task-0251 기록, `.env`, 테스트용 사전 검사 우회 경로, push, 봇 재시작, 실제 AI 호출 |

## 예상 변경 파일 (등록 시점)

| 파일 | 변경 |
| --- | --- |
| `orchestrator/worker/goal_budget.py` | `run_check`, 실행 유형별 단계, `goal_budget_run_short` |
| `adapters/discord/bot_minimal.py` | `_run_go` 지점 A·B, 거절 응답 문구, status 다음 명령, self-check suite 검사 하나 |
| `orchestrator/worker/run_smoke_tests.py` | 새 검사 묶음, `/go` 통합 검사 기대값 수정, 정적 검사 분리 |
| `docs/jarvis-multi-agent-sop-v0.1.md` | §10.1 3단계 문단과 1단계 문단의 한 문장 |
| 이 task 기록 | 진행 기록 |

## 테스트 항목 (등록 시점)

- 유지: RunGate·`_gated_call` 단위 검사(`run_smoke_tests.py`의 `goal_budget_call_flow` 앞부분)는 바꾸지 않는다.
- `/go` 통합 검사 기대값 수정(D3-8 B, 예상): 장부 없는 목표는 `/go`가 `goal_budget_required`로 거절하고 TODO 유지. $0.60 예산은 `goal_budget_run_short`(필요 $0.95)로 거절하고 상태 유지. 증액은 아무것도 시작하지 않고 Owner가 다시 보낸 `/go`가 장부를 거쳐 실행. 사용량 기록 실패 뒤 resume은 `/go`에서 거절, FAILED 유지, worktree 없음. 대조 불가 recheck와 예산 부족 revise는 `/go`에서 거절하고 NEEDS_APPROVAL 유지(revise 지시 저장 없음). $0.50 읽기 전용은 `goal_budget_run_short`(필요 $0.60). $1.00(repair 직전 멈춤)과 $1.20(무효 리뷰 재시도 직전 멈춤) 시나리오는 그대로 통과해야 하며 `/go`를 거친 2단계 회귀 확인이다.
- 경계: 필요액과 같으면 통과, 1센트 적으면 거절(일반·revise 95/94, resume·recheck 35/34, 읽기 전용 60/59).
- 상태 불변 측정: task 파일 바이트와 상태, 다음 `/go`가 `worker_busy`가 아님, `git worktree list`, attempt 폴더 수, 브랜치 목록, 장부 바이트, `goal-budgets` 폴더와 잠금 파일 존재 여부, 사용량 기록 바이트, 감사 기록 줄 수, 가짜 claude 호출 0회.
- 영속 차단 5종 각각의 `/go` 거절과 응답(AI 호출 명령 없음, revise·recheck 거절 뒤 NEEDS_APPROVAL과 accept·reject 가능 유지, 새 승인·거절 감사 기록 없음).
- 지점 A·B 각각의 거절, 기존 거절이 먼저인 순서.
- 영향 없음: accept, reject, recover, `/work`, 목표 없는 task, status의 쓰기 없음.
- status 일치: TODO 일반·읽기 전용, FAILED 세 경우(둘 다 통과, resume만 통과, 둘 다 거절), 차단, 장부 없음, 손상. 각 사례에서 status가 보인 명령을 실제 `/go`로 보냈을 때 판정이 같다.
- 정적 검사: `claude_worker.py`에 `goal_budget` 없음 유지. `_run_go`에는 `run_check`만 있고 `take_lock`, `RunGate`, `append`, `set_budget`이 없다. 사전 검사를 끄는 경로(env, 인자, 전역 플래그)가 없다.
- 격리: `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 두고 실제 reports 폴더 수, 사용량 기록 줄 수, 계획 파일 수, 운영 예산 장부 폴더 없음이 전후 같다.

## QA (등록 시점)

- 저장소 밖 새 detached worktree를 exact candidate에 둔다. 실행 전 HEAD = candidate, 작업 트리 깨끗(ignored 포함), 변경 파일이 owned 안, `jarvis.bat`이 트리에 없음.
- `git diff --check`, preflight `--require-quotes`, SOP validator, Console `--self-test`·smoke, discord-intake smoke, Discord `--self-check-suite`, Daily AI Radar·Studyroom·Research Council smoke, `check_no_secrets.py`, Worker smoke(임시 경로).
- 실제 claude 호출, 실제 봇 실행, push, 봇 재시작은 하지 않는다.

## 최종 통과 기준 (등록 시점)

1. 위 테스트 항목과 QA 묶음이 모두 통과한다(Worker smoke `failed=0`).
2. 거절된 `/go`는 상태 불변 측정 항목이 모두 전후 같다.
3. 필요액 경계가 범위안 A의 금액과 1센트 단위로 일치한다.
4. status 다음 명령이 모든 사례에서 실제 `/go` 판정과 같다.
5. RunGate 단위 검사를 고치지 않았고 사전 검사 우회 경로가 없다.
6. 변경 파일은 owned 다섯뿐이고 `jarvis.bat`과 task-0251 기록은 untracked 그대로다.
7. self-review → Reviewer PASS(exact candidate) → QA PASS. Docs는 SOP 변경이 candidate에 들어 있어 `not_required` 예정.
8. 운영 데이터 불변을 숫자로 기록하고, 실제 봇 동작은 확인하지 못한 것으로 남긴다.

## 선행 조건과 별도 Owner 승인 사항

- 구현 시작 전: task-0243·0244 DONE과 main 반영(등록 시 확인함), `NEEDS_APPROVAL`·`DOING` task 없음과 main 추적 파일 무변경(구현 시작 때 다시 확인).
- 각각 별도 승인: (1) 구현 범위 승인(baseline, worktree, Start, 구현), (2) task-0244 실제 봇 확인(대상 목표·비용·봇 사용, D3-9. 하지 않으면 미확인으로 남김), (3) 범위 확대나 deny 파일 변경(즉시 escalation), (4) repair·retry 예산 증액, (5) 최종 승인, (6) push, (7) 봇 재시작과 3단계 실사용 확인, (8) D3-10 후속 task 등록.
- 기준선(구현 승인 뒤 확정): baseline = 구현 시작 시점 main HEAD(이 등록 커밋), `retry_budget=1`, `repair_budget=1`, `repair_count=0`, 저장소 밖 worktree `jarvis-core-worktrees/task-0252-goal-budget-run-check`, 브랜치 `work/task-0252-goal-budget-run-check`. `bot_minimal.py`가 안전 핵심 경로라 수동 SOP로 진행한다.

## 완료와 main 반영 절차 (등록 시점)

1. 구현 범위 승인 → baseline 확정, worktree 생성, Console Start Preview 확인 뒤 Confirm(TODO → DOING).
2. 구현 → Implementer 검증 → `/jarvis-self-review` 반영 → candidate commit → Reviewer. finding이면 budget 안에서 repair하고 candidate가 바뀌면 Reviewer부터 다시 한다.
3. fresh worktree QA. 실패하면 repair 뒤 Reviewer → QA.
4. Manager 요약(원문 인용 대조) 뒤 Owner에게 결과 보고.
5. Owner 최종 승인 → Record Completion Evidence → Console Complete(DOING → DONE) → DONE checkpoint 커밋 → main ff-only 반영.
6. history 한 줄, push, 봇 재시작, 실제 봇 확인은 각각 따로 승인받는다.

## 예상 위험 (등록 시점)

- D3-1 B 기준은 지금이라면 시작은 되었을 실행을 거절한다(의도한 동작 변화).
- 사전 검사를 통과해도 실제 비용이 예약액보다 크면 실행 중 멈출 수 있다(2단계가 처리).
- 잠금 없이 읽어 쓰는 중인 줄을 손상으로 보고 거절할 수 있다. 상태가 바뀌지 않아 다시 보내면 된다.
- 사용량 기록(최대 20MB)을 이벤트 루프에서 읽는다(지금 status와 같다).
- status와 `/go`의 읽는 시점이 달라 결과가 엇갈릴 수 있고 `/go` 판정이 우선한다.
- `/go` 통합 smoke 7개 안팎의 기대값을 고쳐야 한다.

## 다음 단계

Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다. 그 전에 task-0244 실제 봇 확인을 할지는 Owner가 따로 정한다.
