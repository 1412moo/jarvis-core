# task-0254-goal-status-read-only-resume-and-budget-wording

- id: `task-0254-goal-status-read-only-resume-and-budget-wording`
- title: `Goal status read-only resume hint and budget set reply wording (D3-10)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-29 12:15 UTC`
- updated_at: `2026-11-30 04:44 UTC`
- summary: `task-0252 D3-10 후속. /goal status가 FAILED 읽기 전용 task에 /go <task-id> resume을 안내하지만 /go는 resume_not_for_read_only로 거절하는 불일치를 고쳐 읽기 전용 task에는 다시 실행만 안내하고, 예산 지정 응답의 "호출별 예산 통제는 아직 적용 전입니다" 문구를 2단계 뒤의 사실에 맞게 고친다. 예산 판정, run_check, RunGate, 금액 상수, /go의 거절 규칙은 바꾸지 않는다.`
- completion_evidence: `candidate b12c7c8d97c5236c5adce1fd0ae59706007f331d (repair 0, retry 1 for a Reviewer call missing the approval marker). Reviewer PASS with no findings. QA PASS in a fresh detached worktree (Worker smoke 993/0 on temp paths, Discord self-check, SOP validator, no-secrets, diff check, ops data unchanged). Change 3 wording confirmed by the Owner. Owner final approval. Live bot check not done.`
- source_command: `Owner 지시: D3-10 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `5f4e477` (등록 시점 main HEAD. origin/main보다 1커밋 앞, task-0252 실제 봇 확인 기록) |
| 선행 task | task-0252(3단계) DONE, DONE checkpoint `c2851ea`가 main과 origin/main에 있음. 실제 봇 확인 기록 `5f4e477`은 main에만 있음(미push) |
| 대기 중인 Worker task | `memory/tasks/`에 `NEEDS_APPROVAL`·`DOING` 상태 task 없음 |
| main 추적 파일 | 변경 없음. untracked는 `jarvis.bat`, task-0251 기록, `memory/tasks/task-0253-studyroom-readme-add.md`(task-0252 실제 봇 확인용 TODO) 세 개이며 그대로 둔다 |
| 중복 task | `memory/tasks/`에 task-0254 없음. D3-10을 맡은 task 없음(task-0252 기록에 비범위로만 언급) |
| 승인 범위 | TODO 등록과 이 파일 하나의 main 로컬 커밋만. 구현, worktree, Start·Confirm, 봇 실행·재시작, 실제 AI 호출, push는 승인되지 않았다 |

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `207ebf5121608b221fedfdbce221829b2893425c` (구현 시작 시점 main HEAD, 등록 커밋. origin/main보다 2커밋 앞, 미push) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=1`, `repair_count=0` (SOP §5 기본값) |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0254-goal-status-read-only-resume`, 브랜치 `work/task-0254-goal-status-read-only-resume`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 구현 범위 승인)

```text
[Manager 질문]
task-0254 구현 범위를 지금 승인할까요, 아니면 나중에 할까요?

[Owner 답]
구현 승인
```

질문 바로 앞의 보고는 task-0254 등록(커밋 `207ebf5`)과 다음 권장 작업(구현 범위 승인, push 여부, task-0253 정리 여부)이었다. Manager는 이 답을 아래 "등록안"과 "범위" 절 그대로의 구현 승인으로 읽었다(Manager 해석. Owner 원문은 위 블록 한 줄뿐이다). 등록안이 "정확한 문구는 구현 범위 승인 때 확정한다"고 한 변경 3은 Owner가 문구를 따로 주지 않아 등록안의 예시 문구를 그대로 썼다(Manager 해석). 질문이 문구를 보여 주지 않았으므로 이 답은 문구를 확정하지 않았다. 변경 3의 정확한 문구는 DONE 전 Owner 확인이 남은 열린 항목이었고, 아래 "변경 3 문구 확정" 블록(A14)으로 닫혔다.

## Owner 결정 (원문, 변경 3 문구 확정)

```text
[Manager 질문]
이 문구를 그대로 확정하고 candidate 커밋과 Reviewer로 진행할까요, 아니면 문구를 고칠까요?

[Owner 답]
문구 확정, 진행
```

질문 바로 앞의 보고는 self-review 반영 결과와 지금 들어간 변경 3 문구("목표 task의 실행은 `/go` 전에, AI 호출은 호출마다 이 예산으로 검사합니다. 지정만으로는 실행, task 생성, 상태 변경을 하지 않았습니다.")였다.

## Start

선행 조건을 다시 확인했다(task-0252 DONE, `NEEDS_APPROVAL`·`DOING` task 없음, main 추적 파일 변경 없음). main 체크아웃에서 baseline에 worktree와 브랜치를 만들고, worktree에서 Console 모듈의 Start Preview(`preview_task_transition`, TODO → DOING, 실행 없음)를 확인한 뒤 `START TASK`로 Confirm(`confirm_task_transition`)했다(`updated_at` 12:40 UTC). 서버는 띄우지 않았다. 그 뒤 summary에서 등록 단계 문장을 빼고 본문을 적었다.

## Owner 결정 (원문, task 등록 승인)

```text
[Manager 질문]
D3-10을 이 등록안 그대로 task-0254로 등록할까요, 아니면 고칠 곳이 있을까요?

[Owner 답]
등록안 승인
```

질문 바로 앞의 보고는 아래 "등록안" 절의 표(가칭, 기존 목적, 변경 1~3, 참고 근거, 예상 변경 파일, 범위 밖, 완료 조건, 테스트, 위험)였다. 이 기록은 그 표를 그대로 옮기고 코드 위치만 등록 시점 HEAD로 다시 확인했다.

## Owner 결정 (원문, 3단계 정책 D3-10, task-0252 기록에서 옮김)

```text
D3-10: A 승인. FAILED 읽기 전용 task의 resume 안내 불일치는 3단계에서 제외하고 별도 task로 남깁니다.
```

task-0252 기록의 "Owner 결정 (원문, 3단계 정책)" 블록 중 D3-10 줄이다. D3-10은 이 불일치를 3단계 범위에 넣을지에 대한 결정이었다(A 비범위, B 포함).

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, task 등록 승인) | "[Manager 질문]" | 블록 머리말이다. 조건이 아니다 |
| A2 | Owner 결정 (원문, task 등록 승인) | "D3-10을 이 등록안 그대로 task-0254로 등록할까요, 아니면 고칠 곳이 있을까요?" | A4 답의 질문 |
| A3 | Owner 결정 (원문, task 등록 승인) | "[Owner 답]" | 블록 머리말이다. 조건이 아니다 |
| A4 | Owner 결정 (원문, task 등록 승인) | "등록안 승인" | 등록안을 고치지 않고 TODO로 등록하는 승인으로 읽었다. 이 파일 하나의 main 로컬 커밋까지이며 구현, Start, 봇 재시작, push는 포함하지 않는다 |
| A5 | Owner 결정 (원문, 3단계 정책 D3-10, task-0252 기록에서 옮김) | "D3-10: A 승인." | 3단계에서 뺀 결정이다. 이 task가 그 "별도 task"다 |
| A6 | Owner 결정 (원문, 3단계 정책 D3-10, task-0252 기록에서 옮김) | "FAILED 읽기 전용 task의 resume 안내 불일치는 3단계에서 제외하고 별도 task로 남깁니다." | 변경 1·2의 근거다. 예산 문구(변경 3)는 이 결정이 아니라 task-0252 실제 봇 확인에서 발견한 것이며 등록안 승인(A4)으로 함께 넣었다 |
| A7 | Owner 결정 (원문, 구현 범위 승인) | "[Manager 질문]" | 블록 머리말이다. 조건이 아니다 |
| A8 | Owner 결정 (원문, 구현 범위 승인) | "task-0254 구현 범위를 지금 승인할까요, 아니면 나중에 할까요?" | A10 답의 질문 |
| A9 | Owner 결정 (원문, 구현 범위 승인) | "[Owner 답]" | 블록 머리말이다. 조건이 아니다 |
| A10 | Owner 결정 (원문, 구현 범위 승인) | "구현 승인" | 등록안과 범위 절 그대로의 구현 승인으로 읽었다(Manager 해석). baseline `207ebf5`, worktree, Start, 구현까지이며 봇 재시작, push, 실제 AI 호출은 포함하지 않는다. 변경 3은 등록안 예시 문구를 썼지만, 질문이 문구를 보여 주지 않았고 원문도 문구를 확정하지 않았다. 변경 3의 정확한 문구는 Owner가 확정하지 않은 열린 항목이며 DONE 전에 Owner 확인을 받는다 |

| A11 | Owner 결정 (원문, 변경 3 문구 확정) | "[Manager 질문]" | 블록 머리말이다. 조건이 아니다 |
| A12 | Owner 결정 (원문, 변경 3 문구 확정) | "이 문구를 그대로 확정하고 candidate 커밋과 Reviewer로 진행할까요, 아니면 문구를 고칠까요?" | A14 답의 질문. 질문 앞 보고에 문구 전체를 보였다 |
| A13 | Owner 결정 (원문, 변경 3 문구 확정) | "[Owner 답]" | 블록 머리말이다. 조건이 아니다 |
| A14 | Owner 결정 (원문, 변경 3 문구 확정) | "문구 확정, 진행" | 변경 3 문구를 지금 그대로 확정하고 candidate 커밋과 Reviewer로 진행하는 승인으로 읽었다. A10의 열린 항목은 이것으로 닫혔다. 봇 재시작, push는 포함하지 않는다 |
| A15 | Owner 결정 (원문, 최종 승인) | "[Manager 질문]" | 블록 머리말이다. 조건이 아니다 |
| A16 | Owner 결정 (원문, 최종 승인) | "task-0254를 최종 승인하시겠어요, 아니면 보류하시겠어요?" | A18 답의 질문 |
| A17 | Owner 결정 (원문, 최종 승인) | "[Owner 답]" | 블록 머리말이다. 조건이 아니다 |
| A18 | Owner 결정 (원문, 최종 승인) | "승인" | 질문 앞 보고의 순서대로 Record Completion Evidence → Complete(DOING → DONE) → DONE checkpoint 커밋 → main ff-only 반영으로 읽었다. push, 봇 재시작, 실제 봇 확인, task-0253 정리, QA worktree 정리는 포함하지 않는다 |
| A19 | Owner 결정 (원문, 실제 봇 확인 생략) | "[Manager 질문]" | 블록 머리말이다. 조건이 아니다 |
| A20 | Owner 결정 (원문, 실제 봇 확인 생략) | "실제 봇 확인을 생략할까요, 아니면 테스트 목표 예산을 $0.51로 올려 확인할까요?" | A22~A33 답의 질문 |
| A21 | Owner 결정 (원문, 실제 봇 확인 생략) | "[Owner 답]" | 블록 머리말이다. 조건이 아니다 |
| A22 | Owner 결정 (원문, 실제 봇 확인 생략) | "실제 Discord 봇 응답 확인은 생략합니다." | 생략했다. DONE 뒤 기록만 남긴다 |
| A23 | Owner 결정 (원문, 실제 봇 확인 생략) | "테스트 목표 예산을 $0.51로 올리지 마세요." | 올리지 않았다 |
| A24 | Owner 결정 (원문, 실제 봇 확인 생략) | "운영 예산 장부에 추가 기록도 남기지 마세요." | 장부 파일 2개, 내용 그대로다 |
| A25 | Owner 결정 (원문, 실제 봇 확인 생략) | "task-0254 기록에 다음을 명확히 남겨 주세요." | 아래 여섯 항목을 "실제 봇 확인 (DONE 뒤, 2026-11-30)" 표에 적었다 |
| A26 | Owner 결정 (원문, 실제 봇 확인 생략) | "실제 Discord 명령 응답 확인: 미실시" | 표의 같은 이름 행 |
| A27 | Owner 결정 (원문, 실제 봇 확인 생략) | "봇 프로세스: PID 19280, 새 코드로 실행 확인" | 표의 같은 이름 행 |
| A28 | Owner 결정 (원문, 실제 봇 확인 생략) | "봇 시작 시각: 2026-11-30 01:33 KST" | 표의 같은 이름 행 |
| A29 | Owner 결정 (원문, 실제 봇 확인 생략) | "task-0254 DONE checkpoint: b24b41f" | 표의 같은 이름 행 |
| A30 | Owner 결정 (원문, 실제 봇 확인 생략) | "미확인 사유: 새 문구 확인에 운영 예산 증액이 필요함" | 표의 같은 이름 행 |
| A31 | Owner 결정 (원문, 실제 봇 확인 생략) | "단위 검사, QA, Discord self-check 결과는 기존 PASS 유지" | 표의 검증 결과 행 |
| A32 | Owner 결정 (원문, 실제 봇 확인 생략) | "기록 수정 후 검증 결과를 보고하세요." | 이 기록 커밋 뒤 Owner에게 보고한다 |
| A33 | Owner 결정 (원문, 실제 봇 확인 생략) | "예산 증액, AI 호출, task-0253 실행, 추가 봇 재시작은 하지 마세요." | 하지 않았다. 표의 하지 않은 것 행 |

## 등록안 (Owner 승인, 등록 시점)

| 항목 | 내용 |
| --- | --- |
| 기존 목적 (D3-10 A) | 목표 status가 FAILED 읽기 전용 task에 `/go <task-id> resume`을 안내하는데 `/go`는 `resume_not_for_read_only`로 거절한다(`adapters/discord/bot_minimal.py`의 `_run_go` 쪽 검사, 등록 시점 3329줄). 3단계에서 뺀 이 불일치를 고친다 |
| 변경 1 | `_goal_next_command`의 FAILED 분기(등록 시점 2703~2704줄)에서 읽기 전용 task에는 `/go <task-id>`(다시 실행)만 안내한다. 읽기 전용 판정은 `/go`와 같은 `claude_worker.is_read_only_request`를 쓴다 |
| 변경 2 | `_goal_run_check_next`의 docstring에서 "A FAILED read-only task still shows resume as before" 문장을 현재 동작에 맞게 고친다 |
| 변경 3 | 예산 지정 응답 `_format_goal_budget_reply`의 "호출별 예산 통제는 아직 적용 전입니다" 문구(등록 시점 2312줄)를 2단계(task-0244) 뒤의 사실에 맞게 고친다. 예: "목표 task의 실행은 `/go` 전에, AI 호출은 호출마다 이 예산으로 검사합니다. 지정만으로는 실행, task 생성, 상태 변경을 하지 않았습니다." 정확한 문구는 구현 범위 승인 때 확정한다 |
| 참고 근거 | task-0252 기록의 "실제 봇 확인 (DONE 뒤, 2026-11-29)" 절(`5f4e477`). 그 확인의 2번 응답에서 변경 3의 문구를 실제 봇에서 보았다. FAILED 읽기 전용 경우는 실제 봇에서 재현하지 않았다 |
| 예상 변경 파일 | `adapters/discord/bot_minimal.py`, `orchestrator/worker/run_smoke_tests.py`, 이 task 기록 |
| 범위 밖 (deny) | 예산 판정, `goal_budget.run_check`, `RunGate`, 금액 상수, `/go`의 거절 규칙(`resume_not_for_read_only` 포함), 사용량 기록 형식, `/work`, `jarvis.bat`, 운영 데이터, push, 봇 재시작 |
| 완료 조건 | ① FAILED 읽기 전용 task의 목표 status에 resume이 나오지 않는다. ② FAILED 일반 task의 안내는 지금 그대로다. ③ 예산 지정 응답에 "아직 적용 전" 문구가 없다. ④ 기존 smoke와 self-check가 모두 통과한다 |
| 테스트 | smoke 추가: FAILED 읽기 전용 status 안내, FAILED 일반 status 회귀, 예산 지정 응답 문구(등록 시점에는 이 문구를 직접 검사하는 테스트가 없다). 검증 묶음: Worker smoke(임시 경로), Discord `--self-check-suite`, preflight `--require-quotes`, SOP validator, `check_no_secrets.py` |
| 위험 | 읽기 전용 판정이 제목 문자열 기준이라 `/go`와 어긋나면 안내가 다시 틀어진다(같은 함수를 써서 줄인다). 응답 문구를 부분 문자열로 검사하는 기존 smoke가 있으면 깨질 수 있다. 봇 적용은 재시작이 필요하다 |

## 범위 (등록 시점, 구현 승인(A10)으로 변경 없이 확정)

| 구분 | 경로·항목 |
| --- | --- |
| owned | `adapters/discord/bot_minimal.py`, `orchestrator/worker/run_smoke_tests.py`, `memory/tasks/task-0254-goal-status-read-only-resume-and-budget-wording.md` |
| deny | `orchestrator/worker/goal_budget.py`, `orchestrator/worker/claude_worker.py`, `RunGate`·reserve/settle·금액 상수, `/go`의 거절 규칙(`resume_not_for_read_only` 포함), 사용량 기록 형식, `/work`, Console, 다른 task 기록(task-0252·0253 포함), 운영 데이터, `jarvis.bat`, `.env`, push, 봇 재시작, 실제 AI 호출 |

## 선행 조건과 별도 Owner 승인 사항

- 각각 별도 승인: (1) 구현 범위 승인(baseline, worktree, Start, 구현, 변경 3의 정확한 문구), (2) 봇 재시작과 실제 봇 확인, (3) push.
- (1)은 A10으로 받았다. 변경 3의 정확한 문구는 그 승인에 들어 있지 않아 열린 항목이었고, A14로 확정됐다.
- task-0253(실제 봇 확인용 TODO)의 정리는 이 task의 범위가 아니다.

## 다음 단계

구현 승인(A10), Start, 구현, self-review를 마쳤다. 남은 순서는 self-review 반영 → candidate commit → Reviewer → QA → Owner 최종 승인이다. 변경 3의 정확한 문구는 candidate 전에 Owner가 확정했다(A14). 봇 재시작과 실제 봇 확인, push는 각각 별도 승인이다.

## 구현

- `adapters/discord/bot_minimal.py`
  - 새 `_goal_task_read_only(task_id)`: task 기록의 title을 `/go`와 같은 `claude_worker.is_read_only_request`로 판정한다. 기록을 읽지 못하면 읽기 전용이 아닌 것으로 보아 기존 안내를 그대로 둔다.
  - `_goal_next_command`의 FAILED 분기(변경 1): 읽기 전용 task면 `` `/go <task-id>` (다시 실행 · 읽기 전용 task는 resume이 없습니다)``만 돌려준다. 읽기 전용이 아닌 FAILED task의 안내는 바꾸지 않았다.
  - `_goal_run_check_next` docstring(변경 2): "still shows resume as before" 문장을 지금 동작(읽기 전용 FAILED task는 일반 `/go`만 판정하고 `_goal_next_command`가 resume을 안내하지 않음)으로 고쳤다. 함수 코드는 바꾸지 않았다. 예산이 모자라면 기존대로 증액을 먼저 안내하고 "올린 뒤" 뒤에 고친 다시 실행 안내가 붙는다.
  - `_format_goal_budget_reply`(변경 3): "호출별 예산 통제는 아직 적용 전입니다. 실행, task 생성, 상태 변경은 하지 않았습니다." 줄을 "목표 task의 실행은 `/go` 전에, AI 호출은 호출마다 이 예산으로 검사합니다. 지정만으로는 실행, task 생성, 상태 변경을 하지 않았습니다."로 바꿨다(등록안 예시 문구 그대로, A10).
  - `/go`의 거절 규칙, `run_check`, `RunGate`, 금액 상수는 바꾸지 않았다.
- `orchestrator/worker/run_smoke_tests.py`: 검사 3개를 더했다.
  - `goal_approve_flow`(예산 지정 `$10.00` 검사 바로 뒤): 예산 지정 응답에 "아직 적용 전"이 없고 새 문구 두 문장이 있다.
  - `goal_budget_run_check_flow`: 읽기 전용 목표 task를 `reportempty`로 실패시켜 FAILED로 만든 뒤, (1) 예산이 충분하면 status 다음 명령이 다시 실행 안내 하나이고 resume이 없으며 `/go <task-id> resume`은 여전히 `resume_not_for_read_only`로 거절된다, (2) 예산 $0.60에서 실패해 남은 예산이 모자라면 증액 안내 뒤 "올린 뒤" 자리에 다시 실행 안내만 붙는다.
  - FAILED 일반 task 회귀는 기존 검사("with a whole run left status names both as before", 다시 실행과 resume 둘 다)가 그대로 맡는다. 이 검사는 `goal_budget_run_check_flow` 안에서 일반 FAILED task의 다음 명령 전체를 정확히 비교한다. 등록안 테스트 칸의 "FAILED 일반 status 회귀" 추가 항목을 새 검사 대신 이 기존 검사로 충족한 것으로 보았다(Manager 해석, Reviewer 확인 대상).

## Implementer 검증 (작업 트리, candidate 전)

- Worker smoke `total=993 failed=0`(baseline 990에서 새 검사 3개). `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했고, 실제 reports 147개, 사용량 기록 28줄, 계획 파일 11개, 예산 장부 폴더 파일 2개가 실행 전후 같았으며 임시 폴더는 지웠다(task-0252 때의 27줄·10개·폴더 없음은 그 뒤 task-0252 실제 봇 확인으로 늘었다).
- Discord `--self-check-suite` rc=0, `git diff --check` 통과.
- 실제 `claude` 호출, 실제 봇 실행·재시작, push는 하지 않았다.

## Self-review (candidate 전, Owner 실행)

Owner가 worktree에서 `/jarvis-self-review`를 한 번 실행했다(baseline `207ebf5`, read-only self-reviewer). major 0건, minor 4건이며 모두 이 기록의 서술 문제였다. 코드는 기록에 적힌 동작과 맞는다고 보았다. self-review는 Reviewer 판정이 아니며 이번 반영은 repair로 세지 않는다(`repair_count=0`).

| # | 지적 | 처리 |
| --- | --- | --- |
| S1 | 구현 절이 예산 응답 검사 위치를 `goal_budget_flow`로 적었지만 실제 검사는 `goal_approve_flow` 안에 있다 | 고쳤다. 구현 절을 `goal_approve_flow`(예산 지정 `$10.00` 검사 바로 뒤)로 바꿨다 |
| S2 | 등록안 테스트 칸은 FAILED 일반 status 회귀 smoke를 "추가"한다고 했는데 구현은 기존 검사로 대신했고 해석 표시가 없다 | 기록으로 고쳤다. 기존 검사가 일반 FAILED task의 다음 명령 전체를 정확히 비교하므로 새 검사는 더하지 않았다. 이를 Manager 해석과 Reviewer 확인 대상으로 구현 절에 적었다. 소스는 바꾸지 않았다 |
| S3 | A10이 변경 3의 정확한 문구까지 승인된 것처럼 읽힌다. Owner 원문은 "구현 승인" 한 줄이고 질문은 문구를 보여 주지 않았다 | 고쳤다. A10, 구현 범위 승인 블록 아래 설명, 선행 조건 절에 변경 3의 문구가 Owner가 확정하지 않은 열린 항목이라고 적었다. 다음 단계 절에 DONE 전 Owner 문구 확인을 남은 승인 항목으로 두었다 |
| S4 | 다음 단계 절이 등록 단계 그대로이고 범위 절 제목이 확정 여부를 말하지 않는다 | 고쳤다. 다음 단계를 현재 단계로 바꾸고 범위 절 제목에 A10으로 변경 없이 확정됐다고 적었다 |

반영 뒤 바뀐 파일은 이 기록 하나다. `bot_minimal.py`와 `run_smoke_tests.py`는 self-review 대상 그대로이므로 Worker smoke는 다시 돌리지 않았다. 반영 뒤 preflight 결과는 아래 "Self-review 반영 뒤 검증"에 적는다.

## Self-review 반영 뒤 검증 (작업 트리, candidate 전)

- preflight `check_task_record.py --require-quotes --baseline 207ebf5`: `staged_files=3`, `violations=0`, `status=PASS`, rc=0.
- SOP validator PASS, `check_no_secrets.py` PASS(findings=0), `git diff --cached --check` 통과.
- 소스 두 파일은 self-review 대상 그대로이므로 Worker smoke `total=993 failed=0`과 Discord `--self-check-suite` rc=0 결과를 그대로 쓴다.

## Reviewer 결과 (candidate `b12c7c8d97c5236c5adce1fd0ae59706007f331d`)

이 절부터는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다.

- 첫 호출은 verdict BLOCKED였다. Manager가 Owner 승인 원문을 `=== OWNER APPROVAL (verbatim) ===` 표시 줄 아래에 넣지 않은 호출 형식 문제였고 Reviewer는 아무것도 검토하지 않았다. 소스를 바꾸지 않고 형식만 고쳐 같은 candidate로 다시 불렀다(retry 1/1 사용, `repair_count=0`).
- 두 번째 호출: verdict PASS, findings 없음, self_deviations 없음. 세 파일을 baseline..candidate diff로 읽었고, `/go`의 `read_only` 판정과 같은 `claude_worker.is_read_only_request`를 쓰는 것, 일반 FAILED 회귀를 기존 정확 비교 검사가 맡는다는 Manager 해석도 diff와 `git grep`으로 확인했다.
- Reviewer unverified: Worker smoke와 검증 스크립트 실행 결과(아래 QA에서 실행해 확인), 변경 3 문구를 질문 앞 보고에서 보였다는 Manager 기록(대화 내용이라 허용 명령으로 볼 수 없음), 봇 재시작·push·실제 AI 호출 없음(Manager가 하지 않았다고 기록한다).

## QA 결과 (candidate `b12c7c8d97c5236c5adce1fd0ae59706007f331d`)

- 저장소 밖 새 detached worktree(`jarvis-core-worktrees/qa-task-0254-b12c7c8`)를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전후 작업 트리 깨끗, baseline 대비 변경 파일 3개(owned 행 안).
- Worker smoke `total=993 failed=0`(새 검사 3개와 기존 "with a whole run left status names both as before" 모두 PASS), Discord `--self-check-suite` rc=0, SOP validator PASS, `check_no_secrets.py` PASS, `git diff --check` 통과.
- Worker smoke는 `JARVIS_REPORT_DIR`, `JARVIS_USAGE_LOG`, `JARVIS_GOAL_BUDGET_DIR`, `JARVIS_GOAL_PLAN_DIR`를 임시 경로로 돌려 실행했다. 실제 reports 147개, 사용량 기록 28줄, 계획 파일 11개, 예산 장부 폴더 파일 2개가 QA 전후 같았고 임시 폴더는 지웠다.
- 실제 `claude` 호출, 실제 봇 실행·재시작, push는 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(봇 응답 문구와 안내만 바뀌었고 기준 문서가 다루는 동작이 아니다).
- 확인하지 못한 것: 실제 봇에서 바뀐 예산 지정 응답과 FAILED 읽기 전용 task의 status 안내(봇 재시작 뒤 적용된다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0254를 최종 승인하시겠어요, 아니면 보류하시겠어요?

[Owner 답]
승인
```

질문 바로 앞의 보고는 Reviewer PASS(첫 호출 BLOCKED 뒤 retry), QA PASS, 운영 데이터 변화 없음, 예산 사용(retry 1/1, repair 0/1)과 승인 뒤 순서(completion evidence 기록 → Complete → DONE checkpoint → main ff 병합, push·봇 재시작은 따로 묻는다)였다.

## DONE checkpoint (2026-11-30)

- worktree에서 Console 모듈의 Record Completion Evidence Preview(`preview_completion_evidence`)와 `RECORD EVIDENCE` Confirm, Complete Preview(`preview_task_transition`, DOING → DONE)와 `COMPLETE TASK` Confirm을 차례로 했다. 서버는 띄우지 않았다.
- 이 기록 한 파일을 task 브랜치에 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. push, 봇 재시작, 실제 봇 확인, task-0253 정리는 하지 않았다. main의 untracked `jarvis.bat`, task-0251·task-0253 기록은 그대로다.

## Owner 결정 (원문, 실제 봇 확인 생략)

```text
[Manager 질문]
실제 봇 확인을 생략할까요, 아니면 테스트 목표 예산을 $0.51로 올려 확인할까요?

[Owner 답]
실제 Discord 봇 응답 확인은 생략합니다.
테스트 목표 예산을 $0.51로 올리지 마세요.
운영 예산 장부에 추가 기록도 남기지 마세요.
task-0254 기록에 다음을 명확히 남겨 주세요.
* 실제 Discord 명령 응답 확인: 미실시
* 봇 프로세스: PID 19280, 새 코드로 실행 확인
* 봇 시작 시각: 2026-11-30 01:33 KST
* task-0254 DONE checkpoint: b24b41f
* 미확인 사유: 새 문구 확인에 운영 예산 증액이 필요함
* 단위 검사, QA, Discord self-check 결과는 기존 PASS 유지
기록 수정 후 검증 결과를 보고하세요.
예산 증액, AI 호출, task-0253 실행, 추가 봇 재시작은 하지 마세요.
```

질문 바로 앞의 보고는 push 완료(`c2851ea..b24b41f`), Owner의 봇 재시작 뒤 Manager가 확인한 봇 프로세스, 새 예산 문구는 예산 지정·증액이 성공할 때만 나오므로 Discord에서 보려면 테스트 목표 `goal-20261129-115130-773`의 예산을 $0.50보다 올려 운영 예산 장부에 한 줄을 써야 한다는 점이었다.

## 실제 봇 확인 (DONE 뒤, 2026-11-30)

| 항목 | 결과 |
| --- | --- |
| 실제 Discord 명령 응답 확인 | 미실시(Owner 결정으로 생략) |
| 봇 프로세스 | PID 19280, `C:\project\work\jarvis-core\adapters\discord\bot_minimal.py` 실행, 새 코드로 실행 확인 |
| 봇 시작 시각 | 2026-11-30 01:33 KST(Owner 재시작). DONE checkpoint 커밋 시각 2026-11-30 00:56 KST 뒤이므로 task-0254 코드를 읽었다 |
| task-0254 DONE checkpoint | `b24b41f`(main과 origin/main에 있음) |
| 미확인 사유 | 새 예산 문구는 `/goal <goal-id> budget <USD>`의 지정·증액이 성공할 때만 나온다. 같거나 낮은 금액은 `goal_budget_not_increased`로 거절되어 새 문구가 나오지 않으므로, 확인하려면 운영 예산 증액이 필요하다 |
| 검증 결과 | 단위 검사(Worker smoke 993/0), QA, Discord `--self-check-suite` 결과는 기존 PASS를 유지한다 |
| 하지 않은 것 | 예산 증액, 운영 예산 장부 추가 기록, 실제 AI 호출, task-0253 실행, 추가 봇 재시작 |

FAILED 읽기 전용 task의 status 안내도 실제 봇에서 재현하지 않았다(실패하는 실행이 필요하다).
