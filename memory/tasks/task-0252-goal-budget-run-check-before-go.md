# task-0252-goal-budget-run-check-before-go

- id: `task-0252-goal-budget-run-check-before-go`
- title: `Goal budget check before a run starts in /go (goal budget stage 3)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-28 05:27 UTC`
- updated_at: `2026-11-29 12:06 UTC`
- summary: `목표 예산 통제 3단계. 목표 task의 /go(일반, resume, revise, recheck, 읽기 전용)가 Worker 잠금, 상태 전이, worktree 생성 전에 예산 장부와 사용량 기록을 읽기만 해 검사하고, 2단계의 영속 차단 5종이 있거나 남은 예산이 실행 유형별 최소액(첫 리뷰 결과까지의 예약액 합)보다 적으면 아무것도 바꾸지 않고 거절하며, status의 다음 명령도 같은 판정을 따른다. 2단계 호출별 검사, reserve/settle 정책, 사용량 기록 형식, /work는 바꾸지 않는다.`
- completion_evidence: `candidate f2b612604d2f942737d7daeb435a8e53be3a06ba (repair 0). Reviewer minor finding (smoke diff too large to read) accepted by the Owner under SOP 8 after a full-diff check showed no change in the RunGate unit tests. QA PASS in a fresh detached worktree (preflight with quotes, SOP validator, no-secrets, Console, intake, Discord self-check, Radar, Studyroom, Research Council, Worker smoke 990/0 on temp paths, ops data unchanged). Owner final approval. Live bot check not done.`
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

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `26fd18ae715b9bb6a5f9561d88032165db1d8541` (구현 시작 시점 main HEAD, 등록 커밋. origin/main보다 24커밋 앞, 미push) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=1`, `repair_count=0` (SOP §5 기본값) |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0252-goal-budget-run-check`, 브랜치 `work/task-0252-goal-budget-run-check`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 구현 범위 승인)

```text
task-0252 구현 범위 승인, 진행해
```

질문 바로 앞의 보고는 task-0252를 TODO로 등록하고 main에 로컬 커밋 `26fd18a`로 남겼다고 알렸고, 다음에 Owner가 정할 것으로 구현 범위 승인(승인되면 baseline을 이 등록 커밋으로 정하고 저장소 밖 worktree에서 Start), 그 전에 task-0244 실제 봇 확인을 할지(대상 목표와 비용의 별도 승인), D3-10 후속 task 등록 여부를 들었다. Manager는 이 승인을 그 보고가 가리킨 이 기록의 범위안 A~E, 범위 표, 예상 변경 파일, 테스트 항목, QA, 최종 통과 기준을 따르는 구현 승인으로 읽었고, task-0244 실제 봇 확인, 봇 재시작, push, D3-10 후속 task는 포함하지 않는 것으로 보았다(Manager 해석. Owner 원문은 위 블록 한 줄뿐이다).

## Start

선행 조건을 다시 확인했다(task-0243·0244 DONE, `NEEDS_APPROVAL`·`DOING` task 없음, main 추적 파일 변경 없음). main 체크아웃에서 baseline에 worktree와 브랜치를 만들고, worktree에서 Console 모듈의 Start Preview(`preview_task_transition`, TODO → DOING, 실행 없음)를 확인한 뒤 `START TASK`로 Confirm(`confirm_task_transition`)했다. 서버는 띄우지 않았다. 그 뒤 summary에서 등록 단계 문장을 빼고 본문을 적었다.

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

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 구현 범위 승인) | "task-0252 구현 범위 승인, 진행해" | 구현 승인. Owner 원문은 이 한 줄이고, 범위는 Manager 해석으로 질문 바로 앞 보고(등록 커밋 `26fd18a`, baseline은 그 커밋, 저장소 밖 worktree)가 가리킨 범위안 A~E, 범위 표, 예상 변경 파일, 테스트 항목, QA, 최종 통과 기준. 변경 파일은 owned 다섯뿐이다(`goal_budget.py`, `bot_minimal.py`, `run_smoke_tests.py`, SOP §10.1, 이 기록). 범위안과 다른 해석은 구현 절 Manager 해석 다섯 줄이다. Owner 최종 승인, DONE, main 반영은 보고 뒤 Owner가 정한다. 그 보고가 별도 결정으로 든 task-0244 실제 봇 확인과 D3-10 후속 task는 하지 않았다 |
| A2 | Owner 결정 (원문, task 등록 승인) | "task-0252 등록안을 승인합니다." | 등록 승인. TODO 등록만 했다(main 커밋 `26fd18a`) |
| A3 | Owner 결정 (원문, task 등록 승인) | "단, 아래 문구 한 곳만 수정한 뒤 등록해 주세요." | 수정은 A5·A6 한 곳뿐이다 |
| A4 | Owner 결정 (원문, task 등록 승인) | "revise·recheck가 거절되면 accept·reject를 남깁니다." | 바꾸기 전 문구(인용). 범위안 B에는 남기지 않았다 |
| A5 | Owner 결정 (원문, task 등록 승인) | "revise·recheck가 예산 검사에서 거절되어도 기존 NEEDS_APPROVAL 상태와 Owner의 accept·reject 가능 여부는 유지합니다." | 범위안 B 응답 항목에 그대로 적었다(등록 승인 블록 아래 Manager 기록). 구현: 지점 B의 거절은 `_acquire_worker_locks` 전에 돌아가 상태·기록·잠금을 바꾸지 않고, 응답이 NEEDS_APPROVAL과 accept·reject가 거절 전과 같다고 보인다. smoke "run check: a recheck short of a Reviewer call is refused and the wait stays as it is", "run check: a revise a cent short is refused; the wait, accept and reject stay and no instruction is kept", 그 뒤 "run check: accept makes no AI call and is not checked, with nothing left" |
| A6 | Owner 결정 (원문, task 등록 승인) | "거절 과정에서 새로운 승인·거절 감사 기록은 작성하지 않습니다." | 거절은 `_audit_owner_approval`·`_audit_execution_result`를 부르지 않는다. smoke `snapshot`이 승인 감사 호출 수를 전후로 비교한다 |
| A7 | Owner 결정 (원문, task 등록 승인) | "등록 작업 승인 범위" | 아래 A8~A16의 머리말. 조건 없음 |
| A8 | Owner 결정 (원문, task 등록 승인) | "수정된 내용을 반영해 `memory/tasks/task-0252-goal-budget-run-check-before-go.md`를 TODO로 등록합니다." | 등록 커밋 `26fd18a`가 이 파일 하나를 TODO로 만들었다 |
| A9 | Owner 결정 (원문, task 등록 승인) | "등록 직전에 선행 조건을 다시 확인합니다." | 등록 시 확인 표에 적었다 |
| A10 | Owner 결정 (원문, task 등록 승인) | "task-0243, task-0244 DONE 및 main 반영 여부" | 등록 시 확인 표의 선행 task 행. 구현 시작 때 다시 확인했다(Start 절) |
| A11 | Owner 결정 (원문, task 등록 승인) | "NEEDS_APPROVAL 또는 DOING task 존재 여부" | 등록 시와 Start 때 모두 없음 |
| A12 | Owner 결정 (원문, task 등록 승인) | "main 추적 파일의 변경 여부" | 등록 시와 Start 때 모두 변경 없음 |
| A13 | Owner 결정 (원문, task 등록 승인) | "task 기록 파일 하나만 main에 로컬 커밋합니다." | `26fd18a`는 이 파일 하나다 |
| A14 | Owner 결정 (원문, task 등록 승인) | "push하지 않습니다." | push하지 않았다. 이번 구현에서도 하지 않았다 |
| A15 | Owner 결정 (원문, task 등록 승인) | "구현, worktree 생성, Start/Confirm, 봇 실행·재시작, 실제 AI 호출은 하지 않습니다." | 등록 단계에서는 하지 않았다. 구현, worktree, Start/Confirm은 A1의 구현 승인 뒤에 했다. 봇 실행·재시작과 실제 AI 호출은 하지 않았다 |
| A16 | Owner 결정 (원문, task 등록 승인) | "`jarvis.bat`과 task-0251 기록은 수정·삭제하지 않고 기존 untracked 상태를 유지합니다." | 두 파일은 main에서 untracked 그대로이고 worktree에는 없다. 변경 파일 목록에 없다 |
| A17 | Owner 결정 (원문, task 등록 승인) | "중요: 이번 승인은 task-0252의 TODO 등록만 승인한 것입니다." | 등록 승인의 범위. 구현은 A1 뒤에 시작했다 |
| A18 | Owner 결정 (원문, task 등록 승인) | "구현 승인은 아닙니다." | A17과 같다 |
| A19 | Owner 결정 (원문, 3단계 정책) | "D3-1~D3-9를 다음과 같이 결정합니다." | A20~A33의 머리말. 각 선택지의 뜻은 블록 아래 Manager 기록(그 앞 범위안의 결정 목록)대로 읽었다. 이전 정책(task-0243·0244 정책 블록)도 그대로 지켰다: D-1 순서(3단계만 함), 자동 재개 없음(증액은 아무것도 시작하지 않음, smoke "run check: a raise starts nothing by itself"), 우회 명령 없음(A30), `/work` 제외(goal brief 없는 task는 검사하지 않음), 자동 복구 없음(거절은 아무것도 쓰지 않음), reserve/settle·예약액 무변경 |
| A20 | Owner 결정 (원문, 3단계 정책) | "D3-1: B 승인" | 첫 리뷰 결과까지의 최소액: `RUN_STAGES`와 `run_need_cents`(modify·revise 95, resume·recheck 35, report 60). smoke "run check: the need of each kind is its first review's reserves", "a cent below the need is short and the need itself passes, for every kind" |
| A21 | Owner 결정 (원문, 3단계 정책) | "D3-2: B 승인" | `run_check`가 `call_block`(2단계 차단 다섯)을 먼저 보고 금액을 본다. smoke "run check: each stage 2 block refuses a run before it starts"와 `/go`의 unsettled·ledger_invalid·usage_log_failed·usage_unverified·required 거절 |
| A22 | Owner 결정 (원문, 3단계 정책) | "D3-3: A 승인" | 다섯 유형 모두 `_go_run_kind`로 판정해 검사한다(지점 A: modify, resume, report. 지점 B: revise, recheck) |
| A23 | Owner 결정 (원문, 3단계 정책) | "D3-4: A 승인" | 두 지점 모두 `_acquire_worker_locks()` 바로 앞. smoke의 `lock_free()` 확인 |
| A24 | Owner 결정 (원문, 3단계 정책) | "D3-5: A 승인" | `run_check`는 `read_ledger`만 쓰고 잠금·쓰기·폴더 생성이 없다. smoke "run check: a goal without a ledger is refused and no folder is made", "run check: it reads only and has no switch to turn it off" |
| A25 | Owner 결정 (원문, 3단계 정책) | "D3-6: A 승인" | 2단계 차단은 그 코드 그대로, 금액 부족만 `goal_budget_run_short`(A36) |
| A26 | Owner 결정 (원문, 3단계 정책) | "D3-7: A 승인" | `_goal_run_check_next`가 같은 `run_check`로 status 다음 명령을 판정한다. smoke "run check: status names the raise before that /go", "with a Reviewer call left status names resume alone and a plain /go is refused", "with nothing left status names the raise and both /go are refused with nothing changed", "with a whole run left status names both as before" |
| A27 | Owner 결정 (원문, 3단계 정책) | "D3-8: B로 변경" | A28~A30 |
| A28 | Owner 결정 (원문, 3단계 정책) | "기존 2단계 RunGate 단위 테스트는 유지합니다." | RunGate·`_gated_call` 단위 검사는 바꾸지 않았다 |
| A29 | Owner 결정 (원문, 3단계 정책) | "`/go` 통합 테스트는 3단계의 조기 차단 결과에 맞춰 수정합니다." | `goal_budget_call_flow`의 `/go` 통합 검사 일곱 개의 기대값을 3단계 결과로 고쳤다(구현 절) |
| A30 | Owner 결정 (원문, 3단계 정책) | "테스트를 위해 사전 검사를 끄는 별도 우회 경로는 만들지 않습니다." | 우회 경로는 없다. 정적 검사 "run check: /go asks the budget only through run_check and has no switch to skip it"(환경 변수·잠금·쓰기 없음, `_run_go`의 호출 두 곳) |
| A31 | Owner 결정 (원문, 3단계 정책) | "D3-9: A 권장." | 2단계 실제 봇 확인을 3단계 구현 전에 하는 안. A32·A33의 조건 때문에 이번에는 하지 않았다 |
| A32 | Owner 결정 (원문, 3단계 정책) | "단, 실제 봇 검증은 비용과 실행 대상에 대한 Owner의 별도 승인을 받은 후 진행합니다." | 별도 승인이 없어 실제 봇 확인을 하지 않았다 |
| A33 | Owner 결정 (원문, 3단계 정책) | "이번 결정만으로 실제 봇 실행이나 재시작을 승인하는 것은 아닙니다." | 봇 실행·재시작을 하지 않았다 |
| A34 | Owner 결정 (원문, 3단계 정책) | "D3-10: A 승인." | A35 |
| A35 | Owner 결정 (원문, 3단계 정책) | "FAILED 읽기 전용 task의 resume 안내 불일치는 3단계에서 제외하고 별도 task로 남깁니다." | 불일치의 내용은 블록 아래 Manager 기록(status는 resume을 보이고 `/go`는 `resume_not_for_read_only`로 거절)이다. `_goal_run_check_next`는 FAILED 읽기 전용 task의 `/go`만 판정하고 기존 resume 안내 문구는 그대로 둔다. 후속 task는 등록하지 않았다(별도 승인) |
| A36 | Owner 결정 (원문, 3단계 정책) | "새 금액 부족 사유 코드는 `goal_budget_run_short`로 확정합니다." | `goal_budget.RUN_SHORT = "goal_budget_run_short"` |
| A37 | Owner 결정 (원문, 3단계 정책) | "`jarvis.bat`과 task-0251 기록은 이번 작업에서 수정·삭제하지 않습니다." | A16과 같다 |
| A38 | Owner 결정 (원문, 3단계 정책) | "기존 untracked 상태를 유지합니다." | A16과 같다 |
| A39 | Owner 결정 (원문, 3단계 정책) | "task-0244의 실제 봇 검증은 별도 Owner 승인 전까지 실행하지 않습니다." | 하지 않았다(A32) |
| A40 | Owner 결정 (원문, 3단계 정책) | "task-0252 등록과 구현은 분리합니다." | 등록(`26fd18a`)과 구현(A1 뒤 worktree)을 나눴다 |
| A41 | Owner 결정 (원문, Reviewer minor 수용) | "[Manager 질문]" | 블록 머리말이다. 조건이 아니다 |
| A42 | Owner 결정 (원문, Reviewer minor 수용) | "이 minor 지적을 SOP §8로 수용하고 QA로 갈까요?" | A44 답의 질문 |
| A43 | Owner 결정 (원문, Reviewer minor 수용) | "[Owner 답]" | 블록 머리말이다. 조건이 아니다 |
| A44 | Owner 결정 (원문, Reviewer minor 수용) | "수용, QA 진행" | SOP §8 수용. 수용은 candidate `f2b6126`에만 효력이 있고, 소스를 바꾸지 않아 `repair_count=0`이다. 새 detached worktree에서 QA 전체를 돌려 PASS였다 |
| A45 | Owner 결정 (원문, 최종 승인) | "task-0252를 최종 승인할까요, 아니면 보류할까요?" | A46 답의 질문 |
| A46 | Owner 결정 (원문, 최종 승인) | "승인" | 등록 시점 절차 5대로 Record Completion Evidence → Complete(DOING → DONE) → DONE checkpoint 커밋 → main ff-only 반영으로 읽었다. push, 봇 재시작, history 한 줄, 실제 봇 확인, D3-10 후속 task는 포함하지 않는다(절차 6) |

## 범위안 (등록 시점, 구현 범위 승인으로 확정)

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

## 범위 (구현 범위 승인으로 확정)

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

등록 시점에는 "Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다"였고, 구현 범위 승인 뒤 위 기준선과 Start 절대로 했다. 지금 단계: Owner의 self-review 실행 → 반영 → candidate commit → Reviewer → QA → Owner에게 결과 보고. DONE 처리와 main 반영은 보고 뒤 Owner가 정한다. task-0244 실제 봇 확인은 하지 않았다(별도 승인 사항).

## Implementer 검증 (작업 트리, candidate 전)

- Worker smoke `total=990 failed=0`(baseline 958에서 새 검사 32개, 기대값을 고친 `/go` 통합 검사 7개는 같은 수). `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했고, 실제 reports 폴더 147개, 사용량 기록 27줄, 계획 파일 10개, 운영 예산 장부 폴더 없음이 실행 전후 같았으며 임시 폴더는 지웠다(task-0244 때의 140개·24줄은 그 뒤 task-0245~0251의 실제 실행으로 늘었다).
- 그 smoke 뒤 검사 이름 하나("a revise the budget cannot cover is refused at /go; the wait stays and no instruction is kept")를 고치고 Manager 요약을 채운 뒤, staged 상태 그대로 Worker smoke를 다시 돌려 `total=990 failed=0`(같은 임시 경로, 운영 데이터 147개·27줄·10개·장부 폴더 없음 그대로)과 Discord `--self-check-suite` rc=0을 확인했다. preflight `--require-quotes` PASS(violations 0, unquoted 0).
- Discord `--self-check-suite` rc=0(`goal_run_check` 포함 117개 통과), SOP validator PASS(negative_failures=0), discord-intake smoke rc=0, Console `--self-test` rc=0, `check_no_secrets.py` PASS, `git diff --check` 통과.
- 처음 한 번은 고치기 전 smoke로 돌리다 결과를 보기 전에 멈췄다(새 검사를 넣은 뒤 다시 돌림). 실제 claude 호출, 실제 봇 실행·재시작, push는 하지 않았다.
- Console smoke, Radar·Studyroom·Research Council smoke는 QA에서 돌린다.

## 구현

- `orchestrator/worker/goal_budget.py`
  - `RUN_STAGES`(실행 유형별 첫 리뷰 결과까지의 단계: modify·revise = worker+reviewer, resume·recheck = reviewer, report = worker), `RUN_SHORT = "goal_budget_run_short"`, `run_need_cents`(`RESERVE_CENTS`의 합, 새 금액 상수 없음).
  - `run_check(budget_dir, goal_id, repo_root, usage_log, run_kind)`: `read_ledger` → `call_block`(2단계 차단 그대로) → `budget − spent_cents`와 필요액 비교. `{"reason", "detail", "need_cents", "left_cents"}`를 돌려준다. 장부 잠금, 줄 쓰기, 폴더 생성이 없고 예외를 던지지 않는다(모르는 유형과 예외는 `goal_budget_ledger_invalid`). 모듈 주석에 3단계 한 문단을 더했다.
  - `RunGate`, reserve/settle, 읽기 규칙, 2단계 사유 코드는 바꾸지 않았다.
- `adapters/discord/bot_minimal.py`
  - `_go_run_kind(mode, read_only, resume)`: mode → 읽기 전용 → resume → 일반 순서(`_run_worker_job`과 같음).
  - `_go_budget_refusal(goal_brief, task_id, run_kind, suffix)`: goal brief가 있을 때만 `goal_budget.run_check`를 불러, 막히면 오류 payload(`budget_precheck`, 사유, goal_id, 유형, 필요액, 남은 예산, 상세)를 돌려준다. 읽기만 한다.
  - `_run_go`: 지점 B(revise·recheck, `goal_error` 검사 뒤, Worker 잠금 전)와 지점 A(일반·resume·읽기 전용, 선행 task 검사 뒤, Worker 잠금 전)에서 `_go_budget_refusal`을 부른다. 그 앞의 거절과 그 뒤의 잠금·전이·감사는 그대로다.
  - `_format_go_budget_refusal`과 `_format_reply` 첫머리의 분기: 첫 줄 "⛔ 실행 전 예산 검사로 시작하지 않음", 금액 부족은 `GO_BUDGET_RUN_SHORT_LABEL`과 "남은 예산 · 이 실행에 필요(Worker·Reviewer 예약액)", 2단계 차단은 기존 `GOAL_CALL_STOP_LABELS` 설명과 상세, "task 상태와 기록, Worker 잠금, worktree, 예산 장부는 바꾸지 않았고 AI 호출도 하지 않았습니다", revise·recheck면 NEEDS_APPROVAL과 accept·reject가 이 거절 전과 같다는 줄. 다음 선택지는 금액 부족·예산 없음이면 예산을 올리거나 정한 뒤 같은 `/go` 명령, 다른 차단이면 "없음 (자동 복구 없음 · Owner 판단 필요)".
  - `_run_goal_status` 끝의 `_goal_run_check_next`: 장부가 정상이고 차단이 없으며 `_goal_budget_next`가 명령을 바꾸지 않았을 때만, `_goal_next_command`가 고른 task의 `/go`를 같은 `run_check`로 판정한다. TODO는 유형별로, FAILED(읽기 전용 아님)는 `/go`와 `resume`을 따로 본다.
  - self-check suite에 `goal_run_check` 검사 하나(유형별 필요액, 유형 판정 순서, 거절 응답 문구. 만든 payload로만 확인하고 실제 장부는 읽거나 쓰지 않음).
- `orchestrator/worker/run_smoke_tests.py`
  - 새 `goal_budget_run_check_unit`(run_check 단위)과 `goal_budget_run_check_flow`(봇을 통한 `/go`와 status), bot flow에서 `goal_budget_call_flow` 다음에 부른다.
  - `goal_budget_call_flow`의 `/go` 통합 검사 일곱 개를 3단계 결과로 고쳤다(D3-8 B): 대조 불가 recheck, $0.60 예산(이름을 "a budget below a run's first review stops /go before the run; nothing is written"으로), 증액 뒤 실행(이름을 "after a raise the Owner's /go runs and its calls go through the ledger"로, resume 대신 일반 `/go`), 사용량 기록 실패 뒤 resume, 장부 없는 목표, 예산 부족 revise(이름을 "a revise the budget cannot cover is refused at /go; the wait stays and no instruction is kept"로), $0.50 읽기 전용. RunGate·`_gated_call` 단위 검사와 $1.00·$1.20 호출 사이 멈춤 시나리오는 바꾸지 않았다.
  - 정적 검사 "goal budget: /go and the Worker pipeline never name the budget ledger"는 내용 그대로 두고 주석만 고쳤다.
- SOP §10.1: 1단계 문단의 "실행 전 차단은 3단계다"를 현재형으로 고치고, 호출별 예산 문단 뒤에 "실행 전 예산(task-0252, 3단계)" 문단을 더했다.
- Manager 해석
  - 테스트 항목의 정적 검사 줄은 "`_run_go`에는 `run_check`만 있고"였지만, 코드는 `_run_go`가 `_go_budget_refusal`을 부르고 그 함수가 `goal_budget.run_check`를 부른다. `_run_go`는 여전히 장부 이름을 쓰지 않으므로 기존 정적 검사를 그대로 두고, 새 정적 검사(`goal_budget_run_check_flow`)가 `_run_go`의 호출 두 곳과 `_go_budget_refusal`이 `run_check`만 쓰고 잠금·쓰기·환경 변수 스위치가 없음을 확인한다. 예상 변경 파일의 `run_smoke_tests.py` 행("정적 검사 분리")은 이 두 검사로 대신했다.
  - 2단계 차단으로 revise·recheck가 거절되면 다음 선택지는 "없음 (자동 복구 없음 · Owner 판단 필요)"이고, 그 위 줄이 Owner 결정대로 NEEDS_APPROVAL과 accept·reject 가능 여부가 이 거절 전과 같다고 적는다(accept를 막는 Reviewer 지적이 있는지는 이 거절에서 따로 판정하지 않는다).
  - status는 `run_check`가 금액 부족(`goal_budget_run_short`)일 때만 다음 명령을 바꾼다. status가 차단을 읽은 뒤 다시 읽은 `run_check`가 다른 차단을 돌려주면(그 사이 기록이 바뀐 경우) 명령을 그대로 두고 `/go`의 판정을 따른다.
  - FAILED 읽기 전용 task는 `/go`(읽기 전용 $0.60)만 판정하고, 기존 `resume` 안내 문구는 그대로 둔다(D3-10 A).
  - 예산 없음(`goal_budget_required`) 거절의 설명은 2단계 실패 응답과 같은 `GOAL_CALL_STOP_LABELS` 문구를 쓴다.

## Self-review

Owner가 worktree에서 `/jarvis-self-review task-0252-goal-budget-run-check-before-go 26fd18ae715b9bb6a5f9561d88032165db1d8541`를 실행했다. 지적은 major 2건, minor 2건이었고 모두 candidate 전에 이 기록만 고쳐 처리했다(코드, smoke, SOP는 바꾸지 않음).

1. (major) Manager 요약 A1~A40 행의 인용 칸 뒤에 `|`가 두 번 들어가 해석이 다섯째 칸으로 밀렸다. 고침: 40행 모두 네 칸으로 바로잡았다.
2. (major) A41~A45 행이 원문 블록 밖 Manager 기록을 "Owner 결정 (원문, …)" 출처로 인용했고, 구현 승인 블록 아래 문장이 승인 범위를 Owner 말처럼 적었다. 고침: A41~A45 행을 지우고 그 내용을 A1, A5, A19, A35의 해석 칸으로 옮기며 Manager 기록임을 밝혔다. 구현 승인 블록 아래 문장은 "Manager는 … 로 읽었다(Manager 해석. Owner 원문은 위 블록 한 줄뿐이다)"로 고쳤다.
3. (minor) Implementer 검증 절이 preflight `--require-quotes`를 이미 통과했다고 하면서 뒤에서 아직 돌리지 않은 목록에 넣었다. 고침: 뒤 목록에서 뺐다(통과한 것은 staged 상태에서 돌린 결과다).
4. (minor) 구현 절 Manager 해석 1이 "범위안 A"와 없는 "범위안 5절"을 근거로 들었다. 고침: 근거를 "테스트 항목의 정적 검사 줄"과 "예상 변경 파일의 `run_smoke_tests.py` 행(정적 검사 분리)"으로 고쳤다.

## Reviewer 결과 (candidate `f2b612604d2f942737d7daeb435a8e53be3a06ba`)

Owner가 "Reviewer 직접 호출해"라고 해 Manager가 `jarvis-reviewer-call` 형식으로 호출문을 만들어 읽기 전용 Reviewer를 불렀다. 이 절부터는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다.

verdict FINDINGS(minor 1), self_deviations 없음.

1. (minor) `run_smoke_tests.py`의 baseline..candidate diff가 30.5KB로 허용 명령의 출력에 다 담기지 않아, Reviewer는 task-0252로 표시된 영역(3462-3466, 3808-3957), 새 `goal_budget_run_check_unit`(3969-4037)과 `goal_budget_run_check_flow`(4040-4265), 그 호출(4752-4753)만 `git grep`으로 읽었다. 그 밖에 바뀐 곳이 없다는 것과 RunGate·`_gated_call` 단위 검사가 바뀌지 않았다는 것(D3-8, A28, 최종 통과 기준 5)을 확인하지 못했다. 최소 조치: Manager나 QA가 전체 diff로 그 영역 밖과 RunGate 단위 검사에 바뀐 곳이 없음을 확인하거나, diff를 읽을 수 있게 나눈다.
   - Manager 확인(candidate 뒤, 소스 변경 없음): `git diff -U0 <baseline> <candidate> -- orchestrator/worker/run_smoke_tests.py`의 hunk는 baseline 줄 기준 3465(정적 검사 주석), 3818~3937(`/go` 통합 검사 기대값), 3955 뒤(새 함수 두 개 301줄), 4437 뒤(호출 두 줄)뿐이다. RunGate·`_gated_call` 단위 검사는 baseline 3470(`goal_budget_call_flow` 시작)~3764("goal call: without a gate a call runs as before")이며 그 안에 hunk가 없다. QA worktree에서 같은 명령으로 다시 확인했다.

Reviewer unverified(smoke·self-check·validator·preflight·QA 묶음 실행 결과, 저장소 밖 행동, untracked 두 파일 내용, candidate worktree의 깨끗함)는 아래 QA에서 실행해 확인했다. 저장소 밖 행동(push 없음, 봇 실행·재시작 없음, 실제 AI 호출 없음)은 Manager가 하지 않았다고 기록한다.

## Owner 결정 (원문, Reviewer minor 수용)

```text
[Manager 질문]
이 minor 지적을 SOP §8로 수용하고 QA로 갈까요?

[Owner 답]
수용, QA 진행
```

질문 바로 앞의 보고는 위 Reviewer minor 지적 1건(코드 결함이 아닌 확인 공백)과 Manager의 전체 diff hunk 확인(RunGate 단위 검사 범위 baseline 3470~3764에 hunk 없음)을 알리고, 수용하면 소스와 기록을 바꾸지 않고 QA로 가며 확인 내용과 수용 원문은 candidate 뒤 기록으로 DONE checkpoint에 남기고 repair 예산은 쓰지 않는다고 했다. `repair_count=0` 그대로다.

## QA 결과 (candidate `f2b612604d2f942737d7daeb435a8e53be3a06ba`)

- 저장소 밖 새 detached worktree(`jarvis-core-worktrees/qa-task-0252`)를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전 작업 트리 깨끗(ignored 포함), baseline 대비 변경 파일 5개(owned 행 안), `jarvis.bat` 트리에 없음. `run_smoke_tests.py`의 hunk가 위 Manager 확인과 같음(RunGate 단위 검사 범위에 없음).
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0, `check_no_secrets.py` PASS, Worker smoke `total=990 failed=0`.
- Worker smoke는 `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했다. 실제 reports 폴더 147개, 사용량 기록 27줄, 계획 파일 10개, 운영 예산 장부 폴더 없음이 QA 묶음 전후 같았고 임시 폴더는 지웠다.
- 실행 뒤 QA worktree에 ignored `apps/research-council/artifacts/`(Research Council smoke 산출물)만 생겼고 worktree와 함께 지웠다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다. main의 untracked `jarvis.bat`과 task-0251 기록은 그대로다(내용은 열지 않았다).
- QA 판정: PASS. Docs는 `not_required`(SOP §10.1 변경이 candidate에 들어 있다).
- 확인하지 못한 것: 실제 봇에서 목표 task `/go`의 실행 전 거절 응답과 status 표시(봇 재시작 뒤 적용되고, 통과하는 실행은 실제 AI 비용이 든다). task-0244의 실제 봇 확인도 하지 않았다(별도 승인 사항).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0252를 최종 승인할까요, 아니면 보류할까요?

[Owner 답]
승인
```

질문 바로 앞의 보고는 QA PASS, Reviewer minor 수용(`repair_count=0`), 운영 데이터 변화 없음, 확인하지 못한 것(실제 봇 동작, task-0244 실제 봇 확인)과 승인 뒤 순서(Record Completion Evidence → Complete → DONE checkpoint 커밋 → main ff-only 반영, push·봇 재시작·history 한 줄은 제외)였다.

## DONE checkpoint (2026-11-28)

- worktree에서 Console 모듈의 Record Completion Evidence Preview(`preview_completion_evidence`)로 제안 값과 기존 값 없음을 확인한 뒤 `RECORD EVIDENCE`로 Confirm(`confirm_completion_evidence`)했다. 이어서 Complete Preview(`preview_task_transition`, DOING → DONE)의 `completion_evidence`가 방금 기록한 값인지 확인하고 `COMPLETE TASK`로 Confirm(`confirm_task_transition`)했다. 서버는 띄우지 않았다(Start와 같은 방식).
- 이 기록 한 파일을 task 브랜치에 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. push, 봇 재시작, history 한 줄, 실제 봇 확인, D3-10 후속 task 등록은 하지 않았다. main의 untracked `jarvis.bat`과 task-0251 기록은 그대로다.

## 실제 봇 확인 (DONE 뒤, 2026-11-29)

DONE 뒤 Owner의 별도 승인으로 한 확인이다. completion_evidence는 한 번만 쓰는 값이라 "Live bot check not done." 문구가 그대로 남고, 이 확인의 결과는 이 절이 기록이다. 아래 근거를 두 가지로 나눈다. "Owner 붙여넣기"는 Owner가 Discord에서 보내고 받은 내용을 붙여 준 것이고 Manager가 Discord를 직접 보지는 않았다. "Manager 확인"은 Manager가 저장소와 저장소 밖 운영 데이터를 읽어 확인한 것이다.

### 재시작과 비용 범위 (Manager 확인)

- `main`과 `origin/main`이 `c2851ea`로 같아진 뒤 Owner가 직접 봇을 재시작했다. 새 봇 프로세스(PID 34248, `adapters/discord/bot_minimal.py`)가 2026-11-29 01:24(로컬)에 시작해 `127.0.0.1:8792`에서 LISTENING이었다. 시작 시각이 `c2851ea` 커밋(2026-11-28 21:18 +0900) 뒤라 3단계 코드로 돈다.
- Jarvis는 `claude` CLI를 `claude -p`로 부르고, 사용량 기록의 `cost_usd`는 CLI의 API 환산 추정치다(`claude_worker.py` 주석). 이 확인에서 생긴 호출은 팀장 계획 1회뿐이다.

### Discord 실제 봇 응답 (Owner 붙여넣기)

| 순서 | 명령 | 응답 |
| --- | --- | --- |
| 1 | `/goal apps/studyroom/README.md 끝에 "예산 실사용 확인" 한 줄 추가` | 목표 계획 `goal-20261129-115130-773` 생성, 하위 작업 1개 · 판정 auto 1, 팀장 사용량 추정 $0.13, 실행과 task 생성 없음 |
| 2 | `/goal goal-20261129-115130-773 budget 0.5` | 목표 예산 지정 $0.50 (예산 장부 1번째 줄) |
| 3 | `/goal goal-20261129-115130-773 approve` | 승인, 예산 $0.50, "task 1개 × $2.50" 경고만 하고 승인, TODO task `task-0253-studyroom-readme-add` 1개 생성 |
| 4 | `/goal goal-20261129-115130-773 status` | 예산 $0.50 · 사용 $0.00 · 남음 $0.50. 다음 명령이 `/go`가 아니라 예산 증액이었고 "남은 예산 $0.50로는 `/go task-0253-studyroom-readme-add`($0.95)를 시작하지 않습니다"라고 안내했다 |
| 5 | `/go task-0253-studyroom-readme-add` | "⛔ 실행 전 예산 검사로 시작하지 않음", 사유 `goal_budget_run_short`, 남은 예산 $0.50 · 이 실행에 필요 $0.95 (Worker $0.60 + Reviewer $0.35), task 상태·기록·Worker 잠금·worktree·예산 장부를 바꾸지 않았고 AI 호출도 하지 않았다는 줄 |

### 저장소와 운영 데이터 대조 (Manager 확인)

시작 전 값은 1번 명령 전에 Manager가 저장한 값이고, 뒤 값은 5번 응답 뒤에 다시 읽은 값이다.

| 항목 | 시작 전 | 뒤 | 근거 |
| --- | --- | --- | --- |
| 사용량 기록 | 27줄 | 28줄 | 늘어난 마지막 줄은 `stage` `lead_goal`, `goal_id` `goal-20261129-115130-773`, `cost_usd` 약 0.129(표시 $0.13). `worker`·`reviewer` 줄은 늘지 않았다 |
| 예산 장부 | 폴더 없음 | `goal-20261129-115130-773.jsonl` 2줄 | 1줄 `budget_set` 50센트(11:55:09Z), 2줄 `approval_recorded`(11:56:06Z, eligible T1, warning true). reserve·settle 줄은 없다 |
| 계획 파일 | 10개 | 11개 | 새 목표의 계획 파일 1개 |
| task 기록 | 205개 | 206개 | 새 파일 `task-0253-studyroom-readme-add.md`(main에 untracked). status `TODO`, `created_at`과 `updated_at` 모두 `2026-11-29 11:56 UTC`라 `/go`가 상태를 바꾸지 않았다 |
| reports | 147개 | 147개 | 실행이 시작되지 않았다 |
| worktree | 3개 | 3개 | 같은 목록 |
| 브랜치 | (목록 저장 안 함) | task-0253 브랜치 없음 | 시작 전 브랜치 목록은 따로 저장하지 않았다. 뒤에 읽은 로컬 브랜치 중 가장 최근 커밋은 `c2851ea`이고 task-0253 이름의 브랜치는 없다 |

- 예산 장부 폴더에 0바이트 `goal-20261129-115130-773.lock` 파일이 생겼다. 만든 시각이 `2026-11-29 11:55:09Z`로 `budget_set` 줄과 같은 초이고, 이 확인 뒤에도 남아 있다.

### 판정과 확인하지 않은 것

- 판정: 재시작한 봇에서 status의 다음 명령 안내와 `/go`의 실행 전 거절(`goal_budget_run_short`)이 3단계 설계대로 동작했다. 거절 때 task 상태, 예산 장부, Worker 호출에 변화가 없었다.
- 확인하지 않은 것: 예산이 충분해 사전 검사를 통과하는 실행, revise·recheck·resume·읽기 전용의 실제 봇 거절, 2단계 호출별 통제의 실제 봇 동작(task-0244 실제 봇 확인), 봇 출력 로그. 이것들은 이 절의 근거로 쓰지 않는다.
- 하면서 발견한 것: 2번 응답의 "호출별 예산 통제는 아직 적용 전입니다" 문구(`adapters/discord/bot_minimal.py`의 `_format_goal_budget_reply`)는 2단계(task-0244) 뒤의 사실과 맞지 않는다. 이 task에서는 고치지 않고 D3-10 등록안에 넣는다.
- task-0253: Console Close는 DOING·FAILED·ON_HOLD에서만 받으며 TODO는 받지 않는다(`TASK_CLOSE_TRANSITIONS`). 닫으려면 Hold(TODO → ON_HOLD) 뒤 Close가 필요해 이번에는 손대지 않았다. TODO 그대로이고 예산이 $0.50이라 `/go`는 실행 전에 거절된다.
