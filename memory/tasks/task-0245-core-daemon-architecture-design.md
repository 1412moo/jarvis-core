# task-0245-core-daemon-architecture-design

- id: `task-0245-core-daemon-architecture-design`
- title: `Jarvis Core 데몬 전환 설계 (앱·Web UI·모바일·Discord 공통 core, 설계 문서만)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-25 07:24 UTC`
- updated_at: `2026-11-25 10:00 UTC`
- summary: `Discord 봇 프로세스가 품고 있는 명령 처리와 Worker 실행을 독립 Core 데몬으로 옮기고 자체 앱·Web UI·모바일·Discord를 그 클라이언트로 두는 구조를 설계 문서 하나로 정리한다. 코드와 기준 문서는 바꾸지 않고, 기준 문서 변경은 제안으로만 남긴다. Owner 범위 승인 뒤 설계 문서를 작성했고 Reviewer와 QA를 거친다.`
- completion_evidence: `candidate 3c6ebf7322af07f025e7b50a979902c5991e46b6 (repair 1): Reviewer PASS (no findings); QA PASS in a fresh detached worktree (diff check, preflight, summary quotes, SOP validator, no-secrets, Console self-test and smoke, intake smoke, Discord self-check suite, Radar and Studyroom smoke); Owner final approval`
- source_command: `Owner 지시: Core 데몬 전환 설계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `50cb38f` (등록 시점 main HEAD = origin/main) |
| 선행 조사 | 같은 세션의 읽기 전용 오픈소스 비교 조사(Dodaios `00bb8c9`, OpenClaw `4bb99fe`, OpenJarvis `ae36ac9`). 저장소 변경 없음 |
| 중복 task | `memory/tasks/`에서 Core 데몬, 게이트웨이, 자체 앱, WebSocket을 검색했고 Buzz/Nostr 관련 기록 외에는 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL`, `DOING` 상태 task 없음 |
| 승인 범위 | TODO 등록만. 설계 작성, Start, 기준 문서 수정, 코드 변경, 봇 재시작, push는 승인되지 않았다 |

## Owner 결정 (원문, task 등록 승인)

```text
[Manager 질문]
이 등록안대로 task-0245를 TODO로 등록할지(등록 승인), 고칠 곳이 있는지(수정 후 등록) 알려 주세요.

[Owner 답]
등록 승인
```

질문 바로 앞의 등록안은 이 기록의 범위안, 범위, 완료 조건과 같다. 그 등록안은 Owner가 전달한 검토 의견("Core 데몬 전환 방향을 설계 문서 task로 채택하는 것", "구현은 아직 시작하지 않습니다", "첫 구현부터 Discord를 제거하지 않는 것이 중요합니다")을 바탕으로 했고, master-plan에 방향을 기록하는 일은 설계 승인 뒤 별도 task로 두자는 추천을 포함했다.

## 범위안 (등록 시점, 설계 착수 전 범위 승인 필요)

결과물: `docs/jarvis-core-daemon-v0.1-design.md` 한 건. 담을 내용:

1. 목표와 비목표. Discord는 계속 병행하고, 이번에는 구현하지 않는다.
2. 현재 Discord 종속 지점을 기준 HEAD의 파일과 줄 근거로 정리한다(`_authorize_command` 인증 게이트, 진행 전달, 봇 프로세스 안의 Worker 스레드).
3. 데몬의 책임과 프로세스 모델: 감독, 단일 인스턴스, 크래시 후 복구.
4. 프로토콜: HTTP 명령(Preview/Confirm, idempotency key), WebSocket 이벤트(seq, 재연결), 오류 코드.
5. 인증과 기기 권한: 페어링, 토큰 해시 저장과 폐기, read·operate·approve scope, 127.0.0.1 바인드, 원격 접속 단계(Tailscale Serve).
6. 승인 체계: Discord ID에서 기기·scope·Confirm 문구로 승인 근거를 옮기는 방법, P2-4 불변식과 감사 기록 신원 정책의 선택지.
7. 작업 지속성: job 기록, Worker 잠금, stalled scan과 recover.
8. 기록 위치: 대화와 이벤트는 저장소 밖 SQLite, task 상태는 `memory/tasks/*.md`를 기준으로 유지.
9. 예산·사용량: task-0244 RunGate와 사용량 기록을 데몬 경로에서 같게 통과시키는 방법.
10. 기준 문서 변경안(제안만): SOP §10·§10.1, `SAFETY_KERNEL_PATHS`와 validator, master-plan(잠긴 기능, task-0038 판단), Console D1.
11. 단계 계획: S1 Worker 진행 상황의 읽기 전용 WebSocket 송출(Discord 병행) → Web UI → 승인 이전 → 모바일 읽기.
12. Owner 결정이 필요한 항목 목록과 참고 오픈소스 근거(커밋 고정).

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `docs/jarvis-core-daemon-v0.1-design.md`, 이 task 기록 |
| deny | 코드 전부, `AGENTS.md`, `docs/jarvis-multi-agent-sop-v0.1.md`, `docs/master-plan.md`, `docs/master-plan-history.md`, `docs/task-model.md`, `docs/codex-operating-rules.md`, 다른 task 기록, 봇 수정·재시작, 패키지·로컬 LLM 설치, 외부 네트워크 연결, `jarvis.bat`, `.env`, push |

## 완료 조건 (등록 시점)

- 설계 문서에 범위안 1~12가 모두 있다.
- 현재 코드에 관한 서술은 모두 기준 HEAD에서 확인한 파일과 줄을 근거로 든다.
- 미결정 항목은 Owner 결정 목록으로 분리돼 있다.
- 수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과한다.

## 예상 위험 (등록 시점)

- 설계가 SOP §10 승인 예외(Discord 봇 한정), safety kernel, 감사 신원 불변식, Console D1, master-plan 잠긴 기능에 닿으므로 제안이 기준 문서와 다를 수 있다. 이번 task는 제안까지만 하고 기준 문서는 바꾸지 않는다.
- 오픈소스 프로젝트는 빠르게 바뀌므로 근거는 조사 커밋에 고정한다.

## 다음 단계 (등록 시점)

Owner가 설계 범위를 승인하면 baseline을 정하고 설계 문서를 작성한다. 그 전에는 설계 작성, Start, 코드·기준 문서 변경을 하지 않는다.

## Owner 결정 (원문, 범위 승인)

```text
[Manager 질문]
설계 문서 작성 범위를 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요.

[Owner 답]
범위 승인
```

승인된 범위는 위 범위안 1~12, 범위 표(owned: 설계 문서와 이 기록), 완료 조건과 같다. push와 봇 재시작은 포함하지 않는다.

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `77e419070682154e42b91c58384aca097da59b24` (main, task-0245 등록 커밋) |
| worktree | 저장소 밖 `jarvis-core-worktrees/task-0245-core-daemon-design`, 브랜치 `work/task-0245-core-daemon-design` |
| 시작 시 상태 | 작업 트리 깨끗, `NEEDS_APPROVAL`·`DOING` 상태 task 없음 |

## Start

worktree에서 Console 모듈의 `preview_task_transition`(action `start`, TODO → DOING, 실행 없음)을 확인한 뒤 `confirm_task_transition`에 `START TASK`로 Confirm했다. 서버는 띄우지 않았다. 그 뒤 summary를 이 단계에 맞게 고치고 본문을 적었다.

## 구현

- `docs/jarvis-core-daemon-v0.1-design.md`를 새로 만들었다. 범위안 1~12는 문서 1~12절이고, 13절에 참고 오픈소스 근거(커밋 고정)를 더했다.
- 코드 근거 줄 번호는 baseline에서 다시 확인했다. task-0244 커밋으로 `bot_minimal.py`의 줄이 조사 보고 때와 달라져(예: `_run_command` 4385 → 4464) baseline 값으로 적었다.
- Manager 해석: 감사 신원 결정(D-3)은 master-plan에 이미 대기 중인 "승인 감사 기록에 승인자 ID 추가 여부"와 같은 결정이라 6.2절에 그렇게 적었다. 새 결정 항목을 만들지 않았다.
- 기준 문서, 코드, 다른 task 기록은 바꾸지 않았다.

## Implementer 검증 (작업 트리, candidate 전)

- 문서에 인용한 파일:줄을 baseline에서 grep으로 대조했다(2·3·4·6·7·9·10절).
- `check_no_secrets.py`, SOP validator, `git diff --cached --check`는 아래 사전 점검에서 돌렸고 QA에서 candidate 기준으로 다시 돌린다.

## 사전 점검 (staged, candidate 전)

| 검사 | 결과 |
| --- | --- |
| `scripts/check_task_record.py --require-quotes` | violations=0, PASS (staged 파일 2개) |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | negative_failures=0, PASS |

self-review 수정 뒤 같은 검사를 다시 돌린 결과는 Self-review 절에 적는다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| L1 | Owner 결정 (원문, task 등록 승인) | "[Manager 질문]" | 블록 구분 라벨이다. 조건이 아니며, 범위 승인 블록의 같은 라벨에도 해당한다. 질문 문장은 A1·A3에 인용했다 |
| L2 | Owner 결정 (원문, task 등록 승인) | "[Owner 답]" | 블록 구분 라벨이다. 조건이 아니며, 범위 승인 블록의 같은 라벨에도 해당한다. Owner 답 원문은 A2·A4에 인용했다 |
| A1 | Owner 결정 (원문, task 등록 승인) | "이 등록안대로 task-0245를 TODO로 등록할지(등록 승인), 고칠 곳이 있는지(수정 후 등록) 알려 주세요." | Manager 질문이다. 선택지는 등록 승인과 수정 후 등록 두 가지였다 |
| A2 | Owner 결정 (원문, task 등록 승인) | "등록 승인" | TODO 등록만 승인됐다(커밋 `77e4190`). 설계 작성과 Start는 이 승인에 들지 않았다 |
| A3 | Owner 결정 (원문, 범위 승인) | "설계 문서 작성 범위를 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요." | Manager 질문이다. 범위는 범위안 1~12, 범위 표(owned·deny), 완료 조건이다 |
| A4 | Owner 결정 (원문, 범위 승인) | "범위 승인" | 설계 작성이 승인됐다. 바뀐 파일은 owned 두 파일뿐이고 deny 경로(코드, 기준 문서, 다른 task 기록, `jarvis.bat`, `.env`)는 바꾸지 않았다. 봇 재시작, 설치, 외부 연결, push는 하지 않았다 |
| A5 | 완료 조건 (등록 시점) | "설계 문서에 범위안 1~12가 모두 있다." | 문서 1~12절이 범위안 1~12와 같은 순서로 있다. 13절은 참고 근거다 |
| A6 | 완료 조건 (등록 시점) | "현재 코드에 관한 서술은 모두 기준 HEAD에서 확인한 파일과 줄을 근거로 든다." | "기준 HEAD"는 등록 시점 `50cb38f`가 아니라 설계를 쓴 baseline `77e4190`으로 읽었다. 두 커밋 사이에는 이 기록만 더해졌다. 줄 번호는 baseline에서 대조했고 self-review가 찾은 어긋남은 고쳤다 |
| A7 | 완료 조건 (등록 시점) | "미결정 항목은 Owner 결정 목록으로 분리돼 있다." | 12절 D-1~D-9에 모았다 |
| A8 | 완료 조건 (등록 시점) | "수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과한다." | 사전 점검과 self-review는 끝났다. Reviewer와 QA는 candidate 뒤에 한다 |
| A9 | Owner 결정 (원문, 최종 승인) | "task-0245를 최종 승인할까요?" | A10 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A10 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. DONE 처리와 main ff-only 반영을 한다. master-plan·history 변경, push, 봇 재시작은 포함하지 않는다 |

## Self-review

Owner가 `/jarvis-self-review task-0245-core-daemon-architecture-design 77e419070682154e42b91c58384aca097da59b24`로 실행했다. self-review는 Reviewer 판정이 아니다. minor 6건이 나왔고, 범위 밖 변경과 deny 경로 변경은 없다고 했다.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | Manager 요약의 A1·A3 라벨 행이 비어 있고 Owner 답 원문 인용 행이 없다 | 라벨 행은 `check_task_record --require-quotes`(C6)가 인용을 요구해 지울 수 없어서 L1·L2로 두고 해석 칸을 채웠다. 질문과 Owner 답("등록 승인", "범위 승인")은 A1~A4에 각각 한 행씩 인용했다 |
| 2 | 요약에 완료 조건 충족과 deny 준수가 없고, 기준 HEAD `50cb38f`와 baseline `77e4190` 차이가 정리되지 않았다 | A4에 deny 준수를, A5~A8에 완료 조건별 충족을 적었다. A6에 기준 HEAD를 baseline으로 읽은 해석을 적었다 |
| 3 | "아래 사전 점검"이 가리키는 절이 없다 | 사전 점검 절을 만들어 결과를 적었다 |
| 4 | 설계 문서 2.1의 `_authorize_command` 호출 줄이 `:6559`(주석 줄)다 | `:6560`으로 고쳤다. 2.2의 `:6559` 주석 인용은 그대로 뒀다 |
| 5 | 3.1이 `PROGRESS_STAGES`를 `_make_progress`의 정의로 적었다 | `PROGRESS_STAGES` (`claude_worker.py:1872`)와 봇의 전달부 `_make_progress` (`bot_minimal.py:3734`)로 나눠 적었다 |
| 6 | 5.2 scope 표에 `/run`·`/retry`가 없고, `/goal <id> status`의 scope가 9절 예산 표시와 맞지 않는다 | `/run`·`/retry`를 폐기 명령으로 표에 넣고 어떤 scope에도 열지 않는다고 적었다. `/goal <id> status`는 D-9로 넘기고 정하기 전에는 `operate`로 보며, 9절에 그동안 `read` 기기에는 예산을 보이지 않는다고 적었다 |

수정 뒤 재점검은 아래와 같다.

| 검사 | 결과 |
| --- | --- |
| `scripts/check_task_record.py --require-quotes` | 첫 재점검에서 C6 위반 1건(라벨 행 "[Manager 질문]", "[Owner 답]" 미인용). 라벨 행을 L1·L2로 되살린 뒤 violations=0, PASS |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | negative_failures=0, PASS |

## Reviewer 1차 (candidate `d0da875f88077e1bd2e7e69b0588790abb473caf`)

verdict FINDINGS, minor 2건. Reviewer PASS는 QA PASS·승인·release 권한이 아니다.

| # | 지적 | Repair |
| --- | --- | --- |
| 1 | 2.2의 `claude_lead.py`·`task_file_writer.py` 행, 3.1 Gateway 행의 Console 패턴, 9절 `goal_budget.py` 모듈 주석에 줄 근거가 없다 | 각각 `claude_lead.py:19-35`, `run_web_app.py:65`, `run_web_app.py:4681`·`:4248-4252`·`:3170`, `goal_budget.py:17-18`을 baseline에서 확인해 넣었다 |
| 2 | 5.2의 `/run`·`/retry` 행이 빈 줄 때문에 표 밖에 있다 | 빈 줄을 지워 scope 표의 행으로 넣었다 |

Manager가 repair budget 안에서 처리했다: `repair_count` 0 → 1 (`repair_budget=1` 소진). 이전 Reviewer 결과는 무효이고 새 candidate에 Reviewer → QA를 다시 한다.

Reviewer가 미확인으로 남긴 항목 가운데 `50cb38f`..`77e4190` 차이(A6 근거)는 Manager가 `git diff --name-status`로 확인했고, 결과는 아래 재점검 표에 적는다.

| 검사 (repair 뒤, staged) | 결과 |
| --- | --- |
| `git diff --name-status 50cb38f 77e4190` | `A memory/tasks/task-0245-core-daemon-architecture-design.md` 한 줄. A6 해석의 근거 |
| `scripts/check_task_record.py --require-quotes` | violations=0, PASS |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | negative_failures=0, PASS |

## Reviewer 2차 (candidate `3c6ebf7322af07f025e7b50a979902c5991e46b6`)

verdict PASS, findings 없음. 이 절부터는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer는 self_deviations 5건을 스스로 보고했다: 허용 형식 밖의 `git grep -i` 3건과 `\|` 대안 패턴 2건이다. 모두 candidate hash에 묶인 읽기 전용 grep이었고 판정은 허용 형식의 다른 명령 결과로도 뒷받침된다. Reviewer unverified 가운데 사전 점검 실행 결과는 아래 QA에서 실행해 확인했다. A6 근거(`50cb38f`..`77e4190`)는 Manager가 repair 때 `git diff --name-status`로 확인했다. 13절 외부 근거, Start 실행, 봇·push 미실행은 git으로 확인할 수 없는 항목이다.

## QA 결과 (candidate `3c6ebf7322af07f025e7b50a979902c5991e46b6`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전 작업 트리 깨끗(ignored 포함), baseline 대비 변경 파일 2개(owned 행 안), `jarvis.bat` 트리에 없음.
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, `check_summary_quotes` ALL_QUOTED, SOP validator PASS, `check_no_secrets.py` PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0.
- 문서만 바뀐 task라 Worker smoke와 Research Council smoke는 가장 가벼운 충분한 방법에서 뺐다.
- 실행 뒤 QA worktree에 새 파일(ignored 포함)이 없었고 worktree를 지웠다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(결과물 자체가 문서다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0245를 최종 승인할까요?

[Owner 답]
승인
```

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. `docs/master-plan.md`와 `docs/master-plan-history.md`는 바꾸지 않았다. push와 봇 재시작은 하지 않는다.
