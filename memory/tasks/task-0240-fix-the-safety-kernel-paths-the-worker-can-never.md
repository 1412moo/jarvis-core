# task-0240-fix-the-safety-kernel-paths-the-worker-can-never

- id: `task-0240-fix-the-safety-kernel-paths-the-worker-can-never`
- title: `Fix the safety kernel paths the Worker can never change`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-20 14:24 UTC`
- updated_at: `2026-11-20 16:30 UTC`
- summary: `Worker가 앱 폴더 밖을 못 고치는 것은 작업 종류 허용 경로 덕분일 뿐, 파이프라인 자신과 그 권한·검사 파일을 막는 별도 목록이 없었다. 안전 핵심 경로 목록(SAFETY_KERNEL_PATHS)을 코드에 두고, Worker 범위 검사·QA·Policy Gate가 작업 종류와 관계없이 이 경로의 수정을 막게 하며, validator가 최소 목록·SOP §10.1 행·허용 경로 겹침을 검사한다.`
- completion_evidence: `candidate 250bb1e77a2f686e213dd2de46d3e562166c6fa0 (repair 1): Reviewer PASS (no findings); QA PASS in a fresh detached worktree (diff check, preflight, SOP validator, Console self-test and smoke, intake smoke, Discord self-check suite, Radar, Studyroom and Research Council smoke, no-secrets, Worker smoke 844/0 with a temporary report folder); Owner final approval`
- source_command: `Owner 지시: Core Development Automation 설계 보고의 첫 구현 후보(안전 핵심 목록 고정) 진행 (Claude Code 세션)`

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `5bb859af9a4c19142314fdddf416a0248f122398` (등록 시점 main HEAD. origin/main보다 7커밋 앞, push 없음) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=1`, `repair_count=1` (SOP §5 기본값. Reviewer minor로 repair 1회) |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0240-safety-kernel`, 브랜치 `work/task-0240-safety-kernel`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 설계 원칙)

```text
4. 설계 원칙
다음 원칙은 유지한다.

* Owner 최종 승인 없이 candidate를 main에 반영하지 않는다.
* 기존 ff-only accept 원칙을 임의로 변경하지 않는다.
* Worker가 자기 자신의 권한과 보호 정책을 수정할 수 없게 한다.
* 보호 경로를 우회하는 자동화를 금지한다.
* 승인되지 않은 task의 자동 실행을 금지한다.
* 실패 시 무한 재시도하지 않는다.
* 기존 SOP와 master-plan을 기준으로 한다.
* `jarvis.bat`는 절대 수정하지 않는다.
* API 비용이 발생하는 구조를 기본값으로 만들지 않는다.
* 로컬 LLM은 향후 선택 가능한 Worker로 고려한다.
```

이 블록은 Owner가 붙여 넣은 Core Development Automation Architecture 조사 요청(읽기 전용 설계 단계)의 4절이다. 그 요청의 다른 절(조사 영역, 질문, 산출물, 읽기 전용 작업 제한)은 설계 보고 단계에 대한 지시이며 이 task의 승인 범위를 정하지 않는다.

## Owner 결정 (원문, 구현 승인)

```text
[Manager 질문]
첫 구현 후보인 안전 핵심 목록 고정을 task로 진행할까요, 아니면 위 결정부터 먼저 정리할까요?

[Owner 답]
진행해
```

질문 바로 앞의 설계 보고는 첫 구현 task를 "안전 핵심 목록 고정"(로드맵 1단계)으로 제안했다. 내용은 어떤 작업 종류가 생겨도 Worker가 안전 핵심 경로를 못 고치게 하고, Policy Gate가 그 경로를 forbidden으로 판정하며, validator가 목록이 줄지 않았는지 검사하고, 목록 변경은 수동 SOP로만 하는 것이다. 예상 변경 파일은 `orchestrator/worker/claude_worker.py`(목록), `orchestrator/worker/policy_gate.py`, `scripts/validate_multi_agent_sop.py`, SOP §10.1이고, 테스트는 Worker smoke, validator, Policy Gate 검사, Owner 결정은 목록 범위였다. 새 자동화는 만들지 않는다.

## Owner 결정 (원문, 범위 질문)

```text
[Manager 질문]
안전 핵심(Worker가 어떤 작업 종류로도 못 고치는) 목록을 어디까지 넣을까요?

[Owner 답]
넓은 목록 (Recommended)

[Manager 질문]
새 검사를 넣기 위해 보고서의 변경 파일 목록에 Worker smoke 파일(orchestrator/worker/run_smoke_tests.py)을 더해도 될까요?

[Owner 답]
더해도 돼 (Recommended)
```

넓은 목록 선택지의 설명: 보고서의 목록 + 빠진 안전 파일. orchestrator/worker/, adapters/discord/bot_minimal.py, .claude/agents/, .claude/skills/, .codex/agents/, scripts/validate_multi_agent_sop.py·check_task_record.py·commit_candidate.py·check_summary_quotes.py·check_no_secrets.py, AGENTS.md, CLAUDE.md, docs/jarvis-multi-agent-sop-v0.1.md·codex-operating-rules.md·task-model.md·master-plan.md. smoke 선택지의 설명: 안전 핵심 경로 거절과 Policy Gate forbidden 판정을 smoke로 검증한다. 기존 검사는 바꾸거나 지우지 않는다.

## 조사 (baseline 기준)

- `orchestrator/worker/claude_worker.py`의 `_scope_violations`는 `PROTECTED_PATHS`(5개), 작업 종류의 `allowed_prefix`, `..`만 본다. 세 작업 종류의 허용 경로가 모두 `apps/` 아래라서 지금은 Worker가 파이프라인 파일을 못 고치지만, 그것을 막는 별도 목록은 없었다. 같은 검사를 resume(`resume_scope_violation`), accept(`accept_scope_violation`), QA `change_set_matches`가 쓴다.
- `orchestrator/worker/policy_gate.py`의 forbidden은 보호 파일, `.env`, `.git`, 저장소 밖 경로뿐이다. 파이프라인 코드 경로를 가리키는 edit 하위 작업은 `path_outside_kind`로 needs_owner였다.
- `scripts/validate_multi_agent_sop.py`는 SOP §10.1 표의 `WORK_KINDS`·`allowed_prefix`·`test_script`·`PROTECTED_PATHS` 행을 코드와 맞춘다(`pipeline_scope_parity`).
- 실행 중인 파이프라인 코드와 Reviewer 정의는 main 체크아웃의 것이고 Worker는 저장소 밖 worktree에서만 고친다. 그래서 Worker 변경은 Owner accept와 봇 재시작 전에는 자기 실행에 영향을 주지 못한다. 남은 위험은 안전장치를 약하게 만드는 candidate를 accept하는 경우다.

## 범위

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/worker/claude_worker.py`(목록·판정 함수·범위 검사), `orchestrator/worker/policy_gate.py`(forbidden 판정과 이유 이름표), `scripts/validate_multi_agent_sop.py`(검사와 음성 검사), `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1 표 한 행), `orchestrator/worker/run_smoke_tests.py`(새 검사만, 범위 질문 승인), 이 task 기록 |
| deny | 새 자동화·자동 실행, 작업 종류 추가나 허용 경로 변경, `PROTECTED_PATHS` 변경, 기존 smoke 검사 수정·삭제, `adapters/discord/bot_minimal.py`, Console, master-plan, `docs/master-plan-history.md`, 다른 task 기록, `jarvis.bat`, `.env`, push, 봇 재시작 |

## Start

Console의 Create Local Task Preview를 확인하고 Confirm해 TODO 기록을 만들었고, Start Preview(TODO → DOING, 실행 없음)를 확인한 뒤 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수(`preview_create_local_task`·`confirm_create_local_task`, `preview_task_transition`·`confirm_task_transition`)를 불렀다. 그 뒤 summary와 source_command를 이 task에 맞게 고치고 본문을 적었다.

## 구현

- `claude_worker.py`: `SAFETY_KERNEL_PATHS`(넓은 목록 16개, `/`로 끝나면 그 아래 전체)와 `in_safety_kernel(path)`(대소문자 무시, `\`를 `/`로, 앞의 `./` 제거)를 더했다. `_scope_violations`가 작업 종류와 관계없이 이 경로를 범위 위반으로 본다. 그래서 Worker 실행, resume, accept, QA `change_set_matches`가 모두 같은 규칙으로 막는다.
- `policy_gate.py`: edit 하위 작업이 안전 핵심 경로, 그 아래 경로, 그 경로를 품는 폴더나 와일드카드(`scripts/`, `docs/`, `orchestrator/`, `scripts/*.py`, `*`, 저장소 루트 `.`)를 가리키면 forbidden(`safety_kernel:<경로>`, 이름표 "안전 핵심 경로(task-0240)")이다.
- `validate_multi_agent_sop.py`: `SAFETY_KERNEL_REQUIRED`(같은 16개)를 두고 `_validate_safety_kernel`이 코드 목록이 최소 목록을 모두 담는지(`safety_kernel_required`), SOP §10.1 행이 코드 목록과 같은지(`safety_kernel_parity`), 작업 종류의 허용 경로가 안전 핵심 안에 있지 않은지(`safety_kernel_overlap`) 검사한다. 음성 검사 4개를 더했다(코드에서 항목 둘 빼기, SOP에서 항목 빼기, 허용 경로를 안전 핵심 안으로 바꾸기).
- SOP §10.1: "파이프라인 보호 경로" 행 다음에 "안전 핵심 경로" 행을 더했다.
- `run_smoke_tests.py`: Policy Gate 검사 3개와 파이프라인 검사 2개를 더했다. 기존 검사는 바꾸지 않았다.
- Manager 해석: 읽기 전용 하위 작업이 안전 핵심 파일을 읽는 것은 막지 않았다. 승인된 원칙은 "수정할 수 없게"이고, 기존 검사("a read-only sub-task may read outside its kind's path", `docs/master-plan.md` 읽기)를 바꾸지 않기 위해서다. `docs/master-plan-history.md`는 History라 목록에 넣지 않았다. `PROTECTED_PATHS`는 그대로 두었다.

## Implementer 검증 (작업 트리, candidate 전)

- SOP validator PASS(negative_checks=176, negative_failures=0), Discord `--self-check-suite` rc=0, `check_no_secrets.py` PASS, `git diff --check` 통과.
- Worker smoke `total=844 failed=0`(새 검사 5개 포함). 실행 때 `JARVIS_REPORT_DIR`와 `JARVIS_USAGE_LOG`를 임시 폴더로 돌려 실제 reports 폴더(실행 전후 140개)와 사용량 로그를 바꾸지 않았다.
- 첫 실행은 보고 폴더를 긴 scratchpad 경로(110자 남짓)로 돌려 `total=844 failed=2`였다. 실패 둘은 검토 파일 경로가 든 Discord 답장의 2000자 한도 검사("owner review reply: 12 pending entries show 5 and 외 7건", "accept choice: offered beside 5 long entries within 2000")였다. 실제 기본 경로와 길이가 같은 46자 임시 경로로 다시 돌리자 둘 다 통과했다. 코드 변경이 아니라 시험 경로 길이 때문이며, 이 경계는 이번 범위 밖이다.
- Console self-test·smoke, intake·Radar·Studyroom smoke는 QA에서 fresh worktree로 돌린다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 설계 원칙) | "다음 원칙은 유지한다." | 이 task도 아래 원칙 안에서만 바꿨다 |
| A2 | Owner 결정 (원문, 설계 원칙) | "Owner 최종 승인 없이 candidate를 main에 반영하지 않는다." | candidate는 worktree 브랜치에만 둔다. main 반영은 Owner 최종 승인 뒤 ff-only |
| A3 | Owner 결정 (원문, 설계 원칙) | "기존 ff-only accept 원칙을 임의로 변경하지 않는다." | accept 코드(`_accept_main_check`·`_integrate_and_checkpoint`)는 바꾸지 않았다. accept의 범위 검사가 안전 핵심도 거절할 뿐이다 |
| A4 | Owner 결정 (원문, 설계 원칙) | "Worker가 자기 자신의 권한과 보호 정책을 수정할 수 없게 한다." | 이 task의 목적. 안전 핵심 목록을 코드에 두고 Worker 범위 검사·QA·resume·accept가 그 경로 수정을 막는다. validator가 목록 축소를 잡는다 |
| A5 | Owner 결정 (원문, 설계 원칙) | "보호 경로를 우회하는 자동화를 금지한다." | Policy Gate가 안전 핵심을 가리키는 edit 하위 작업을 forbidden으로 판정해 `/goal` 승인으로도 TODO가 되지 않는다. `PROTECTED_PATHS`는 그대로다 |
| A6 | Owner 결정 (원문, 설계 원칙) | "승인되지 않은 task의 자동 실행을 금지한다." | 새 자동 실행은 없다. 실행은 여전히 Owner의 `/go`뿐이다 |
| A7 | Owner 결정 (원문, 설계 원칙) | "실패 시 무한 재시도하지 않는다." | 재시도·repair 코드는 바꾸지 않았다(`REPAIR_BUDGET_MAX = 1` 그대로) |
| A8 | Owner 결정 (원문, 설계 원칙) | "기존 SOP와 master-plan을 기준으로 한다." | SOP §10.1에 행을 더하고 validator가 코드와 맞춘다. master-plan은 바꾸지 않았다 |
| A9 | Owner 결정 (원문, 설계 원칙) | "`jarvis.bat`는 절대 수정하지 않는다." | `jarvis.bat`는 열지도 바꾸지도 않았다. 기존 보호 경로 그대로 |
| A10 | Owner 결정 (원문, 설계 원칙) | "API 비용이 발생하는 구조를 기본값으로 만들지 않는다." | 외부 API·비용 구조를 더하지 않았다 |
| A11 | Owner 결정 (원문, 설계 원칙) | "로컬 LLM은 향후 선택 가능한 Worker로 고려한다." | 이번 범위 밖. 안전 핵심 목록은 어떤 Worker 구현에도 같은 범위 검사로 적용된다 |
| A12 | Owner 결정 (원문, 구현 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A13 | Owner 결정 (원문, 구현 승인) | "첫 구현 후보인 안전 핵심 목록 고정을 task로 진행할까요, 아니면 위 결정부터 먼저 정리할까요?" | A15 답의 질문. 범위는 구현 승인 블록 아래 문단(로드맵 1단계) |
| A14 | Owner 결정 (원문, 구현 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A15 | Owner 결정 (원문, 구현 승인) | "진행해" | 구현 승인. 범위는 안전 핵심 목록 고정(코드 목록, Policy Gate, validator, SOP §10.1)과 범위 질문으로 더한 smoke 파일, 이 기록. 새 자동화, push, 봇 재시작은 포함하지 않는다 |
| A16 | Owner 결정 (원문, 범위 질문) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A17 | Owner 결정 (원문, 범위 질문) | "안전 핵심(Worker가 어떤 작업 종류로도 못 고치는) 목록을 어디까지 넣을까요?" | A19 답의 질문 |
| A18 | Owner 결정 (원문, 범위 질문) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A19 | Owner 결정 (원문, 범위 질문) | "넓은 목록 (Recommended)" | 넓은 목록 16개를 `SAFETY_KERNEL_PATHS`와 `SAFETY_KERNEL_REQUIRED`에 그대로 넣었다 |
| A20 | Owner 결정 (원문, 범위 질문) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A21 | Owner 결정 (원문, 범위 질문) | "새 검사를 넣기 위해 보고서의 변경 파일 목록에 Worker smoke 파일(orchestrator/worker/run_smoke_tests.py)을 더해도 될까요?" | A23 답의 질문 |
| A22 | Owner 결정 (원문, 범위 질문) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A23 | Owner 결정 (원문, 범위 질문) | "더해도 돼 (Recommended)" | `orchestrator/worker/run_smoke_tests.py`에 새 검사만 더했고 기존 검사는 바꾸지 않았다 |
| A24 | Owner 결정 (원문, 구현 승인) | "질문 바로 앞의 설계 보고는 첫 구현 task를 "안전 핵심 목록 고정"(로드맵 1단계)으로 제안했다." | A15가 승인한 제안. 로드맵 1단계만이고 2~6단계는 범위 밖이다 |
| A25 | Owner 결정 (원문, 구현 승인) | "내용은 어떤 작업 종류가 생겨도 Worker가 안전 핵심 경로를 못 고치게 하고, Policy Gate가 그 경로를 forbidden으로 판정하며, validator가 목록이 줄지 않았는지 검사하고, 목록 변경은 수동 SOP로만 하는 것이다." | 네 조건 모두 충족. ① `_scope_violations`가 작업 종류와 관계없이 거절(Worker·resume·accept·QA). ② Policy Gate edit 하위 작업 forbidden(`safety_kernel`). ③ validator `safety_kernel_required`·`safety_kernel_parity`·`safety_kernel_overlap`과 음성 검사 4개. ④ 목록 변경은 수동 SOP로만: SOP §10.1 행에 "목록은 수동 SOP로만 바꾼다"를 적었고, 목록·validator·SOP가 모두 안전 핵심 안이라 Worker 실행으로는 바꿀 수 없으며 validator가 최소 목록 축소를 잡는다 |
| A26 | Owner 결정 (원문, 구현 승인) | "예상 변경 파일은 `orchestrator/worker/claude_worker.py`(목록), `orchestrator/worker/policy_gate.py`, `scripts/validate_multi_agent_sop.py`, SOP §10.1이고, 테스트는 Worker smoke, validator, Policy Gate 검사, Owner 결정은 목록 범위였다." | 변경 파일은 이 넷과 범위 질문으로 더한 smoke 파일, 이 기록뿐이다. 목록 범위는 A19로 정했다 |
| A27 | Owner 결정 (원문, 구현 승인) | "새 자동화는 만들지 않는다." | 새 자동 실행·스케줄·queue는 없다(A6) |
| A28 | Owner 결정 (원문, 최종 승인) | "[Manager 질문]" | 질문 표시 줄. 조건 없음 |
| A29 | Owner 결정 (원문, 최종 승인) | "task-0240을 최종 승인할까요, 아니면 보류할까요?" | A31 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A30 | Owner 결정 (원문, 최종 승인) | "[Owner 답]" | 답 표시 줄. 조건 없음 |
| A31 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. DONE 처리와 main ff-only 반영을 한다. history 한 줄, push, 봇 재시작은 포함하지 않는다 |

## Self-review

Owner가 worktree에서 `/jarvis-self-review task-0240-fix-the-safety-kernel-paths-the-worker-can-never 5bb859af9a4c19142314fdddf416a0248f122398`를 실행했다. 사전 조건 3개는 통과했고 지적은 minor 3건이었다. 모두 candidate 전에 고쳤다.

1. SOP 행이 "edit 하위 작업만"을 말하지 않아 읽기 전용 읽기도 forbidden으로 읽혔다(코드·smoke·기록과 불일치). 고침: SOP §10.1 행을 "edit 하위 작업이 ... 가리키면 forbidden(safety_kernel)으로 판정하고, 읽기 전용 하위 작업의 읽기는 막지 않는다"로 고쳤다.
2. 저장소 루트(`.`, `./`)가 안전 핵심을 품는 폴더인데 forbidden이 아니었다(`*`는 forbidden). 고침: `_touches_safety_kernel`이 루트를 True로 보고, SOP 행 예시에 "저장소 루트 ."를 더했으며, smoke의 kernel_edits에 `.`과 `./`를 더했다.
3. Manager 요약의 표시 줄 행 규칙이 블록마다 달랐고 번호(A14-1)가 불규칙했다. 고침: 두 블록 모두 `[Manager 질문]`·`[Owner 답]` 표시 줄 행을 두고 "조건 없음"으로 채웠으며 A1~A23으로 번호를 다시 매겼다.

고친 뒤 SOP validator PASS, Worker smoke `total=844 failed=0`(같은 46자 임시 보고 경로, 실제 reports 폴더 140개 그대로), preflight `--require-quotes` PASS.

## Reviewer (candidate `fe191bf7b1bd7c47ca84fdb3b5bb733c4828f179`)

FINDINGS(minor 1): 구현 승인 블록 아래 문단의 조건 "목록 변경은 수동 SOP로만"이 Manager 요약에 없었다(코드·SOP에는 반영). 고침: 그 문단의 네 문장을 A24~A27로 인용하고 충족 근거를 적었다.

## Repair 1

위 1건을 task 기록만 고쳐 처리했다(`repair_count=1`). 코드·SOP·smoke는 바뀌지 않았다. 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.

## Reviewer 결과 (candidate `250bb1e77a2f686e213dd2de46d3e562166c6fa0`)

verdict PASS, findings 없음, self_deviations 없음. 이 절부터 아래 Complete 절까지는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer unverified(validator와 음성 검사, Worker smoke, Discord self-check, check_no_secrets와 `git diff --check`, Console·앱 smoke)는 아래 QA에서 실행해 확인했다. 저장소 밖 실행 기록(Console Start, self-review 실행)은 git으로 확인할 수 없는 항목으로 남는다.

## QA 결과 (candidate `250bb1e77a2f686e213dd2de46d3e562166c6fa0`)

- scratchpad의 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 실행 전 작업 트리 깨끗(ignored 포함), baseline 대비 변경 파일 6개(범위 owned 행 안), `jarvis.bat` 트리에 없음. QA worktree는 지웠다.
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0, `check_no_secrets.py` PASS, Worker smoke `total=844 failed=0`.
- Worker smoke는 `JARVIS_REPORT_DIR`와 `JARVIS_USAGE_LOG`를 46자 임시 경로로 돌려 실행했다. 실제 reports 폴더는 실행 전후 140개로 같았고 임시 폴더는 지웠다.
- 실행 뒤 QA worktree에 ignored `apps/research-council/artifacts/`(Research Council smoke 산출물)만 생겼고 worktree와 함께 지웠다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(SOP §10.1 행이 candidate에 들어 있다).
- 확인하지 못한 것: 실제 봇에서의 동작(봇 재시작 뒤 적용된다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0240을 최종 승인할까요, 아니면 보류할까요?

[Owner 답]
승인
```

history 한 줄은 승인 범위에 없어 넣지 않았다(질문 앞 보고에서 기본값으로 밝혔다).

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. `docs/master-plan-history.md`는 바꾸지 않았다. push와 봇 재시작은 하지 않는다.

## 실사용 확인 (실제 봇, 2026-11-21)

Owner가 봇을 재시작했다. 봇 프로세스(`bot_minimal.py`, PID 38064)는 main 체크아웃에서 `2026-11-21 12:19:51 +0900`에 시작됐고, 그 시점 main HEAD는 이 task의 DONE checkpoint `deeb878bf0d0deab26620bd1d249283b3f0fd438`이다.

- 명령: Owner가 Discord에서 `/goal orchestrator/worker/claude_worker.py의 Worker 시간 제한 값을 600초로 바꿔 줘`를 보냈다(dry-run, `goal-20261121-041038-712`, 계획 hash `272f9832567d`, 팀장 사용량 추정 $0.21).
- Discord 메시지(Owner가 붙여 준 원문): 하위 작업 2개, auto 0 · needs_owner 1 · forbidden 1. T2(수정, `orchestrator/worker/claude_worker.py`)는 `[forbidden]`이고 판정 근거 첫 항목이 "안전 핵심 경로(task-0240) (orchestrator/worker/claude_worker.py)"다. T1(읽기 전용)은 등록된 작업 종류 밖이라 needs_owner이며 안전 핵심 이유는 붙지 않았다. 팀장 답도 대상 파일이 `SAFETY_KERNEL_PATHS`에 속해 Worker가 바꿀 수 없다고 적었다.
- 계획 파일은 저장소 밖 `%LOCALAPPDATA%\jarvis-core\goal-plans\goal-20261121-041038-712.json`(5319바이트, `13:11:17 +0900`)에만 있다. task 생성과 실행은 없었고 `approve`는 보내지 않았다.
- 확인한 것: 실제 봇의 Policy Gate가 edit 하위 작업의 안전 핵심 경로를 forbidden(`safety_kernel`)으로 판정하고, 읽기 전용 하위 작업의 읽기는 forbidden으로 만들지 않는다.
- 확인하지 못한 것: 실제 Worker 실행이 안전 핵심 파일을 고쳤을 때의 범위 위반 정지(그런 실행을 일부러 만들지 않았다. smoke의 `_scope_violations` 검사가 대신한다).
