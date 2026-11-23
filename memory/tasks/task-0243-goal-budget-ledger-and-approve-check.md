# task-0243-goal-budget-ledger-and-approve-check

- id: `task-0243-goal-budget-ledger-and-approve-check`
- title: `Goal budget ledger with budget set, raise and approve check (goal budget stage 1)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-23 15:59 UTC`
- updated_at: `2026-11-23 15:59 UTC`
- summary: `목표 예산 통제 1단계. 저장소 밖 목표별 append-only 예산 장부, Owner 전용 /goal <goal-id> budget <USD> 명령(처음 지정과 증액만, 정수 센트, $0.01~$100.00), 예산이 없거나 장부를 쓸 수 없으면 /goal <goal-id> approve 거절, approval_recorded 기록과 5개 항목 재사용 규칙, /goal <goal-id> status의 예산·승인 기록 상태 표시를 더한다. 실행 차단, Worker·Reviewer 호출, /go, /work, 사용량 기록 형식은 바꾸지 않는다. 지금은 TODO 등록만 했고 구현은 별도의 범위 승인 뒤에 시작한다.`
- source_command: `Owner 지시: 목표 예산 1단계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `aa86ffb` (등록 시점 main HEAD = origin/main) |
| 중복 task | `memory/tasks/`에서 `goal_budget`, `goal-budget`, `목표 예산`을 검색해 task-0242 기록(비범위로 언급) 외에는 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL` 상태 task 없음 |
| 승인 범위 | TODO 등록만. 구현, 브랜치·worktree, Start, 봇 재시작, push는 승인되지 않았다 |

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

## 범위안 (등록 시점, 구현 전 범위 승인 필요)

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

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/goal_budget.py`(새 파일), `adapters/discord/bot_minimal.py`(/goal budget 분기, approve 검증과 승인 기록, status 예산·승인 상태 줄, 응답 문구), `orchestrator/worker/run_smoke_tests.py`(새 검사, 기존 approve 테스트의 예산 설정, approve 정적 검사 문구), `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1 목표 예산 1단계 문단), 이 task 기록 |
| deny | 실행 전·실행 중 예산 차단, `_run_go`, `claude_worker.py`의 실행·호출·사용량 기록 함수, 사용량 기록 형식, task 모델, Console, `/work`, master-plan, `docs/master-plan-history.md`, 다른 task 기록, 실제 사용량 기록·reports·계획 파일, `jarvis.bat`, `.env`, push, 봇 재시작 |

## 예상 변경 파일 (범위 승인 때 확정)

| 파일 | 변경 |
| --- | --- |
| `orchestrator/worker/goal_budget.py` | 새 파일: 경로, 읽기·검증, 잠금 쓰기, 센트 파싱, 승인 기록 비교, 생성 상태 분류 |
| `adapters/discord/bot_minimal.py` | `_run_goal` 분기, budget 처리, approve 검증·기록, status 예산·승인 상태 줄, Discord 응답 문구 |
| `orchestrator/worker/run_smoke_tests.py` | 새 검사, 기존 approve 테스트에 예산 설정, approve 정적 검사 문구를 "no Worker lock"으로 |
| `docs/jarvis-multi-agent-sop-v0.1.md` §10.1 | 목표 예산 1단계 문단 |
| 이 task 기록 | 진행 기록 |

Discord `--self-check-suite`에 목표 응답 문구 검사가 있으면 그것도 바뀐다(범위 승인 뒤 조사에서 확정).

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

Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다. 그 전에는 Start, 코드 변경, 브랜치·worktree 생성을 하지 않는다.
