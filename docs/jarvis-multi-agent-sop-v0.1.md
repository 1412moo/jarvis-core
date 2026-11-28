# Jarvis Multi-Agent SOP v0.1

## 1. 목적과 적용 범위

이 문서는 Jarvis-Core의 승인된 개발 milestone을 운영하는 기본 SOP다. Manual
Pilot v0.1A에서 검증한 역할 분리와 evidence 흐름을 반복 가능한 저장소 규칙으로
고정한다. 읽기 전용 질의나 단순 설명에는 Worker 조직을 강제하지 않지만, tracked
file을 바꾸는 개발 work package에는 이 SOP를 기본 적용한다.

이 SOP는 Codex SDK/app-server 연결, 자동 dispatcher, background worker, runtime
queue persistence, 외부 API/LLM, multi-project registry 또는 push/PR 권한을
만들지 않는다. 현재 운영은 Owner가 승인한 bounded work package와 로컬 Codex
task를 이용한 수동 조직 운영이다.

## 2. 공식 조직 구조

```text
Owner
  ↓
Director (primary Codex task)
  ↓
Manager
  ├─ Implementer
  ├─ Reviewer
  ├─ QA
  └─ Docs
```

기본 실행 흐름은 다음과 같다.

```text
Owner milestone approval
→ Director creates or engages Manager
→ Manager fixes work package, dependencies, file ownership and validation
→ Implementer produces a candidate local commit
→ Reviewer examines the exact candidate commit
→ finding이면 Manager가 Repair를 운영하고 새 candidate에 Reviewer를 다시 실행
→ QA validates the same exact candidate commit
→ 실패하면 Manager가 Repair를 운영하고 새 candidate에 Reviewer → QA를 다시 실행
→ optional Docs
→ Manager reconciles reports with Git evidence
→ Manager Report
→ Director Report
→ Owner
```

별도 Dispatcher는 조직 역할로 두지 않는다. Worker orchestration은 Manager의
책임이다.

## 3. 역할 계약

### Owner

- milestone과 권한 경계를 승인한다.
- 구현 세부사항이나 budget 안의 retry/repair에는 개입하지 않는다.
- budget 증액과 escalation gate를 넘는 결정만 내린다.

### Director

- Owner와 소통하는 primary Codex task다.
- 승인된 milestone을 Manager에게 전달하고 Manager의 계획과 최종 결과를 평가한다.
- Worker를 직접 운영하거나 assignment, 순서, retry, repair를 판단하지 않는다.
- 구현 세부사항을 중간 보고하지 않고 최종 Director Report 한 번을 제출한다.
- Manager가 escalation한 사안을 bounded Owner decision으로 정리한다.

현재 Codex 표면에서 Manager의 nested spawning이 지원되지 않거나 불명확하면
Director가 Manager의 확정된 assignment plan에 따라 Worker task를 기계적으로
생성할 수 있다. 이 fallback은 task 생성 위치에 관한 것으로, Worker 선택·순서,
repair·retry와 pass/fail 판단은 계속 Manager가 소유한다. nested spawning을
지원한다고 가정하거나 가장하지 않는다.

### Manager

- Worker orchestration의 유일한 논리적 책임자다.
- 시작 전에 branch, baseline HEAD와 exact `git status --short`를 확인한다.
- bounded work package, dependency, target/deny files, file ownership과 가장
  가벼운 충분한 validation profile을 확정한다.
- Implementer → Reviewer → QA → 필요 시 Docs 순서를 관리한다.
- retry 또는 repair 여부와 budget 사용을 결정한다.
- Worker 주장과 실제 branch, HEAD, status, diff, staged paths와 commit evidence를
  대조한다.
- scope 밖 변경, branch/HEAD drift, protected file 변경 또는 evidence 불일치는
  fail closed로 처리한다.
- 최종 Manager Report 또는 한 개의 bounded escalation을 Director에게 제출한다.
- tracked file을 직접 수정하지 않는다.
- Owner 승인 메시지의 포함·제외 조건을 task 기록에 요약 없이 원문 그대로
  인용한다. Manager의 해석은 원문 인용과 구분해 따로 적는다.
- 승인 원문의 조건끼리, 또는 승인 원문과 제안서가 충돌하면 구현을 시작하지
  않고 충돌한 조건을 인용한 bounded question을 Director에게 escalation해 Owner
  결정을 받는다. 그 질문과 답도 원문 그대로 task 기록에 남긴다.
- Reviewer assignment에는 Manager 요약과 함께 Owner 승인 원문을 전달한다.
- candidate(repair candidate 포함)를 커밋하기 전에 변경 파일과 task 기록을 stage한 상태로
  `python -B scripts/check_task_record.py memory/tasks/<task-id>.md --baseline <baseline> --require-quotes`를
  실행하고, 종료 코드가 0이 아니면 candidate를 만들지 않고 출력된 위반(파서·Console 읽기,
  `owned` 행과 staged 파일, `updated_at`, 파일 끝 줄바꿈, Manager 요약에 그대로 인용되지 않은
  Owner 원문 문장)을 먼저 고친다(task-0171, 미인용 문장은 task-0203부터 위반). 이 검사는 Reviewer의
  조건 대조나 판정을 대신하지 않는다.
- Manager 요약 표는 `python -B scripts/check_summary_quotes.py --emit-table <기록>`이 출력하는 뼈대(Owner
  원문 문장마다 한 행)로 만들고 Manager는 해석 칸만 채운다(task-0203. task-0197 파일럿의 A1 요약 표 생성).
- candidate와 repair candidate는
  `python -B scripts/commit_candidate.py --record <기록> --baseline <baseline> --message-file <파일> --require-quotes`로만
  커밋한다. 이 스크립트는 위 점검이 PASS일 때만 커밋하며, 직접 `git commit`으로 candidate를 만들지 않는다
  (task-0203. task-0197 파일럿의 A4 커밋 보호). 두 도구는 task-0197 파일럿(task-0198·0199·0201, 측정과 비교는 task-0201 기록) 뒤 Owner 결정으로
  고정됐고 파일럿 측정 의무는 끝났다.

### Implementer

- 한 assignment에서 유일한 source writer다. 병렬 source writer는 허용하지 않는다.
- 승인된 file ownership 안에서만 구현하고 테스트한다.
- self-review와 결정론적 validation 뒤 명시된 파일만 stage한다.
- 수동 SOP task의 self-review는 첫 candidate 전에 한 번, `jarvis-self-review` Skill로 한다. task-0171
  사전 점검이 종료 0인 staged 상태를 읽기 전용 `self-reviewer`(`claude -p --agent self-reviewer
  --tools Read,Grep,Glob`)가 Reviewer 관점으로 보고, Implementer(수동 SOP task에서는 Manager
  역할을 겸하는 세션)는 지적을 고치거나 이유와 함께 두고 각 지적의 처리와 수정 뒤 사전 점검 결과를
  task 기록 `Self-review` 절에 남기며, 사전 점검이 다시 종료 0일 때만 candidate를 만든다. 여기서 고친 것은 §5의 repair가 아니고, candidate 뒤 공식 Reviewer 지적에는
  §5 예산과 승인 규칙이 그대로다. self-review는 Reviewer 판정을 대신하지 않고, Codex 표면에는
  이 agent의 짝이 없다(task-0172).
- `git add .`과 `git add -A`를 사용하지 않는다.
- 안전한 candidate local commit과 Worker Report를 만든다.
- push/PR, 외부 호출, credential과 protected `jarvis.bat`를 다루지 않는다.

### Reviewer

- Manager가 지정한 exact candidate commit에 고정된다.
- strict read-only로 diff와 관련 contract를 검토한다.
- actionable finding만 severity, evidence와 최소 correction 조건으로 보고한다.
- 허용 명령으로 확인할 수 없는 요구와 주장은 finding이 아니라 `unverified`로,
  자기 명령의 허용 형식 이탈은 `self_deviations`로 보고한다. 판정은 findings로만
  정한다.
- findings가 없으면 Reviewer 단계는 PASS가 될 수 있다. 이 PASS는 task 전체의 PASS나
  DONE이 아니다. `unverified` 항목은 반드시 QA로 넘기고, 최종 acceptance는 QA
  검증 뒤에 결정한다.
- Manager 요약과 Owner 승인 원문을 함께 받고, diff의 범위는 승인 원문을 기준으로
  대조한다. Manager 요약이 승인 원문과 다르면 그 차이를 finding으로 보고한다.
- 참조 커밋(선택, task-0177). Manager는 호출문의 `=== REFERENCE COMMITS ===` 블록에
  scope 파일별 참조 커밋을 `<reference> -- <path>`로 줄 수 있다. Owner 승인 원문에 같은
  `<전체 40자 해시> -- <path>` 줄이 그대로 한 줄로 적혀 있고 참조 커밋이 baseline의 조상일 때만 쓸 수 있으며,
  해시와 경로가 승인 원문의 서로 다른 곳에 따로 있는 것으로는 참조 커밋이 되지 않는다.
  아니면 Reviewer는 BLOCKED로 보고한다. `jarvis.bat`·`.env` 계열·디렉터리·와일드카드는
  참조 경로가 될 수 없고, 전체 40자 baseline이 없어도 BLOCKED다. 이때 새로 쓰는 명령은
  `git merge-base --is-ancestor <reference> <baseline>`과
  `git diff <reference> <hash> -- <path>` 둘뿐이다.
  참조 diff는 그 파일의 검토 근거일 뿐이고, 변경 범위 판정과 검토 대상은 baseline..candidate 규칙 그대로다.
  참조 커밋과 baseline 사이의 다른 변경은 검토하지도 승인하지도 않는다.
  참조 diff로 판단한 scope 파일은 Reviewer 보고의 `commands_run`에 그 diff 명령으로 남는다.
  §10 Worker 파이프라인은 참조 커밋을 쓰지 않는다.
- tracked/untracked file을 수정하거나 stage/commit하지 않는다.
- pass는 QA pass나 release 권한을 뜻하지 않는다.

### QA

- Reviewer pass 후 같은 exact candidate commit을 검증한다.
- tracked source를 수정하지 않는다. workspace write 권한이 필요하면 test temp,
  cache와 runtime artifact에만 사용하고 종료 전에 정리한다.
- unit/deterministic test부터 가장 가벼운 충분한 QA를 선택한다.
- 서버가 꼭 필요할 때만 background로 시작하고 readiness timeout을 적용한다.
- 성공·실패와 무관하게 소유 PID, temp artifact와 대상 listener를 정리하고
  cleanup evidence를 보고한다.
- docs/config-only 단계에는 서버와 브라우저를 실행하지 않는다.

### Docs

- 변경 성격에 따라 QA 뒤에 순차 실행하거나 `not_required`와 이유를 기록한다.
- 실행할 때는 Manager가 지정한 documentation file ownership만 수정한다.
- 제품 source, runtime 또는 다른 Worker의 파일을 수정하지 않는다.
- Docs 변경으로 candidate commit이 바뀌면 이전 Reviewer/QA evidence는 전부
  무효가 되며 새 candidate에 Reviewer → QA를 다시 실행한다.

## 4. File ownership과 candidate 규칙

1. Manager는 assignment마다 owned files와 deny files를 exact path로 기록한다.
2. Implementer 한 명만 product source를 쓴다.
3. Reviewer와 QA는 candidate commit hash를 받기 전 시작하지 않는다.
4. Reviewer와 QA report에는 검증한 full commit hash를 기록한다.
5. tracked file이 바뀌는 repair 또는 Docs sync는 새 candidate commit을 만든다.
6. **candidate commit 변경 시 기존 Reviewer/QA 결과는 전부 무효**다.
7. 새 candidate는 반드시 fresh Reviewer → fresh QA 순서를 다시 통과한다.
8. Manager는 final HEAD, candidate hash와 report hash가 모두 같은지 대조한다.

## 5. Retry와 Repair budget

모든 package의 초기값은 다음과 같다.

```text
retry_budget=1
retry_count=0
repair_budget=1
repair_count=0
```

- Retry는 source 변경이 없는 test 재실행, 일시적 환경 복구 또는 동일 candidate의
  evidence 재수집이다. retry를 실행할 때 `retry_count += 1`이다.
- Reviewer 보고의 `self_deviations`로 무효가 된 검토의 재검토와, Manager 요약·승인
  원문 전달 누락(호출 결함)을 고친 같은 candidate의 재검토는 candidate를 바꾸지
  않으므로 retry이며 repair 예산을 쓰지 않는다. `self_deviations`에 따른 재검토는
  한 candidate에 1회까지이고, 재검토에서도 다시 나오면 그 검토는 실패로 보고
  Manager가 Director에게 escalation한다.
- Repair는 Reviewer finding 또는 QA 실패를 해결하기 위해 tracked source를 바꾸는
  correction이다. source-changing repair마다 `repair_count += 1`이다.
- budget 1은 Manager가 Owner 개입 없이 해당 동작을 한 번 실행할 수 있다는 뜻이다.
- 다음 retry/repair가 필요한 시점에 count가 budget과 같으면 budget이 소진된
  것이므로 실행하지 않고 Manager → Director로 escalation한다.
- budget 안의 retry/repair는 Manager가 결정하며 Owner에게 중간 승인 요청을 하지
  않는다.
- budget 증액은 Owner만 결정할 수 있다.
- repair가 candidate를 바꾸면 모든 이전 Reviewer/QA evidence를 무효화하고 새
  Reviewer → QA를 실행한다.

## 6. Budget과 무관한 즉시 escalation

다음 조건은 남은 budget과 관계없이 작업을 멈추고 Manager → Director로
escalation한다.

- 승인된 scope 또는 권한 확대
- `jarvis.bat` 접근·수정·stage·commit 필요
- 외부 API/LLM, credential 또는 secret 필요
- destructive action이나 복구하기 어려운 변경 필요
- push 또는 PR 필요
- 기존 안전 계약과 승인된 요구의 충돌
- baseline 이후 예상하지 못한 저장소 변경, branch/HEAD drift 또는 file ownership 충돌

Owner 승인 원문의 조건끼리 또는 승인 원문과 제안서가 충돌하는 경우는 위 목록의
안전 계약·승인 요구 충돌 gate(`gate_safety_conflict`)에 해당한다. 별도 gate를 두지
않고 구현 전에 §3 Manager의 bounded question을 위와 같이 Manager → Director로
escalation해 처리한다.

Director는 필요한 Owner 결정 한 가지만 명확히 보고한다. 안전하게 좁힐 수 없는
상태를 추정으로 통과시키지 않는다.

## 7. Evidence와 보고 흐름

Worker의 보고는 주장이며 Git evidence를 대신하지 않는다. Manager는 최소한 다음을
직접 대조한다.

- branch와 baseline/final HEAD
- 시작·candidate·final `git status --short`
- candidate commit의 exact changed paths와 diff
- staged paths가 승인된 ownership과 같은지
- Reviewer/QA가 기록한 full hash가 candidate와 같은지
- protected file, scope 밖 파일, secret, external call, push/PR 부재
- QA temp/process/listener cleanup

Worker Report는 역할, assignment, candidate hash, changed paths, 실행한 validation,
finding/결과와 cleanup을 포함한다. Manager Report는 milestone result, budget 사용,
역할별 결과, evidence reconciliation, risk, escalation 또는 다음 추천을 포함한다.
Director Report는 Owner outcome, milestone result, bounded risk, Owner decision과
다음 추천만 보여주며 상세 Manager evidence는 펼쳐보는 증거로 남긴다.

## 8. Fail-closed 완료 조건

다음 조건을 모두 만족해야 Manager가 완료를 보고할 수 있다.

- exact candidate에 Reviewer pass
- 같은 exact candidate에 QA pass
- 필요한 Docs가 완료됐거나 `not_required` 이유가 있음
- candidate 변경 뒤 stale Reviewer/QA evidence가 사용되지 않음
- 실제 Git evidence와 Worker Report가 일치함
- scope 밖 변경과 동시 source writer가 없음
- `jarvis.bat`가 untouched/untracked 상태임
- push/PR, 외부 호출과 escalation gate 위반이 없음
- runtime artifact와 listener가 남지 않음

조건 하나라도 증명할 수 없으면 완료로 추정하지 않고 blocked 또는 escalation으로
보고한다.

DONE 경로는 두 가지다. 수동 SOP 작업의 DONE은 위 조건을 만족한 뒤 Owner가 Jarvis
Console Complete(Preview + Confirm)로 결정한다. §10 Worker 파이프라인의 자동
DONE은 §10.2의 적용 조건을 만족할 때만 파이프라인이 기록한다.

DONE이 아닌 종결도 있다. `DOING`인 수동 SOP 작업을 위 조건 없이 끝내야 할 때
Owner는 그 작업을 `CLOSED`로 닫기로 결정할 수 있고, 닫기는 Jarvis Console Close(Preview +
Confirm)로만 하며 종료 사유를 `closed_reason`에 남긴다(`docs/task-model.md` 13절).
`CLOSED`는 완료가 아니고 위 조건을 만족했다는 증거도 아니므로 Manager는 이를 완료로
보고하지 않는다. `CLOSED`는 되돌릴 수 없어 다시 하려면 새 task를 만든다. §10
Worker 파이프라인 task는 `DOING`이면 Close 대상이 아니고, `FAILED`이면 Owner가 같은 방법으로
닫을 수 있다(task-0206). `ON_HOLD`인 task도 Owner가 같은 방법으로 닫을 수 있다(task-0218).

Owner의 minor finding 수용(수동 경로 한정). Reviewer FINDINGS의 지적이 모두
minor이면 Owner는 지적별로 수용할 수 있고, 그때 같은 candidate로 QA를 진행한다.

- blocking과 major는 수용할 수 없다.
- 지적마다 Owner의 수용 원문을 task 기록에 남긴다.
- 수용은 그 candidate에만 효력이 있고 candidate가 바뀌면 무효다.
- QA는 그대로 전부 통과해야 하며 수용이 QA를 대신하지 않는다.
- Manager는 finding을 수용할 수 없다.
- §10 Worker 파이프라인에는 적용하지 않는다.

## 9. 현재 자동화 경계와 성숙도

이 SOP는 조직 계약과 project custom-agent 설정을 제공하지만 Hermes가 자동으로
Worker를 실행하는 runtime은 아니다. SDK/app-server, dispatcher subsystem,
background execution과 queue persistence는 별도 승인 전까지 금지다. §10의 승인된
예외는 이 금지에서 제외되며 그 범위와 규칙은 §10을 따른다.

Manual Pilot v0.1A는 실제 Implementer candidate에서 Reviewer가 P2 finding을 찾고,
Manager가 repair 1회를 지시한 뒤 새 candidate에 Reviewer와 QA를 다시 실행해
완료했다. 이 SOP의 채택은 완료됐지만 운영 성숙도를 확정하려면 실제 기능
work package 1~2개에서 같은 흐름을 반복 성공해야 한다. 그 뒤에만 Hermes 자동
runtime 검토를 제안한다.

## 10. 승인된 예외: Worker 파이프라인

Owner 승인(task-0142, 보완 task-0144·task-0145)에 따라 Discord 봇이 Worker
파이프라인 `orchestrator/worker/claude_worker.py`를 실행한다. 이 절은 §9 금지의
예외이며 두 부분으로 나뉜다. §10.1은 현재 실행 범위이고, §10.2는 범위 값과 무관한
파이프라인 규칙이다.

### 10.1 현재 실행 범위 (v0.2, 일반 규칙 아님)

아래 값은 task-0142 Owner 승인이 정하고 task-0164 Owner 승인이 Daily AI Radar 작업 종류와 프로세스 간
잠금으로, task-0189 Owner 승인이 Research Council 작업 종류와 그 추가 금지 문구 검사로, task-0201 Owner 승인이 읽기 전용 확인·보고 실행으로 넓힌 현재 실행 범위다. task-0247 Owner 승인은 안전 핵심 경로에 데몬 폴더를 더하고 S1 이벤트 리스너의 제한적 예외 행을 두었다. 범위를 넓히거나 바꾸려면
새 Owner 승인과 이 표의 갱신이 필요하며, 다른 작업이나 저장소 전체의 규칙으로
해석하지 않는다.

| 항목 | 현재 값 | 코드 위치 |
| --- | --- | --- |
| 지원 작업 | `studyroom_content`(Studyroom 앱 수정: 콘텐츠·웹 화면·로컬 서버, task-0185부터 앱 전체, 표지어 studyroom·스터디룸), `daily_ai_radar`(Daily AI Radar 수정, 표지어는 앱 이름 daily ai radar·daily-ai-radar·daily_ai_radar·데일리 ai 레이더이고 radar·레이더 같은 일반 단어만으로는 고르지 않음), `research_council`(Research Council 수정, task-0189부터, 표지어는 앱 이름 research council·research-council·research_council·리서치 카운슬). 표지어가 함께 있으면 표의 앞 항목(Studyroom)이 우선한다. `/work`는 표지어가 없으면 팀장 단계로 간다(task-0183, 아래 팀장 문단. 읽기 전용 문구가 있으면 팀장 없이 아래 읽기 전용 행). `/go`는 task 제목으로 종류를 정하며 표지어가 없으면 기존처럼 studyroom_content | `WORK_KINDS` |
| Worker 변경 허용 경로 | `apps/studyroom/`(studyroom_content), `apps/daily-ai-radar/`(daily_ai_radar), `apps/research-council/`(research_council) | `allowed_prefix` |
| 파이프라인 보호 경로 | `jarvis.bat`, `apps/studyroom/studyroom.bat`, `apps/research-council/research_council/openrouter_advisor.py`, `apps/research-council/research_council/llm_advisor.py`, `apps/research-council/.env.example` | `PROTECTED_PATHS` |
| 안전 핵심 경로 | task-0240부터(task-0247에서 데몬 폴더 추가). 파이프라인 자신과 그 권한·검사를 정하는 파일이다. `.claude/agents/`, `.claude/skills/`, `.codex/agents/`, `AGENTS.md`, `CLAUDE.md`, `adapters/discord/bot_minimal.py`, `docs/codex-operating-rules.md`, `docs/jarvis-multi-agent-sop-v0.1.md`, `docs/master-plan.md`, `docs/task-model.md`, `orchestrator/core-daemon/`, `orchestrator/worker/`, `scripts/check_no_secrets.py`, `scripts/check_summary_quotes.py`, `scripts/check_task_record.py`, `scripts/commit_candidate.py`, `scripts/validate_multi_agent_sop.py`. /로 끝나는 항목은 그 아래 전체다. 대소문자를 무시하고 비교한다. 작업 종류와 관계없이, 나중 작업 종류의 허용 경로가 이 경로를 품더라도 Worker 변경은 범위 위반으로 멈추고 QA의 change_set_matches도 거짓이다. Policy Gate는 edit 하위 작업이 이 경로, 그 아래 경로, 이 경로를 품는 폴더나 와일드카드(예: scripts/, docs/, orchestrator/, 저장소 루트 .)를 가리키면 forbidden(safety_kernel)으로 판정하고, 읽기 전용 하위 작업의 읽기는 막지 않는다. 목록은 수동 SOP로만 바꾼다. validator가 최소 목록(SAFETY_KERNEL_REQUIRED)을 모두 담는지, 이 행이 코드 목록과 같은지, 작업 종류의 허용 경로가 이 안에 있지 않은지 검사한다 | `SAFETY_KERNEL_PATHS`, `in_safety_kernel`, `policy_gate._touches_safety_kernel` |
| 추가 금지 문구 | research_council만(task-0189): 변경 파일에서 기준선에 없던 새 줄이 네트워크 모듈(urllib, http.client, httpx, aiohttp, websocket, 낱말 socket, `from http`·`from requests` 같은 네트워크 모듈 import, requests는 낱말이 흔해서 `import`가 있는 줄과 `requests.get` 같은 호출만, `import http`·`import http.server` 같은 http 패키지 import, ftplib·smtplib·imaplib·poplib·telnetlib·xmlrpc·ssl 같은 표준 라이브러리 네트워크 모듈, asyncio의 `open_connection` 같은 연결 호출), `__import__`·importlib, subprocess, openrouter, LIVE 모드 선택, candidate_generator, 환경 변수·API 키 읽기(os.environ, getenv, api_key)를 담으면(대소문자 무시, 항목마다 정규식) scope 단계에서 `forbidden_addition`으로 멈추고 QA의 `change_set_matches`도 거짓이다. 남아 있거나 옮긴 줄과 지운 줄은 보지 않는다. 한 줄씩 보므로 여러 줄로 나눈 import는 줄마다 위 규칙으로 판정한다. 이 목록은 정해진 목록이며 완전한 네트워크 격리가 아니다. 목록 밖의 네트워크 접근은 Worker 지시와 Reviewer 검토가 맡는다. 다른 종류는 목록이 비어 있다 | `forbidden_additions`, `_forbidden_additions` |
| 읽기 전용 확인·보고 | task-0201부터. 요청(`/go`에서는 task 제목)에 정해진 문구(수정하지 마, 수정하지 말, 수정 금지, 고치지 마, 고치지 말, 변경하지 마, 변경하지 말, 변경 금지, 보고만, 확인만, 읽기 전용, read-only, read only, readonly. 소문자로, 공백을 하나로 줄여 봄)가 있으면 작업 종류 표지어와 관계없이 읽기 전용 실행이다. 아래 읽기 전용 문단 | `READ_ONLY_MARKERS`, `run_report` |
| 테스트 명령 | `apps/studyroom/run_smoke_tests.py`(studyroom_content), `apps/daily-ai-radar/run_smoke_tests.py`(daily_ai_radar), `apps/research-council/run_smoke_tests.py`(research_council) | `test_script` |
| worktree 위치 | 저장소 밖, 저장소 폴더와 같은 상위 폴더의 `jarvis-core-worktrees`(환경 변수 `JARVIS_WORKTREE_ROOT`로 바꿀 수 있음). 저장소 위치는 Worker 파일의 실제 경로(`resolve()`)에서 구하므로 junction 같은 다른 이름으로 열어도 같은 폴더다. 만들 worktree가 저장소 안이면 `worktree_inside_repo`로 실패한다(task-0247에서 PC별 절대경로 표기를 코드 기준으로 고침) | `WORKTREE_ROOT`, `_ensure_outside_repo` |
| S1 이벤트 리스너 | task-0247 Owner 결정. §9의 금지는 그대로이고, 이 행은 S1 task(`core-daemon-s1-sse-v0.1`)의 Owner 승인 범위 안에서 리스너 하나만 제한적 예외로 둔다. S1 task 승인 전에는 효력이 없다. 형태: Discord 봇 프로세스 안에서 `127.0.0.1:8792`에만 바인드하는 표준 라이브러리 SSE 리스너 하나이며, 이미 일어난 진행 이벤트를 읽기 전용으로 내보낸다. 금지: 명령 수신, 승인 처리, Worker·팀장·git 실행, 디스크 저장. 버퍼: 크기 제한이 있는 메모리 버퍼만 쓴다(전체 이벤트 1,000개, 연결별 송신 대기 100개, 동시 연결 4개). 전체 버퍼가 가득 차면 가장 오래된 이벤트를 버리고(다시 붙은 클라이언트는 seq 공백으로 유실을 안다), 연결별 대기가 넘친 연결은 끊는다(클라이언트는 Last-Event-ID로 다시 붙는다). 동시 연결 상한을 넘는 새 연결은 `503`과 `Retry-After`로 거절하고 열린 연결은 그대로 둔다(task-0248). 이벤트: `job.accepted`·`job.progress`·`job.finished` 세 종류만 보낸다. 모든 이벤트는 `task_id`를 담고, payload 허용 필드는 `job.accepted`가 `work_kind`·`mode`·`retry`·`resume`·`accept`·`read_only`, `job.progress`가 `stage`·`repairs`(0 이상의 정수)·`review_pass`(`review` 단계만), `job.finished`가 `ok`·`result_type`·`stage`·`reason`이다. 허용값은 코드 칸 모듈의 상수가 기준이며 목록 밖 값은 `unknown`으로 바꾼다. 프롬프트, Owner 요청 원문, 모델 답변, Reviewer 지적 발췌, 파일 목록, 테스트 요약, 예외 메시지, 비밀값은 넣지 않는다. 무제한 메모리 누적과 디스크 저장은 금지다. 보장: 버퍼에 넣는 일은 Worker 스레드를 기다리게 하지 않고(task-0248: 버퍼 잠금과 연결별 잠금을 각각 0.1초까지만 기다리고 못 얻으면 그 이벤트를 버리거나 그 연결을 끊는다. 이벤트 루프에서 보내는 `job.accepted`·`job.finished`와 Worker 스레드에서 보내는 `job.progress`가 모두 같다), 이벤트를 넣거나 보내다 실패하거나 버려도 로그만 남기며 Worker 실행, Reviewer·QA 판정, 반영, task 기록은 바뀌지 않는다. 확장: 리스너를 더 두거나 이 범위·상한을 바꾸려면 새 Owner 승인과 이 행의 갱신이 필요하다. 봇 재시작은 Owner가 따로 승인하고 직접 한다 | `orchestrator/core-daemon/event_stream.py`, `bot_minimal._publish_event`, `bot_minimal._start_event_listener` |
| 진입 명령 | Owner 전용 `/work`(슬래시 없는 메시지의 `자비스,`·`jarvis:`·봇 멘션 호출은 `/work`와 같음, task-0184), `/go`(`resume`, `accept`, `reject`, `revise`, `recheck`, `recover` 포함), `/goal`(task-0225, task를 만들거나 실행하지 않고 계획만 보임, Worker 잠금이 아니라 팀장 잠금을 써서 `lead_busy`로 거절, 아래 목표 계획 문단), `/goal <goal-id> approve`(task-0229, 승인한 계획의 하위 작업 중 일부를 TODO task로 만들 뿐 실행하지 않음, 아래 목표 계획 승인 문단), `/goal <goal-id> status`(task-0241, 읽기만 함, 아래 목표 진행 상황 문단). Worker는 동시 실행 1개. 프로세스 안 잠금과 저장소 밖 파일 잠금을 함께 잡아 다른 봇 프로세스의 실행도 `worker_busy`로 거절. `/work`로 만든 DOING task는 실행 중인 Worker(두 잠금, 그리고 살아 있는 프로세스를 가리키는 실행 표지)가 없으면 이전 실행 기록과 관계없이 멈춤으로 보고, `/go`는 `stalled_doing`으로 알리기만 하고 상태는 바꾸지 않음(task-0167). 그 밖의 DOING task는 기존처럼 실행 기록이 없을 때 `doing_without_execution_record`. `/work`로 만든 task에 대한 `/retry`는 거절하고 `/go`로 안내. 실행 중에는 실제로 들어간 단계(Worker·Reviewer·repair·QA·통합)마다 작업 스레드에(스레드를 쓸 수 없으면 같은 채널에) 한 줄씩 보고하고(멘션 없음, 보고 실패는 실행에 영향 없음), 실패와 Owner 판단 필요 결과는 설정된 Owner를 멘션해 구분한다. 봇 시작 시 `/work`로 만든 task 중 멈춘 DOING(task-0167 판정)과 봇 없이 Worker가 아직 실행 중인 DOING을 프로세스당 한 번 Owner DM으로 알리고(그 밖의 DOING은 건수만), 상태는 바꾸지 않음(task-0165) | `bot_minimal.py` |

진행 보고(task-0247): Discord 작업 스레드나 채널로 보내는 단계 진행 줄의 전송이 실패하면 봇은 예외 이름만 로그에 남기고 실행을 계속한다(`bot_minimal._make_progress`). 진행 보고의 실패는 판정·repair·QA·반영과 task 기록을 바꾸지 않으며, 위 표 진입 명령 행의 "보고 실패는 실행에 영향 없음"을 풀어 쓴 것이며, 아래 팀장 문단의 최종 결과 알림과 같은 원칙이다. S1 이벤트 리스너도 이 원칙을 따른다.

자연어 호출(task-0184): 슬래시 없는 Discord 메시지가 `자비스` 또는 `jarvis` 뒤 쉼표·콜론, 또는 이 봇의 멘션으로
시작하면, 호출어를 뗀 본문으로 `/work <본문>`과 똑같이 처리한다(같은 Owner 권한 검사와 경로). 호출어가 없는 메시지는
기존 자연어 해석으로 간다.

팀장(Lead) 단계(task-0183): 작업 종류 표지어가 없는 `/work` 요청은(읽기 전용 문구가 있는 요청은 제외, 아래 읽기 전용 문단) `orchestrator/worker/claude_lead.py`의
팀장이 먼저 계획한다. 팀장은 같은 `claude` CLI를 저장소 밖의 임시 detached worktree(HEAD의 커밋된 파일만 있어
`jarvis.bat`·`.env` 같은 추적되지 않는 파일이 없음)에서 읽기 전용(Read·Grep·Glob만, plan 권한 모드, 시간 제한. task-0195부터 `--tools`로 이 세 도구만 보이고 `--strict-mcp-config`로 MCP 서버를 싣지 않음)으로
한 번에 하나만 실행하고, worktree를 만들 수 없으면 실행하지 않는다. worktree와 그 git 등록 정보, 임시 폴더는 끝나면 지우고,
만들다 실패해도 지운다. 폴더를 지우지 못하면 그 git 등록 정보는 남겨 목록에 계속 보이게 하고 정리 실패를
로그로 남긴다. 다른 worktree의 등록 정보는 건드리지 않는다. 팀장이 실패하면 Discord에는 사유 코드만
보내고 모델 응답이나 오류 출력은 보내지 않는다. Worker 잠금을 잡지 않으며 아무것도 바꾸지 않는다. 답은 정해진 필드만
받고 형식이 어긋나면 실패로 본다(종류가 없다는 답은 이유가 있어야 한다). 등록된 작업 종류를 고르면 봇이 그 종류의
표지어로 시작하는 팀장 제목과, Owner가 입력한 `/work` 원문을 summary에 담은 TODO task(`source_command` `/task`)를
만든다. 종류가 없거나, 팀장이 실패했거나, 다른 팀장이 실행 중이거나(`lead_busy`), 제목이 다른 종류를 고르게
되거나(`lead_task_kind_conflict`), Owner 원문이 summary에 그대로 들어가지 않으면(`lead_request_too_long`)
아무것도 만들지 않는다. 실행은 이 표의 진입 명령대로 Owner의 `/go`로만 시작하며, 그때 작업 종류는 제목에서
정하고 Worker와 Reviewer는 Owner의 `/work` 원문만 받는다. 팀장의 계획과 제안 지시는 Owner에게 보이기만 하고
Owner 원문 승인으로 넘기지 않는다. 팀장은 작업 종류, 허용 경로, 보호 경로, 테스트를 넓히지 않는다.
Discord에는 작업별 스레드에 팀장 계획, 단계 진행, Reviewer 판정과 지적 요지(Reviewer 보고의 findings 발췌,
최대 300자), Worker 수정 결과(수정 candidate의 변경 파일과 테스트 요약), 재검토 판정을 올린다. `/go` 실행의 최종
결과(완료, 실패, Owner 판단 필요)는 스레드가 아니라 채널에 보낸다(task-0191). `/go`가 스레드 안에서 왔으면 그 스레드의
상위 채널이고, 상위 채널을 알 수 없거나 채널 전송이 실패하면 작업 스레드로 보낸다. 이 알림은 파이프라인이 이미 가진
값만 전하고, 실패해도 판정·repair·QA·반영과 task 기록을 바꾸지 않는다. 스레드를 만들 수 없거나 스레드 전송이
실패하면 원래 채널로 보낸다.

목표 계획 dry-run(task-0225): Owner 전용 `/goal <목표>`(1500자 이하)는 위 팀장과 같은 방식(같은 잠금, 임시 worktree, 도구,
권한 모드, 시간 제한)으로 팀장을 한 번 실행해 목표를 하위 작업 1~8개로 나눈다. 하위 작업마다 작업 종류(또는 없음), 방식(수정
또는 읽기 전용), 목적, 경로, 선행 작업, 완료 조건, 팀장 위험도, Owner 결정 사유, Worker 지시를 받고, 답은 정해진 JSON 형식만
받아 어긋나면(순환 의존, 선행 작업보다 앞선 순서 포함) 실패로 본다(`orchestrator/worker/goal_plan.py`). 코드의 Policy Gate
(`orchestrator/worker/policy_gate.py`)가 하위 작업마다 auto, needs_owner, forbidden을 판정한다. 팀장의 위험도와 Owner 결정 사유는
판정을 엄격하게만 만들고 느슨하게 만들지 않는다. 등록된 작업 종류가 없는 하위 작업은 방식과 관계없이 needs_owner이고, 팀장이
그 사유를 빠뜨려도 계획을 거절하지 않고 판정 근거에 남긴다(task-0226). 이 판정 기준은 Owner 승인 전 제안이며 auto는 실행 권한이 아니다. 봇은 계획과
판정을 작업 스레드에(스레드를 쓸 수 없으면 채널에) 2000자 이하 메시지로 보이고, 검토 자료로 저장소 밖에 계획 파일 한 개를 쓴다
(저장소 안을 가리키거나 쓰기에 실패하면 쓰지 않은 것으로 보고 계획은 그대로 보인다). 계획이 실패하면 같은 곳에 팀장 답 원문 없이
목표, 사유 코드, 사용량을 담은 실패 기록을 쓴다(task-0226). `/goal <목표>`는 task 생성, Worker 실행, 배정, 큐, 반영을 하지 않는다.
계획 파일을 다시 읽는 것은 아래 목표 계획 승인 한 번(task-0229)과 읽기 전용 `/goal <goal-id> status`(task-0241, 아래 목표 진행 상황 문단)뿐이다. 실패하면 팀장 답 원문 없이 사유 코드, 등록된 코드의 한국어 설명, 사용량, 실패 기록 경로를
보낸다(task-0226). 이 문단은 §9 금지의 예외를 넓히지 않는다.

목표 계획 승인(task-0229): Owner 전용 `/goal <goal-id> approve`는 그 goal id의 계획 파일을 읽어, 등록된 작업 종류이고 Policy Gate가
auto로 판정한 하위 작업마다 TODO task 하나를 만든다(`bot_minimal._run_goal_approve`). 이 승인으로 Policy Gate v0의 auto는 "task를 만들 자격"이
되며 실행 권한은 여전히 아니다. 계획 파일은 lead 답과 같은 파서로 다시 전부 검사하고, 계획의 sha256이 파일에 적힌 hash와 다르거나,
파일이 없거나 읽을 수 없거나, 다른 goal id를 담았거나, 실패 기록이거나, 계획 폴더가 저장소 안을 가리키면 아무것도 만들지 않는다. 판정은
승인 시점의 코드로 다시 하며 파일에 적힌 판정은 쓰지 않는다. needs_owner·forbidden 하위 작업, 등록된 작업 종류가 없는 하위 작업, 제목이
다른 작업 종류나 다른 방식(수정·읽기 전용)을 고르게 되는 하위 작업, 제목이나 요약을 task 기록으로 쓸 수 없는 하위 작업, 그리고 task로
만들어지지 않은 하위 작업에 의존하는 하위 작업은 만들지 않고 사유와 함께 보인다. 이 검사는 첫 task를 쓰기 전에 모두 한다. 만든 task는 `source_command`가 `/task`인 Worker 경로 task이고, 제목은 작업 종류의 첫 표지어와 팀장 제목(읽기
전용이면 끝에 "(읽기 전용)")이며, 메타데이터에 `goal_id`, `goal_task`, `goal_plan_sha256`과 선행 task가 있으면 `goal_depends_on`을
둔다(`docs/task-model.md` 14절). 승인은 그 task 기록의 머리말 아래에 "목표 지시 묶음" 절을 함께 쓴다. 이 절은 Owner의 `/goal` 원문과 그
하위 작업의 팀장 제목·목적·지시·완료 조건·경로, 계획 hash, 승인 명령, 그리고 이 내용의 sha256(`brief_sha256`)을 담은 JSON 블록이며, 승인 뒤
승인과 `/go`는 계획 파일을 다시 읽지 않는다(`/goal <goal-id> status`는 읽기만 함, task-0241). 같은 goal id의 task가 하나라도 있으면 다시 승인하지 않는다(`goal_already_approved`). task를 쓰다가 실패하면
(`goal_task_not_created`) 이미 쓴 task는 남고 그 목표는 승인된 것으로 보아 다시 승인하지 않으므로, 남은 하위 작업은 Owner가 따로 지시한다.
승인은 Worker, 팀장, git, Worker 잠금, 상태 전이를 쓰지 않고(task-0243부터 그 목표의 예산 장부 잠금만 잡는다, 아래 목표 예산 문단) 아무것도 실행하지 않는다. 실행은 task마다 Owner의 `/go`로만 시작하고 main 반영은
10.2의 9·12항 그대로 accept로만 한다. 목표 task의 `/go`(`resume`, `revise`, `recheck` 포함)는 그 task 기록의 지시 묶음 절만 읽는다. 절이
한 번 있고, 정해진 항목만 정해진 형식으로 담고, `brief_sha256`이 내용과 맞고, goal id·하위 작업·계획 hash가 머리말의 필드와 같을 때만
시작하며(아니면 `goal_brief_missing`, `goal_brief_malformed`, `goal_brief_mismatch`로 거절), 새 실행과 `resume`은 `goal_depends_on`의
task가 모두 `DONE`일 때만 시작한다(`goal_dependency_not_done`). 거절은 잠금과 상태 전이 전에 한다. `brief_sha256`은 실수로 바뀐 기록을
걸러 낼 뿐 저장소에 쓸 수 있는 사람의 의도적 수정을 막는 장치가 아니다. `accept`, `reject`, `recover`는 Worker와 Reviewer를 부르지
않으므로 지시 묶음 없이도 받는다. 목표 task에서 Worker와 Reviewer가 받는 요청 원문은
Owner의 `/goal` 원문이고, 팀장이 쓴 그 하위 작업의 지시·목적·경로·완료 조건은 "팀장의 말"로 표시해 함께 전달한다(`claude_worker.GoalBrief`).
Worker는 그 하위 작업 하나만 하고, 팀장 지시가 Owner 목표 밖을 요구하면 그 부분은 하지 않는다. Reviewer 호출의 승인 원문은 `/goal <목표
원문>`, `/goal <goal-id> approve`, 실행한 `/go` 명령 세 줄이며 팀장의 말은 승인 원문에 넣지 않는다. Reviewer는 팀장 지시와 candidate가 Owner
목표 안인지, candidate가 완료 조건을 충족하는지 본다(`.claude/agents/reviewer.md`의 Goal plan sub-task 절). 읽기 전용 하위 작업은 위 읽기 전용
확인·보고와 같은 실행이며 같은 요청 원문과 팀장 지시를 받는다. 목표에서 만들지 않은 task는 이 문단의 영향을 받지 않고 지금처럼 Owner 원문만
받는다. 자동 실행, 배정, 큐, 백그라운드 실행, 목표 단위 반영은 없고, 이 문단은 §9 금지의 예외를 넓히지 않는다.

목표 진행 상황(task-0241): Owner 전용 `/goal <goal-id> status`는 그 goal id의 계획 파일(승인과 같은 검사, 판정은 현재 코드로 다시 함)과 task 기록(연결된 task를 찾으려고 `memory/tasks`의 task 기록을 훑음), 사용량 기록(task-0242, 아래 목표 사용량 문단), 예산 장부(task-0243, 아래 목표 예산 문단)만 읽어(`bot_minimal._run_goal_status`), 하위 작업마다 계획 순서대로 번호, 제목, 판정, 연결된 task와 그 상태를, 그리고 예산과 승인 기록 상태, 목표 사용량을 한 메시지(2000자 이하)로 보인다. 끝에는 계획 순서에서 다음에 보낼 Owner 명령 하나를 보인다. 승인 전이면 `/goal <goal-id> approve`(auto 판정이고 등록된 작업 종류인 하위 작업이 없으면 만들 task가 없다고 알림), `NEEDS_APPROVAL`이면 `/go <task-id> accept` 또는 `reject`, `DOING`이면 기다림(Worker 없이 멈췄으면 `recover`), `FAILED`면 `/go <task-id>` 또는 `resume`, 선행 task가 모두 `DONE`인 `TODO`면 `/go <task-id>`다. 승인 뒤 계획 파일이 없으면 사유와 함께 연결된 task만 보이고, 계획 파일도 연결된 task도 없으면 승인과 같은 사유로 거절한다(실패한 계획의 기록이면 그 팀장 호출의 사용량을 함께 보인다, task-0242). 명령을 보일 뿐 보내지 않으며 task 생성, 상태 전이, 잠금, 팀장·Worker 호출, 파일 쓰기를 하지 않는다. 자동 실행은 없다.

목표 사용량(task-0242): 저장소 밖 사용량 기록(`agent-usage.jsonl`, task-0199)의 Worker·Reviewer 호출 줄은 목표에서 만든 task의 지시 묶음이 있는 실행(recheck 포함, accept 제외)이면 `goal_id`와 `goal_task`를 함께 담고, accept 줄은 goal id 없이 연결된 task로 목표에 들어간다. 팀장 호출도 같은 기록에 남는다. `/goal <목표>`의 계획 호출(실패한 계획 포함)은 `stage=lead_goal`과 그 goal id로, `/work`의 계획 호출은 `stage=lead_work`와 만든 task id(만들지 않았으면 빈 값)로 남으며, `/work` 호출은 어느 목표에도 넣지 않는다. 계획 파일과 실패 기록의 `usage`, `/goal` 답장은 그대로다. 제한 시간을 넘긴 Worker·Reviewer·팀장 호출은 비용 없음(`null`)과 `reason=timeout`으로 남는다(Discord의 실행 결과 사용량 줄은 그대로다). `/goal <goal-id> status`는 이 기록을 읽어 목표 사용량(API 환산 추정)을 합계, 팀장·Worker·Reviewer별 호출 수와 비용, 연결된 task별 비용으로 보인다(기록된 호출이 없는 연결 task 행은 '기록된 호출 없음'). 그 goal id를 담은 줄과, goal id가 없는 줄 중 연결된 task의 줄을 한 번씩 세고, 기록에 그 목표의 팀장 계획 줄이 없으면(task-0242 전에 세운 계획) 계획 파일의 사용량을 쓴다. 비용 정보가 없는 호출은 0으로 세지 않고 따로 세며, 읽지 못한 줄은 경고로 보이고, 사용량 기록이 없거나 읽을 수 없으면 $0이 아니라 확인 불가로 보인다. 기존 기록 줄은 형식을 바꾸지 않고 그대로 읽는다. 이 단계는 기록과 조회뿐이며 목표 예산, 실행 전 차단, 실행 중 차단은 없다.

목표 예산(task-0243, 1단계): 목표마다 저장소 밖 예산 장부 하나(`goal-budgets/<goal-id>.jsonl`, 위치는 `JARVIS_GOAL_BUDGET_DIR`로 바꿀 수 있고 저장소 안이면 읽지도 쓰지도 않음, `orchestrator/worker/goal_budget.py`)에 줄을 덧붙이기만 한다. 줄은 처음 예산(`budget_set`), 증액(`budget_raise`), 승인 기록(`approval_recorded`) 세 가지다. Owner 전용 `/goal <goal-id> budget <USD>`는 소수 둘째 자리까지의 USD 총액($0.01~$100.00, 앞의 `$`는 있어도 없어도 같음)을 정수 센트로 적는다. 장부가 없으면 처음 예산이고, 있으면 지금보다 큰 총액일 때만 증액이며 같거나 작은 금액은 `goal_budget_not_increased`로 거절한다(낮추기 없음, 총액이라 같은 명령을 두 번 보내도 한 번만 오른다). 계획 파일이 정상이거나 연결된 task가 있는 목표만 받으며, 이미 승인된 목표에도 처음 예산을 정할 수 있다. Discord 작성자 id는 장부에 적지 않는다. 장부는 fail-closed로 읽는다. 정해진 형식에서 조금이라도 벗어나면(줄 끝, UTF-8, JSON, 이어지는 `seq`, goal id, 이벤트와 키, 금액 범위, 줄어든 금액, 첫 줄이 처음 예산이 아님, 크기 1MB 초과) 손상, OS 오류는 읽기 불가로 보고 예산이 없는 것으로 다루며(빈 파일은 첫 쓰기가 첫 바이트 전에 실패한 경우라 예산 없음으로 보고, 처음 예산을 받는다), 자동으로 고치거나 줄을 지우는 길은 없다(복구는 Owner 판단의 별도 작업). 쓰기는 목표별 잠금 파일을 기다리지 않고 잡고(잡혀 있으면 `goal_budget_busy`), 잠근 채로 다시 읽어 검사한 뒤 한 줄을 붙여 fsync하고 다시 읽어 확인하며, 확인하지 못하면 `goal_budget_ledger_write_failed`다(그 줄이 이미 써졌을 수 있으므로 응답은 `/goal <goal-id> status`로 확인하라고 안내한다). `/goal <goal-id> approve`는 예산이 없으면 `goal_budget_required`, 장부가 손상·읽기 불가면 `goal_budget_ledger_invalid`로 아무것도 쓰지 않고 거절한다. 예산이 있으면 장부 잠금을 승인이 끝날 때까지 잡고, 만들 task가 있을 때 첫 task를 쓰기 전에 승인 기록(계획 hash, 판정 버전, 계획 순서의 만들 하위 작업, 그때 예산, 경고 여부)을 남긴다. 승인 기록을 쓰지 못하면 task를 하나도 만들지 않고 거절한다. 예산이 만들 task 수 × $2.50보다 작으면 경고만 하고 승인한다. 이미 승인 기록이 있고 task가 없으면(첫 task 쓰기 실패 등) 다섯 항목(계획 hash, 판정 버전, 만들 하위 작업과 그 순서, 지금 예산, 경고 여부)이 모두 같을 때만 새 줄 없이 그 기록을 다시 쓰고, 하나라도 다르면 `goal_approval_record_mismatch`, 승인 기록이 둘 이상이면 `goal_approval_record_multiple`로 아무것도 쓰지 않고 거절해 Owner 판단을 기다린다. task가 하나라도 있으면 지금처럼 `goal_already_approved`이며 다시 만들지 않는다. `/goal <goal-id> status`는 예산, 지정·증액 이력, 장부 상태와 승인 기록 상태(일치, 기록만 있음, 일부 생성, 불일치, 기록 없이 승인됨)를 보이고, 일부 생성이면 승인 기록의 전체 하위 작업, 생성된 task, 생성되지 않은 하위 작업을 따로 보이며, 일부 생성·불일치·승인 기록 뒤 조건이 바뀐 경우에는 다음 명령 없이 Owner 판단이 필요하다고 보인다. 팀장 계획 비용은 예산에 넣지 않는다. 1단계에서는 어느 실행도 예산을 읽지 않았다. task-0244부터 목표 task의 AI 호출은 아래 호출별 예산 문단대로 장부를 읽고 쓰며, task-0252부터 목표 task의 `/go`는 아래 실행 전 예산 문단대로 실행 전에 장부를 읽는다. `/work`와 목표에서 만들지 않은 task는 이 문단의 영향을 받지 않는다.

호출별 예산(task-0244, 2단계): 목표 task의 실행(일반 실행, `resume`, `revise`, `recheck`, 읽기 전용 보고)에서 봇은 Worker에 그 목표의 호출 검사(`goal_budget.RunGate`)를 넘기고, Worker·Reviewer·읽기 전용 보고 호출 함수는 호출마다 그 검사를 거친다(`claude_worker._gated_call`, Worker는 예산 장부를 import하지 않는다). accept와 목표에서 만들지 않은 task(`/work`)에는 검사가 없고 지금처럼 돈다. 호출 직전에는 장부 잠금을 최대 5초 기다려(못 잡으면 `goal_budget_busy`) 장부와 실제 사용량 기록을 다시 읽고, 장부가 없으면 `goal_budget_required`, 손상이면 `goal_budget_ledger_invalid`, 사용량 줄을 쓰지 못한 호출의 정산이 있으면 `goal_budget_usage_log_failed`, 정산 없는 예약이 있으면 `goal_budget_unsettled_call`, 사용량 기록과 장부가 맞지 않으면 `goal_budget_usage_unverified`, 사용액과 이번 예약액(Worker $0.60, Reviewer $0.35)의 합이 예산보다 크면 `goal_budget_exhausted`로 호출하지 않고 그 단계에서 실행을 멈춘다. 통과하면 예약(`reserve`: 호출 id, task, 단계, 예약액)을 쓰고, 그 기록을 확인하지 못하면 호출하지 않는다(`goal_budget_ledger_write_failed`). 호출이 끝나면(오류, 시간 초과, 예외 포함) 정산(`settle`: 결과, 비용, 확정액, `usage_logged`)을 쓴다. 비용은 센트로 올림해 확정하고, 비용을 모르거나 시간 초과나 예외로 끝난 호출은 예약액으로 확정하며, 예약액보다 큰 실제 비용은 그대로 확정한다. 사용액은 정산 확정액의 합에 정산 없는 예약의 예약액을 더한 값이다. 사용량 기록 대조는 첫 예약 이후 이 목표의 Worker·Reviewer 사용량 줄(시간 초과 줄 포함, 팀장 줄 제외) 수가 `usage_logged`가 참인 정산 수와 정확히 같을 때만 통과하며, 사용량 기록이 없거나 읽을 수 없거나 읽지 못한 줄이 있으면 확인할 수 없는 것으로 본다. 사용량 기록 형식에 호출 id가 없어 줄과 예약을 하나하나 짝짓지 못하고 개수만 비교하므로, 한 호출의 줄이 빠지고 같은 목표의 다른 줄이 더해져 개수가 우연히 맞는 경우는 잡지 못한다. 이 중 장부 손상(`goal_budget_ledger_invalid`), 사용량 기록 실패(`goal_budget_usage_log_failed`), 정산 없는 예약(`goal_budget_unsettled_call`), 대조 불가·불일치(`goal_budget_usage_unverified`)는 장부와 사용량 기록에서 다시 읽으므로 같은 실행의 다음 호출뿐 아니라 `resume` 같은 새 실행과 봇 재시작 뒤에도 유지되고, 증액으로도 풀리지 않는다(예산 부족 `goal_budget_exhausted`는 증액으로, 예산 없음 `goal_budget_required`는 예산 지정으로 풀린다). 장부나 사용량 기록을 고치거나 실패 기록을 지우는 자동 복구는 없고, 복구는 Owner 판단의 별도 작업이다. 이미 시작한 호출은 끝까지 두고 다음 호출부터 막는다. 멈춘 실행은 새 상태 없이 지금의 실패 처리를 따른다: 일반 실행·`revise`·읽기 전용 보고는 `FAILED`(기록 `단계:사유`, candidate·worktree·`revise` 지시 보존), `recheck`는 승인 대기를 그대로 둔다. 증액해도 자동으로 다시 시작하지 않으며 Owner가 `/go <task-id> resume`(읽기 전용은 `/go <task-id>`, `recheck`는 다시 `recheck`)을 보낸다. 위 네 차단과 확인하지 못한 예약 쓰기(`goal_budget_ledger_write_failed`)의 실패 응답은 AI 호출을 하는 다음 명령 없이 Owner 판단이 필요하다고 보이며, 최종 승인 대기 중인 `recheck`가 막히면 AI 호출이 없는 accept·reject만 남긴다. status도 그 목표가 막혀 있거나 장부를 읽을 수 없으면 AI 호출을 하는 다음 명령(`/go`, `resume`)을 보이지 않고 accept·reject는 그대로 보이며, 예산이 없는 승인된 목표는 budget 명령을 먼저 보인다. `/goal <goal-id> status`의 예산 줄은 사용액(정산 횟수와 금액, 미확정 예약 횟수와 금액), 예약액 초과분, 남은 예산과 차단 사유를 보인다.

실행 전 예산(task-0252, 3단계): 목표 task의 `/go`(일반 실행, `resume`, `revise`, `recheck`, 읽기 전용 보고)는 Worker 잠금, 상태 전이, worktree 생성 전에 `goal_budget.run_check`로 그 목표의 장부와 실제 사용량 기록을 잠금 없이 읽기만 해 검사한다(`bot_minimal._go_budget_refusal`). 검사 위치는 두 곳이다: 일반 실행·`resume`·읽기 전용은 선행 task 검사 뒤, `revise`·`recheck`는 지시 묶음 검사 뒤이며 둘 다 Worker 잠금 바로 앞이다. 기존 거절(usage, 상태, Worker 경로, 지시 묶음, 선행 task)이 먼저다. 위 호출별 예산 문단의 차단(`goal_budget_required`, `goal_budget_ledger_invalid`, `goal_budget_usage_log_failed`, `goal_budget_unsettled_call`, `goal_budget_usage_unverified`)이 있거나, 예산에서 사용액을 뺀 남은 예산이 그 실행이 첫 리뷰 결과까지 가는 데 필요한 예약액의 합보다 적으면 (`goal_budget_run_short`) 시작하지 않는다. 필요액은 일반 실행·`revise` $0.95(Worker $0.60 + Reviewer $0.35), `resume`·`recheck` $0.35(Reviewer), 읽기 전용 $0.60(Worker)이며 호출별 예약액의 합이다. 거절은 아무것도 바꾸지 않는다: task 상태와 기록, Worker 잠금, worktree·브랜치·시도 번호, 실행 표지, 예산 장부와 그 폴더·잠금 파일, 사용량 기록이 그대로이고, 승인·실행 감사 기록과 진행 이벤트를 남기지 않으며 AI 호출도 없다. `revise`·`recheck`가 예산 검사에서 거절되어도 기존 `NEEDS_APPROVAL` 상태와 Owner의 accept·reject 가능 여부는 유지한다. 금액 부족과 예산 없음의 응답은 예산을 정하거나 올린 뒤 같은 `/go` 명령을 Owner가 다시 보내라고 안내하며(자동 재개 없음), 다른 차단의 응답은 AI 호출을 하는 다음 명령 없이 Owner 판단이 필요하다고 보인다. 이 검사를 통과해도 호출이 보장되지는 않는다: 실제 비용이 예약액보다 크거나 검사와 호출 사이에 장부가 바뀌면 위 호출별 검사가 그 호출 직전에 막는다(최종 판정은 호출별 검사다). `/goal <goal-id> status`는 차단이 없을 때 다음 명령으로 보일 `/go`를 같은 검사로 판정해, 시작하지 못할 `/go`보다 증액 명령을 먼저 보이고, `FAILED`인 task에서 `resume`만 시작할 수 있으면 `resume`만 보인다. 읽는 시점이 달라 둘이 다르면 `/go`의 판정이 따른다. accept·reject·recover, `/work`와 목표에서 만들지 않은 task는 검사하지 않는다. `FAILED`인 읽기 전용 task에 status가 `resume`을 보이는 것은 그대로다(별도 task).

읽기 전용 확인·보고(task-0201): `/work` 요청에 위 표의 읽기 전용 문구가 있으면 팀장을 거치지 않고 TODO task를
만들고, 작업 준비 메시지에 읽기 전용이라고 보인다. Owner의 `/go`로만 시작하며 같은 잠금과 승인 전이·감사를 쓴다. 실행은
Worker 실행과 같은 preflight 뒤 저장소 밖에 attempt 이름의 detached worktree(브랜치 없음)를 만들고 실행 표지(13항)를 둔 채,
Worker를 Read·Grep·Glob만 보이는 plan 권한 모드로 한 번 부른다. 답이 비면 `report_empty`, worktree에 바뀐 파일이 있으면
`report_changed_files`로 실패하고(이때만 worktree를 남김), 바뀐 파일이 없는 것이 정상이다. candidate, Reviewer, QA,
ff-only 반영은 없다(Owner 결정: 검증 없이 보고). 성공하면 답 전문을 저장소 밖 보고 파일(`%LOCALAPPDATA%\jarvis-core\reports\<attempt>.md`,
쓰기 실패와 저장소 안을 가리키는 폴더는 쓰지 않은 것으로 보고 실행을 바꾸지 않음)에 쓰고, `DOING→DONE` 실행 결과 기록과 task 기록 한 파일만 담는 checkpoint commit을 한 뒤
worktree를 지운다. 결과는 채널에 "검증 안 된 Worker 답"으로 보내며, 답은 멘션을 무력화하고 한 메시지에 맞게 잘라 잘렸으면
전문 파일 경로를 적는다. 읽기 전용 task에는 `resume`을 거절하고(`resume_not_for_read_only`) 다시 실행은 `/go`다. 이 실행은
10.2의 candidate·Reviewer·QA·반영·자동 DONE 규칙(1~10항, 12항)의 대상이 아니며, DONE과 task 기록만 담는 checkpoint는 이 문단을 따른다. 실패 기록(`DOING→FAILED`)은 11항을 따르되 worktree는 `report_changed_files`일 때만 남기고(11항의 시도 보존 대신), recover는 13항을 따른다.

작업 종류의 값(종류 이름, 허용 경로, 테스트 스크립트)은 `orchestrator/worker/claude_worker.py`의
`WORK_KINDS` 한 곳에 있고, 위 표는 종류마다 그 값을 적는다. 첫 항목 Studyroom이 기본값이며 기존
이름 `WORK_KIND`·`ALLOWED_PREFIX`·`TEST_COMMAND`는 그 항목을 가리킨다.

`jarvis.bat` 금지 자체는 이미 AGENTS.md와 §6의 일반 gate다. §10.1은 파이프라인
범위 검사가 이것을 강제한다는 사실만 적고 새 규칙을 만들지 않는다.

### 10.2 파이프라인 규칙

1. Candidate. Worker 변경은 attempt 브랜치의 candidate commit으로만 만들어진다.
   이전 시도의 worktree와 branch는 삭제하지 않는다.
2. Reviewer 호출. Owner 요청 원문, baseline..candidate 변경 파일 목록, 범위
   기대값만 전달한다. 목표 계획에서 만든 task(10.1 목표 계획 승인 문단, task-0229)는 여기에 더해 그
   하위 작업의 팀장 지시·목적·경로·완료 조건을 팀장의 말로 표시해 전달하고, 승인 원문은 Owner의
   `/goal` 원문과 계획 승인 명령, `/go` 명령이다. Worker 동작이나 테스트 결과를 주장하지 않는다. evidence는
   candidate 시점 기준의 읽기 전용 파일이며, 요청에 이름이 나온 task 기록과
   요청 또는 baseline..candidate 추가 줄에 적힌 저장소 상대 경로 파일이다(task-0170).
   절대 경로·`..`·URL·디렉터리·와일드카드는 쓰지 않고, candidate tree에 있는 파일만
   쓰며, `jarvis.bat`·`.env` 계열·task 자신의 기록·보호 경로는 빼고 개수만 남긴다.
   변경 파일은 다시 넣지 않고 소스 파일은 정렬해 최대 10개다. 파일 내용은 사실 확인용
   데이터로만 다룬다.
3. 판정 처리. PASS면 QA로 간다. FINDINGS가 아닌 판정(BLOCKED, UNKNOWN, Reviewer
   오류 종료)은 repair 없이 즉시 실패한다(`reviewer_<판정>`). Reviewer 보고의
   `self_deviations`가 비어 있지 않으면 그 검토는 무효이며 같은 호출로 1회만 다시
   검토한다(retry). 재검토에서도 다시 나오면 `reviewer_self_deviation`으로 실패하고
   repair 예산은 쓰지 않는다. `self_deviations` 필드가 없거나 `[]`도 `- {...}` 항목
   목록도 아니면 분류할 수 없으므로 같은 방식으로 무효로 본다. `unverified` 항목은
   판정에 쓰지 않고 8항 QA로 넘긴다(처리는 9항).
4. Repair 가능 판정. FINDINGS의 모든 항목 evidence가 candidate 변경 파일을
   가리키지 않으면 `reviewer_findings_not_repairable`로 실패한다. 이 경우 repair
   예산을 쓰지 않는다. 한 항목이라도 가리키면 repair 대상이다.
5. Repair 예산. §5의 `repair_budget`과 같은 의미이며 파이프라인 상한은 1이다.
   환경변수나 인자로 올릴 수 없다. 소진되면 `reviewer_findings`로 실패하고 Owner
   결정을 기다린다.
6. Repair 흐름. 같은 worktree에서 Worker가 변경 파일을 가리키는 지적만 고친다.
   변경이 없으면 `repair_no_changes`로 실패한다. 새 candidate는 이전 candidate를
   parent로 하고, 이전 Reviewer 결과는 무효다. 그 뒤 fresh Reviewer가 검토한다.
7. Resume. FAILED task에만, Owner가 명시적으로 요청할 때만 한다. 직전 시도의 허용
   경로 변경(commit된 것과 미커밋 포함)을 현재 main을 baseline으로 한 새 시도에
   복사한다. 모든 검사는 새 worktree를 만들기 전에 하고, 거절 사유는
   `resume_no_previous_attempt`, `resume_no_changes`, `resume_scope_violation`,
   `resume_conflict`다.
8. QA. 같은 candidate에서 `head_is_candidate`, `change_set_matches`,
   `diff_check`, `jarvis_bat_absent`, `json_valid`, `tests_rerun` 6개가 모두
   통과해야 한다.
9. 반영. 파이프라인은 Reviewer 호출에 8항의 6개 검사 목록을 주고, Reviewer는 각
   `unverified` 항목에 그 항목을 혼자서 확인하는 검사 이름이나 `none`을 `qa`로
   적는다. 모든 `unverified` 항목의 `qa`가 6개 검사 중 하나이면 QA 통과로 확인된
   것으로 본다. `qa`가 `none`이거나 없거나 목록 밖이면 QA가 통과해도 반영하지 않고
   `qa_unverified_owner_review`로 멈춰 Owner 확인 대상으로 남긴다(candidate 보존,
   새 상태 없음). 이때 기록은
   `qa:qa_unverified_owner_review candidate=<40hex> baseline=<40hex> attempt=<N>`이고(12항), 아래 최종 승인
   대기와 같이 `DOING→NEEDS_APPROVAL`과 한 번의 원자적 쓰기로 적용한다(task-0233, 그 전에 이 기록으로 멈춘 task와 recheck가 미확인 항목으로 끝난 task(task-0151)는 FAILED로 남는다).
   이 대기도 `/go`·`resume`·`recover`·`/approve`를 받지 않고 12항의 accept와 거절만 받으며, 다시 하려면 거절한 뒤 `/go`나 `resume`이다.
   `revise`와 `recheck`는 최종 승인 대기 기록에만 한다.
   이 멈춤(recheck가 미확인 항목으로 끝난 경우 포함)의 보고에는 저장소 밖 검토 파일(`%LOCALAPPDATA%\jarvis-core\reports\<attempt>-owner-review.md`,
   확인 항목 전체·Reviewer 보고·QA·전체 diff)의 경로가 들어간다. 파일을 쓰지 못해도 멈춤과 기록은 같다(task-0237).
   `unverified` 필드가 없거나 `[]`도 `- {...}` 항목 목록도 아니면
   분류할 수 없는 항목이 있는 것으로 보고 같이 멈춘다. 모든 항목이 확인돼도 파이프라인은 반영하지 않고 Owner 최종 승인을
   기다린다(task-0220). `/go`는 실행 승인이고 main 반영 승인이 아니다. 실행 기록은
   `qa:owner_final_review candidate=<40hex> baseline=<40hex> attempt=<N>`이고 `DOING→NEEDS_APPROVAL`과 한 번의
   원자적 쓰기로 적용한다. 쓰지 못하면 `awaiting_not_recorded`로 실패한다. 이 대기 동안 main은 바뀌지 않고 candidate는 attempt
   브랜치와 worktree에 남으며, 상태와 기록은 task 파일에, candidate는 git에 있어 봇을 재시작해도 그대로다. 보고에는 변경 파일,
   diff 앞부분, Reviewer 판정, QA 결과, 저장소 밖 검토 파일(`%LOCALAPPDATA%\jarvis-core\reports\<attempt>-final-review.md`, 전체 diff·
   Reviewer 보고·QA)의 경로와 승인·거절 명령이 들어간다. 대기 중인 task는 `/go`·`resume`·`recover`를 받지 않고
   `/approve`도 `approve_not_for_final_review`로 거절한다. main 반영은 12항 accept로만 하며, main HEAD가 baseline과 같을 때만
   ff-only로 한다. main이 움직였으면 반영하지 않고 거절한다. 대기 중 다른 작업이나 읽기 전용 보고의 커밋으로 main이 움직여도 같다. 실행 전, accept 승인 전, 반영 직전에 main의 tracked 변경이 있으면
   멈추되, `/go`의 상태 전이와 실행 결과 기록이 쓰는 실행 대상 task 자신의 기록(`memory/tasks/<task-id>.md`)
   한 파일만 예외다(task-0157).
10. 자동 DONE. 12항 accept의 ff-only 반영이 성공한 경우에만 실행 결과 기록과 함께 `DOING→DONE`을 한 번의
    원자적 쓰기로 적용하고 task 파일을 checkpoint commit한다. 이것은 파이프라인
    경로에만 적용되는 예외이며 수동 SOP 작업의 DONE 경로(§8)를 바꾸지 않는다.
11. 실패 처리. DONE 기록 전의 실패는 `DOING→FAILED`로 기록한다. DONE 기록 뒤의
    실패는 task가 DONE으로 남으므로 Owner 확인 대상이다. ff-only 반영 이전의 실패는 main에
    반영되지 않는다. ff-only 뒤의 기록·checkpoint 단계에서 실패하면 candidate는 이미
    main에 있으므로 Owner 확인 대상이다. 실패한 시도는 보존한다.
12. Accept. `/go <id> accept`는 9항의 최종 승인 대기 기록이나 확인 대기 기록이 있는 NEEDS_APPROVAL task와(최종 승인 task-0220, 확인 대기 task-0233) 9항의 기록이 있는 FAILED task(task-0233 전에 멈춘 task와 recheck가 미확인 항목으로 끝난 task)에만, Owner가 확인 대기
    항목을 확인한 뒤 명시적으로 요청할 때만 한다. 순서는 candidate 식별 → main baseline 확인 →
    8항 QA 6개 재실행 → 승인 전이(`FAILED→TODO→DOING`, NEEDS_APPROVAL 대기면 `NEEDS_APPROVAL→DOING`, `/go`와 같은 Owner 승인 감사) → baseline
    재확인 → ff-only → `DOING→DONE` → checkpoint이며 Reviewer는 다시 호출하지 않는다. 식별은
    기록된 candidate·baseline·attempt를 git 상태와 대조한다. 기록 형식이 다르면
    `accept_record_invalid`, attempt 이름이 다른 task와 겹치면 `accept_attempt_ambiguous`, 기록보다
    높은 번호의 attempt가 있으면 `accept_newer_attempt`, attempt branch나 worktree가 없으면
    `accept_branch_missing`·`accept_worktree_missing`, worktree가 그 branch로 등록돼 있지 않으면
    `accept_worktree_mismatch`, branch tip·worktree HEAD·기록 candidate가 다르면
    `accept_candidate_mismatch`, worktree에 변경이 있으면(QA 재실행 뒤 포함) `accept_worktree_dirty`,
    baseline에서 candidate까지가 Worker candidate commit 사슬이 아니면 `accept_chain_mismatch`,
    변경이 허용 경로를 벗어나면 `accept_scope_violation`, main이 checkout돼 있지 않거나 baseline과
    다르거나 tracked 변경이 있으면 `accept_main_not_checked_out`·`accept_baseline_moved`·
    `accept_main_dirty`, QA가 실패하면 `accept_qa_failed`로 거절한다. 이 거절들은 승인 전이 전이라
    상태·실패 기록·main·attempt를 바꾸지 않고 감사도 남기지 않으므로 다시 accept할 수 있다. 승인
    전이가 적용되지 않으면 `accept_transition_failed`다. 승인 전이 뒤의 실패는 9~11항과 같이
    처리하며 다시 accept하지 않는다. main이 baseline과 다르면 accept 안에서 rebase·merge·resume으로 우회하지 않는다. 거절 뒤의 resume은 Reviewer·QA·최종 승인을 다시 거치는 새 실행이다.
    잠금과 상태로 중복 반영을 막는다. 실행 중인 accept가 있으면 `worker_busy`, 이미 DONE이면 `accept_requires_failed:<상태>`다.
    거절. `/go <id> reject`는 최종 승인 대기 task와 9항의 확인 대기 기록으로 NEEDS_APPROVAL에 대기 중인 task에만 하며(task-0220, task-0233) `NEEDS_APPROVAL→FAILED`와 거절 기록
    `owner:owner_rejected candidate=<40hex> baseline=<40hex> attempt=<N>`을 한 번의 원자적 쓰기로 적용하고 Owner 승인 감사와
    실행 결과 감사를 남긴다. main은 바뀌지 않고 attempt는 보존되며, 거절된 candidate는 accept할 수 없다. 다시 하려면 `/go`나
    `/go <id> resume`이다. 상태가 다르면 `reject_requires_final_review:<상태>`, `/work`로 만든 task가 아니면
    `reject_not_worker_path`, 잠금이 잡혀 있으면 `worker_busy`, 기록이 맞지 않으면 `reject_record_invalid`, 전이가 적용되지 않으면 `reject_transition_failed`다.
    수정 요청. `/go <id> revise <지시>`는 최종 승인 대기 task에만 하며(task-0220) Owner가 승인한 새 실행이다. 12항의 candidate 식별과 main baseline 확인을
    먼저 하고(`accept_*` 거절은 상태를 바꾸지 않음), 승인 전이 `NEEDS_APPROVAL→DOING`과 Owner 승인 감사 뒤 같은 worktree에서 Worker가 지시를 반영한다. 이어서
    범위 검사, 테스트, 새 candidate, fresh Reviewer와 repair(3~6항), QA(8항)를 거쳐 9항의 대기로 돌아가며, 자동 repair는 실행마다 5항의 상한 1을 따른다. main은 바뀌지 않는다.
    지시는 1000자까지이며 그 commit의 `Owner-Revision:` 줄에 원문이 남고 뒤의 Worker와 Reviewer는 요청 원문과 모든 지시를 받는다. resume은 이전 시도의 지시(commit 전에 실패한 수정의 지시는 attempt worktree 옆 `.owner-revision.json`)를 새 시도의 첫 commit에 옮겨 적어 함께 넘기며, 첫 commit 전까지는 새 시도 옆에도 저장해 다시 resume해도 이어진다. 읽지 못하면 `resume_instruction_unreadable`, 저장하지 못하면 `resume_instruction_not_saved`로 거절한다. 지시를 저장하지 못하면 `revise_instruction_not_saved`로 대기를 유지한다. revise의 변경 범위는 commit될 내용과 baseline의 차이이므로 일부 되돌리기는 그 파일이 빠진 change set이 된다.
    candidate 사슬은 지시 하나씩을 가진 `owner revision <N> candidate` commit을 포함한다. 승인 전이 뒤의 실패는 일반 실행 실패(`DOING→FAILED`, attempt 보존)다. Worker가 바꾼 것이 없으면 `revise_no_changes`, 변경이 모두 사라지면 `revise_empty_change_set`이다.
    재검토. `/go <id> recheck`는 최종 승인 대기 task에만 하며(task-0220) Worker를 부르지 않고 같은 candidate에 fresh Reviewer와 8항 QA만 다시 돌린다. 식별·baseline 거절은 12항과 같다.
    모두 통과하면 상태·기록을 쓰지 않고 대기를 유지한다. FINDINGS(`recheck:recheck_findings`)와 9항의 미확인 항목은
    `NEEDS_APPROVAL→FAILED`로 끝난다(그 기록을 쓰지 못하면 `recheck_transition_failed`로 대기 유지). FINDINGS의 candidate는 accept할 수 없고(기록을 쓰지 못해 대기가 남아도 attempt worktree 옆 `.recheck-findings` 표지로 `accept_recheck_findings` 거절한다. 이 거절을 판정한 답장은 accept를 안내하지 않는다. 그 판정을 거치지 않는 안내(예: Console Next action, `/approve` 거절 답장, 깨진 표지가 남은 뒤의 revise 성공이나 미확인 항목 답장, candidate를 찾지 못한 실패 답장)는 accept를 안내할 수 있지만 실제 accept는 표지 확인(candidate 식별이 계속 실패하면 그 식별 단계)에서 거절된다. 같은 candidate의 다음 recheck에서 Reviewer PASS가 뒤의 QA 결과와 무관하게 표지를 지운다. 표지가 깨져 있으면 거절하고, 표지까지 쓰지 못하면 거절 근거가 남지 않으므로 답장으로 알린다), 미확인 항목은 9항의 기록이라 Owner가 확인한 뒤 accept할 수 있다. QA 실패(`qa_failed`)와 Reviewer가 판정하지 못한 경우(BLOCKED, UNKNOWN, 시간 초과, 재시도 뒤에도 무효)는 아무것도 바꾸지 않고 다시 할 수 있다.
    두 명령의 상태·경로·기록 거절은 `revise_requires_final_review:<상태>`·`recheck_requires_final_review:<상태>`, `revise_not_worker_path`·`recheck_not_worker_path`, `revise_record_invalid`·`recheck_record_invalid`다.
13. Recover. `/go <id> recover`는 `/work`로 만든 DOING task에만, Owner가 명시적으로 요청할 때만
    한다(task-0167). 실행은 attempt를 만들 때부터 결과(DONE·FAILED·최종 승인 대기와 실행 기록)를 쓸 때까지
    attempt worktree 옆(저장소 밖)에 실행 표지를 두고 그 뒤 지운다(repair 1, run 전체). accept는
    기록된 attempt를 찾은 뒤(QA 전)부터 결과를 쓸 때까지 같은 표지를 둔다. 표지는 run을 실행하는
    봇 프로세스와, run이 시작해 아직 실행 중인 자식 프로세스(Worker·Reviewer·테스트·QA·git, 모두
    같은 실행 함수로 시작) 각각을 PID·실행 파일 경로·프로세스 시작 시각으로 적고, 자식이 끝나면
    그 항목을 지운다(repair 2). 같은 attempt의 이전 run이 남긴 표지에 아직 실행 중이거나 식별할 수
    없는 프로세스가 있으면 새 표지에 이어 적고, run이 끝날 때도 그 프로세스를 적은 표지를 남긴다.
    같은 attempt의 이전 표지가 있지만 읽을 수 없거나 불완전하거나(식별하지 못한 프로세스를 빈 값으로
    적은 표지 포함) 다른 task를 가리키면, 새 run은 그 내용을 버리지 않고 자기가 쓰는 표지마다 담아
    run 동안과 끝난 뒤 모두 invalid로 두며, 끝나도 지우지 않는다(repair 3). 그 표지가 남아 있는
    동안 그 task의 recover는 `recover_worker_marker_invalid`로 거절된다. Owner가 확인하고 그 표지를
    직접 지워도, 그것이 마지막 attempt의 표지였다면 그 attempt에 표지가 없으므로
    `recover_worker_marker_missing`으로 거절되고 거절 사유만 바뀐다. 지운 뒤 recover가 진행될 수
    있는 것은 그 표지가 더 이전 attempt의 것이고, 더 새 attempt가 자기 표지를 남긴 채 멈췄으며 그
    표지가 가리키는 프로세스가 모두 끝난 경우뿐이다(task-0168).
    recover는 Worker 잠금 둘을 잡은 채 마지막 attempt의 표지가 가리키는 프로세스가 모두 끝났을
    때만(세 값이 모두 같은 프로세스가 없을 때) 실패 기록과 `DOING→FAILED`를 한 번의 원자적 쓰기로
    적용하고, `/go`와 같은 Owner 승인 감사와 실행 결과 감사를 남긴다. 다시 실행하지 않으며 재실행은
    `/go`나 `/go <id> resume`이다. 상태가 DOING이 아니면 `recover_requires_doing:<상태>`, `/work`로
    만든 task가 아니면 `recover_not_worker_path`, 잠금이 잡혀 있으면 `worker_busy`, 어느 attempt의
    표지든 살아 있는 프로세스를 가리키면 `recover_worker_alive`, 마지막 attempt에 표지가 없으면
    `recover_worker_marker_missing`, 어느 attempt의 표지든 읽을 수 없거나 식별 정보가 불완전하거나
    표지가 가리키는 프로세스를 식별할 수 없으면(접근 거부 등, 끝난 것으로 보지 않는다)
    `recover_worker_marker_invalid`로 거절하고 아무것도 바꾸지 않는다(fail closed). 마지막 attempt는
    worktree·브랜치·표지 파일 번호 중 가장 큰 번호이고, recover는 표지를 지우지 않는다. 표지가
    생기기 전에 시작된 시도는 표지가 없으므로 `recover_worker_marker_missing`이다. DOING 전환 뒤
    이번 실행의 표지를 쓰기 전(preflight)에 멈춘 실행은, 이전 attempt가 남긴 표지가 없으면 같은
    거절이고, 있으면 그 표지가 마지막 attempt의 표지로 판정한다(가리키는 프로세스가 모두 끝났으면
    recover가 된다). 이 구간에는 worktree와 Worker가 아직 없고, 읽기 전용 git 명령만 표지 없이
    실행된다.
