# task-0230-goal-plan-prompt-text-limits-and-json-failure

- id: `task-0230-goal-plan-prompt-text-limits-and-json-failure`
- title: `/goal 팀장 계획 프롬프트에 글자 수 한도를 모두 적고 JSON 실패 사유 코드를 세분화`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-13 14:19 UTC`
- updated_at: `2026-11-13 16:36 UTC`
- summary: `실제 봇 /goal 검증에서 팀장 계획이 두 번 goal_answer_malformed:json으로, 진단 실행 한 번이 216자 완료 조건 때문에 task_acceptance로 거절됐다. A: goal_prompt에 파서가 검사하는 모든 텍스트 한도(완료 조건 200자, 목적·지시·Owner 결정 사유 300자, 경로 수와 길이 포함)를 같은 상수로 적는다. B: JSON 실패를 json:text_outside, json:fence, json:decode로 나누고 한국어 설명을 붙인다. 답 원문은 계속 남기지 않고, 파서 한도·판정 기준·Policy Gate·/goal 동작은 바꾸지 않는다.`
- completion_evidence: `candidate 628f247c66297d02733cff4c97e63ea47206450e: Reviewer PASS, no findings; QA PASS in a fresh detached worktree (diff check, preflight, SOP validator, Console self-test and smoke, intake smoke, Discord self-check suite, Studyroom smoke, secrets check, Worker smoke total=820 failed=0); Owner final approval recorded in the task file. Live bot /goal run not yet verified.`
- source_command: `Owner 지시: 제안서 A+B 승인 (Claude Code 세션)`

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `21e411fe4bf28b8d84182f5dfe592806665afd30` (등록 시점 main HEAD = origin/main) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=1`, `repair_count=0` (SOP §5 기본값) |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0230-goal-prompt-limits`, 브랜치 `work/task-0230-goal-prompt-limits`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 진단 실행)

```text
[Manager 질문]
원인을 어떻게 확인할까요?

[Owner 답]
진단 실행 승인
```

질문 앞 Manager 보고(Manager 문장, 승인 원문 아님): 같은 목표로 보낸 실제 봇 `/goal` 두 번이 모두 `goal_answer_malformed:json`으로 실패했고 retry 1회를 썼다. 진단 실행은 봇과 같은 읽기 전용 팀장 명령을 한 번 실행해 답 원문을 저장소 밖 scratchpad에만 남기고 원인을 확인하는 것이며, 실제 `claude` 호출(약 $0.3)이라 Owner 승인이 필요하다고 적었다.

## Owner 결정 (원문, 제안서)

```text
[Manager 질문]
팀장 프롬프트에 글자 수 한도를 명시하는 수정 제안서를 만들까요?

[Owner 답]
제안서 만들기
```

## Owner 결정 (원문, 구현 승인)

```text
[Manager 질문]
task-0230을 어느 범위로 승인할까요?

[Owner 답]
A+B 승인
```

질문 앞 Manager 제안서(Manager 문장, 승인 원문 아님)가 적은 범위:

- A 1: `orchestrator/worker/goal_plan.py`의 `goal_prompt`에 빠진 한도(완료 조건 200자, purpose·worker_request·owner_decision 300자)를 적는다. 숫자를 직접 쓰지 않고 `GOAL_MAX_CRITERION_CHARS`, `GOAL_MAX_LINE_CHARS` 상수에서 넣는다.
- A 2: `orchestrator/worker/run_smoke_tests.py`에 프롬프트가 파서가 검사하는 모든 텍스트 항목의 한도를 상수 값 그대로 담고 있는지 확인하는 검사를 더한다.
- A 제외: 파서 한도와 판정 기준, Policy Gate, 실패한 답 원문을 남기지 않는 계약(SOP §10.1), `/goal`·`approve`·`/go` 동작, Console.
- A 완료 기준: Worker smoke, SOP validator, 사전 점검, 비밀 검사가 통과한다. Owner가 실제 봇에서 같은 목표로 `/goal`을 1회 실행하고, 성공이든 다른 사유의 실패든 그대로 기록한다.
- B: 답 원문을 저장하지 않고 `goal_answer_malformed:json`을 `json:text_outside`(JSON 앞이나 뒤에 다른 글), `json:fence`(코드 블록이 0개도 1개도 아님), `json:decode`(형식은 맞지만 JSON 문법 오류)로 나누고 각 코드에 한국어 설명과 smoke를 붙인다. 내용 문자열은 한 글자도 남기지 않는다. 실패 기록에 사유 코드가 늘어나 SOP 문서 설명 한 줄을 고쳐야 할 수 있다.
- 권장하지 않은 것(범위 밖): JSON 앞뒤 글을 무시하고 읽기, 답 원문을 저장소 밖에 저장.
- 운영: SOP 기본 흐름, 저장소 밖 worktree, push·PR·`jarvis.bat` 범위 밖, 봇 재시작은 QA 통과 뒤 Owner에게 따로 확인한다.

## 조사 (baseline 기준)

- 실제 봇 `/goal` 두 번(`goal-20261113-125135-239`, `goal-20261113-135725-014`, 같은 목표 "Studyroom 콘텐츠 하나를 만들고, 그 내용을 다룬 Daily AI Radar 요약을 이어서 만들어줘")이 모두 `goal_answer_malformed:json`이었다. 11-10~11-11의 계획 6건은 모두 성공했다. 마지막 성공 뒤 팀장 쪽 코드를 바꾼 커밋은 task-0229(`51b4e03`)뿐이고, `goal_plan.py`에 `plan_from_record`만 더해 프롬프트와 답 파서는 그대로다.
- 진단 실행(Owner 승인, 봇과 같은 `claude_lead._consult`와 `goal_plan.goal_prompt`, 저장소 밖 임시 worktree, 답 원문은 scratchpad에만): 답은 코드 블록 하나로 감싼 JSON 2,704자로 읽혔지만 T2의 완료 조건 하나가 216자여서 `goal_answer_malformed:task_acceptance:T2`로 계획 전체가 거절됐다. 사용량 약 $0.3, 임시 worktree는 남지 않았다.
- baseline `goal_prompt`는 goal_summary 300자, title 100자, flow 500자와 하위 작업 8개, 완료 조건 1~5개만 적었다. 파서가 거절하는데 프롬프트에 없던 한도: 완료 조건 200자(`GOAL_MAX_CRITERION_CHARS`), purpose·worker_request·owner_decision 300자(`GOAL_MAX_LINE_CHARS`), 경로 10개(`GOAL_MAX_PATHS`)와 경로 200자(`GOAL_MAX_PATH_CHARS`).
- 봇의 `json` 실패 두 건은 진단 실행에서 재현되지 않았고 답 원문이 없어 원인을 알 수 없다. `_strip_fence`는 답 전체를 감싼 코드 블록 한 쌍만 벗긴다.
- 사유 코드를 문서에 낱낱이 적은 곳은 없다. SOP §10.1과 Discord README는 "사유 코드"와 "등록된 코드의 한국어 설명"으로만 적는다.

## 범위

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/goal_plan.py`, `adapters/discord/bot_minimal.py`(실패 설명 표와 `_goal_failure_label`), `orchestrator/worker/run_smoke_tests.py`, 이 task 기록, `docs/master-plan-history.md`(DONE checkpoint에서 이 task의 완료 항목 한 줄만) |
| deny | 파서 한도 상수와 판정 기준, `orchestrator/worker/policy_gate.py`, `orchestrator/worker/claude_lead.py`, `/goal`·`approve`·`/go` 동작, Console, 답 원문 저장, JSON 앞뒤 글 허용, `docs/master-plan.md`, `docs/master-plan-history.md`(DONE 전), 다른 task 기록, validator, `jarvis.bat`, `.env`, push, 봇 재시작 |

## Start

Console(worktree에서 띄움)의 Create Local Task Preview를 확인하고 Confirm해 TODO 기록을 만들었고, Start Preview(TODO → DOING, 실행 없음)를 확인한 뒤 Confirm했다. 브라우저 창이 숨겨져 있어 화면 대신 Console 화면이 쓰는 같은 Preview·Confirm API(`/api/create-local-task/*`, `/api/task-transition/*`)를 같은 요청 본문으로 불렀다. 첫 Preview 두 번은 한국어 제목이 셸 인코딩으로 깨지거나 slug가 읽기 어려워 Confirm하지 않았고(Preview는 쓰지 않음), 영어 제목의 세 번째 Preview만 Confirm했다. Console은 수정 전에 껐고(8790 포트 listener 없음 확인) 그 뒤 title·summary·source_command를 이 task 내용으로 고쳤다.

## 구현

- `orchestrator/worker/goal_plan.py` (A): `goal_prompt`의 규칙에 한 줄을 더했다. 모든 한도는 글자 수이고 한 칸이라도 넘으면 계획 전체가 거절된다는 것과 title, purpose·worker_request·owner_decision, 완료 조건, 경로 수와 경로 길이, goal_summary, flow의 한도를 적는다. 답 모양 예시의 purpose, acceptance, owner_decision, worker_request에도 한도를 적었고, 예시의 기존 숫자 300·100·500도 상수에서 넣었다. 모든 숫자는 파서와 같은 상수에서 나온다. 파서 한도 값은 바꾸지 않았다.
- `orchestrator/worker/goal_plan.py` (B): `JSON_FAILURE_KINDS`와 `_json_failure_kind`를 더했다. `parse_goal_answer`가 JSON으로 읽지 못하면 `goal_answer_malformed:json:<kind>`를 돌려준다. 코드 블록 표시가 0개도 2개도 아니면(여러 블록이거나 닫히지 않음) `fence`, 코드 블록 하나 밖에 글이 있거나 첫 `{`에서 읽은 JSON 객체 앞뒤에 글이 있으면 `text_outside`, 그 밖은 `decode`다. 코드 블록 하나가 답 전체를 감싸면 `_strip_fence`가 벗긴 것과 같은 본문으로 판단하므로, json이 아닌 언어 표시(예: python)는 객체 앞의 글이 되어 `text_outside`다. 분류는 읽기만 하고 답을 받아들이는 경우를 늘리지 않는다(같은 입력은 이전처럼 실패). 사유에는 정해진 단어만 들어간다.
- `adapters/discord/bot_minimal.py` (B): `GOAL_JSON_FAILURE_LABELS`(세 종류의 한국어 설명, 백틱 없음)를 더하고, `_goal_failure_label`이 `json:<kind>`면 기존 "JSON으로 읽을 수 없습니다" 뒤에 괄호로 그 설명을 붙인다. 모르는 종류와 기존 `json`은 기존 설명만 붙는다.
- `orchestrator/worker/run_smoke_tests.py`: 프롬프트 한도 줄이 파서 상수 값을 모두 담는지, 답 모양 예시가 텍스트 칸마다 한도를 담는지, 상수를 바꾸면 프롬프트가 따라 바뀌는지, 적힌 한도가 파서가 실제로 거절하는 값인지(완료 조건, 목적·지시·Owner 결정 사유, 경로 수, 경로 길이마다 한도는 통과, 한도+1은 거절), JSON 실패 15가지 입력의 종류, 사유에 답 글자가 없는지, 코드 블록 하나 또는 없는 답은 그대로 읽히고 실패 입력은 모두 실패하는지, 세 종류의 한국어 설명을 확인한다. 기존 검사 세 곳의 기대값을 `json:decode`와 새 설명으로 고쳤다.
- Manager 해석: 제안서 A 1은 빠진 한도로 완료 조건, purpose, worker_request, owner_decision을 적었고 A 2는 "파서가 검사하는 모든 텍스트 항목의 한도"를 검사한다고 적었다. 경로 수(10개)와 경로 길이(200자)도 파서가 검사하는 텍스트 한도라서 함께 적었다. 진단 답의 경로는 한도 안이었다.
- Manager 해석: 제안서 B는 SOP 문서 한 줄을 고쳐야 할 수 있다고 적었다. 조사 절대로 사유 코드를 낱낱이 적은 문서가 없어 SOP와 README는 고치지 않았다.

## Implementer 검증 (작업 트리, candidate 전)

- 첫 Worker smoke는 total=820 failed=2였다. 새 검사가 "코드 블록 한 줄(```` ```{…}``` ````)"을 `fence` 실패로 기대했는데 baseline `_strip_fence`는 그 답을 이미 읽는다(새로 받아들인 것 아님). 그 경우를 실패 목록에서 빼 "읽히는 답" 검사로 옮기고, 분류가 답 전체를 감싼 코드 블록 하나를 `_strip_fence`와 같은 본문으로 판단하게 고쳤다(한 줄 코드 블록 안의 깨진 JSON은 `decode`). 프롬프트 한도 줄 첫머리 "Every limit below"를 "Text limits"로 고쳤다(한도가 같은 줄에 있음).
- 수정 뒤: Worker smoke total=820 failed=0(baseline 812에 새 검사 8건, 기존 검사는 기대값 세 곳만 고쳐 그대로 통과), Discord `--self-check-suite` rc=0, discord-intake smoke rc=0, SOP validator PASS, `check_no_secrets.py` PASS, `git diff --check` 통과.
- 실제 `claude` 호출이나 실제 봇 실행은 하지 않았다. 완료 기준의 실제 봇 `/goal` 1회는 main 반영과 봇 재시작 뒤 Owner가 한다(봇 재시작은 Owner에게 따로 확인).
- self-review 전 사전 점검(`check_task_record.py --require-quotes`): 처음 C5(기록 끝 줄바꿈 없음)로 BLOCKED, 줄바꿈을 더한 뒤 status=PASS violations=0. WARNING 하나: `docs/master-plan-history.md`가 owned인데 바뀌지 않음(DONE checkpoint 몫이라 예상한 경고).

## Self-review

SOP §3대로 staged 변경에 `claude -p --agent self-reviewer --tools Read,Grep,Glob`을 한 번 돌렸다(Reviewer 판정 아님, 사용량 추정 $0.45). 지적 여섯 건(모두 minor)과 처리:

1. 코드 블록 첫 줄의 아무 글이나 언어 표시로 읽어, 코드 블록 첫 줄에서 시작해 여러 줄에 걸친 깨진 JSON이 `fence`가 됐다. 2·3과 함께 언어 표시 규칙을 없애 고쳤다. 그런 답은 `decode`이고 smoke에 그 경우를 더했다.
2. 승인된 `fence`의 뜻은 코드 블록 개수인데 코드가 json이 아닌 언어 표시도 `fence`로 보냈다. 그 규칙을 없앴다. 언어 표시는 `_strip_fence`가 남긴 본문에서 객체 앞의 글이 되어 `text_outside`다(구현 절 B 항목, smoke 기대값).
3. `fence` 한국어 설명이 언어 표시 경우를 덮지 못했다. 규칙을 없앴으므로 설명을 "코드 블록 표시가 한 쌍이 아닙니다(코드 블록이 여러 개이거나 닫히지 않았습니다)"로 고쳐 남은 경우만 말하게 했다.
4. 경로 수·경로 길이 한도는 한도·한도+1 검사가 없었다. 두 경우를 그 검사에 더했다(`task_paths`).
5. 요약 A8이 실제 봇 `/goal` 결과를 "이 기록이나 다음 task"에 적는다고 해 완료 기준을 넓혔다. 이 기록에 적고, 적기 전에는 이 task의 완료 보고에서 그 기준을 미확인으로 둔다고 고쳤다.
6. 사전 점검 결과가 기록에 없었다. 위 Implementer 검증 절에 적었다.

수정 뒤 다시 돌린 결과: Worker smoke total=820 failed=0(새 경우는 기존 새 검사 안에 더해 수가 같다), Discord `--self-check-suite` rc=0, discord-intake smoke rc=0, SOP validator PASS, `check_no_secrets.py` PASS, `git diff --check` 통과. 사전 점검은 commit 직전에 다시 돌린다.

## Reviewer 결과 (candidate `628f247c66297d02733cff4c97e63ea47206450e`)

verdict PASS, findings 없음. 이 절과 아래 QA 절은 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer unverified: 기록의 검사 실행 결과(QA에서 실행), 범위 밖 파일(`claude_lead.py`, Console 등)에 `goal_answer_malformed:json`과 정확히 같은지 비교하는 곳이 없는지(QA에서 확인), 실제 봇 `/goal` 1회(main 반영과 봇 재시작 뒤).

## QA 결과 (candidate `628f247c66297d02733cff4c97e63ea47206450e`)

- scratchpad의 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 작업 트리 깨끗(실행 전후), baseline 대비 변경 파일 4개(범위 owned 행 안), `jarvis.bat` 트리에 없음. QA worktree는 지웠다.
- 저장소 전체(smoke와 task 기록 제외)에서 `malformed:json`이 나오는 곳은 `goal_plan.py`의 새 반환 한 줄뿐이다. 그 사유를 정확히 같은지 비교하는 코드는 없다(Reviewer unverified 2).
- `git diff --check` 통과, 사전 점검 rc=0, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Studyroom smoke rc=0, `check_no_secrets.py` PASS, Worker smoke total=820 failed=0.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(사유 코드를 낱낱이 적은 문서가 없고 기록이 candidate에 포함됨).
- 확인하지 못한 것: 완료 기준의 실제 봇 `/goal` 1회. 바뀐 프롬프트가 실제 팀장 답을 한도 안으로 만드는지는 그 실행으로만 확인된다.

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0230을 최종 승인해 main에 반영할까요?

[Owner 답]
최종 승인
```

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `Confirm Complete`로 DONE이 됐다(updated_at `2026-11-13 16:36 UTC`). 브라우저 창 대신 Console 화면이 쓰는 같은 Preview·Confirm API를 불렀다. Console은 worktree에서 띄웠고 끈 상태다(시작한 PID 종료, 8790 포트 listener 없음). `docs/master-plan-history.md` 끝에 이 task 항목을 붙였다. 이 기록과 history 항목을 DONE checkpoint로 브랜치에 커밋한 뒤 로컬 main을 ff-only로 옮긴다. master-plan은 바꾸지 않았다. push와 봇 재시작은 하지 않았다. 완료 기준의 실제 봇 `/goal` 1회는 아직 미확인이며, 봇 재시작 뒤 Owner가 실행하면 결과를 이 기록에 적는다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 진단 실행) | "[Manager 질문]" | 질문의 표지(세 블록 모두 같다) |
| A2 | Owner 결정 (원문, 진단 실행) | "원인을 어떻게 확인할까요?" | A4 답의 질문. 실제 봇 `/goal` 두 번의 `json` 실패 원인 확인 방법 |
| A3 | Owner 결정 (원문, 진단 실행) | "[Owner 답]" | 답의 표지(세 블록 모두 같다) |
| A4 | Owner 결정 (원문, 진단 실행) | "진단 실행 승인" | 봇과 같은 읽기 전용 팀장 명령 1회 실행(실제 `claude`, 약 $0.3). 답 원문은 저장소 밖 scratchpad에만 두었고 저장소는 바꾸지 않았다. 결과는 조사 절. task 등록 전의 조사이며 이 task의 구현 승인이 아니다 |
| A5 | Owner 결정 (원문, 제안서) | "팀장 프롬프트에 글자 수 한도를 명시하는 수정 제안서를 만들까요?" | A6 답의 질문 |
| A6 | Owner 결정 (원문, 제안서) | "제안서 만들기" | 제안서를 채팅으로 냈다(구현 승인 절 아래의 A·B 범위). 제안서만으로는 구현하지 않았다 |
| A7 | Owner 결정 (원문, 구현 승인) | "task-0230을 어느 범위로 승인할까요?" | A8 답의 질문. 선택지는 A+B와 A만 |
| A8 | Owner 결정 (원문, 구현 승인) | "A+B 승인" | 제안서 A와 B 모두의 구현 승인. A 1·2는 구현 절의 프롬프트 한도와 smoke, B는 `json:text_outside`·`json:fence`·`json:decode`와 한국어 설명·smoke. 경로 수·길이 한도도 적은 것과 SOP·README를 고치지 않은 것은 구현 절의 Manager 해석. A 제외 항목(파서 한도, 판정 기준, Policy Gate, 답 원문 비저장 계약, `/goal`·`approve`·`/go` 동작, Console)은 바꾸지 않았다. 권장하지 않은 두 가지(JSON 앞뒤 글 허용, 답 원문 저장)는 하지 않았다. A 완료 기준 중 Worker smoke·SOP validator·비밀 검사·사전 점검은 Implementer 검증 절과 Self-review 절, 실제 봇 `/goal` 1회는 main 반영과 봇 재시작 뒤 Owner가 하며 결과를 이 기록에 적는다. 적기 전에는 이 task의 완료 보고에서 그 기준을 미확인으로 둔다. push·PR·`jarvis.bat`은 범위 밖이고 봇 재시작은 QA 뒤 Owner에게 따로 묻는다 |
| A9 | Owner 결정 (원문, 최종 승인) | "task-0230을 최종 승인해 main에 반영할까요?" | A10 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A10 | Owner 결정 (원문, 최종 승인) | "최종 승인" | candidate `628f247`의 최종 승인. Complete 절대로 completion_evidence 기록, DONE 전이, history 항목, DONE checkpoint, 로컬 main ff-only를 했다. push와 봇 재시작은 이 승인에 들지 않는다. 실제 봇 `/goal` 1회는 아직 미확인이다 |

## 실사용 확인 (DONE 뒤, 완료 기준의 실제 봇 `/goal` 1회)

- 봇 재시작: Owner가 재시작했다. 봇 프로세스는 `2026-11-14 13:29 +0900`에 시작됐고, 이 task의 DONE checkpoint 커밋(`f609138`, `2026-11-14 01:37 +0900`)보다 뒤라서 이 task의 코드로 실행 중이다.
- 실행: Owner가 실패했던 두 번과 같은 목표("Studyroom 콘텐츠 하나를 만들고, 그 내용을 다룬 Daily AI Radar 요약을 이어서 만들어줘")로 실제 봇 `/goal`을 1회 보냈다.
- 결과: **성공**. 계획 파일 `goal-20261114-051510-601.json`(저장소 밖 goal-plans 폴더, `created_at` `2026-11-14 05:15 UTC`)이 생겼다. `goal_answer_malformed`도 `task_acceptance` 거절도 없었다.
  - 계획: T1 `studyroom_content`(`apps/studyroom/content/learn.json`에 학습 주제 1건 추가) → T2 `daily_ai_radar`(T1에 의존, `apps/daily-ai-radar/examples/`에 입력 JSON과 report.md 추가). 2단계, 순서 T1 → T2.
  - policy gate(dry run): `overall` `auto`, auto 2 / needs_owner 0 / forbidden 0.
  - 실행 상태: `dry_run: true`, `executed: false`. `plan_sha256` `ea837bc6faff8e657e6f0d80fe3902c45db2c81d33f59e1d9e9e70169faffcb3`.
  - 비용: 약 $0.26, 약 44초, 10 turn.
- 확인하지 않은 것: `/goal <goal-id> approve`와 `/go` 실행(task-0229의 실제 봇 확인 항목)은 아직 하지 않았다.
