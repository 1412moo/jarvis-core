# task-0243-goal-budget-ledger-and-approve-check

- id: `task-0243-goal-budget-ledger-and-approve-check`
- title: `Goal budget ledger with budget set, raise and approve check (goal budget stage 1)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-23 15:59 UTC`
- updated_at: `2026-11-24 04:31 UTC`
- summary: `목표 예산 통제 1단계. 저장소 밖 목표별 append-only 예산 장부, Owner 전용 /goal <goal-id> budget <USD> 명령(처음 지정과 증액만, 정수 센트, $0.01~$100.00), 예산이 없거나 장부를 쓸 수 없으면 /goal <goal-id> approve 거절, approval_recorded 기록과 5개 항목 재사용 규칙, /goal <goal-id> status의 예산·승인 기록 상태 표시를 더한다. 실행 차단, Worker·Reviewer 호출, /go, /work, 사용량 기록 형식은 바꾸지 않는다.`
- completion_evidence: `candidate c786b1e86e2cee5a75510d8de5f25b7af9219784 (repair 3): Reviewer PASS (no findings, no self_deviations); QA PASS in a fresh detached worktree (diff check, preflight, SOP validator, Console self-test and smoke, intake smoke, Discord self-check suite, Radar, Studyroom and Research Council smoke, no-secrets, Worker smoke 924/0 with temporary report, usage, goal budget and goal plan paths); Owner final approval`
- source_command: `Owner 지시: 목표 예산 1단계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `aa86ffb` (등록 시점 main HEAD = origin/main) |
| 중복 task | `memory/tasks/`에서 `goal_budget`, `goal-budget`, `목표 예산`을 검색해 task-0242 기록(비범위로 언급) 외에는 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL` 상태 task 없음 |
| 승인 범위 | TODO 등록만. 구현, 브랜치·worktree, Start, 봇 재시작, push는 승인되지 않았다 |

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `619401601518ebbd0c9f8f6d03840843266f9877` (구현 시작 시점 main HEAD, 등록 커밋. origin/main보다 1커밋 앞, 미push) |
| budget | `retry_budget=1`, `repair_budget=1` (SOP §5 기본값으로 시작). 지금 `retry_budget=2`(Owner 결정, A67), `retry_count=1`, `repair_budget=3`(Owner 결정, A67), `repair_count=3` |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0243-goal-budget`, 브랜치 `work/task-0243-goal-budget`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 구현 범위 승인)

```text
[Manager 질문]
task-0243 구현을 이 범위로 시작할까요?

[Owner 답]
범위 승인, 진행해.
task-0243에 등록된 A~G 설계와 승인된 변경 파일 및 테스트 범위 안에서만 구현해 주세요.
기존에 확정한 정책과 예외 처리 규칙을 그대로 지켜 주세요.
구현 후 테스트, self-review, Reviewer, QA까지 진행하고 결과를 보고해 주세요.
다음 사항은 별도 승인 전까지 금지합니다.

* 2~4단계 예산 기능 구현
* `/work` 및 비범위 파일 변경
* `jarvis.bat` 변경
* 봇 재시작
* push

DONE 처리와 최종 반영은 결과 보고 후 별도로 결정하겠습니다.
```

질문 바로 앞의 보고는 task-0243을 TODO로 등록하고 main에 로컬 커밋 `6194016`으로 남겼다고 알렸고, 구현은 이 기록의 범위안(A~G, owned·deny 행, 예상 변경 파일, 테스트 항목, 완료 조건)대로 별도 승인 뒤 시작한다고 했다.

## Start

main 체크아웃에서 baseline에 worktree와 브랜치를 만들고, worktree에서 Console 모듈의 Start Preview(`preview_task_transition`, TODO → DOING, 실행 없음)를 확인한 뒤 `START TASK`로 Confirm(`confirm_task_transition`)했다. 서버는 띄우지 않았다. 그 뒤 summary에서 등록 단계 문장을 빼고 본문을 적었다.

## Owner 결정 (원문, 설계 차이 수용)

```text
[Manager 질문]
설계와 다른 동작 3가지를 수용하고 repair 1회로 기록을 고칠까요?

[Owner 답]
수용, repair 진행
```

질문 바로 앞의 보고는 candidate `849b5ec`의 Reviewer minor 지적 2건(구현 절 Manager 해석이 범위안 C에 없는 문장을 인용함, 등록 설계와 다른 동작 세 가지(빈 장부 파일을 예산 없음으로 봄, approve의 잠금 전 첫 읽기, 팀장 비용 제외 문구를 사용량 줄이 아닌 예산 줄에 둠)에 Owner 수용 기록이 없음)을 알리고, 수용하면 repair 1회로 기록만 고치며 코드는 바꾸지 않는다고 제안했다.

## Owner 결정 (원문, repair·retry 예산 재증액)

```text
[Manager 질문]
repair·retry 예산을 1회씩 늘려 이 응답 문구를 고칠까요?

[Owner 답]
예산 늘려 고쳐
```

질문 바로 앞의 보고는 repair 2 candidate `f9c0c11`의 Reviewer minor 지적 1건(장부 쓰기를 확인하지 못한 응답 `goal_budget_ledger_write_failed`가 '기록하지 못해 처리하지 않았습니다'라고만 해, fsync 단계에서 실패해 줄이 이미 써진 경우 budget 증액이 반영됐는데도 처리되지 않았다고 알림)과 그 리뷰가 Reviewer 명령 규칙 위반 3건으로 무효이며 repair(2/2)·retry(1/1) 예산이 모두 소진됐음을 알리고, 예산을 1회씩 늘리면 그 응답 문구와 smoke 검사를 고치며 동작은 바꾸지 않는다고 제안했다.

## Owner 결정 (원문, repair 예산 증액)

```text
[Manager 질문]
repair 예산을 1회 늘려 A2 행만 고칠까요?

[Owner 답]
예산 늘려 고쳐
```

질문 바로 앞의 보고는 repair 1 candidate `29cc65e`의 Reviewer minor 지적 1건(Manager 요약 A2 행이 승인된 범위에서 '완료 조건'을 빠뜨림)과 repair 예산(1회) 소진을 알리고, 예산을 늘리면 A2 행만 고치고 이 결정을 기록하며 코드는 바꾸지 않는다고 제안했다.

## Owner 결정 (원문, task 등록 승인)

```text
[Manager 질문]
이 등록안으로 task를 등록할지 승인해 주세요.

[Owner 답]
task 등록 승인해
```

질문 바로 앞의 보고는 Owner가 요청한 보완(승인 기록 재사용 조건에 budget_cents와 warning 추가, 일부 생성 상태의 status 구분, 테스트 5개)을 반영한 1단계 task 등록안이었다. 등록 승인을 받으면 task 기록만 만들고 구현은 별도의 범위 승인 뒤에 시작한다고 했다.

## Owner 결정 (원문, 목표 예산 정책)

목표 예산 정책 조사와 설계 중 Owner가 확정한 결정이다. 모두 이 세션 대화에 붙여 준 원문이다.

```text
* 목표 예산은 필수입니다. 예산이 없으면 `/goal <id> approve`를 거절합니다.
* `/work`는 이번 범위에서 제외하고 별도로 취급합니다.
* Lead의 목표 계획 생성 비용은 목표 예산에서 제외합니다. 단, `/goal status` 등에서 별도로 확인할 수 있도록 합니다.
* 예산 장부 기록에 실패하면 목표 승인도 차단합니다.
* timeout 또는 비용 미확정 호출은 해당 호출의 예약액을 사용액으로 확정합니다.
* 예산 증액 후 자동 재개하지 않습니다. Owner가 직접 `/go <task> resume`을 실행합니다.
* 예산 입력은 USD 센트 단위로 제한하고 정수 센트로 저장합니다.
* 호출별 예약액은 Worker $0.60, Reviewer $0.35입니다.
* 예산 낮추기는 허용하지 않습니다.
* 예산 증액은 Owner의 명시적 승인만 허용합니다.
* 예산 초과를 우회하는 실행 명령은 제공하지 않습니다.
```

```text
1. D-1 단계 순서: 변경합니다.
   * 1단계: 예산 장부와 지정·증액·승인 검증
   * 2단계: 호출별 reserve/settle 및 호출 사이 차단
   * 3단계: 실행 전 예산 차단
   * 4단계: status 및 운영 검증
2. D-2 금액 범위:
   * 최소 $0.01
   * 최대 $100.00
   * auto 하위 작업 수 × $2.50보다 예산이 작으면 승인 거절이 아니라 경고만 표시합니다.
3. D-3 approval_recorded: 기록합니다.
   * 기록 실패 시 task를 하나도 생성하지 않고 승인을 거절합니다.
4. D-4 기존 승인 목표: 이미 승인된 목표에도 최초 예산 지정을 허용합니다.
5. D-5 손상 장부 복구: 1단계에서는 복구 명령을 제공하지 않습니다. Owner 판단에 따라 별도 작업으로 처리합니다.
6. D-6 Discord 작성자 ID: 장부에 저장하지 않습니다. 기존 Owner 권한 검사를 그대로 사용합니다.
7. D-7 `$` 접두사: 허용합니다. `5`와 `$5.00`은 동일한 금액으로 처리합니다.
```

```text
따라서 기존 `approval_recorded`를 재사용하려면 위 5개 항목이 모두 동일해야 합니다.
```

```text
이 경우 기존 승인 기록을 그대로 재사용하면 안 됩니다. 예산이 달라졌으므로 `goal_approval_record_mismatch`로 거절하고 Owner 판단을 기다려야 합니다.
```

```text
일부 task만 생성된 경우 자동으로 재생성하거나 장부를 수정하지 마세요. 기존에 확정한 대로 Owner가 판단하도록 유지해 주세요.
```

```text
task 등록 승인과 실제 구현 승인은 별개입니다. 이후에도 구현은 별도의 범위 승인 후에 진행합니다.
```

## 범위안 (등록 시점, A4의 범위 승인으로 확정)

### A. 장부 모듈 (`orchestrator/worker/goal_budget.py`, 새 파일)

- 경로: env `JARVIS_GOAL_BUDGET_DIR`, 없으면 `REPORT_DIR.parent / "goal-budgets"`. 목표마다 `<goal_id>.jsonl` 하나. `GOAL_ID_PATTERN`에 완전히 맞는 id만 받고, 읽기·쓰기마다 `_ensure_outside_repo`로 저장소 밖인지 검사한다.
- 이벤트: `budget_set`, `budget_raise`(`amount_cents`, `previous_cents`, `command`), `approval_recorded`(`plan_sha256`, `policy_version`, 계획 순서의 `eligible`, `budget_cents`, `warning`, `command`). 줄마다 `v`, `seq`, `at`, `goal_id`. Discord 작성자 id는 저장하지 않는다.
- 읽기는 fail-closed: 크기 1MB 초과, UTF-8·JSON 오류, 마지막 줄 개행 없음, seq 불연속, goal_id 불일치, 모르는 이벤트, 범위 밖이거나 줄어든 금액, 첫 줄이 `budget_set`이 아니면 `corrupt`. 파일 없음은 `missing`, OS 오류는 `unreadable`. 자동 복구는 없다.
- 쓰기: 목표별 잠금 파일을 `acquire_process_lock`으로 잡고(잡혀 있으면 `goal_budget_busy`), 잠근 채로 다시 읽고 검증한 뒤 한 줄을 붙이고 flush·fsync, 다시 읽어 방금 쓴 줄인지 확인한다. 실패하면 `goal_budget_ledger_write_failed`.

### B. `/goal <goal-id> budget <USD>`

- 입력 `^\$?\d{1,3}(\.\d{1,2})?$`(ASCII 숫자), float 없이 정수 센트, 1~10000센트. `5`와 `$5.00`은 같은 금액.
- 금액은 총액이다. 장부가 없으면 `budget_set`(이미 승인된 목표도 허용), 있으면 지금보다 클 때만 `budget_raise`, 같거나 작으면 `goal_budget_not_increased`.
- 대상은 계획 파일이 정상이거나 연결된 task가 있는 목표만. 형식 오류는 `usage:/goal <goal-id> budget <USD>`이고 기존 approve usage 문자열은 그대로 둔다. 권한은 기존 Owner 검사를 쓴다.

### C. `/goal <goal-id> approve` 검증

순서: 계획 파일 읽기 → `goal_already_approved` 검사(장부를 읽지도 쓰지도 않음) → 장부 잠금(approve 끝까지 유지) → 장부 검사(`goal_budget_required`, `goal_budget_ledger_invalid`) → Policy Gate 판정과 초안 미리 검사 → 만들 task가 없으면 기록 없이 `goal_no_task_to_create` → `warning` 계산(예산 센트 < 만들 task 수 × 250, 경고만) → 승인 기록 판정 → task 쓰기. `approve` 명령 문자열, 지시 묶음의 `approval_command`, `_goal_brief_for` 대조 규칙은 바꾸지 않는다.

### D. 승인 기록 재사용

| 장부의 승인 기록 | 처리 |
| --- | --- |
| 0줄 | 새로 쓴다. 실패하면 task 0개로 거절 |
| 1줄, 5개 항목(`plan_sha256`, `policy_version`, 순서 포함 `eligible`, 현재 장부 총액과 같은 `budget_cents`, `warning`) 모두 같음 | 새 줄 없이 그 기록으로 task를 만든다 |
| 1줄, 하나라도 다름 | `goal_approval_record_mismatch`, 아무것도 쓰지 않음, Owner 판단 |
| 2줄 이상 | `goal_approval_record_multiple`, 아무것도 쓰지 않음, Owner 판단 |

### E. 일부 생성 상태의 status

승인 기록과 실제 task 기록(`_goal_task_ids`)을 비교해 승인 기록의 전체 하위 작업, 생성됨(task id와 현재 상태), 생성되지 않음, 불일치(기록 밖 하위 작업의 task, 읽을 수 없는 task 기록, 승인 기록 2줄 이상, 장부 손상)를 따로 보인다. 종합 상태는 일치, 기록만 있음(같은 조건이면 재승인 가능, 예산이 바뀌었으면 불일치), 일부 생성(Owner 판단 필요, 다음 명령 없음), 불일치(Owner 판단 필요), 기록 없이 승인됨(1단계 전 승인). 자동 재생성과 장부 수정은 없다.

### F. 그 밖의 status 표시

예산 총액, 지정·증액 이력(최근 5줄), 장부 상태, "장부 기준 사용 $0.00 · 호출별 예산 통제는 아직 적용 전", 팀장 비용 뒤 "(예산 제외)", 승인 전 예산이 없으면 다음 명령으로 `/goal <goal-id> budget <USD>`. status는 쓰지 않고 잠금도 잡지 않는다.

### G. 바꾸지 않는 것

`_run_go`, `claude_worker.py`의 실행·호출·사용량 기록 함수, 사용량 기록 형식, task 모델, Console, `/work`, `master-plan`.

## 구현

- `orchestrator/worker/goal_budget.py`(새 파일)
  - `parse_amount`: `\$?[0-9]{1,3}(\.[0-9]{1,2})?`(ASCII)만 받아 float 없이 정수 센트로 바꾸고, 1~10000센트 밖은 `goal_budget_amount_out_of_range`, 형식 오류는 `goal_budget_amount_invalid`. `format_cents`, `warning_for`(센트 < task 수 × 250).
  - `read_ledger`: fail-closed 읽기. 없음·빈 파일(첫 쓰기가 첫 바이트 전에 실패한 경우)은 `missing`, 범위안 A의 형식 위반은 `corrupt`(사유 `line_<n>:<항목>` 등), 파일이 아님·OS 오류·저장소 안 폴더·잘못된 goal id는 `unreadable`. 승인 기록의 `budget_cents`는 그 줄 시점 예산과 같아야 한다.
  - `LedgerLock`/`take_lock`: 목표별 `<goal_id>.lock`을 `claude_worker.acquire_process_lock`으로 기다리지 않고 잡는다(잡혀 있으면 `goal_budget_busy`, 폴더를 만들 수 없으면 `goal_budget_ledger_write_failed`). `append`는 잠근 채로 다시 읽어 검사하고 한 줄을 `O_APPEND`로 쓰고 fsync한 뒤 다시 읽어 마지막 줄이 방금 쓴 줄인지 확인한다.
  - `set_budget`: 없으면 `budget_set`, 있으면 더 큰 총액일 때만 `budget_raise`, 같거나 작으면 `goal_budget_not_increased`(지금 금액을 함께 돌려줌). 손상 장부는 `goal_budget_ledger_invalid`.
  - `approval_record`, `approval_decision`(write/reuse/mismatch/multiple, 다섯 항목 비교), `approval_state`(none/legacy/consistent/recorded_only/partial/mismatch/ledger_invalid와 전체·생성됨·생성되지 않음·기록 밖 task·읽을 수 없는 기록, recorded_only면 예산·계획 hash·판정 버전 변화).
- `adapters/discord/bot_minimal.py`
  - `GOAL_BUDGET_DIR`(env `JARVIS_GOAL_BUDGET_DIR`, 없으면 `REPORT_DIR.parent / "goal-budgets"`).
  - `_run_goal`: `/goal <goal-id> budget <USD>` 분기. 단어 수가 다르면 `usage:/goal <goal-id> budget <USD>`. 그 밖의 입력과 approve usage 문자열은 그대로다.
  - `_run_goal_budget`: 금액을 먼저 검사하고, 계획 파일이 정상이거나 연결된 task가 있는 목표만 `set_budget`으로 넘긴다. 응답 `_format_goal_budget_reply`.
  - `_run_goal_approve`: `goal_already_approved` 뒤 잠금 없이 장부를 읽어 없음·손상이면 쓰기 없이 거절(`_goal_budget_refusal`), 그 다음 장부 잠금을 잡고 `_approve_goal_plan`(기존 본문)을 돌린 뒤 잠금을 푼다. `_approve_goal_plan`은 잠금 안에서 연결 task와 장부를 다시 확인하고, 만들 task가 있을 때만 승인 기록을 판정한다(write면 기록, reuse면 새 줄 없음, mismatch·multiple이면 거절). 기록 실패면 task를 만들지 않고 거절한다. 결과에 `budget_cents`, `warning`, `warning_cents`, `approval_record`를 더했다. task 쓰기 본문, 지시 묶음, `approval_command`는 그대로다.
  - approve 응답에 예산 줄과 경고 줄을 더했다. 예산 거절 사유는 `GOAL_BUDGET_REASON_LABELS`의 한국어 설명과 함께 보인다(`_format_goal_budget_error`, 첫 줄 `❌ error: \`사유\``는 그대로).
  - `_run_goal_status`: 장부를 읽기만 해 `budget`(상태, 예산, 변경 횟수, 최근 5건 이력, 승인 기록 상태)을 더하고, `_goal_budget_next`로 다음 명령을 고친다(예산 없음이면 budget 명령, 장부 손상이면 없음, 일부 생성·불일치·조건 바뀐 기록이면 없음과 Owner 판단). 응답 `_goal_budget_lines`는 사용량 줄 앞에 붙는다. 기존 사용량 줄은 바꾸지 않았고 "팀장 계획 비용은 예산에서 제외"는 예산 줄에 적었다.
  - 도움말에 budget 줄을 더하고 approve 줄에 "예산이 있어야 함"을 더했다. self-check suite에 `goal_budget_command` 검사 하나(도움말, 없는 목표는 장부 전에 거절, 금액 형식·범위, usage, `$5.00`과 `5`)를 더했다. 운영 장부는 쓰지 않는다.
- `orchestrator/worker/run_smoke_tests.py`
  - bot 흐름의 `bot.GOAL_BUDGET_DIR`를 clone 옆 폴더로 돌린다. `main`은 운영 장부 폴더(기본 경로, `REPORT_DIR` 기준 경로, env 경로)의 상태를 실행 전후로 비교한다.
  - 기존 approve 흐름: 예산 없는 approve 거절과 쓰기 없음, status의 budget 명령 안내, `$10.00` 지정, 승인 기록 한 줄과 다섯 항목, 두 번째 approve 뒤 장부 줄 수 그대로, 만들 task가 없는 계획에는 예산을 정하고 승인 기록이 없음을 더했다. approve 정적 검사 이름을 "takes no Worker lock"으로 바꿨다(검사 내용은 그대로).
  - 새 `goal_budget_flow`: 아래 Implementer 검증의 항목.
- SOP §10.1: 목표 계획 승인 문단의 "잠금" 문장을 "Worker 잠금"과 예산 장부 잠금으로, 목표 진행 상황 문단의 읽는 범위와 보이는 내용에 예산 장부와 승인 기록 상태를 더하고, 목표 사용량 문단 다음에 "목표 예산(task-0243, 1단계)" 문단을 더했다.
- Manager 해석
  - 빈 장부 파일은 `missing`으로 본다(범위안 A의 "첫 줄이 `budget_set`이 아님" 손상 규칙과 다름). 정상 쓰기는 항상 줄 하나를 통째로 붙이므로 0바이트 파일은 첫 쓰기가 첫 바이트 전에 실패한 경우뿐이고, 어느 쪽이든 예산이 없다(승인 거절). `corrupt`로 보면 그 목표는 복구 작업 없이는 예산을 정할 수 없게 된다.
  - status의 recorded_only 판정에서 "같은 조건"은 예산, 계획 hash, 판정 버전으로만 본다. 만들 하위 작업과 경고는 approve의 초안 검사까지 해야 알 수 있어 status에서는 판정하지 않고, 실제 재승인은 다섯 항목 모두로 판정한다.
  - 범위안 C는 "장부 잠금(approve 끝까지 유지) → 장부 검사" 순서였지만, 코드는 잠금 없이 장부를 먼저 읽어 없음·손상이면 거절하고, 그 다음 잠금을 잡아 잠근 채로 연결 task와 장부를 다시 확인한다. 예산이 없는 목표의 거절이 예산 폴더와 잠금 파일도 만들지 않게 하려는 것이다(Manager 판단이다. 범위안 C에는 이 이유를 적은 문장이 없다. 확인은 smoke "a goal without a budget is not approved and nothing is written". repair 1에서 바로잡음). 잠금은 다시 확인한 때부터 마지막 task까지 유지한다.
  - 범위안 F는 "팀장 비용 뒤 \"(예산 제외)\""였지만, 기존 사용량 줄(task-0242)과 그 self-check 정확 문자열 검사를 바꾸지 않으려고 사용량 줄은 그대로 두고 "팀장 계획 비용은 예산에서 제외"를 예산 줄에 적었다. 장부 상태와 관계없이 예산 줄(정상, 없음, 예산 기능 전 승인, 장부 손상)마다 이 문구를 붙인다(self-review 2).
  - `goal_budget.py`는 기존 `claude_worker`의 프로세스 잠금 함수와 저장소 밖 검사를 그대로 쓴다. 2단계에서 `claude_worker`가 이 모듈을 쓰게 되면 import 방향은 그때 정한다.

## Implementer 검증 (작업 트리, candidate 전)

- SOP validator PASS(negative_failures=0), Discord `--self-check-suite` rc=0(`goal_budget_command` ok, total 112), `check_no_secrets.py` PASS, `git diff --check` 통과, preflight `--require-quotes` PASS.
- Worker smoke `total=923 failed=0`(baseline 874에서 이 task의 검사 49개 더함). `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했고, 실제 reports 폴더 140개, 사용량 기록 24줄, 계획 파일 10개, 운영 예산 장부 폴더 없음이 실행 전후 같았으며 임시 폴더는 지웠다.
- 첫 두 번의 smoke에서 실패가 있었고 둘 다 테스트를 고쳤다(코드 변경 없음).
  - 기존 검사 "goal status: before approval the next command is the approval"이 예산이 없는 상태에서 돌아 다음 명령이 budget 명령으로 바뀌었다. 예산 없는 approve 거절 검사와 `$10.00` 지정을 그 status 검사 앞으로 옮겨, 기존 검사는 내용 그대로 예산이 있는 상태에서 돈다.
  - 새 검사 "an approval record that cannot be confirmed ..."가 연결 task를 다음 approve(재사용) 뒤에 읽었다. 거절 직후에 읽도록 고쳤다.
- 새 검사 49개: 금액 파싱(통과 7종, 거절 15종, 숫자가 아닌 값), 센트 표시, 장부 없음, 지정·증액·같은 총액 두 번·낮은 금액, 손상 14종, 손상 장부의 증액 거절과 불변, 빈 파일, 파일이 아닌 경로, 저장소 안 폴더, 잘못된 goal id, 만들 수 없는 폴더, 잠금 경합, fsync 실패, 다섯 항목 재사용 판정(항목마다), 경고 기준, Owner 전용, 없는 목표, usage, 도움말, Owner 지정 테스트 다섯(증액 뒤 재사용 거절, 같은 조건 재사용, 경고만 다름, 일부 생성 status, 일부 생성 재승인의 중복 없음), 기록 밖 task·읽을 수 없는 기록, 승인 기록 둘, 확인 못 한 기록의 거절과 다음 재사용, 쓰기 불가 장부, 잠금 중 approve·budget, 손상 장부의 approve·budget·status, 예산 기능 전 승인 목표, status 예산 줄과 쓰기 없음, `/work` 불변, `_run_go`·`claude_worker.py` 정적 검사, 운영 예산 장부 폴더 불변. 기존 approve 흐름에 예산 관련 검사 5개를 더했다.
- Console self-test·smoke, intake·Radar·Studyroom·Research Council smoke는 QA에서 fresh worktree로 돌린다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 구현 범위 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A2 | Owner 결정 (원문, 구현 범위 승인) | "task-0243 구현을 이 범위로 시작할까요?" | A4 답의 질문. 범위는 이 기록의 범위안 A~G, owned·deny 행, 예상 변경 파일, 테스트 항목, 완료 조건(완료 조건 절: 검사 통과, Reviewer PASS → QA PASS → Owner 최종 승인 → DONE → ff-only, 운영 데이터 불변 기록). 완료 조건 중 Owner 최종 승인, DONE, main 반영은 A12대로 보고 뒤 Owner가 정한다(repair 2) |
| A3 | Owner 결정 (원문, 구현 범위 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A4 | Owner 결정 (원문, 구현 범위 승인) | "범위 승인, 진행해." | 구현 승인. 조건은 A5~A12 |
| A5 | Owner 결정 (원문, 구현 범위 승인) | "task-0243에 등록된 A~G 설계와 승인된 변경 파일 및 테스트 범위 안에서만 구현해 주세요." | 변경 파일은 owned 행의 다섯(새 `goal_budget.py`, `bot_minimal.py`, `run_smoke_tests.py`, SOP §10.1, 이 기록)뿐이다. Discord self-check suite는 `bot_minimal.py` 안에 있다(예상 변경 파일 절의 단서). A~G와 다른 해석은 구현 절 Manager 해석 다섯 줄이다(빈 파일, recorded_only 판정, 잠금 전 첫 읽기, "(예산 제외)" 위치, 모듈 import). 이 중 등록 설계와 동작이 다른 세 가지(빈 파일, 잠금 전 첫 읽기, "(예산 제외)" 위치)는 A54~A58의 Owner 수용으로 정했다 |
| A6 | Owner 결정 (원문, 구현 범위 승인) | "기존에 확정한 정책과 예외 처리 규칙을 그대로 지켜 주세요." | A15~A53의 1단계 해당 조건을 지켰다(각 행). 2단계 이후 조건(A21~A23, A25, A28의 실행 쪽)은 이 단계에 구현하지 않았다 |
| A7 | Owner 결정 (원문, 구현 범위 승인) | "구현 후 테스트, self-review, Reviewer, QA까지 진행하고 결과를 보고해 주세요." | 아래 Implementer 검증, Self-review, Reviewer, QA 절의 순서로 진행한다 |
| A8 | Owner 결정 (원문, 구현 범위 승인) | "다음 사항은 별도 승인 전까지 금지합니다." | A9~A11과 원문의 "봇 재시작", "push" 줄. 모두 하지 않았다 |
| A9 | Owner 결정 (원문, 구현 범위 승인) | "2~4단계 예산 기능 구현" | reserve/settle, 호출 사이 차단, 실행 전 차단, status 운영 검증은 없다. `_run_go`와 `claude_worker.py`는 바뀌지 않았고 smoke 정적 검사가 둘에 `goal_budget`이 없음을 확인한다 |
| A10 | Owner 결정 (원문, 구현 범위 승인) | "`/work` 및 비범위 파일 변경" | `/work` 코드는 바뀌지 않았다. smoke "goal budget: /work makes its task as before and writes no ledger". deny 행 파일은 바뀌지 않았다 |
| A11 | Owner 결정 (원문, 구현 범위 승인) | "`jarvis.bat` 변경" | `jarvis.bat`는 건드리지 않았다(main에서 untracked 그대로) |
| A12 | Owner 결정 (원문, 구현 범위 승인) | "DONE 처리와 최종 반영은 결과 보고 후 별도로 결정하겠습니다." | QA 뒤 결과만 보고하고 DONE, main 반영은 하지 않는다 |
| A13 | Owner 결정 (원문, task 등록 승인) | "이 등록안으로 task를 등록할지 승인해 주세요." | A14 답의 질문 |
| A14 | Owner 결정 (원문, task 등록 승인) | "task 등록 승인해" | TODO 등록만 했다(main 커밋 `6194016`) |
| A15 | Owner 결정 (원문, 목표 예산 정책) | "목표 예산은 필수입니다." | approve는 장부가 없으면 `goal_budget_required`. smoke "goal budget: a goal without a budget is not approved and nothing is written" |
| A16 | Owner 결정 (원문, 목표 예산 정책) | "예산이 없으면 `/goal <id> approve`를 거절합니다." | A15와 같다. 거절은 잠금과 쓰기 전이다 |
| A17 | Owner 결정 (원문, 목표 예산 정책) | "`/work`는 이번 범위에서 제외하고 별도로 취급합니다." | A10과 같다 |
| A18 | Owner 결정 (원문, 목표 예산 정책) | "Lead의 목표 계획 생성 비용은 목표 예산에서 제외합니다." | 장부에는 팀장 비용 줄이 없다. status 예산 줄에 "팀장 계획 비용은 예산에서 제외"라고 적는다 |
| A19 | Owner 결정 (원문, 목표 예산 정책) | "단, `/goal status` 등에서 별도로 확인할 수 있도록 합니다." | 팀장 비용은 기존 사용량 줄(task-0242)에 그대로 보인다. 사용량 줄은 바꾸지 않았다 |
| A20 | Owner 결정 (원문, 목표 예산 정책) | "예산 장부 기록에 실패하면 목표 승인도 차단합니다." | 승인 기록을 쓰지 못하거나 확인하지 못하면 `goal_budget_ledger_write_failed`, task 0개. smoke "a ledger that cannot be written refuses the approval and makes no task", "an approval record that cannot be confirmed refuses the approval with no task" |
| A21 | Owner 결정 (원문, 목표 예산 정책) | "timeout 또는 비용 미확정 호출은 해당 호출의 예약액을 사용액으로 확정합니다." | 2단계(reserve/settle)의 규칙. 이 단계에는 호출 줄이 없어 status는 "장부 기준 사용 $0.00 · 호출별 예산 통제는 아직 적용 전"으로 보인다 |
| A22 | Owner 결정 (원문, 목표 예산 정책) | "예산 증액 후 자동 재개하지 않습니다." | budget 명령은 장부 한 줄만 쓰고 아무것도 실행하지 않는다(응답 문구에도 적음) |
| A23 | Owner 결정 (원문, 목표 예산 정책) | "Owner가 직접 `/go <task> resume`을 실행합니다." | 2·3단계의 차단 뒤 재개 규칙. 이 단계에는 차단이 없어 바뀐 것이 없다 |
| A24 | Owner 결정 (원문, 목표 예산 정책) | "예산 입력은 USD 센트 단위로 제한하고 정수 센트로 저장합니다." | `parse_amount`(소수 둘째 자리까지, float 없음)와 장부의 정수 `amount_cents`. smoke "goal budget: amounts become integer cents, $5 and 5 alike", "every other amount is refused" |
| A25 | Owner 결정 (원문, 목표 예산 정책) | "호출별 예약액은 Worker $0.60, Reviewer $0.35입니다." | 2단계에서 쓴다. 이 단계에는 상수도 두지 않았다 |
| A26 | Owner 결정 (원문, 목표 예산 정책) | "예산 낮추기는 허용하지 않습니다." | 같거나 작은 총액은 `goal_budget_not_increased`, 읽기에서도 줄어든 증액 줄은 손상. smoke "set once, raised only to a larger total" |
| A27 | Owner 결정 (원문, 목표 예산 정책) | "예산 증액은 Owner의 명시적 승인만 허용합니다." | 증액은 Owner 전용 `/goal` 명령(`PRIVILEGED_COMMANDS`)으로만 한다. smoke "only the Owner may set a budget" |
| A28 | Owner 결정 (원문, 목표 예산 정책) | "예산 초과를 우회하는 실행 명령은 제공하지 않습니다." | 우회 명령은 없다. 실행 쪽 차단은 2·3단계다 |
| A29 | Owner 결정 (원문, 목표 예산 정책) | "D-1 단계 순서: 변경합니다." | A30~A33의 순서. 이 task는 1단계다 |
| A30 | Owner 결정 (원문, 목표 예산 정책) | "1단계: 예산 장부와 지정·증액·승인 검증" | 이 task의 범위 전부 |
| A31 | Owner 결정 (원문, 목표 예산 정책) | "2단계: 호출별 reserve/settle 및 호출 사이 차단" | 하지 않았다(A9) |
| A32 | Owner 결정 (원문, 목표 예산 정책) | "3단계: 실행 전 예산 차단" | 하지 않았다(A9) |
| A33 | Owner 결정 (원문, 목표 예산 정책) | "4단계: status 및 운영 검증" | 하지 않았다. 이 단계의 status 표시는 범위안 E·F뿐이다 |
| A34 | Owner 결정 (원문, 목표 예산 정책) | "D-2 금액 범위:" | A35~A37 |
| A35 | Owner 결정 (원문, 목표 예산 정책) | "최소 $0.01" | `BUDGET_MIN_CENTS = 1`. `0`, `0.00`은 `goal_budget_amount_out_of_range` |
| A36 | Owner 결정 (원문, 목표 예산 정책) | "최대 $100.00" | `BUDGET_MAX_CENTS = 10000`. `100.01`, `999.99`는 범위 밖 |
| A37 | Owner 결정 (원문, 목표 예산 정책) | "auto 하위 작업 수 × $2.50보다 예산이 작으면 승인 거절이 아니라 경고만 표시합니다." | "auto 하위 작업 수"는 실제로 만들 하위 작업 수(auto이고 등록된 작업 종류이며 초안 검사를 통과한 것)로 센다. 경고는 응답 줄과 승인 기록의 `warning`뿐이고 승인은 한다. smoke "the record is reused and the tasks are made"(경고와 함께 승인) |
| A38 | Owner 결정 (원문, 목표 예산 정책) | "D-3 approval_recorded: 기록합니다." | 첫 task를 쓰기 전에 `approval_recorded`를 남긴다. 만들 task가 없으면 남기지 않는다. smoke "the approval is recorded once in the ledger, with the five reuse fields", "an approval with nothing to create records no approval" |
| A39 | Owner 결정 (원문, 목표 예산 정책) | "기록 실패 시 task를 하나도 생성하지 않고 승인을 거절합니다." | A20과 같다 |
| A40 | Owner 결정 (원문, 목표 예산 정책) | "D-4 기존 승인 목표: 이미 승인된 목표에도 최초 예산 지정을 허용합니다." | 연결된 task가 있는 목표는 계획 파일 없이도 budget을 받는다. smoke "a goal approved before task-0243 shows no record and takes a first budget" |
| A41 | Owner 결정 (원문, 목표 예산 정책) | "D-5 손상 장부 복구: 1단계에서는 복구 명령을 제공하지 않습니다." | 복구 명령은 없다. 손상 장부는 approve·budget 모두 `goal_budget_ledger_invalid`이고 파일은 그대로다. smoke "a corrupt ledger refuses approve and budget, is shown as such and is left as it is" |
| A42 | Owner 결정 (원문, 목표 예산 정책) | "Owner 판단에 따라 별도 작업으로 처리합니다." | 응답과 status에 "자동으로 고치지 않습니다 · Owner 판단 필요"를 보인다 |
| A43 | Owner 결정 (원문, 목표 예산 정책) | "D-6 Discord 작성자 ID: 장부에 저장하지 않습니다." | 장부 줄의 키는 `v`, `seq`, `at`, `goal_id`, `event`, `command`와 이벤트별 값뿐이다(키가 하나라도 더 있으면 손상) |
| A44 | Owner 결정 (원문, 목표 예산 정책) | "기존 Owner 권한 검사를 그대로 사용합니다." | `_authorize_command`와 `PRIVILEGED_COMMANDS`는 바꾸지 않았다 |
| A45 | Owner 결정 (원문, 목표 예산 정책) | "D-7 `$` 접두사: 허용합니다." | 금액 앞의 `$` 하나를 받는다(`$$5`는 거절) |
| A46 | Owner 결정 (원문, 목표 예산 정책) | "`5`와 `$5.00`은 동일한 금액으로 처리합니다." | 둘 다 500센트. smoke와 self-check `goal_budget_command` |
| A47 | Owner 결정 (원문, 목표 예산 정책) | "따라서 기존 `approval_recorded`를 재사용하려면 위 5개 항목이 모두 동일해야 합니다." | `APPROVAL_MATCH_FIELDS` 다섯(계획 hash, 판정 버전, 순서 포함 만들 하위 작업, 지금 예산, 경고). smoke "an approval record is reused only when all five fields are the same", "a warning that differs alone refuses the reuse and writes nothing" |
| A48 | Owner 결정 (원문, 목표 예산 정책) | "이 경우 기존 승인 기록을 그대로 재사용하면 안 됩니다." | $5.00 기록 → task 0개 → $10.00 증액 → approve는 재사용하지 않는다. smoke "after a raise the old record is not reused" |
| A49 | Owner 결정 (원문, 목표 예산 정책) | "예산이 달라졌으므로 `goal_approval_record_mismatch`로 거절하고 Owner 판단을 기다려야 합니다." | 그 거절은 장부 줄 수와 task 0개를 그대로 두고, status는 "승인 기록 뒤 바뀜: 예산"과 다음 명령 없음을 보인다 |
| A50 | Owner 결정 (원문, 목표 예산 정책) | "일부 task만 생성된 경우 자동으로 재생성하거나 장부를 수정하지 마세요." | 재승인은 `goal_already_approved`로 task 수·장부 줄 수·task 파일 내용이 그대로다. smoke "a new approval of a partial goal is refused and makes no duplicate task" |
| A51 | Owner 결정 (원문, 목표 예산 정책) | "기존에 확정한 대로 Owner가 판단하도록 유지해 주세요." | status가 전체 하위 작업, 생성됨, 생성되지 않음과 "일부 생성 · Owner 판단 필요"를 따로 보이고 다음 명령을 보이지 않는다. smoke "status tells the whole record, the made task, the missing ones and that the Owner decides" |
| A52 | Owner 결정 (원문, 목표 예산 정책) | "task 등록 승인과 실제 구현 승인은 별개입니다." | 구현은 A4의 범위 승인 뒤에 시작했다 |
| A53 | Owner 결정 (원문, 목표 예산 정책) | "이후에도 구현은 별도의 범위 승인 후에 진행합니다." | 2~4단계는 각각 별도 범위 승인을 받는다 |
| A54 | Owner 결정 (원문, 설계 차이 수용) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A55 | Owner 결정 (원문, 설계 차이 수용) | "설계와 다른 동작 3가지를 수용하고 repair 1회로 기록을 고칠까요?" | A57 답의 질문. 세 가지는 구현 절 Manager 해석의 빈 파일, 잠금 전 첫 읽기, "(예산 제외)" 위치 |
| A56 | Owner 결정 (원문, 설계 차이 수용) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A57 | Owner 결정 (원문, 설계 차이 수용) | "수용, repair 진행" | 세 가지 동작을 그대로 둔다. repair 1(`repair_count=1`, `repair_budget=1`)은 이 기록만 고친다 |
| A58 | Owner 결정 (원문, 설계 차이 수용) | "질문 바로 앞의 보고는 candidate `849b5ec`의 Reviewer minor 지적 2건(구현 절 Manager 해석이 범위안 C에 없는 문장을 인용함, 등록 설계와 다른 동작 세 가지(빈 장부 파일을 예산 없음으로 봄, approve의 잠금 전 첫 읽기, 팀장 비용 제외 문구를 사용량 줄이 아닌 예산 줄에 둠)에 Owner 수용 기록이 없음)을 알리고, 수용하면 repair 1회로 기록만 고치며 코드는 바꾸지 않는다고 제안했다." | repair 1은 이 결정 블록, A5 행, 구현 절 Manager 해석 두 줄(빈 파일, 잠금 전 첫 읽기의 근거), A54~A58, Reviewer 절, Repair 1 절, updated_at만 바꿨다. 코드, smoke, SOP는 바꾸지 않았다 |
| A59 | Owner 결정 (원문, repair 예산 증액) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A60 | Owner 결정 (원문, repair 예산 증액) | "repair 예산을 1회 늘려 A2 행만 고칠까요?" | A62 답의 질문. 대상은 repair 1 candidate의 Reviewer 지적(A2 행의 완료 조건 누락) |
| A61 | Owner 결정 (원문, repair 예산 증액) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A62 | Owner 결정 (원문, repair 예산 증액) | "예산 늘려 고쳐" | `repair_budget`을 2로 늘린다 |
| A63 | Owner 결정 (원문, repair 예산 증액) | "질문 바로 앞의 보고는 repair 1 candidate `29cc65e`의 Reviewer minor 지적 1건(Manager 요약 A2 행이 승인된 범위에서 '완료 조건'을 빠뜨림)과 repair 예산(1회) 소진을 알리고, 예산을 늘리면 A2 행만 고치고 이 결정을 기록하며 코드는 바꾸지 않는다고 제안했다." | repair 2는 A2 행과 이 결정의 기록(이 블록, A59~A63, Reviewer 절, Repair 2 절, 기준선 budget 행, updated_at)만 바꿨다. 코드, smoke, SOP는 바꾸지 않았다 |
| A64 | Owner 결정 (원문, repair·retry 예산 재증액) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A65 | Owner 결정 (원문, repair·retry 예산 재증액) | "repair·retry 예산을 1회씩 늘려 이 응답 문구를 고칠까요?" | A67 답의 질문. 대상은 repair 2 candidate의 Reviewer 지적(장부 쓰기 확인 실패 응답 문구) |
| A66 | Owner 결정 (원문, repair·retry 예산 재증액) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A67 | Owner 결정 (원문, repair·retry 예산 재증액) | "예산 늘려 고쳐" | `repair_budget`을 3으로, `retry_budget`을 2로 늘린다 |
| A68 | Owner 결정 (원문, repair·retry 예산 재증액) | "질문 바로 앞의 보고는 repair 2 candidate `f9c0c11`의 Reviewer minor 지적 1건(장부 쓰기를 확인하지 못한 응답 `goal_budget_ledger_write_failed`가 '기록하지 못해 처리하지 않았습니다'라고만 해, fsync 단계에서 실패해 줄이 이미 써진 경우 budget 증액이 반영됐는데도 처리되지 않았다고 알림)과 그 리뷰가 Reviewer 명령 규칙 위반 3건으로 무효이며 repair(2/2)·retry(1/1) 예산이 모두 소진됐음을 알리고, 예산을 1회씩 늘리면 그 응답 문구와 smoke 검사를 고치며 동작은 바꾸지 않는다고 제안했다." | repair 3은 `goal_budget_ledger_write_failed`의 응답 문구(줄이 써졌을 수 있음, status로 확인, 승인이면 task 없음), SOP 목표 예산 문단의 같은 내용 한 구절, smoke 검사 하나 보강과 새 검사 하나(확인 못 한 증액이 써졌을 수 있다는 응답과 그 뒤 같은 금액 재시도는 `goal_budget_not_increased`), 그리고 이 기록만 바꿨다. 장부 쓰기와 approve·budget의 동작은 바꾸지 않았다 |
| A69 | Owner 결정 (원문, 최종 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A70 | Owner 결정 (원문, 최종 승인) | "task-0243을 최종 승인할까요?" | A72 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A71 | Owner 결정 (원문, 최종 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A72 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인(A12의 별도 결정). DONE 처리와 main ff-only 반영을 한다. history 한 줄, push, 봇 재시작은 포함하지 않는다 |

## 범위 (A4의 범위 승인으로 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/goal_budget.py`(새 파일), `adapters/discord/bot_minimal.py`(/goal budget 분기, approve 검증과 승인 기록, status 예산·승인 상태 줄, 응답 문구), `orchestrator/worker/run_smoke_tests.py`(새 검사, 기존 approve 테스트의 예산 설정, approve 정적 검사 문구), `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1 목표 예산 1단계 문단), 이 task 기록 |
| deny | 실행 전·실행 중 예산 차단, `_run_go`, `claude_worker.py`의 실행·호출·사용량 기록 함수, 사용량 기록 형식, task 모델, Console, `/work`, master-plan, `docs/master-plan-history.md`, 다른 task 기록, 실제 사용량 기록·reports·계획 파일, `jarvis.bat`, `.env`, push, 봇 재시작 |

## 예상 변경 파일 (A4의 범위 승인으로 확정)

| 파일 | 변경 |
| --- | --- |
| `orchestrator/worker/goal_budget.py` | 새 파일: 경로, 읽기·검증, 잠금 쓰기, 센트 파싱, 승인 기록 비교, 생성 상태 분류 |
| `adapters/discord/bot_minimal.py` | `_run_goal` 분기, budget 처리, approve 검증·기록, status 예산·승인 상태 줄, Discord 응답 문구 |
| `orchestrator/worker/run_smoke_tests.py` | 새 검사, 기존 approve 테스트에 예산 설정, approve 정적 검사 문구를 "no Worker lock"으로 |
| `docs/jarvis-multi-agent-sop-v0.1.md` §10.1 | 목표 예산 1단계 문단 |
| 이 task 기록 | 진행 기록 |

Discord `--self-check-suite`에 목표 응답 문구 검사가 있으면 그것도 바뀐다(범위 승인 뒤 조사에서 확정). 확정(A5): self-check suite는 `bot_minimal.py` 안에 있고, 기존 목표 응답 검사(`goal_status_command`, `goal_usage_lines`)는 바뀌지 않았으며 `goal_budget_command` 검사 하나만 더했다.

## 테스트 항목 (등록 시점)

- 금액: $0.01·$100.00 통과, $0·$100.01 거절, `5.001`·`-1`·`1e3`·`5,00`·전각 숫자·빈 값 거절, `5`와 `$5.00` 같음.
- 처음 지정 → 증액 → 같거나 낮은 금액 거절 → 같은 명령 두 번은 한 번만 반영. 이미 승인된 목표에 처음 지정.
- 장부 손상 유형마다 `corrupt`와 승인 거절, 쓰기 실패 시 기록 없음과 승인 거절, 잠금 경합 시 `goal_budget_busy`, 저장소 안 경로·잘못된 goal id 거절.
- approve: 예산 없으면 task 0개, 있으면 지금과 같은 task와 기록 1줄, 예산 부족이면 경고와 함께 승인, 만들 task가 없으면 기록 없음, `approval_command` 불변과 `_goal_brief_for` 통과.
- 재사용(Owner 지정 포함): $5.00 기록 → task 0개 → $10.00 증액 → approve는 `goal_approval_record_mismatch`이고 장부 줄 수와 task 0개가 그대로. 예산과 `plan_sha256`·`policy_version`·`eligible`·`warning`이 같으면 새 줄 없이 재사용. 경고 기준 상수를 바꿔 끼워 `warning`만 다르면 거절. `plan_sha256`·`policy_version`·`eligible`을 하나씩 바꿔도 거절. 다시 읽기만 실패한 경우. 승인 기록 2줄이면 `goal_approval_record_multiple`.
- 일부 생성(Owner 지정 포함): 3개 중 2번째 task 쓰기 실패 뒤 status에 전체 3개, 생성됨 1개(id와 상태), 생성되지 않음 2개, "일부 생성 · Owner 판단 필요"가 정확히 보임. 그 상태에서 approve 재시도는 `goal_already_approved`이고 task 수·장부 줄 수·task 파일 내용 불변(중복 task 0개). 기록 밖 하위 작업의 task와 읽을 수 없는 task 기록은 불일치. status 전후 장부와 task 파일 불변.
- 영향 없음: `/work`와 목표 없는 task의 `/go` 기존 smoke 통과, `_run_go`와 `claude_worker.py`에 `goal_budget`이 나오지 않는 정적 검사.
- 격리: 장부 경로를 임시 폴더로 바꿔 끼우고, QA는 `JARVIS_GOAL_BUDGET_DIR`·`JARVIS_USAGE_LOG`·`JARVIS_REPORT_DIR`를 임시 경로로 준다. 운영 장부 폴더 없음, 사용량 기록 24줄, reports 140개, 계획 파일 10개가 전후 같아야 한다.

## 완료 조건 (등록 시점)

- 위 테스트를 포함해 Worker smoke, Discord self-check, SOP validator, preflight `--require-quotes`, Console·앱 smoke, `check_no_secrets` 통과.
- self-review → Reviewer PASS → QA PASS → Owner 최종 승인 → DONE → main ff-only 반영.
- 운영 데이터 불변을 숫자로 기록. 실제 봇 확인은 Owner의 재시작 승인 뒤 따로 하고, 그 전에는 확인하지 못한 것으로 남긴다.

## 예상 위험 (등록 시점)

- 승인 기록 뒤 task 0개에서 증액하면 예산을 낮출 수 없어 그 목표를 명령으로 다시 승인할 수 없다. 복구는 Owner 판단의 별도 작업이다.
- 일부 생성 상태도 명령으로 이어서 만들 수 없다(Owner 판단의 별도 작업).
- 기존 approve smoke 전체에 예산 설정이 들어가 테스트 변경이 크다.
- approve가 장부 잠금을 쥐는 동안 `budget` 명령은 `goal_budget_busy`가 된다. 같은 목표의 동시 approve는 하나만 통과한다(기존 동작 변화).
- 재시도 사이 Policy 버전이 바뀌면 불일치로 거절된다(fail-closed).
- 2단계 전까지 실행은 예산을 보지 않는다. status 문구로 알리지만 오해할 수 있다.

## 다음 단계

등록 시점에는 "Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다"였고, A4의 범위 승인 뒤 위 기준선과 Start 절대로 했다. 지금 단계: self-review 반영 → candidate commit → Reviewer → QA → Owner에게 결과 보고. DONE 처리와 main 반영은 A12대로 보고 뒤 Owner가 따로 정한다.

## Self-review

Owner가 worktree에서 `/jarvis-self-review task-0243-goal-budget-ledger-and-approve-check 619401601518ebbd0c9f8f6d03840843266f9877`를 실행했다. 사전 조건 3개는 통과했고(preflight exit 0, 작업 트리와 index 같음, Self-review 절 없음) 지적은 major 2건, minor 2건이었다. 모두 candidate 전에 처리했다.

1. (major) 기록의 "다음 단계" 절이 아직 범위 승인을 기다린다고 적었고, 범위안·범위·예상 변경 파일 제목과 self-check 단서가 "범위 승인 때 확정"으로 열려 있었다. 고침: 세 제목을 "A4의 범위 승인으로 확정"으로 바꾸고, self-check 단서 뒤에 확정 내용(기존 목표 응답 검사는 그대로, `goal_budget_command` 하나만 더함)을 적고, "다음 단계"를 지금 단계(self-review 반영 → candidate → Reviewer → QA → 보고)로 고쳤다. 등록 시점 문장은 인용으로 남겼다.
2. (major) A5가 A~G와 다른 해석을 "세 줄"이라 했지만, 범위안 C의 순서(잠금 → 장부 검사)와 다르게 잠금 없이 먼저 읽는 것, 범위안 F의 "(예산 제외)"를 사용량 줄이 아닌 예산 줄에 둔 것이 Manager 해석에 없었다. 또 장부 손상과 예산 기능 전 승인 상태의 예산 줄에는 그 문구가 없었다. 고침: 두 항목을 이유와 함께 구현 절 Manager 해석에 더하고 A5를 "다섯 줄"로 고쳤다. 코드는 예산 줄의 모든 상태(정상, 없음, 예산 기능 전 승인, 장부 손상)에 "팀장 계획 비용은 예산에서 제외"를 붙이도록 고치고, smoke 두 검사(손상 장부, 예산 기능 전 승인)에 그 문구 확인을 더했다.
3. (minor) `_run_goal_approve` docstring이 장부 검사부터 잠금을 쥔다고 읽혔다. 고침: 잠금 없는 첫 읽기가 쓰기 없이 거절하고, 그 뒤 잠금을 잡아 다시 확인하며 마지막 task까지 쥔다고 고쳤다.
4. (minor) SOP 목표 예산 문단이 형식에서 벗어나면 모두 손상이라 했지만 코드는 빈 파일을 예산 없음으로 본다. 고침: SOP 문단에 빈 파일은 예산 없음으로 보고 처음 예산을 받는다는 구절을 더했다.

고친 뒤 SOP validator PASS, Discord `--self-check-suite` rc=0, `git diff --check` 통과, Worker smoke `total=923 failed=0`(같은 임시 경로, 실제 reports 폴더 140개·사용량 기록 24줄·계획 파일 10개·운영 예산 장부 폴더 없음 그대로, 임시 폴더는 지움), preflight `--require-quotes` PASS였다.

## Reviewer (candidate `849b5ec21e3ded8ceb0a26815ce8a979904615d4`)

FINDINGS(minor 2). Reviewer의 self_deviations 1건(`git grep`에 여러 패턴을 정규식 `|`로 묶음)이 있어 이 리뷰는 무효로 본다. 지적은 repair 1에서 고쳤고 새 candidate에 Reviewer를 다시 한다(같은 candidate의 재시도는 하지 않음, `retry_count=0`).

1. 구현 절 Manager 해석이 잠금 전 첫 읽기의 근거로 범위안 C에 "거절하면 아무것도 쓰지 않는다"가 있다고 적었지만, 범위안 C에는 그 문장이 없다. 처리: 근거를 Manager 판단으로 고쳤다.
2. 등록 설계와 동작이 다른 세 가지(빈 장부 파일을 `missing`으로 봄, approve의 잠금 전 첫 읽기, "(예산 제외)" 위치)가 Manager 해석으로만 있고 Owner 수용 기록이 없었다. 처리: Owner에게 물었고 Owner가 "수용, repair 진행"으로 답했다(위 설계 차이 수용 블록, A54~A58).

## Repair 1

- 이 기록: 설계 차이 수용 결정 블록과 A54~A58을 더하고, A5 행과 구현 절 Manager 해석 두 줄(빈 파일이 범위안 A와 다르다는 것, 잠금 전 첫 읽기의 근거)을 고쳤다.
- 코드, smoke, SOP는 바꾸지 않았다. `repair_budget=1`, `repair_count=1`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 preflight `--require-quotes` PASS. 코드 변경이 없어 Worker smoke는 다시 돌리지 않았고 QA에서 돈다.

## Reviewer (candidate `29cc65e995a3b813d3c2c89c5ed3778866c8c61e`)

첫 리뷰는 PASS였지만 self_deviations 1건(`git diff --stat`, 허용 형식에 없는 옵션)이 있어 무효로 보고, source 변경 없이 같은 candidate에 한 번 다시 했다(`retry_count=1`). 다시 한 리뷰는 self_deviations 없이 FINDINGS(minor 1):

1. Manager 요약 A2 행이 승인 문단의 범위 목록(범위안 A~G, owned·deny 행, 예상 변경 파일, 테스트 항목, 완료 조건)에서 "완료 조건"을 빠뜨렸고, 다른 행도 완료 조건 절을 승인과 잇지 않았다. 처리: repair 예산이 소진되어 Owner에게 물었고 Owner가 "예산 늘려 고쳐"로 답했다(위 repair 예산 증액 블록, A59~A63). repair 2에서 고쳤다.

## Repair 2

- 이 기록: A2 행에 완료 조건을 더하고(Owner 최종 승인, DONE, main 반영은 A12대로 보고 뒤 Owner가 정함), repair 예산 증액 블록과 A59~A63을 더하고, 기준선 budget 행을 지금 값으로 고쳤다.
- 코드, smoke, SOP는 바꾸지 않았다. `repair_budget=2`(Owner 결정), `repair_count=2`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 preflight `--require-quotes` PASS. 코드 변경이 없어 Worker smoke는 다시 돌리지 않았고 QA에서 돈다.

## Reviewer (candidate `f9c0c1187c8a9c3e4e28ba8a0494b07a8e07a87b`)

FINDINGS(minor 1). Reviewer의 self_deviations 3건(`git grep`에 패턴을 `|`로 묶음 2건, 허용 형식의 출력이 너무 커 저장 파일로 넘어감 1건)이 있어 이 리뷰는 무효로 본다. 지적은 실제 문제라 repair 3에서 고쳤다.

1. `goal_budget_ledger_write_failed`의 응답이 "예산 장부에 기록하지 못해 처리하지 않았습니다"였지만, `LedgerLock.append`는 `os.write` 뒤 fsync에서 실패해도 이 사유를 돌려주므로 줄이 이미 장부에 있을 수 있다. budget 증액이면 Owner는 처리되지 않았다고 듣지만 장부에는 새 총액이 있고, 다시 보내면 `goal_budget_not_increased`가 된다. 처리: repair·retry 예산이 소진되어 Owner에게 물었고 Owner가 "예산 늘려 고쳐"로 답했다(위 repair·retry 예산 재증액 블록, A64~A68). repair 3에서 고쳤다.

## Repair 3

- `bot_minimal.py`: `goal_budget_ledger_write_failed`의 응답을 "예산 장부 기록을 확인하지 못했습니다. 줄이 써졌을 수 있습니다. `/goal <goal-id> status`로 예산과 승인 기록을 확인하세요(승인이면 task를 하나도 만들지 않았습니다)"로 바꿨다. 동작은 그대로다.
- SOP 목표 예산 문단: 확인하지 못한 쓰기는 줄이 이미 써졌을 수 있어 응답이 status 확인을 안내한다는 구절을 더했다.
- smoke: 확인 못 한 승인 기록 검사에 새 문구 확인을 더하고, 새 검사 "a raise that cannot be confirmed tells the Owner it may have landed and how to check"(fsync 실패한 증액의 응답, 장부의 새 총액, 같은 금액 재시도는 `goal_budget_not_increased`)를 더했다.
- 이 기록: repair·retry 예산 재증액 블록과 A64~A68, 기준선 budget 행, Reviewer 절, 이 절, updated_at.
- `repair_budget=3`, `repair_count=3`, `retry_budget=2`(Owner 결정), `retry_count=1`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 SOP validator PASS, Discord `--self-check-suite` rc=0, Worker smoke `total=924 failed=0`(새 검사 1개, 같은 임시 경로, 실제 reports 폴더 140개·사용량 기록 24줄·계획 파일 10개·운영 예산 장부 폴더 없음 그대로, 임시 폴더는 지움), preflight `--require-quotes` PASS.

## Reviewer 결과 (candidate `c786b1e86e2cee5a75510d8de5f25b7af9219784`)

verdict PASS, findings 없음, self_deviations 없음. 이 절부터는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer unverified(Worker smoke·self-check·SOP validator·preflight 실행 결과, 실제 운영 데이터 불변, 봇 재시작·push 없음)는 아래 QA에서 실행해 확인했다. Reviewer가 repair 3에서 바뀌지 않은 부분을 줄마다 다시 보지 않았다고 적은 항목은, 앞선 리뷰들이 같은 내용을 읽었고 그 뒤 바뀌지 않았다(repair 1·2는 기록만, repair 3은 응답 문구·SOP 한 구절·smoke·기록).

## QA 결과 (candidate `c786b1e86e2cee5a75510d8de5f25b7af9219784`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전 작업 트리 깨끗(ignored 포함), baseline 대비 변경 파일 5개(owned 행 안), `jarvis.bat` 트리에 없음. QA worktree는 지웠다.
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0, `check_no_secrets.py` PASS, Worker smoke `total=924 failed=0`.
- Worker smoke는 `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했다. 실제 reports 폴더 140개, 사용량 기록 24줄, 계획 파일 10개, 운영 예산 장부 폴더 없음이 실행 전후 같았고 임시 폴더는 지웠다.
- 실행 뒤 QA worktree에 ignored `apps/research-council/artifacts/`(Research Council smoke 산출물)만 생겼고 worktree와 함께 지웠다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(SOP §10.1 변경이 candidate에 들어 있다).
- 확인하지 못한 것: 실제 봇에서의 `/goal <goal-id> budget`, 예산 없는 approve 거절, status 예산 줄(봇 재시작 뒤 적용된다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0243을 최종 승인할까요?

[Owner 답]
승인
```

history 한 줄은 승인 범위에 없어 넣지 않았다.

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. `docs/master-plan-history.md`는 바꾸지 않았다. push와 봇 재시작은 하지 않는다.

## 실사용 확인 (실제 봇, 2026-11-24)

Owner의 "봇 재시작해" 지시로, 진행 중인 Worker가 없음을 확인한 뒤 봇 프로세스만 끝냈고 감시 스크립트가 봇을 다시 띄웠다. 그 뒤 Owner가 서비스를 다시 시작해 감시 스크립트(`scripts/discord_bot_service.ps1 -Run`, PID 8728)와 봇(`bot_minimal.py`, PID 18124)이 `2026-11-24 04:26:41 UTC`에 main 체크아웃에서 시작했다. 그 시점 main HEAD는 이 task의 DONE checkpoint `f4f93995903d7312c5c385346649d7d76ccbebf7`이다. 봇은 Discord에 다시 연결했고 시작 점검은 `worker_running=False stalled=0 orphaned=0 other_doing=0`이었다. `jarvis.bat`는 쓰지 않았다.

- 명령과 Discord 메시지(Owner가 붙여 준 원문 기준):
  - `/goal goal-20261121-041038-712 status`: task-0242 실사용 확인과 같은 머리줄, 목표, "승인: 승인 전", 하위 작업 2개(T1 `[needs_owner]`, T2 `[forbidden]`, 둘 다 task 없음) 다음에 "예산: 없음. `/goal goal-20261121-041038-712 budget <USD>`로 정해야 승인할 수 있습니다 · 팀장 계획 비용은 예산에서 제외" 줄과 "사용량(API 환산 추정): 합계 $0.21 · 팀장 1회 $0.21" 줄이 보였다. 다음 명령은 승인으로 만들 task가 없다는 기존 안내 그대로였다(만들 task가 없는 목표라 budget 안내로 바뀌지 않음, `_goal_budget_next`의 규칙대로). 마지막 줄은 읽기만 했다는 기존 문구였다.
  - `/goal goal-20261121-041038-712 budget 5.001`: "❌ error: `goal_budget_amount_invalid`"와 "금액은 USD로 소수 둘째 자리까지 적습니다(예: `5`, `$5.00`, `12.5`)".
  - `/help`: `/goal <goal-id> budget <USD>` 줄과 "예산이 있어야 함"이 들어간 approve 줄이 보였다.
- 실행 뒤 운영 예산 장부 폴더는 없는 그대로이고(금액 형식 거절은 장부 전에 끝난다), 계획 파일은 5319바이트·수정 시각 `2026-11-21 13:11:17 +0900` 그대로, 실제 사용량 기록 24줄, reports 폴더 140개, 계획 파일 10개 그대로이며 main 작업 트리도 그대로다(`jarvis.bat`만 untracked).
- 확인한 것: 실제 봇에서 status가 예산 없음과 팀장 비용 제외를 보이고, budget 명령이 잘못된 금액을 장부 전에 거절하며, 도움말이 새 명령을 보인다. 아무것도 쓰지 않았다.
- 확인하지 못한 것: 올바른 금액의 `budget`(운영 장부 생성), 예산 없는 approve 거절, 승인 기록과 재사용·불일치, 일부 생성 status, 장부 손상·잠금 경합 응답(실제로 승인할 목표가 없어 하지 않았다. smoke와 self-check가 대신한다).
