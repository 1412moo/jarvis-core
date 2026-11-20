# task-0239-sync-the-master-plan-approval-state-with-the

- id: `task-0239-sync-the-master-plan-approval-state-with-the`
- title: `Sync the master plan approval state with the Worker exception`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-20 10:35 UTC`
- updated_at: `2026-11-20 13:52 UTC`
- summary: `master-plan의 잠긴 기능 두 곳이 SOP §10 Worker 파이프라인 승인 예외를 언급하지 않고, 안전 작업 운영 성숙도가 실제 작업 1건 검증, §2 기준점이 2026-11-05, §5 Task/Discord 행이 작업 종류 2종에 머물렀다. 두 잠금 절에 예외를 가리키는 문장을 더하고(잠금은 그대로), 성숙도 줄, §2 Last verified·Verified implementation HEAD·Current milestone·Recent completed, §5 Task/Discord 행을 2026-11-20 상태로 맞춘다.`
- completion_evidence: `candidate 1d6b43927772e878349a61596342c11b963da93c (repair 2): Reviewer PASS (no findings); QA PASS in a fresh detached worktree (diff check, preflight, SOP validator, Console self-test and smoke, intake smoke, Discord self-check suite, Radar and Studyroom smoke, no-secrets); Owner final approval without a history line`
- source_command: `Owner 지시: 후속 분석의 다음 구현 후보(master-plan 동기화) 진행 (Claude Code 세션)`

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `1634dee8f1f58eaa35083384b012a6cc66ef0088` (등록 시점 main HEAD. origin/main보다 3커밋 앞, push 없음) |
| budget | `retry_budget=1`, `retry_count=0`, `repair_budget=2`, `repair_count=2` (SOP §5 기본값 1에서 Owner가 2로 증액. Reviewer FINDINGS로 repair 2회) |
| 작업 위치 | 저장소 밖 worktree `jarvis-core-worktrees/task-0239-master-plan-sync`, 브랜치 `work/task-0239-master-plan-sync`. main 체크아웃은 그대로 둔다 |

## Owner 결정 (원문, 후속 분석 요청)

```text
이번 최종 목표 대비 점검 보고서를 바탕으로 후속 작업을 진행해줘.
목표는 Jarvis-Core의 최종 목표와 실제 구현 사이의 차이를 줄이는 것이야.
진행 순서:

1. 기존 점검 보고서에서 발견한 문제를 중요도순으로 분류해줘.
   * 최종 목표 달성을 막는 문제
   * 기능은 작동하지만 설계와 다른 부분
   * 안정성 및 운영상 개선 사항
   * 나중에 해도 되는 항목
2. 각 문제에 대해 관련 문서, 실제 코드, 테스트를 대조해줘.
3. 문제별로 다음 내용을 정리해줘.
   * 현재 상태
   * 목표 상태
   * 차이가 발생한 이유
   * 수정해야 할 파일과 영향 범위
   * 필요한 테스트
   * 예상되는 부작용
4. 기존 설계와 충돌하거나 Owner의 결정이 필요한 사항은 임의로 변경하지 마.
5. 가장 중요한 문제 1개를 다음 구현 후보로 추천해줘.

이번 단계에서는 코드, 문서, task 기록, 브랜치 및 Git 상태를 변경하지 마.
최종 보고서는 반드시 다음 순서로 작성해줘.

* 전체 목표 달성도
* 가장 중요한 문제 TOP 5
* 문제별 개선 방안
* 다음 구현 작업 1개
* Owner 결정이 필요한 사항
```

## Owner 결정 (원문, 구현 승인)

```text
[Manager 질문]
master-plan 동기화를 다음 task로 진행할까요?

[Owner 답]
진행해
```

질문 바로 앞의 분석 보고는 범위를 `docs/master-plan.md` 한 파일의 네 곳으로 제안했다: (a) 잠금 목록 두 곳에 SOP §10 승인 예외를 가리키는 문장(잠금은 그대로), (b) 성숙도 막대의 "안전 작업 운영" 줄, (c) §2 Last verified·Verified implementation HEAD·Current milestone·Recent completed(task-0220~0238), (d) §5 Task/Discord 행. history 파일은 손대지 않는다. 완료 기준은 validator PASS, Console smoke·self-test PASS, Console 카드에 새 기준점이 보임, 잠금을 푸는 문장이 없음이다.

## 조사 (baseline 기준)

- `docs/master-plan.md` 잠긴 고위험 기능 절과 §6은 "Jarvis/Hermes 앱이 촉발하는 자동 stage, commit", "background worker, scheduler, unattended execution"을 잠금으로 적고, Discord Worker 파이프라인 예외를 언급하지 않았다. 그 예외는 `docs/jarvis-multi-agent-sop-v0.1.md` §9("§10의 승인된 예외는 이 금지에서 제외")와 §10(task-0142)에 있다. 코드는 `orchestrator/worker/claude_worker.py`가 저장소 밖 worktree에 candidate commit을 만들고, `_accept_main_check`·`_accept_candidate`가 Owner의 accept로만 ff-only로 main에 반영한다(task-0220).
- 성숙도 막대 "안전 작업 운영"은 "실제 작업 1건 검증"이었다. `memory/tasks`에서 execution_summary가 `worker candidate`로 시작하는 DONE 기록은 15건이다. 장기 가동·장애 복구 기록은 없어 막대는 "사용자 기능"(4칸) 그대로 둔다.
- §2 `Last verified`는 2026-11-05, `Verified implementation HEAD`는 `b695174`였다. Current milestone과 Recent completed에 task-0217 뒤의 일(task-0218~0238)이 없었다.
- §5 Task/Discord 행은 Worker 실행을 "Studyroom 콘텐츠와 Daily AI Radar 2종"으로 적었다. `WORK_KINDS`에는 research_council(task-0189)도 있고, NEEDS_APPROVAL 대기(task-0220/0233), 검토 파일(task-0237), `/goal`(task-0225~0230)이 없었다.
- Console은 §2 필드를 파싱하고 값마다 500자 한도(`MASTER_PLAN_VALUE_MAX_CHARS`, 백틱·`**`를 뺀 길이)를 둔다(`apps/jarvis-console/run_web_app.py:91`). baseline의 Recent completed는 약 495자라 그대로 덧붙이면 한도를 넘는다. 파일 전체 한도는 128,000바이트이고 baseline은 52,928바이트다.
- validator `_validate_master_plan`은 필수 문구 8개와 CONTRADICTIONS 패턴만 본다. 이번 수정 줄에는 필수 문구가 없다.

## 범위

| 구분 | 경로 |
| --- | --- |
| owned | `docs/master-plan.md`(잠긴 고위험 기능 절 한 문단, 성숙도 막대 한 줄, §2 네 필드, §5 Task/Discord 행, §6 한 문단), 이 task 기록 |
| deny | 잠금의 해제나 새 예외, §2의 다른 필드(Current workstream, Recommended next step, Approval state·note, Owner decision, Manager reporting), Dashboard 줄(최근 완료, 현재 다음 작업, 현재 사용자 체감 결과, 현재 결정 필요), §3 단계 표, SOP, 코드, Console, validator, 다른 task 기록, `docs/master-plan-history.md`(승인된 제안이 "history 파일은 손대지 않는다"고 했으므로 DONE 때도 쓰지 않는다. task-0228의 완료 한 줄 관례와 다르면 최종 승인 때 Owner에게 묻는다), `jarvis.bat`, `.env`, push, 봇 재시작 |

## Start

Console의 Create Local Task Preview를 확인하고 Confirm해 TODO 기록을 만들었고, Start Preview(TODO → DOING, 실행 없음)를 확인한 뒤 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수(`preview_create_local_task`·`confirm_create_local_task`, `preview_task_transition`·`confirm_task_transition`)를 불렀다. 그 뒤 summary와 source_command를 이 task에 맞게 고치고 본문을 적었다.

## 구현

- (a) 잠긴 고위험 기능 절: "Discord 봇의 Worker 파이프라인은 이 잠금의 승인된 예외"이며 범위와 규칙은 SOP §10을 따르고(task-0142), 실행은 Owner의 `/go`로만 시작하며 저장소 밖 worktree에 candidate commit을 만들고 candidate의 main 반영은 Owner의 `/go <id> accept`로만 ff-only로 하며 main의 task 기록 checkpoint commit은 SOP §10.2 10항과 §10.1 읽기 전용 확인·보고 규칙을 따른다(task-0220)는 네 줄과 "이 예외는 위 잠금을 풀지 않는다"를 더했다. §6 목록 뒤에도 같은 뜻의 한 문단과 "봇 상시 실행(task-0194/0196)은 봇 프로세스를 띄울 뿐 작업을 시작하지 않는다"를 더했다. 목록 항목은 바꾸지 않았다.
- (b) 성숙도 막대: "안전 작업 운영 ████░ 사용자 기능 — Discord Worker 실제 작업 반복, 장기 안정성 미검증". 칸 수는 그대로다.
- (c) §2: Last verified `2026-11-20`, Verified implementation HEAD `1634dee8f1f58eaa35083384b012a6cc66ef0088`(baseline). Current milestone은 기존 항목을 유지하고 Owner 최종 승인과 확인 대기(task-0220/0233/0237), `/goal` 계획·승인(task-0225~0230), Worker 실사용(task-0231/0232/0234/0235/0238)을 더했으며, 길이를 맞추려고 "attempt worktree 정리(task-0209)"를 빼고 표현을 줄였다(471자). Recent completed는 500자 한도 때문에 기존 묶음을 줄여 쓰고 승인 범위 task-0220~0238 중 DONE인 기록(task-0220/0221/0222/0225~0238)을 묶음에 더했다. FAILED인 task-0223·0224는 넣지 않았다. 승인 범위 밖인 task-0217~0219는 넣지 않았다(repair 1). Console 개선 묶음은 개별 번호로 적어 다른 묶음과 겹치지 않게 했고, 한도 여유를 위해 `/goal` 묶음 이름을 "계획"으로 줄였다(repair 1, 497자). Current milestone의 Worker 실사용에도 task-0221을 넣었다(476자). task-0217이 Owner 결정으로 뺀 task-0179·0182·0199는 범위 표기에도 넣지 않았다.
- (d) §5 Task/Discord 행: 첫 칸에 Research Council 작업 종류 task-0189, Owner 최종 승인 대기 task-0220/0233, 팀장 목표 계획 task-0225~0230을 더했다. 둘째 칸은 3종 Worker 실행, `NEEDS_APPROVAL` 대기와 accept·reject(최종 승인 대기는 revise·recheck도), 검토 파일(task-0237), `/goal` dry-run과 승인으로 TODO task 생성을 적었다. 다음 안전 단계 칸은 그대로다.
- Manager 해석: Dashboard의 "현재 사용자 체감 결과" 줄은 Worker 결과가 "main에 반영되고"라고만 적어 accept 단계가 빠져 있지만, 승인 범위(네 곳)에 없어 바꾸지 않았다. Dashboard "최근 완료" 줄(Buzz Phase 1)도 같은 이유로 그대로다. 둘 다 후속 후보다.

## Implementer 검증 (작업 트리, candidate 전)

- SOP validator PASS(negative_failures=0), Console `--self-test` PASS, `git diff --check` 통과.
- Current milestone 476자, Recent completed 497자(Console 파서와 같은 정규화). 파일 크기 53,743바이트.
- Console smoke와 check_no_secrets는 QA에서 fresh worktree로 돌리고, Console self-test도 QA에서 다시 돌린다.
- master-plan 문서만 바뀌므로 Worker smoke·Discord self-check·intake·Radar·Studyroom smoke는 영향이 없다. QA에서 SOP 기본 세트대로 돌린다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 후속 분석 요청) | "이번 최종 목표 대비 점검 보고서를 바탕으로 후속 작업을 진행해줘." | 이 세션의 후속 분석 보고(읽기 전용). 이 task는 그 보고가 추천한 구현 후보다 |
| A2 | Owner 결정 (원문, 후속 분석 요청) | "목표는 Jarvis-Core의 최종 목표와 실제 구현 사이의 차이를 줄이는 것이야." | 이 task는 그중 문서와 실제 구현의 차이 한 가지(master-plan 승인 상태 drift)를 줄인다 |
| A3 | Owner 결정 (원문, 후속 분석 요청) | "진행 순서:" |  |
| A4 | Owner 결정 (원문, 후속 분석 요청) | "기존 점검 보고서에서 발견한 문제를 중요도순으로 분류해줘." | 분석 보고의 문제 분류표(네 범주) |
| A5 | Owner 결정 (원문, 후속 분석 요청) | "최종 목표 달성을 막는 문제" |  |
| A6 | Owner 결정 (원문, 후속 분석 요청) | "기능은 작동하지만 설계와 다른 부분" |  |
| A7 | Owner 결정 (원문, 후속 분석 요청) | "안정성 및 운영상 개선 사항" |  |
| A8 | Owner 결정 (원문, 후속 분석 요청) | "나중에 해도 되는 항목" |  |
| A9 | Owner 결정 (원문, 후속 분석 요청) | "각 문제에 대해 관련 문서, 실제 코드, 테스트를 대조해줘." | 분석 보고 3절. 이 task의 근거는 조사 절 |
| A10 | Owner 결정 (원문, 후속 분석 요청) | "문제별로 다음 내용을 정리해줘." | 분석 보고 3절의 문제별 항목 |
| A10-1 | Owner 결정 (원문, 후속 분석 요청) | "현재 상태" |  |
| A10-2 | Owner 결정 (원문, 후속 분석 요청) | "목표 상태" |  |
| A11 | Owner 결정 (원문, 후속 분석 요청) | "차이가 발생한 이유" |  |
| A12 | Owner 결정 (원문, 후속 분석 요청) | "수정해야 할 파일과 영향 범위" |  |
| A13 | Owner 결정 (원문, 후속 분석 요청) | "필요한 테스트" |  |
| A14 | Owner 결정 (원문, 후속 분석 요청) | "예상되는 부작용" |  |
| A15 | Owner 결정 (원문, 후속 분석 요청) | "기존 설계와 충돌하거나 Owner의 결정이 필요한 사항은 임의로 변경하지 마." | 잠금 해제·새 예외·SOP·코드는 바꾸지 않았다. Owner 결정이 필요한 ①·③·④·⑤와 history 규칙은 범위 밖이다 |
| A16 | Owner 결정 (원문, 후속 분석 요청) | "가장 중요한 문제 1개를 다음 구현 후보로 추천해줘." | 추천은 ② master-plan 승인 상태 동기화였고 A27로 승인됐다 |
| A17 | Owner 결정 (원문, 후속 분석 요청) | "이번 단계에서는 코드, 문서, task 기록, 브랜치 및 Git 상태를 변경하지 마." | 분석 단계의 제한. 그 단계에서는 읽기만 했고, task 등록·worktree·수정은 A27 승인 뒤에 했다 |
| A18 | Owner 결정 (원문, 후속 분석 요청) | "최종 보고서는 반드시 다음 순서로 작성해줘." | 분석 보고는 A19~A23 순서로 썼다 |
| A19 | Owner 결정 (원문, 후속 분석 요청) | "전체 목표 달성도" |  |
| A20 | Owner 결정 (원문, 후속 분석 요청) | "가장 중요한 문제 TOP 5" |  |
| A21 | Owner 결정 (원문, 후속 분석 요청) | "문제별 개선 방안" |  |
| A22 | Owner 결정 (원문, 후속 분석 요청) | "다음 구현 작업 1개" |  |
| A23 | Owner 결정 (원문, 후속 분석 요청) | "Owner 결정이 필요한 사항" |  |
| A24 | Owner 결정 (원문, 구현 승인) | "[Manager 질문]" |  |
| A25 | Owner 결정 (원문, 구현 승인) | "master-plan 동기화를 다음 task로 진행할까요?" | A27 답의 질문. 범위는 구현 승인 블록 아래 문단의 네 곳 |
| A26 | Owner 결정 (원문, 구현 승인) | "[Owner 답]" |  |
| A27 | Owner 결정 (원문, 구현 승인) | "진행해" | 구현 승인. 범위는 (a)~(d) 네 곳과 이 기록이다. 승인된 제안대로 history 파일은 포함하지 않는다. push와 봇 재시작도 포함하지 않는다 |
| A28 | Owner 결정 (원문, 구현 승인) | "완료 기준은 validator PASS, Console smoke·self-test PASS, Console 카드에 새 기준점이 보임, 잠금을 푸는 문장이 없음이다." | 승인된 제안의 완료 기준. validator PASS와 Console self-test PASS는 Implementer 검증에서 확인했고, Console smoke와 카드의 새 기준점은 QA에서 확인한다. 잠금을 푸는 문장은 넣지 않았다(Reviewer 확인 대상) |
| A29 | Owner 결정 (원문, repair budget) | "[Manager 질문]" |  |
| A30 | Owner 결정 (원문, repair budget) | "budget을 2로 늘려 고칠까요, 아니면 minor를 수용하고 QA로 갈까요?" | A31 답의 질문 |
| A31 | Owner 결정 (원문, repair budget) | "[Owner 답]" |  |
| A32 | Owner 결정 (원문, repair budget) | "budget 2로 고쳐" | repair_budget을 2로 늘리고 Reviewer minor(A28 불일치)를 repair 2로 고친다. 범위는 이 task 기록뿐이다 |
| A33 | Owner 결정 (원문, 최종 승인) | "[Manager 질문]" |  |
| A34 | Owner 결정 (원문, 최종 승인) | "task-0239를 최종 승인할까요?" | A36 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A35 | Owner 결정 (원문, 최종 승인) | "[Owner 답]" |  |
| A36 | Owner 결정 (원문, 최종 승인) | "승인, history 없이" | 최종 승인. DONE 처리와 main ff-only 반영을 하고, `docs/master-plan-history.md`에는 한 줄도 넣지 않는다. push와 봇 재시작은 포함하지 않는다 |

## Self-review

Owner가 worktree에서 `/jarvis-self-review task-0239-sync-the-master-plan-approval-state-with-the 1634dee8f1f58eaa35083384b012a6cc66ef0088`를 실행했다. preflight 3조건은 통과했고 지적은 3건이었다. 모두 candidate 전에 고쳤다.

1. major, 승인 범위와 기록 불일치: 승인된 제안은 "history 파일은 손대지 않는다"였는데 범위 표 owned와 A27이 DONE 때 history 한 줄을 넣었다. 고침: owned와 A27에서 빼고 deny에 두었다. task-0228의 완료 한 줄 관례와 맞지 않는 점은 최종 승인 때 Owner에게 묻는다.
2. minor, Recent completed 누락: DONE인 task-0219·0221이 빠졌는데 기록 (c)는 묶음을 다 더했다고 읽혔다. 고침: Recent completed의 정리·문서 동기화에 task-0219, Worker 실사용에 task-0221을 넣고(495자), Current milestone의 Worker 실사용에도 task-0221을 넣었다(476자). 기록 (c)도 고쳤다.
3. minor, main 반영 문장이 넓음: "main 반영은 accept뿐"이라고 읽히지만 읽기 전용 보고는 accept 없이 task 기록 checkpoint commit을 만든다(SOP §10.1). 자동 DONE의 checkpoint commit은 §10.2 10항이다. 고침: 잠금 절과 §6 문장을 "candidate의 main 반영은"으로 바꾸고, task 기록 checkpoint commit은 SOP §10.2 10항과 §10.1 읽기 전용 확인·보고 규칙을 따른다는 구절을 더했다.

## Reviewer (candidate `1afbf0f47073ec158748aad8a852df03685eaba9`)

첫 호출은 승인 원문 표시 줄(`=== OWNER APPROVAL (verbatim) ===`)이 없어 검토 없이 BLOCKED였다(호출 형식 문제, retry). `jarvis-reviewer-call` 형식으로 다시 호출한 결과는 FINDINGS(minor 4)였다.

1. Manager 요약이 승인 문단의 완료 기준 문장을 인용하지 않았다. 고침: A28 행을 더했다.
2. 원문 3항의 하위 항목 "현재 상태"·"목표 상태"가 요약에 없었다. 고침: A10-1·A10-2 행을 더했다.
3. Recent completed에 승인 범위(task-0220~0238) 밖의 task-0217·0218·0219가 들어갔고 기록 (c)도 맞지 않았다. 고침: 셋을 빼고 기록 (c)를 고쳤다. self-review 지적 2의 task-0219 추가는 이 고침으로 되돌렸다.
4. Console 개선 묶음 `task-0205~0214`가 다른 묶음의 task와 겹쳤다. 고침: 개별 번호(task-0205/0207/0208/0211/0214/0236)로 되돌렸다.

## Repair 1

위 4건을 한 commit으로 고쳤다(`repair_count=1`). 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.

## Reviewer (candidate `8d9ef426589451b266ca8c9d534d1643b9f11aed`)

FINDINGS(minor 1): A28 해석 칸은 "Console self-test PASS는 Implementer 검증에서 확인"이라 적었는데 Implementer 검증 절은 self-test를 QA로 미룬다고 적어 기록 안에서 맞지 않았다. 실제로는 candidate 전에 worktree에서 Console `--self-test`를 돌려 PASS였으나 그 절에 적지 않았다. repair_budget 1을 다 써서 Owner에게 물었다.

## Owner 결정 (원문, repair budget)

```text
[Manager 질문]
budget을 2로 늘려 고칠까요, 아니면 minor를 수용하고 QA로 갈까요?

[Owner 답]
budget 2로 고쳐
```

## Repair 2

Implementer 검증 절에 Console `--self-test` PASS를 적고, smoke·check_no_secrets와 self-test 재실행은 QA에서 한다고 고쳐 A28과 맞췄다. 파일 크기도 측정값으로 고쳤다(`repair_count=2`). 이전 Reviewer 결과는 무효이며 새 candidate에 Reviewer → QA를 다시 한다.

## Reviewer 결과 (candidate `1d6b43927772e878349a61596342c11b963da93c`)

verdict PASS, findings 없음, self_deviations 없음. 이 절부터 아래 Complete 절까지는 candidate 뒤에 쓴 기록이며 DONE checkpoint에 함께 커밋한다. Reviewer unverified(validator, Console self-test·smoke, 카드의 새 기준점과 길이 한도, 파일 크기와 `git diff --check`, check_no_secrets와 기본 QA 세트)는 아래 QA에서 확인했다. Worker smoke는 아래 이유로 돌리지 않았다.

## QA 결과 (candidate `1d6b43927772e878349a61596342c11b963da93c`)

- scratchpad의 새 detached worktree를 candidate에 두고 돌렸다. HEAD = candidate, 작업 트리 깨끗(실행 전후, ignored 포함), baseline 대비 변경 파일 2개(범위 owned 행 안), `jarvis.bat` 트리에 없음. QA worktree는 지웠다.
- `git diff --check` 통과, 사전 점검 `--require-quotes` PASS, SOP validator PASS, Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, `check_no_secrets.py` PASS.
- Console `read_master_plan_snapshot()`이 candidate의 master-plan을 읽어 `last_verified = 2026-11-20`, `verified_implementation_head = 1634dee8f1f58eaa35083384b012a6cc66ef0088`, 새 Current milestone·Recent completed 값을 돌려줬다(카드가 쓰는 값).
- Worker smoke는 돌리지 않았다. 바뀐 것이 master-plan 문서와 이 기록뿐이라 Worker 코드 경로에 영향이 없고, 돌리면 실제 reports 폴더에 테스트 파일이 생긴다.
- 실제 `claude` 호출, 실제 봇 실행, push, main 반영, 봇 재시작은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(이 task 자체가 문서 수정이다).
- 확인하지 못한 것: 브라우저에서 카드가 그려진 모습(서버를 띄우지 않았다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0239를 최종 승인할까요?

[Owner 답]
승인, history 없이
```

history 한 줄은 넣지 않는다. 승인된 제안의 "history 파일은 손대지 않는다"를 따르며, task-0228의 완료 한 줄 관례와 다른 점은 이 결정으로 정했다.

## Complete

Owner 최종 승인에 따라 Record Completion Evidence(Preview 확인 뒤 Confirm)로 completion_evidence를 남기고, Console Complete Preview(DOING → DONE)를 확인한 뒤 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않고 worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. `docs/master-plan-history.md`는 바꾸지 않았다. push는 하지 않는다.
