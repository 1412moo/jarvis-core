# task-0244-goal-budget-call-reserve-settle

- id: `task-0244-goal-budget-call-reserve-settle`
- title: `Goal budget call reserve, settle and block between calls (goal budget stage 2)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-24 04:49 UTC`
- updated_at: `2026-11-25 06:15 UTC`
- summary: `목표 예산 통제 2단계. 목표 task 실행의 Worker·Reviewer·읽기 전용 보고 호출마다 직전에 예산 장부에 예약(reserve)을, 끝나면 정산(settle, usage_logged 포함)을 남기고, 매 호출 직전에 장부와 실제 사용량 기록을 다시 읽어 예산 부족, 사용량 기록 실패, 미정산 예약, 사용량 기록 불일치가 있으면 호출을 막는다. 차단은 새 실행과 봇 재시작 뒤에도 유지되고 자동 복구는 없다. 실행 전 차단(_run_go), /work, 팀장 호출, 사용량 기록 형식은 바꾸지 않는다.`
- completion_evidence: `candidate be26aa917ca02a4471a794bcca1e811aea4b3653 (repair 2): Reviewer PASS (no findings, no self_deviations); QA PASS in a fresh detached worktree (diff check, preflight, SOP validator, Console self-test and smoke, intake smoke, Discord self-check suite, Radar, Studyroom and Research Council smoke, no-secrets, Worker smoke 958/0 with temporary report, usage, goal budget and goal plan paths); Owner final approval`
- source_command: `Owner 지시: 목표 예산 2단계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `419a7e9` (등록 시점 main HEAD = origin/main) |
| 선행 task | task-0243(목표 예산 1단계) DONE, main 반영과 push 완료 |
| 중복 task | `memory/tasks/`에서 `reserve/settle`, `goal_budget_unsettled`, `usage_logged`를 검색해 task-0243 기록(비범위로 언급) 외에는 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL` 상태 task 없음 |
| 승인 범위 | TODO 등록만. 구현, 브랜치·worktree, Start, 봇 재시작, push는 승인되지 않았다 |

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `b1a34a41a35555156b89af311d43f81ef0fa3e7c` (구현 시작 시점 main HEAD, 등록 커밋. origin/main보다 1커밋 앞, 미push) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=2`(Owner 결정, A29), `repair_count=2` |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0244-goal-budget-calls`, 브랜치 `work/task-0244-goal-budget-calls`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 구현 범위 승인)

```text
[Manager 질문]
task-0244 구현을 이 범위로 시작할까요?

[Owner 답]
범위 승인, 진행해
```

질문 바로 앞의 보고는 task-0244를 TODO로 등록하고 main에 로컬 커밋 `b1a34a4`로 남겼다고 알렸고, 구현은 이 기록의 범위안(A~F, owned·deny 행, 테스트 항목, 완료 조건)대로 별도 승인 뒤 시작한다고 했다.

## Start

main 체크아웃에서 baseline에 worktree와 브랜치를 만들고, worktree에서 Console 모듈의 Start Preview(`preview_task_transition`, TODO → DOING, 실행 없음)를 확인한 뒤 `START TASK`로 Confirm(`confirm_task_transition`)했다. 서버는 띄우지 않았다. 그 뒤 summary에서 등록 단계 문장을 빼고 본문을 적었다.

## Owner 결정 (원문, repair 예산 증액)

```text
[Manager 질문]
repair 예산을 1회 늘려 정수 검사를 고칠까요?

[Owner 답]
예산 늘려 고쳐
```

질문 바로 앞의 보고는 repair 1 candidate `49274f2`의 Reviewer minor 지적 1건(repair 1이 reserve 금액 검사를 단계 예약액과의 비교로 바꾸면서 정수 확인이 빠져 `60.0` 같은 소수 금액이 읽히고, status의 금액 표시가 그런 값에서 오류를 낼 수 있음)과 repair 예산(1회) 소진을 알리고, 예산을 늘리면 정수 확인과 smoke 사례 하나만 더하며 다른 코드는 바꾸지 않는다고 제안했다.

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

## Implementer 검증 (작업 트리, candidate 전)

- SOP validator PASS(negative_failures=0), Discord `--self-check-suite` rc=0, `check_no_secrets.py` PASS, `git diff --check` 통과.
- Worker smoke `total=949 failed=0`(baseline 924에서 새 검사 25개). `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했고, 실제 reports 폴더 140개, 사용량 기록 24줄, 계획 파일 10개, 운영 예산 장부 폴더 없음이 실행 전후 같았으며 임시 폴더는 지웠다.
- 새 검사(`goal_budget_call_flow`): 올림 센트와 예약액 확정, reserve→settle 짝과 사용액, reserve·settle 손상 6종, Worker $0.60·Reviewer $0.35 경계와 증액 뒤 통과, 정산 없는 예약의 사용액, 사용량 줄을 못 쓴 호출의 같은 실행·새 gate(재시작)·증액 뒤 차단, 거절이 장부와 사용량 기록을 쓰지 않음, 정산 쓰기 실패로 남은 예약의 차단, 사용량 줄 수 정확 일치(같음·하나 많음·하나 적음·읽지 못한 줄·기록 없음, 첫 예약 전 줄 제외), 예약 없는 목표의 대조 생략, 잠금 대기와 busy, 장부 없는 목표, Worker 세 호출 함수의 거절(프로세스 없음)·비용 전달·오류·시간 초과·예외·사용량 줄 실패·gate 없음, 봇에서 목표 task의 실행(reserve·settle과 status 사용액), recheck 차단의 대기 유지, accept의 장부 무변경, 예산 소진의 호출 사이 멈춤과 증액 뒤 resume, 사용량 줄 실패 뒤 resume 차단과 status 다음 명령 없음, 장부 없는 목표 task의 첫 호출 전 거절.
- self-review 1에서 더한 검사 9개: 예약 쓰기 실패의 프로세스 없음, repair Worker 직전 멈춤(검토된 candidate 보존), 무효 리뷰 재시도 직전 멈춤, 봇을 통한 revise의 reserve·settle과 예산 부족 멈춤(지시 보존), 읽기 전용 보고의 예산 부족(호출 없음, 다시 실행 안내)과 증액 뒤 실제 비용 확정, 장부 없는 승인 목표의 status budget 안내, 장부 손상 목표의 status 다음 명령 없음.
- Console self-test·smoke, intake·Radar·Studyroom·Research Council smoke는 QA에서 fresh worktree로 돌린다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 구현 범위 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A2 | Owner 결정 (원문, 구현 범위 승인) | "task-0244 구현을 이 범위로 시작할까요?" | A4 답의 질문 |
| A3 | Owner 결정 (원문, 구현 범위 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A4 | Owner 결정 (원문, 구현 범위 승인) | "범위 승인, 진행해" | 구현 승인. 범위는 A22 |
| A22 | Owner 결정 (원문, 구현 범위 승인) | "질문 바로 앞의 보고는 task-0244를 TODO로 등록하고 main에 로컬 커밋 `b1a34a4`로 남겼다고 알렸고, 구현은 이 기록의 범위안(A~F, owned·deny 행, 테스트 항목, 완료 조건)대로 별도 승인 뒤 시작한다고 했다." | 범위안 A~F대로 구현했다. 변경 파일은 owned 행의 여섯(`goal_budget.py`, `claude_worker.py`, `bot_minimal.py`, `run_smoke_tests.py`, SOP §10.1, 이 기록)뿐이다. 범위안과 다른 해석은 구현 절 Manager 해석 일곱 줄이다. 완료 조건 중 Owner 최종 승인, DONE, main 반영은 보고 뒤 Owner가 정한다. push, 봇 재시작은 하지 않았다 |
| A5 | Owner 결정 (원문, task 등록 승인) | "이 보완본으로 task-0244를 등록할까요?" | A6 답의 질문 |
| A6 | Owner 결정 (원문, task 등록 승인) | "task 등록 승인해" | TODO 등록만 했다(main 커밋 `b1a34a4`) |
| A7 | Owner 결정 (원문, 2단계 정책) | "추천대로 1~6 확정, 등록안 작성해" | 여섯 결정은 A23. 등록안은 이 기록의 범위안이다 |
| A23 | Owner 결정 (원문, 2단계 정책) | "위 "1~6"은 그 앞 범위안의 추가 결정 항목이며, 추천은 다음과 같았다: 1 호출 비용은 센트로 올림해 정수 센트로 확정, 2 실제 비용이 예약액보다 크면 실제 비용으로 확정하고 초과분은 status에 보임, 3 장부가 없는 목표 task는 첫 호출 전에 `goal_budget_required`로 막음, 4 사용량 기록 실패 차단은 목표 task에만 적용, 5 실행 중 장부 잠금 대기는 최대 5초, 6 이번 단계에서 status 예산 줄을 실제 사용액으로 바꿈." | 1 `ceil_cents`·`charge_for`(Decimal 올림). 2 실제 비용 그대로 확정, status의 "예약액 초과". 3 장부 없으면 `goal_budget_required`(smoke "a goal task whose goal has no ledger is stopped before its first call"). 4 gate는 목표 task에만(`_run_worker_job`), `/work`는 기존 smoke "usage: ..."대로 기록 실패에도 진행. 5 `LOCK_WAIT_SECONDS = 5.0`, 0.2초 간격. 6 status 예산 줄이 사용액·정산·미확정·남음을 보인다 |
| A8 | Owner 결정 (원문, 2단계 정책) | "사용량 기록 실패가 발생하면 해당 실행의 다음 AI 호출을 차단합니다." | 정산 `usage_logged=false`와 `RunGate.failed`로 다음 호출이 `goal_budget_usage_log_failed`. smoke "a usage line that was not written stops the run before its next call" |
| A9 | Owner 결정 (원문, 2단계 정책) | "`/go resume` 등으로 새 실행이 시작되더라도, 이전 실행의 사용량 기록 실패가 해결되지 않았다면 AI 호출을 허용하면 안 됩니다." | 새 실행의 gate가 장부에서 같은 정산을 읽어 막는다. smoke "a new run of that goal (resume, a new gate) is blocked from the ledger before any call" |
| A10 | Owner 결정 (원문, 2단계 정책) | "봇이 재시작되어도 동일한 안전성이 유지되어야 합니다." | 판정은 저장소 밖 장부·사용량 기록 파일에서 읽는다. 새 `RunGate`(메모리 표시 없음)로 확인: smoke "a failed usage line blocks the next call, a new run and a restart, and a raise does not clear it" |
| A11 | Owner 결정 (원문, 2단계 정책) | "settle 기록 실패로 미정산 reserve가 남은 경우에는 기존 정책대로 예약액을 사용액으로 계산해야 합니다." | `spent_cents`에 정산 없는 예약의 예약액을 넣고 `goal_budget_unsettled_call`로 막는다. smoke "an open reserve blocks every later call of the goal and still counts at its reserve" |
| A12 | Owner 결정 (원문, 2단계 정책) | "기록 실패를 단순히 메모리상의 `RunGate` 상태로만 관리해서는 안 됩니다." | `RunGate.failed`는 보조이고 차단 판정(`call_block`)은 파일에서 읽는다 |
| A13 | Owner 결정 (원문, 2단계 정책) | "재시작 후에도 확인할 수 있는 영속적인 처리 방법을 검토해 주세요." | 정산의 `usage_logged`, 정산 없는 예약, 사용량 줄 수 대조 세 가지(범위안 B) |
| A14 | Owner 결정 (원문, 2단계 정책) | "실제 사용량 기록과 예산 장부의 정합성이 확인되지 않는 경우에는 안전하게 호출을 차단해야 합니다." | `usage_log_check`가 확인 불가·불일치면 `goal_budget_usage_unverified`. 예약이 없는 목표는 대조를 건너뛴다(구현 절 Manager 해석 1) |
| A15 | Owner 결정 (원문, 2단계 정책) | "자동으로 장부를 수정하거나 실패 기록을 삭제하는 복구 기능은 추가하지 마세요." | 차단을 풀거나 장부·사용량 기록을 고치는 코드는 없다. 거절은 아무것도 쓰지 않는다(smoke "a refused call writes nothing to the ledger or the usage log") |
| A16 | Owner 결정 (원문, 2단계 정책) | "복구는 별도 Owner 판단으로 진행합니다." | 실패 응답과 status가 "자동 복구 없음 · Owner 판단 필요"와 다음 명령 없음을 보인다 |
| A17 | Owner 결정 (원문, 2단계 정책) | "단, 이번 task의 기존 범위와 변경 파일을 불필요하게 확대하지 마세요." | 변경 파일은 등록안의 여섯 그대로다. `claude_lead.py`, `_run_go`, task 모델, Console은 바꾸지 않았다 |
| A18 | Owner 결정 (원문, 2단계 정책) | "기존 사용량 기록 형식도 변경하지 마세요." | `_append_usage_line`·`_note_usage`·`_note_timeout`은 반환값만 더했고 줄의 키와 순서는 그대로다 |
| A19 | Owner 결정 (원문, 2단계 정책) | "따라서 첫 예약 시각 이후 해당 목표의 Worker·Reviewer 사용량 줄 수와 `usage_logged=true` 정산 수가 정확히 같아야 통과하도록 하는 것이 더 안전합니다." | `usage_log_check`가 `count != logged`면 막는다. smoke "the call lines since the first reserve must match the logged settles exactly" |
| A20 | Owner 결정 (원문, 2단계 정책) | "다만 기존 사용량 기록 형식에 호출 ID가 없으므로 완벽한 개별 호출 대조는 아닙니다." | 개수만 비교한다 |
| A21 | Owner 결정 (원문, 2단계 정책) | "이 한계는 문서에 명시해야 합니다." | SOP 호출별 예산 문단, `usage_log_check` docstring, 이 기록의 범위안 B와 예상 위험에 적었다 |
| A24 | Owner 결정 (원문, task 등록 승인) | "질문 바로 앞의 보고는 사용량 기록 대조 조건을 "첫 예약 이후 이 목표의 Worker·Reviewer 사용량 줄 수가 usage_logged=true 정산 수와 정확히 같을 때만 통과"로 바꾸고, 호출 id가 없어 개수만 비교한다는 한계를 문서에 적겠다고 한 2단계 등록안 보완본이었다. 등록 승인을 받으면 task 기록만 만들고 구현은 별도의 범위 승인 뒤에 시작한다고 했다." | 등록 승인이 묶인 조건은 정확한 개수 대조와 개수만 비교한다는 한계의 문서화다. 충족은 A19~A21. 구현은 A4의 범위 승인 뒤에 시작했다(repair 1) |
| A25 | Owner 결정 (원문, 2단계 정책) | "이전에 확정한 목표 예산 정책(task-0243 기록의 "Owner 결정 (원문, 목표 예산 정책)" 블록: 호출 사이 검사, 이미 시작한 호출은 완료, reserve/settle 기준 사용액, Worker $0.60·Reviewer $0.35, timeout·비용 미확정은 예약액 확정, 사용량 기록 실패 시 다음 호출 차단, 자동 재개 없음, 우회 명령 없음, `/work` 제외)은 그대로 적용한다." | 항목별 충족(repair 1): 호출 사이 검사는 `_gated_call`이 세 호출 함수에서 호출 직전에 `before`를 부른다. 이미 시작한 호출은 끝까지 두며 `before`는 다음 호출 전에만 돈다. 사용액은 `spent_cents`(정산 확정액 + 정산 없는 예약)다. 예약액은 `RESERVE_CENTS`(worker 60, reviewer 35)이고 reserve 줄은 그 금액의 정수 센트여야 읽힌다(repair 1, 정수 확인은 repair 2). timeout·비용 미확정·예외는 `charge_for`가 예약액으로 확정한다. 사용량 기록 실패는 다음 호출을 막는다(A8). 증액은 아무것도 실행하지 않는다(smoke "a raise starts nothing by itself"). 우회 명령은 없다. `/work`에는 gate가 없다(`_run_worker_job`, 목표 지시 묶음이 있을 때만) |
| A26 | Owner 결정 (원문, repair 예산 증액) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A27 | Owner 결정 (원문, repair 예산 증액) | "repair 예산을 1회 늘려 정수 검사를 고칠까요?" | A29 답의 질문. 대상은 repair 1 candidate의 Reviewer 지적(reserve 금액의 정수 확인 누락) |
| A28 | Owner 결정 (원문, repair 예산 증액) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A29 | Owner 결정 (원문, repair 예산 증액) | "예산 늘려 고쳐" | `repair_budget`을 2로 늘린다 |
| A30 | Owner 결정 (원문, repair 예산 증액) | "질문 바로 앞의 보고는 repair 1 candidate `49274f2`의 Reviewer minor 지적 1건(repair 1이 reserve 금액 검사를 단계 예약액과의 비교로 바꾸면서 정수 확인이 빠져 `60.0` 같은 소수 금액이 읽히고, status의 금액 표시가 그런 값에서 오류를 낼 수 있음)과 repair 예산(1회) 소진을 알리고, 예산을 늘리면 정수 확인과 smoke 사례 하나만 더하며 다른 코드는 바꾸지 않는다고 제안했다." | repair 2는 `goal_budget._line_error`의 reserve 금액 정수 확인(bool 제외)과 smoke 손상 사례 하나(소수 금액), 그리고 이 기록(이 블록, A26~A30, A25의 정수 언급, Reviewer 절, Repair 2 절, 기준선 budget 행, updated_at)만 바꿨다 |
| A31 | Owner 결정 (원문, 최종 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A32 | Owner 결정 (원문, 최종 승인) | "task-0244를 최종 승인할까요?" | A34 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A33 | Owner 결정 (원문, 최종 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A34 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. DONE 처리와 main ff-only 반영을 한다. history 한 줄, push, 봇 재시작은 포함하지 않는다 |

## 범위안 (등록 시점, 구현 범위 승인으로 확정)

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

## 범위 (구현 범위 승인으로 확정)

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

등록 시점에는 "Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다"였고, 구현 범위 승인 뒤 위 기준선과 Start 절대로 했다. 지금 단계: Owner의 self-review 실행 → 반영 → candidate commit → Reviewer → QA → Owner에게 결과 보고. DONE 처리와 main 반영은 보고 뒤 Owner가 정한다.

## 구현

- `orchestrator/worker/goal_budget.py`
  - 이벤트 `reserve`(call_id, task_id, stage, amount_cents)와 `settle`(call_id, outcome, cost_usd, charged_cents, usage_logged). 읽기 검사: call_id 형식과 반복, task_id·stage 형식, settle이 정산 안 된 reserve 하나를 가리킴, outcome·cost 형식, `charged_cents`가 `charge_for`(올림 센트, 비용 없음·timeout·unknown이면 예약액)와 같음. 예산보다 먼저 올 수 없다(1단계 규칙).
  - `Ledger.calls`, `settles`, `unsettled`, `first_reserve_at`, `settled_cents`, `unsettled_cents`, `spent_cents`, `over_reserve_cents`. `ceil_cents`(Decimal로 올림), `charge_for`.
  - `take_lock_waiting`(busy일 때만 0.2초 간격으로 최대 5초), `usage_log_check`(첫 예약 시각 이후 이 목표의 worker·reviewer 줄 수 == usage_logged 참 정산 수, 없음·크기 초과·읽기 실패·읽지 못한 줄은 확인 불가), `call_block`(없음, 손상, 사용량 기록 실패 정산, 정산 없는 예약, 대조 불가 순서), `RunGate.before`/`after`, `spend_summary`.
- `orchestrator/worker/claude_worker.py`
  - `_ACTIVE_CALL_GATE` contextvar와 `_gated_call(stage)`: gate가 있으면 호출 전 `before`(거절이면 그 사유로 `StageFailure`, 프로세스 시작 없음), 호출 뒤 `finally`에서 `after`(결과, 비용, 사용량 줄 기록 여부). 예외로 끝난 호출은 unknown과 기록 안 됨으로 전한다. gate가 없으면 그대로다.
  - `_run_worker`, `_run_reviewer`, `_run_report_worker`를 `_gated_call`로 감싸고 `_gated_finished`·`_gated_timed_out`이 기존 `_note_usage`·`_note_timeout`을 부른다. 실패 판정(`worker_failed`, 시간 초과)과 그 순서는 그대로다.
  - `_append_usage_line`이 쓰기 성공 여부를, `_note_usage`가 (성공 여부, 비용)을, `_note_timeout`이 성공 여부를 돌려준다. 사용량 기록 형식은 그대로다.
  - `run_pipeline`, `revise_candidate`, `recheck_candidate`, `run_report`에 `call_gate=None` 인자와 contextvar 설정·해제.
- `adapters/discord/bot_minimal.py`
  - `_run_worker_job`: `goal_brief`가 있고 accept가 아닐 때만 `goal_budget.RunGate(GOAL_BUDGET_DIR, goal_id, task_id, REPO_ROOT, claude_worker.USAGE_LOG)`를 네 진입점에 넘기고, 결과에 `goal_id`를 더한다.
  - 실패 응답: `GOAL_CALL_STOP_LABELS`의 설명 줄, 장부·사용량 기록에서 읽은 차단(`GOAL_CALL_BLOCKS`)은 다음 선택지를 "없음 (자동 복구 없음 · Owner 판단 필요)"로 바꾼다.
  - status: 장부가 정상이면 `spend_summary`와 `call_block`을 읽어 예산 줄을 "사용 $x(정산 n회 $a, 미확정 m회 $b)[ · 예약액 초과 $c] · 남음 $d"로 보이고, 차단이면 "⚠️ AI 호출 차단: `사유`(상세) · 자동 복구 없음 · Owner 판단 필요" 줄을 더한다. 차단이면 AI 호출을 하는 다음 명령(`/go`, `resume`)을 보이지 않는다(accept·reject는 그대로).
- `orchestrator/worker/run_smoke_tests.py`
  - 1단계 status 예산 줄 검사를 새 형식으로, 정적 검사 이름을 "/go and the Worker pipeline never name the budget ledger"로 바꿨다(내용은 그대로).
  - 새 `goal_budget_call_flow`: 위 Implementer 검증의 항목.
- SOP §10.1: 목표 예산 문단의 1단계 문장을 고치고 "호출별 예산(task-0244, 2단계)" 문단을 더했다(개수만 비교하는 한계 포함).
- Manager 해석
  - 아직 예약이 하나도 없는 목표는 사용량 기록과 비교할 것이 없어 대조를 건너뛴다. 대조할 호출이 없으므로 "정합성을 확인할 수 없는 경우"가 아니라고 보았다. 첫 호출부터는 대조한다.
  - 호출 직전 검사 때 그 목표의 호출이 진행 중인 경우는 없다(Worker는 전체에서 하나, 검사는 호출 사이). 그래서 그 시점의 정산 없는 예약은 끊긴 호출이나 정산 쓰기 실패로 본다.
  - 실행 중 잠금을 5초 안에 못 잡으면 `goal_budget_busy`로 실행을 멈춘다(FAILED, 다음 선택지는 그대로).
  - status는 장부가 없는 승인된 목표에서 AI 호출을 하는 다음 명령(`/go`, `resume`) 앞에 budget 명령을 먼저 보이고, 장부를 읽을 수 없는(손상·읽기 불가) 목표에서는 그런 명령을 보이지 않는다. accept·reject는 AI 호출이 없어 그대로 보인다(self-review 2·3).
  - `RunGate.failed`(메모리 표시)는 같은 실행의 보조 차단이고, 새 실행과 재시작 뒤의 차단은 장부와 사용량 기록에서 읽는다.
  - 범위안 B는 `after(ticket, cost, timed_out, usage_logged)`였지만, 코드는 `timed_out` 대신 `outcome`(ok, error, timeout, unknown)을 받는다(`after(ticket, cost_usd, outcome, usage_logged)`). settle 줄의 `outcome`을 그대로 넘기려는 것이며 시간 초과는 `outcome=timeout`이다(self-review 7).
  - 장부·사용량 기록 차단으로 멈춘 실패 응답은 AI 호출을 하는 다음 명령을 보이지 않지만, 최종 승인 대기 중인 recheck가 막히면 AI 호출이 없는 accept·reject는 남긴다(self-review 4).

## Self-review

Owner가 worktree에서 `/jarvis-self-review task-0244-goal-budget-call-reserve-settle b1a34a41a35555156b89af311d43f81ef0fa3e7c`를 실행했다. 사전 조건 3개는 통과했고(preflight exit 0, 작업 트리와 index 같음, Self-review 절 없음) 지적은 major 1건, minor 7건이었다. 모두 candidate 전에 처리했다.

1. (major) 등록한 테스트 항목 중 네 묶음(repair Worker 직전 멈춤, 무효 리뷰 재시도 직전 멈춤, 봇을 통한 revise와 읽기 전용 실행, 예약 쓰기 실패)에 smoke가 없었다. 고침: 네 묶음의 smoke를 더했다(Implementer 검증의 self-review 1 항목).
2. (minor) status가 장부 없는 목표에는 차단을 계산하지 않아 `goal_budget_required` 제외 조건이 쓰이지 않았고, 그런 목표에 `/go`를 그대로 보였다. 고침: `_goal_budget_next`가 장부 없는 승인 목표의 `/go`·`resume` 앞에 budget 명령을 보이고, 쓰이지 않던 조건을 지웠다. Manager 해석을 고치고 smoke를 더했다.
3. (minor) 장부를 읽을 수 없는 목표의 status가 `/go`·`resume`을 그대로 보여 SOP와 달랐다. 고침: 손상·읽기 불가 장부를 `/go` 명령의 차단으로 다룬다. smoke를 더했다.
4. (minor) 막힌 recheck의 실패 응답이 다음 선택지를 "없음"으로 바꿔, 여전히 쓸 수 있는 accept·reject도 지웠다. 고침: 최종 승인 대기 중이면 AI 호출이 없는 accept·reject를 남긴다(Reviewer 지적으로 accept가 막힌 대기는 reject만). smoke 기대를 고쳤다.
5. (minor) `GOAL_CALL_BLOCKS` 주석이 모두 파일에서 읽는 차단이라고 했지만 `goal_budget_stage_unknown`과 `goal_budget_ledger_write_failed`는 그렇지 않다. 고침: 주석에 각 사유가 무엇인지 적었다. SOP 문장도 고쳤다(6번).
6. (minor) SOP의 "이 차단들은 … 증액으로도 풀리지 않는다"가 예산 부족까지 포함하는 것으로 읽혔다. 고침: 유지되는 네 차단을 이름으로 적고, 예산 부족은 증액으로, 예산 없음은 예산 지정으로 풀린다고 적었다. 실패 응답과 status가 보이는 다음 명령 문장도 지금 동작대로 고쳤다.
7. (minor) 범위안 B의 `after(ticket, cost, timed_out, usage_logged)`와 코드의 `after(ticket, cost_usd, outcome, usage_logged)`가 달랐는데 Manager 해석에 없었다. 고침: Manager 해석에 한 줄을 더하고 A22의 해석 줄 수를 고쳤다.
8. (minor) 구현 절이 Implementer 검증을 "아래"라고 했지만 위에 있다. 고침: "위"로 고쳤다.

고친 뒤 SOP validator PASS, Discord `--self-check-suite` rc=0(마지막 smoke 뒤 출력을 버린 한 번의 실행이 rc=1이었고, 다시 돌린 네 번은 모두 rc=0·112개 통과였다. 원인은 repair 1에서 확인했다: 이 기록의 `updated_at`이 기록 수정 스크립트의 자리표시자인 채로 self-check가 돌아, self-check 안의 discord-intake smoke가 `task_file_invalid_updated_at`으로 실패했다. 코드 문제가 아니다), `check_no_secrets.py` PASS, `git diff --check` 통과, Worker smoke `total=958 failed=0`(새 검사 9개, 같은 임시 경로, 실제 reports 폴더 140개·사용량 기록 24줄·계획 파일 10개·운영 예산 장부 폴더 없음 그대로, 임시 폴더는 지움), preflight `--require-quotes` PASS였다. 고치는 중 두 번의 smoke에서 새 검사 하나(읽기 전용 보고)가 증액 뒤 재실행의 상태를 읽어 실패했고, 첫 실행 직후의 상태를 읽도록 검사를 고쳤다(코드 변경 없음).

## Reviewer (candidate `88d13bd3795b735c6efe2a76b586e07f891332df`)

FINDINGS(major 1, minor 3), self_deviations 없음.

1. (major) 2단계 정책 블록 끝의 이전 정책 문단(task-0243 정책을 그대로 적용)을 인용하고 충족을 적은 Manager 요약 행이 없었다. 처리: A25를 더했다.
2. (minor) task 등록 승인 블록의 맥락 문단을 인용한 행이 없었다. 처리: A24를 더했다.
3. (minor) reserve 줄의 `amount_cents`가 그 단계의 예약액(60 또는 35)과 달라도 읽혔다. 등록 설계는 "`amount_cents`(60 또는 35)"다. 처리: 읽기 검사가 `RESERVE_CENTS[stage]`와 같은지 본다. smoke 사례를 더했다.
4. (minor) reserve의 `stage`가 목록·객체이면 `in RESERVE_CENTS`가 TypeError를 내 `read_ledger`의 "Never raises"를 어겼다(`event`도 baseline부터 같은 모양). 처리: 둘 다 문자열인지 먼저 본다. smoke 사례를 더했다.

## Repair 1

- `goal_budget.py`: `_line_error`가 `event`와 reserve의 `stage`가 문자열인지 먼저 보고, reserve의 `amount_cents`가 `RESERVE_CENTS[stage]`와 같아야 통과한다.
- `run_smoke_tests.py`: 손상 사례 3개(단계와 다른 예약 금액, 목록인 stage, 목록인 event)를 기존 손상 검사에 더했다.
- 이 기록: A24·A25, 기준선 budget 행, 이 절과 Reviewer 절, updated_at.
- `repair_budget=1`, `repair_count=1`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 Worker smoke `total=958 failed=0`(새 손상 사례 3개는 기존 손상 검사 하나에 들어감, 같은 임시 경로, 실제 reports 폴더 140개·사용량 기록 24줄·계획 파일 10개·운영 예산 장부 폴더 없음 그대로), discord-intake smoke rc=0, Discord `--self-check-suite` 두 번 rc=0, preflight `--require-quotes` PASS. 그 전의 self-check 두 번 rc=1은 이 기록의 `updated_at` 자리표시자를 채우기 전에 돌린 것이었다(위 Self-review 절의 같은 원인).

## Reviewer (candidate `49274f2f75c320c5b747ca6c8927129206cab46b`)

FINDINGS(minor 1), self_deviations 없음.

1. repair 1이 reserve 금액 검사를 `_cents(...)`(정수만)에서 `amount != RESERVE_CENTS[stage]`로 바꾸면서 정수 확인이 빠져, `60.0`·`35.0` 같은 소수 금액이 읽혔다. 그 값은 사용액과 예약액 초과 합계로 이어지고 `format_cents`(`:02d`)가 그런 값에서 오류를 낸다. 등록 설계와 Owner 결정 1은 정수 센트다. 처리: repair 예산이 소진되어 Owner에게 물었고 Owner가 "예산 늘려 고쳐"로 답했다(위 repair 예산 증액 블록, A26~A30). repair 2에서 고쳤다.

## Repair 2

- `goal_budget.py`: reserve의 `amount_cents`가 정수(bool 제외)이고 단계 예약액과 같아야 읽힌다.
- `run_smoke_tests.py`: 기존 손상 검사에 소수 금액 reserve 사례 하나를 더했다.
- 이 기록: repair 예산 증액 블록과 A26~A30, A25의 정수 언급, 이 절과 Reviewer 절, 기준선 budget 행, updated_at.
- `repair_budget=2`(Owner 결정), `repair_count=2`. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.
- repair 뒤 Worker smoke `total=958 failed=0`(소수 금액 사례는 기존 손상 검사 하나에 들어감, 같은 임시 경로, 실제 reports 폴더 140개·사용량 기록 24줄·계획 파일 10개·운영 예산 장부 폴더 없음 그대로), discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, SOP validator PASS, preflight `--require-quotes` PASS.

## Reviewer 결과 (candidate `be26aa917ca02a4471a794bcca1e811aea4b3653`)

verdict PASS, findings 없음, self_deviations 없음. 이 절부터는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer unverified(Worker smoke·intake·self-check·SOP validator·preflight 실행 결과, Console·앱 smoke와 `check_no_secrets`, 실제 운영 데이터 불변)는 아래 QA에서 실행해 확인했다. Reviewer가 줄마다 다시 읽지 않았다고 적은 `run_smoke_tests.py`의 앞선 `goal_budget_call_flow` 사례와 기록 전체 diff는 앞선 세 리뷰가 읽었고, 그 뒤 repair 1·2는 `goal_budget.py`의 reserve 읽기 검사, 손상 사례 4개, 기록만 바꿨다.

## QA 결과 (candidate `be26aa917ca02a4471a794bcca1e811aea4b3653`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전 작업 트리 깨끗(ignored 포함), baseline 대비 변경 파일 6개(owned 행 안), `jarvis.bat` 트리에 없음. QA worktree는 지웠다.
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0, `check_no_secrets.py` PASS, Worker smoke `total=958 failed=0`.
- Worker smoke는 `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했다. 실제 reports 폴더 140개, 사용량 기록 24줄, 계획 파일 10개, 운영 예산 장부 폴더 없음이 실행 전후 같았고 임시 폴더는 지웠다.
- 실행 뒤 QA worktree에 ignored `apps/research-council/artifacts/`(Research Council smoke 산출물)만 생겼고 worktree와 함께 지웠다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(SOP §10.1 변경이 candidate에 들어 있다).
- 확인하지 못한 것: 실제 봇에서 목표 task 실행이 남기는 reserve·settle 줄과 차단 응답(봇 재시작 뒤 적용되고, 실제 실행에는 AI 비용이 든다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0244를 최종 승인할까요?

[Owner 답]
승인
```

history 한 줄은 승인 범위에 없어 넣지 않았다.

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. `docs/master-plan-history.md`는 바꾸지 않았다. push와 봇 재시작은 하지 않는다.
