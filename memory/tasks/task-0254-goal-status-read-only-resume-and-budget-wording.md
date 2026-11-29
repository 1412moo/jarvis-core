# task-0254-goal-status-read-only-resume-and-budget-wording

- id: `task-0254-goal-status-read-only-resume-and-budget-wording`
- title: `Goal status read-only resume hint and budget set reply wording (D3-10)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-29 12:15 UTC`
- updated_at: `2026-11-29 12:15 UTC`
- summary: `task-0252 D3-10 후속. /goal status가 FAILED 읽기 전용 task에 /go <task-id> resume을 안내하지만 /go는 resume_not_for_read_only로 거절하는 불일치를 고쳐 읽기 전용 task에는 다시 실행만 안내하고, 예산 지정 응답의 "호출별 예산 통제는 아직 적용 전입니다" 문구를 2단계 뒤의 사실에 맞게 고친다. 예산 판정, run_check, RunGate, 금액 상수, /go의 거절 규칙은 바꾸지 않는다. 지금은 TODO 등록만 했고 구현은 별도의 범위 승인 뒤에 시작한다.`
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

## 범위 (등록 시점, 구현 범위 승인 때 확정)

| 구분 | 경로·항목 |
| --- | --- |
| owned | `adapters/discord/bot_minimal.py`, `orchestrator/worker/run_smoke_tests.py`, `memory/tasks/task-0254-goal-status-read-only-resume-and-budget-wording.md` |
| deny | `orchestrator/worker/goal_budget.py`, `orchestrator/worker/claude_worker.py`, `RunGate`·reserve/settle·금액 상수, `/go`의 거절 규칙(`resume_not_for_read_only` 포함), 사용량 기록 형식, `/work`, Console, 다른 task 기록(task-0252·0253 포함), 운영 데이터, `jarvis.bat`, `.env`, push, 봇 재시작, 실제 AI 호출 |

## 선행 조건과 별도 Owner 승인 사항

- 각각 별도 승인: (1) 구현 범위 승인(baseline, worktree, Start, 구현, 변경 3의 정확한 문구), (2) 봇 재시작과 실제 봇 확인, (3) push.
- task-0253(실제 봇 확인용 TODO)의 정리는 이 task의 범위가 아니다.

## 다음 단계

Owner가 구현 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 Start한다. 그 뒤 SOP 흐름(Implementer → self-review → candidate → Reviewer → QA → Owner)을 따른다.
