# task-0246-core-daemon-owner-decisions-record

- id: `task-0246-core-daemon-owner-decisions-record`
- title: `Core 데몬 방향 Owner 결정(D-1·D-3·D-8)과 Buzz Phase 2 대기 항목 종결을 master-plan과 설계 문서에 반영 (문서만)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-25 11:53 UTC`
- updated_at: `2026-11-25 14:55 UTC`
- summary: `task-0245 설계의 Owner 결정 D-1(Core 데몬 방향 채택, task-0038 §6 ②④⑤ 종결), D-3(감사 기록은 역할만), D-8(S1은 표준 라이브러리 SSE)과 Buzz Phase 2 대기 항목 종결, Manager reporting next package ID 변경을 master-plan과 설계 문서에 반영한다. 코드·감사 스키마·테스트는 바꾸지 않는다. Owner 범위 승인 뒤 문서를 수정했고 Reviewer와 QA를 거친다.`
- completion_evidence: `candidate ac28198238043373d6dde7a977e0b5f72a1788a1 (retry 1, repair 1): Reviewer PASS (no findings); QA PASS in a fresh detached worktree (diff check, preflight, summary quotes, SOP validator, no-secrets, Console self-test and smoke, intake smoke, Discord self-check suite, Radar and Studyroom smoke); Owner final approval`
- source_command: `Owner 지시: task-0246 등록 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `216feef` (task-0245 DONE checkpoint, main. origin/main `50cb38f`보다 4커밋 앞섬, push 안 함) |
| 선행 작업 | task-0245 DONE(설계 문서 `docs/jarvis-core-daemon-v0.1-design.md`). 같은 세션의 읽기 전용 D-1~D-9 조사와 등록안 작성. 저장소 변경 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL`, `DOING` 상태 task 없음 |
| task-0038·0039 상태 | 둘 다 `DONE`. ②④⑤는 task가 아니라 task-0038 보고서 §6 통합 순서 항목이고 보류 상태는 master-plan이 관리한다. task-model 5-2에는 DONE에서 나가는 전이가 없으므로 상태 변경 없이 기록으로 종결한다 |
| 승인 범위 | TODO 등록만. 문서 수정, Start, 코드 변경, 봇 재시작, push는 승인되지 않았다 |

## Owner 결정 (원문, D-1·D-3·D-8)

같은 세션에서 Owner가 D-1~D-9 결정안을 받고 보낸 메시지의 1·2절이다. 3~5절(그 턴의 읽기 전용 작업 지시, 제한, 보고 형식)은 이 기록에 옮기지 않았다.

```text
1. Owner 최종 결정
D-1. Core 데몬 방향 채택

* Jarvis의 장기 구조를 Discord/Buzz 중심에서 독립 Core 데몬 중심으로 전환한다.
* 자체 PC/Web/Mobile 앱은 Core 데몬에 연결되는 클라이언트로 둔다.
* Discord는 개발 전환 기간의 클라이언트 및 선택적 보조 인터페이스로 유지한다.
* Buzz는 기존 선택적 알림 경로로 유지한다.
* task-0038의 미완료 단계 ② Discord intake 연결, ④ Reviewer·QA agent 등록, ⑤ 3개월 병행은 기존 계획에서 종결한다.
* 과거 task-0038의 판단과 기록은 삭제하지 않는다. 새 Owner 결정으로 기존 방향을 대체했다는 이력을 남긴다.

D-3. 감사 신원

* 감사 기록에는 기존처럼 역할(`owner`, `orchestrator`)만 기록한다.
* Discord user ID나 기기 ID 등 주체 식별자는 감사 체인에 추가하지 않는다.
* master-plan의 동일한 대기 결정인 "승인 감사 기록에 승인자 ID 추가 여부"도 이 결정으로 닫는다.
* 기기 식별이 필요한 경우 감사 체인 밖의 데몬 기기 페어링 기록에서 처리하는 방향으로 한다.

D-8. S1 통신 방식

* S1 Worker 진행 이벤트 전달은 표준 라이브러리 기반 SSE(Server-Sent Events)를 사용한다.
* 설계 문서의 S1 WebSocket 추천은 수정 대상이다.
* WebSocket은 S1에서 구현하지 않는다.
* 추후 양방향 통신이 실제로 필요해지는 단계에서 별도로 검토한다.

2. 이번에 확정하지 않는 항목
다음은 Claude의 추천을 잠정 참고안으로만 보존하고, 해당 단계의 별도 task에서 Owner 승인을 받는다.

* D-2: Console 승인 화면 및 승인 이전 여부 — S3
* D-4: 원격 접속 및 Tailscale — S4
* D-5: Worker 실행 주체 이전 — S3
* D-6: Discord 봇 프로세스 분리 — S3
* D-7: 대화 기록 보존 및 삭제 정책 — S2
* D-9: `/goal <id> status`의 데몬 read scope — S2

이 항목들을 이번 결정으로 확정된 것처럼 기록하지 않는다.
```

## Owner 결정 (원문, task 등록 승인)

```text
[Manager 질문]
등록안대로 task-0246을 TODO로 등록할지(등록 승인), 고칠 곳이 있는지(수정 후 등록) 알려 주세요. 위 Buzz 관련 3건의 답도 함께 주시면 등록안에 반영하겠습니다.

[Owner 답]
task-0246 등록을 승인합니다.
D-1·D-3·D-8은 앞서 결정한 내용 그대로 반영합니다.
추가 Buzz 관련 3건은 다음과 같이 결정합니다.

1. master-plan의 Codex/agy bridge 확장 여부: Buzz Phase 2 종결에 따라 현재 계획에서 함께 종결합니다.
2. bridge/relay supervisor 도입 여부: Buzz Phase 2 종결에 따라 현재 계획에서 함께 종결합니다.
3. Manager reporting next package ID: `core-daemon-s1-sse-v0.1`로 변경합니다.
4. Current workstream 및 Owner decision selected workstream은 현재 값을 유지합니다. 실제 Core 데몬 작업 축 변경은 S1 착수 시 별도 task에서 처리합니다.

추가 조건:

* Buzz 관련 과거 결정과 기록은 삭제하지 않습니다.
* 종결된 대기 항목은 종결 사유와 task-0246을 연결해 기록합니다.
* Core 데몬 방향을 채택했다고 해서 기존 잠금 기능이 자동으로 해제되지는 않습니다.
* 미확정 D-2, D-4~D-7, D-9는 잠정 참고안으로 유지합니다.

이 결정에 따라 task-0246 등록안을 필요한 부분만 수정하고, 등록 승인 절차를 진행하세요.
등록 후에는 아직 구현하지 말고, 등록 결과와 등록된 task의 범위를 보고해 주세요. 문서 수정은 별도의 범위 승인 후 진행합니다.
기존 제한 사항과 수동 SOP를 모두 준수하고, push는 하지 마세요.
```

등록안에서 바뀐 곳은 Owner 답 1~4에 따른 master-plan 변경 항목뿐이다(아래 범위안 1의 `현재 결정 필요`·`Manager reporting next package ID` 행, 그리고 작업 축 필드 유지).

## 범위안 (등록 시점, 문서 수정 전 범위 승인 필요)

방식: 수동 SOP(사전 점검 → self-review → Reviewer → QA). `docs/master-plan.md`가 안전 핵심 경로라 Worker 파이프라인으로는 하지 않는다.

1. `docs/master-plan.md`
   - §2 `Current reason`: task-0038의 Buzz 중복 판단은 지우지 않고, 2026-11-25 Owner 결정(task-0246)으로 Core 데몬 방향이 대체했다는 문장을 붙인다(값 500자 한도).
   - Dashboard `현재 다음 작업`, §2 `Current workstream`·`Current milestone`·`Recommended next step`·`Approval note`: "task-0038 §6 ②/④/⑤ 미승인 보류" 서술을 "Owner 결정으로 종결(task-0246, Core 데몬 방향 채택)"으로 바꾼다. 앞을 보는 필드에서는 끝난 항목을 지우기만 한다(task-0217).
   - Dashboard `현재 결정 필요`: "승인 감사 기록에 승인자 ID 추가 여부"는 D-3으로, "Codex/agy bridge 확장 여부"와 "bridge/relay supervisor 도입 여부"는 Buzz Phase 2 종결로 닫고, 각각 종결 사유와 task-0246을 적는다.
   - §2 `Manager reporting next package ID`: `buzz-bridge-phase2-slice1-increment-v0.1` → `core-daemon-s1-sse-v0.1`.
   - §2 `Current workstream`의 작업 축 값(`jarvis-console`)과 `Owner decision selected workstream`은 그대로 둔다.
   - 잠긴 고위험 기능과 §6 잠긴 기능: 잠금은 바꾸지 않고, Core 데몬 방향 채택이 잠금을 풀지 않는다는 문장만 둔다.
   - §4의 2026-08-27 갱신 문단 등 Buzz 관련 과거 서술은 고치지 않는다.
2. `docs/master-plan-history.md`: 끝에 `- **[2026-11-25 Owner 결정] …(task-0246).**` 형식의 결정 항목 한 줄을 붙인다.
3. `docs/jarvis-core-daemon-v0.1-design.md`
   - 1절, 4.1, 4.2, 4.3: S1 이벤트 전달을 SSE(`text/event-stream`, `id:` = seq, `Last-Event-ID` 재연결, keep-alive 주석, `127.0.0.1` 바인드, Origin 검사, 연결 수 제한)로 바꾸고 WebSocket은 "양방향이 필요해질 때 별도 검토"로 남긴다.
   - 6.2: D-3 결정(역할만, master-plan 대기 항목 종결, 기기 기록은 감사 체인 밖)과 그 제약(데몬 승인 경로도 같은 게이트 계약, 감사 payload에 기기 정보 금지, 키 집합 완전 일치 검사를 느슨하게 하면 D-3 위반)을 적는다.
   - 11절 S1 행: SSE로 바꾸고 선행 조건에 D-1·D-8 결정(완료), `bot_minimal.py` 안전 핵심 수동 SOP, 봇 재시작 Owner 승인(재시작 전 `DOING`·`NEEDS_APPROVAL` Worker 작업 없음 확인, main 반영과 재시작 뒤 실사용 확인을 완료 조건으로 분리)을 더한다.
   - 12절 표: D-1·D-3·D-8은 "결정됨(2026-11-25, task-0246)", D-2·D-4~D-7·D-9는 "잠정 참고안, 결정 시점 S2·S3·S4"로 표시한다.
   - 새 14절: Owner 결정 기록(결정 원문 위치와 task id, 바꾼 절 목록).

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `docs/master-plan.md`, `docs/master-plan-history.md`, `docs/jarvis-core-daemon-v0.1-design.md`, 이 task 기록 |
| deny | 코드 전부, `AGENTS.md`, `docs/jarvis-multi-agent-sop-v0.1.md`, `docs/task-model.md`, `docs/codex-operating-rules.md`, 다른 task 기록(task-0038·0039·0245 포함), `reports/task-0038-*`, 감사 스키마와 테스트, 봇 수정·재시작, 패키지 설치, 외부 네트워크 연결, `jarvis.bat`, `.env`, push |

## 완료 조건 (등록 시점)

- master-plan이 D-1·D-3·D-8과 Buzz Phase 2 대기 항목 3건의 종결을 날짜, 종결 사유, task-0246과 함께 적고, Buzz 관련 과거 결정과 기록은 지우지 않는다.
- D-2·D-4~D-7·D-9는 잠정 참고안으로만 적혀 있고 확정된 것처럼 적히지 않는다.
- 잠긴 기능은 그대로이고, Core 데몬 방향 채택이 잠금을 풀지 않는다고 적혀 있다.
- `Manager reporting next package ID`가 `core-daemon-s1-sse-v0.1`이고 작업 축 필드는 바뀌지 않았다.
- 설계 문서가 S1을 SSE로 적고 봇 재시작 Owner 승인 절차를 담는다.
- 감사 스키마(`KIND_ACTOR_MAP`, `FORBIDDEN_PAYLOAD_KEYS`, 키 집합 검사), P2-4 불변식, 회귀 테스트 `audit_payload_has_no_owner_identity`는 바뀌지 않는다.
- validator 필수 문구("Director Dashboard v0.1B", "Hermes 자동 runtime" 등)를 지우지 않고, master-plan이 128,000바이트 안에 있다.
- 수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과하고, QA는 Console `--self-test`·smoke(master-plan 파싱), SOP validator, `check_no_secrets`를 포함한다.

## 예상 위험 (등록 시점)

- master-plan은 Console이 필드 단위로 파싱한다(값 500자, 정규화된 ID, approval state 집합). 문장을 늘리면 Console 읽기가 실패할 수 있다.
- validator가 master-plan의 특정 문구를 요구한다. Buzz·Dashboard 서술을 정리하다 필수 문구를 지우면 validator가 실패한다.
- 설계 문서는 History 분류라 바꾼 위치를 14절에 남겨야 현재 기준으로 오인되지 않는다.

## 다음 단계 (등록 시점의 기록)

Owner가 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 문서를 수정한다. 그 전에는 Start, 문서·코드 변경을 하지 않는다.

## Owner 결정 (원문, 범위 승인)

```text
[Manager 질문]
문서 수정 범위를 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요.

[Owner 답]
범위 승인합니다.

등록된 owned/deny 범위와 완료 조건을 그대로 따르세요.

D-1·D-3·D-8 및 Buzz 관련 대기 항목 2건의 종결 사유를 기록하고, 다음 패키지 ID를 `core-daemon-s1-sse-v0.1`로 변경하세요.

작업 축 `jarvis-console`과 잠긴 기능은 유지하세요. Core 데몬 방향 채택이 잠금 해제를 의미하지 않는다는 점도 명시하세요.

수동 SOP에 따라 진행하고, Reviewer와 QA까지 수행하세요. 승인된 문서 범위를 벗어나는 수정은 하지 마세요.

이번 승인에는 코드 구현, 봇 수정·재시작, 외부 연결, push는 포함되지 않습니다. 최종 결과를 보고하고 대기하세요.
```

## 기준선

| 항목 | 값 |
| --- | --- |
| baseline | `afa55cc225c3b1c82ccd324432028ca5ddfd4f09` (main, task-0246 등록 커밋) |
| worktree | 저장소 밖 `jarvis-core-worktrees/task-0246-core-daemon-decisions`, 브랜치 `work/task-0246-core-daemon-decisions` |
| 시작 시 상태 | 작업 트리 깨끗, `NEEDS_APPROVAL`·`DOING` 상태 task 없음 |

## Start

worktree에서 Console 모듈의 `preview_task_transition`(action `start`, TODO → DOING, 실행 없음)을 확인한 뒤 `confirm_task_transition`에 `START TASK`로 Confirm했다. 서버는 띄우지 않았다.

## 구현

- `docs/master-plan.md`
  - Dashboard `현재 다음 작업`: ②④⑤ 보류 문장을 지우고 Core 데몬 방향(D-1, task-0246)과 다음 패키지 `core-daemon-s1-sse-v0.1`, 별도 착수 승인, 잠금 유지를 적었다.
  - Dashboard `현재 결정 필요`: 미확정 D-2·D-4·D-5·D-6·D-7·D-9를 잠정 참고안으로 적고, 닫힌 대기 항목 4건(task-0038 §6 ②④⑤, Codex/agy bridge 확장, bridge/relay supervisor 도입, 승인자 ID 추가)을 종결 사유와 task-0246과 함께 적었다. 승인자 ID 항목에는 P2-4 불변식·감사 스키마 3곳·회귀 테스트를 바꾸지 않는다는 점과 기기 식별은 감사 체인 밖이라는 점을 적었다.
  - 잠긴 고위험 기능 절: Core 데몬 방향 채택도 잠금을 풀지 않는다는 문장을 더했다. §6 잠긴 기능 목록은 바꾸지 않았다.
  - §2: `Manager reporting next package ID`를 `core-daemon-s1-sse-v0.1`로, `Current workstream`·`Current milestone`·`Approval note`의 ②④⑤ 보류 서술을 종결(task-0246)로, `Recommended next step`의 ②④⑤ 문장을 Core 데몬 다음 패키지 문장으로, `Current reason`에 대체 이력 한 문장을 더했다. 작업 축 값(`jarvis-console`)과 `Owner decision selected workstream`은 그대로다.
  - §4의 2026-08-27 갱신 문단 등 Buzz 관련 과거 서술은 고치지 않았다.
- `docs/master-plan-history.md`: 끝에 `[2026-11-25 Owner 결정]` 항목 한 줄을 붙였다.
- `docs/jarvis-core-daemon-v0.1-design.md`: 머리말에 결정 반영 안내, 1절 표, 4.1, 4.2(SSE 엔드포인트), 4.3(SSE 계약으로 다시 씀), 4.5(새로 둠, WebSocket은 S1에서 만들지 않음), 6.2(D-3 결정과 제약), 11절 S1·S2·S3 행, 잠금 유지 문장, 11.1(새로 둠, S1 봇 재시작 절차), 12절 상태 칸, 14절(새로 둠, Owner 결정 기록).
- Manager 해석 1: 등록 범위안은 `현재 결정 필요`에 종결 사유를 적는다고 했고, master-plan §10은 앞을 보는 필드에서 끝난 항목을 지우기만 한다고 한다(task-0217). 승인된 범위를 따라 종결 사유를 짧게 적고 같은 줄에서 history 항목을 가리켰다. 종결 전체 기록은 history 항목에 있다.
- Manager 해석 2: 범위 승인 원문의 "Buzz 관련 대기 항목 2건"은 등록 승인 답 1·2의 Codex/agy bridge 확장과 bridge/relay supervisor 도입으로 읽었다. 승인자 ID 항목은 D-3으로 닫았다.
- 코드, 감사 스키마와 테스트, 다른 task 기록, `reports/`는 바꾸지 않았다.

## Implementer 검증 (작업 트리, candidate 전)

- master-plan 필드 길이를 쟀다: `Current workstream` 415, `Current milestone` 485, `Recommended next step` 252, `Current reason` 239, `Approval note` 390자(한도 500). 파일 54,210바이트(한도 128,000).
- Console의 `read_master_plan_snapshot()`으로 고친 master-plan을 읽었다: next package `core-daemon-s1-sse-v0.1`, selected workstream `jarvis-console`, approval state `required`, 작업 축 행 6개.
- 설계 문서에서 WebSocket이 남은 곳은 4.1(S1에서 만들지 않음), 4.5, 11절 S1 "하지 않는 것", 12·14절 결정 칸뿐이다.

## 사전 점검 (staged, candidate 전, Self-review 반영 뒤 다시 실행)

| 검사 | 결과 |
| --- | --- |
| `scripts/check_task_record.py --require-quotes` | violations=0, PASS (staged 파일 4개) |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | PASS |
| Console `--self-test` | rc=0 |

## Self-review

Owner가 `/jarvis-self-review task-0246-core-daemon-owner-decisions-record afa55cc225c3b1c82ccd324432028ca5ddfd4f09`를 실행했다. read-only self-reviewer가 minor 지적 7건을 냈다. Reviewer 판정이 아니다. 7건 모두 고쳤다.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | 11절 S1 선행 조건의 "SOP §10.1·안전 핵심 목록 변경"이 "변경 여부 판단"으로 약해져 10절 표("S1 전")와 맞지 않음 | 고침. baseline 문구 "SOP §10.1·안전 핵심 목록 변경"으로 되돌렸다 |
| 2 | 11.1 5항의 별도 스레드·스레드 안전 큐 구조와 4.3의 버퍼 상한·느린 연결 차단은 등록 범위를 넘는 구현 결정 | 고침. 해당 문장을 빼고 "S1 task가 정한다"로 바꿨다. 루프백 바인드와 `Origin` 검사는 남겼다 |
| 3 | 4.3에 "이벤트 로그에 먼저 쓴다"와 "S1에는 로그가 없을 수 있다"가 함께 있어 S1 기준이 불분명 | 고침. S1 기준을 "다시 보낼 수 있는 범위는 메모리 버퍼에 남은 이벤트로 제한하고 크기는 S1 task가 정한다"로 한 번만 적고, 재연결 bullet이 그 기준을 따르게 했다 |
| 4 | 11.1 2항의 "AGENTS.md의 즉시 escalation 대상"은 근거가 틀림(gate 목록에 봇 재시작 없음) | 고침. "운영 영향 작업이라 승인 없이 하지 않는다(AGENTS.md 원칙 3)"로 바꿨다 |
| 5 | 14절 D-1 행의 바뀐 곳 목록에 11절 S1 선행 조건과 잠금 유지 문장이 빠짐 | 고침. 두 곳을 더했다 |
| 6 | 10절의 master-plan Current reason 행과 감사 스키마 행이 끝났는데 앞으로 할 일처럼 남음. 머리말·14절에 10절 누락 | 고침. 두 행 시점 칸에 "완료(task-0246)"와 "(가) 결정, 변경 없음(task-0246)"을 적고, 10절 제목 아래에 "이번 task"가 task-0245라는 한 줄을 더했다. 머리말과 14절(D-1·D-3 행)에 10절을 더했다 |
| 7 | master-plan `현재 결정 필요`의 닫힌 항목 번호 ①~④가 task-0038 §6 단계 번호와 겹침 | 고침. 목록 번호를 (1)~(4)로 바꿨다. §6 단계 번호 ②④⑤·③은 그대로다 |

## Reviewer 1차 (candidate `48a65e43a7a0bc92258d493b6730e2c36480601d`)

- 첫 호출: FINDINGS, minor 4건. 4건 모두 candidate가 아니라 Manager의 호출문 점검 목록이 범위 승인 조건 일부(등록된 완료 조건, Reviewer와 QA까지, 제외 목록 전체, 보고 후 대기)를 빠뜨렸다는 지적이었다. source 변경 없이 호출문을 고쳐 같은 candidate로 다시 실행했다(retry 1회, retry_budget=1 소진).
- retry 호출: FINDINGS, minor 2건.
  1. 설계 문서 4.5의 "패키지 설치는 즉시 escalation 대상이다"는 근거가 틀림. AGENTS.md와 SOP §6의 즉시 escalation 목록에 패키지 설치는 없다. 고침: "외부 패키지를 들이는 일은 별도 Owner 결정이 필요하다(12절 D-8 추천: 의존성 추가는 별도 결정)"로 바꿨다.
  2. master-plan `현재 결정 필요`의 "③승인 게시 흐름 인바운드는 처음부터 범위 밖이었다"가 history(2026-09-03 항목, "Owner 결정으로 범위 밖")와 §2 Approval note에 어긋남. 고침: "Owner 결정으로 범위 밖이라 결정 대상이 아니다(task-0050)"로 바꿨다.
- 위 두 수정은 source를 바꾸는 repair다. repair_count 0 → 1(repair_budget=1 소진). 새 candidate에 Reviewer와 QA를 다시 실행한다.

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, D-1·D-3·D-8) | "Owner 최종 결정" | 블록 1절 제목이다. 조건 없음 |
| A2 | Owner 결정 (원문, D-1·D-3·D-8) | "Core 데몬 방향 채택" | D-1 제목이다. 아래 A3~A9가 내용이다 |
| A3 | Owner 결정 (원문, D-1·D-3·D-8) | "Jarvis의 장기 구조를 Discord/Buzz 중심에서 독립 Core 데몬 중심으로 전환한다." | master-plan Dashboard `현재 다음 작업`, §2 `Current reason`, history 항목에 적었다 |
| A4 | Owner 결정 (원문, D-1·D-3·D-8) | "자체 PC/Web/Mobile 앱은 Core 데몬에 연결되는 클라이언트로 둔다." | history 항목과 설계 14절에 적었다. 설계 1절의 클라이언트 구조는 그대로다 |
| A5 | Owner 결정 (원문, D-1·D-3·D-8) | "Discord는 개발 전환 기간의 클라이언트 및 선택적 보조 인터페이스로 유지한다." | history 항목과 설계 14절에 적었다 |
| A6 | Owner 결정 (원문, D-1·D-3·D-8) | "Buzz는 기존 선택적 알림 경로로 유지한다." | master-plan `현재 결정 필요`(P2-5 알림 경로), `Current reason`, history 항목, 설계 12·14절에 적었다. Buzz 알림 코드는 바꾸지 않았다 |
| A7 | Owner 결정 (원문, D-1·D-3·D-8) | "task-0038의 미완료 단계 ② Discord intake 연결, ④ Reviewer·QA agent 등록, ⑤ 3개월 병행은 기존 계획에서 종결한다." | master-plan `현재 다음 작업`의 보류 문장을 지우고 `현재 결정 필요`·`Current workstream`·`Current milestone`·`Approval note`에 종결(task-0246)로 적었다. history 항목에도 적었다 |
| A8 | Owner 결정 (원문, D-1·D-3·D-8) | "과거 task-0038의 판단과 기록은 삭제하지 않는다." | task-0038 기록과 보고서, master-plan §4의 2026-08-27 문단, history의 과거 항목을 바꾸지 않았다 |
| A9 | Owner 결정 (원문, D-1·D-3·D-8) | "새 Owner 결정으로 기존 방향을 대체했다는 이력을 남긴다." | `Current reason`에 대체 이력 문장을 더했고 history 항목에 "이 결정이 그 방향을 대체했다"고 적었다 |
| A10 | Owner 결정 (원문, D-1·D-3·D-8) | "감사 기록에는 기존처럼 역할(`owner`, `orchestrator`)만 기록한다." | 설계 6.2와 master-plan `현재 결정 필요`, history 항목에 적었다. 감사 코드는 바꾸지 않았다 |
| A11 | Owner 결정 (원문, D-1·D-3·D-8) | "Discord user ID나 기기 ID 등 주체 식별자는 감사 체인에 추가하지 않는다." | 같은 곳에 적었다. 설계 6.2에 기기 정보도 감사 payload에 넣지 않는다는 제약을 적었다 |
| A12 | Owner 결정 (원문, D-1·D-3·D-8) | "master-plan의 동일한 대기 결정인 "승인 감사 기록에 승인자 ID 추가 여부"도 이 결정으로 닫는다." | master-plan `현재 결정 필요`에서 이 대기 항목을 D-3으로 종결하고 바꾸지 않는 불변식·스키마·테스트를 적었다. 설계 6.2에도 닫혔다고 적었다 |
| A13 | Owner 결정 (원문, D-1·D-3·D-8) | "기기 식별이 필요한 경우 감사 체인 밖의 데몬 기기 페어링 기록에서 처리하는 방향으로 한다." | master-plan `현재 결정 필요`와 설계 6.2에 적었다 |
| A14 | Owner 결정 (원문, D-1·D-3·D-8) | "S1 통신 방식" | D-8 제목이다. 아래 A15~A18이 내용이다 |
| A15 | Owner 결정 (원문, D-1·D-3·D-8) | "S1 Worker 진행 이벤트 전달은 표준 라이브러리 기반 SSE(Server-Sent Events)를 사용한다." | 설계 4.1·4.2·4.3을 SSE로 고쳤다 |
| A16 | Owner 결정 (원문, D-1·D-3·D-8) | "설계 문서의 S1 WebSocket 추천은 수정 대상이다." | 설계 1절 표, 4.1, 11절 S1 행의 WebSocket을 SSE로 고쳤다 |
| A17 | Owner 결정 (원문, D-1·D-3·D-8) | "WebSocket은 S1에서 구현하지 않는다." | 설계 4.5와 11절 S1 "하지 않는 것" 칸에 적었다 |
| A18 | Owner 결정 (원문, D-1·D-3·D-8) | "추후 양방향 통신이 실제로 필요해지는 단계에서 별도로 검토한다." | 설계 4.1과 4.5에 적었다 |
| A19 | Owner 결정 (원문, D-1·D-3·D-8) | "이번에 확정하지 않는 항목" | 블록 2절 제목이다. 조건 없음 |
| A20 | Owner 결정 (원문, D-1·D-3·D-8) | "다음은 Claude의 추천을 잠정 참고안으로만 보존하고, 해당 단계의 별도 task에서 Owner 승인을 받는다." | 설계 12절 상태 칸에 "잠정 참고안, 결정 시점"으로 표시하고 master-plan `현재 결정 필요`에 각 단계 task에서 정한다고 적었다 |
| A21 | Owner 결정 (원문, D-1·D-3·D-8) | "D-2: Console 승인 화면 및 승인 이전 여부 — S3" | 설계 12절 D-2 상태: 잠정 참고안, S3 |
| A22 | Owner 결정 (원문, D-1·D-3·D-8) | "D-4: 원격 접속 및 Tailscale — S4" | 설계 12절 D-4 상태: 잠정 참고안, S4 |
| A23 | Owner 결정 (원문, D-1·D-3·D-8) | "D-5: Worker 실행 주체 이전 — S3" | 설계 12절 D-5 상태: 잠정 참고안, S3 |
| A24 | Owner 결정 (원문, D-1·D-3·D-8) | "D-6: Discord 봇 프로세스 분리 — S3" | 설계 12절 D-6 상태: 잠정 참고안, S3 |
| A25 | Owner 결정 (원문, D-1·D-3·D-8) | "D-7: 대화 기록 보존 및 삭제 정책 — S2" | 설계 12절 D-7 상태: 잠정 참고안, S2 |
| A26 | Owner 결정 (원문, D-1·D-3·D-8) | "D-9: `/goal <id> status`의 데몬 read scope — S2" | 설계 12절 D-9 상태: 잠정 참고안, S2. 11절 S2 선행 조건에 D-9를 더했다 |
| A27 | Owner 결정 (원문, D-1·D-3·D-8) | "이 항목들을 이번 결정으로 확정된 것처럼 기록하지 않는다." | 어느 문서에도 이 여섯 항목을 결정됨으로 적지 않았다 |
| A28 | Owner 결정 (원문, task 등록 승인) | "[Manager 질문]" | 질문 표시 줄이다. 조건 없음. 범위 승인 블록의 같은 라벨에도 해당한다 |
| A29 | Owner 결정 (원문, task 등록 승인) | "등록안대로 task-0246을 TODO로 등록할지(등록 승인), 고칠 곳이 있는지(수정 후 등록) 알려 주세요." | A32 답의 질문이다 |
| A30 | Owner 결정 (원문, task 등록 승인) | "위 Buzz 관련 3건의 답도 함께 주시면 등록안에 반영하겠습니다." | A35~A39 답의 질문이다 |
| A31 | Owner 결정 (원문, task 등록 승인) | "[Owner 답]" | 답 표시 줄이다. 조건 없음. 범위 승인 블록의 같은 라벨에도 해당한다 |
| A32 | Owner 결정 (원문, task 등록 승인) | "task-0246 등록을 승인합니다." | TODO 등록이 승인됐다(커밋 `afa55cc`) |
| A33 | Owner 결정 (원문, task 등록 승인) | "D-1·D-3·D-8은 앞서 결정한 내용 그대로 반영합니다." | D-1·D-3·D-8을 위 원문 그대로 반영했다 |
| A34 | Owner 결정 (원문, task 등록 승인) | "추가 Buzz 관련 3건은 다음과 같이 결정합니다." | A35~A39가 그 결정이다 |
| A35 | Owner 결정 (원문, task 등록 승인) | "master-plan의 Codex/agy bridge 확장 여부: Buzz Phase 2 종결에 따라 현재 계획에서 함께 종결합니다." | master-plan `현재 결정 필요`에서 Buzz Phase 2 종결을 사유로 종결하고 history 항목에 적었다 |
| A36 | Owner 결정 (원문, task 등록 승인) | "bridge/relay supervisor 도입 여부: Buzz Phase 2 종결에 따라 현재 계획에서 함께 종결합니다." | 같은 방식으로 종결했다 |
| A37 | Owner 결정 (원문, task 등록 승인) | "Manager reporting next package ID: `core-daemon-s1-sse-v0.1`로 변경합니다." | master-plan §2 값을 바꿨다. 정규화 ID 형식이며 Console 읽기로 확인한다 |
| A38 | Owner 결정 (원문, task 등록 승인) | "Current workstream 및 Owner decision selected workstream은 현재 값을 유지합니다." | `Current workstream`의 작업 축 값과 `Owner decision selected workstream`을 바꾸지 않았다 |
| A39 | Owner 결정 (원문, task 등록 승인) | "실제 Core 데몬 작업 축 변경은 S1 착수 시 별도 task에서 처리합니다." | 이번에 작업 축을 바꾸지 않았다. `Recommended next step`에 작업 축 변경은 별도 Owner 승인으로 정한다고 적었다 |
| A40 | Owner 결정 (원문, task 등록 승인) | "추가 조건:" | 추가 조건 표시 줄이다. 아래 A41~A44가 내용이다 |
| A41 | Owner 결정 (원문, task 등록 승인) | "Buzz 관련 과거 결정과 기록은 삭제하지 않습니다." | Buzz 관련 과거 서술과 기록을 지우지 않았다(diff에 삭제된 과거 결정 문단 없음) |
| A42 | Owner 결정 (원문, task 등록 승인) | "종결된 대기 항목은 종결 사유와 task-0246을 연결해 기록합니다." | 닫은 대기 항목 4건마다 master-plan `현재 결정 필요`에 사유와 task-0246을 적고 history 항목에도 적었다 |
| A43 | Owner 결정 (원문, task 등록 승인) | "Core 데몬 방향을 채택했다고 해서 기존 잠금 기능이 자동으로 해제되지는 않습니다." | master-plan 잠긴 고위험 기능 절, `현재 다음 작업`, `Approval note`, 설계 11절과 14절에 적었다. 잠금 목록은 바꾸지 않았다 |
| A44 | Owner 결정 (원문, task 등록 승인) | "미확정 D-2, D-4~D-7, D-9는 잠정 참고안으로 유지합니다." | A20~A27과 같다 |
| A45 | Owner 결정 (원문, task 등록 승인) | "이 결정에 따라 task-0246 등록안을 필요한 부분만 수정하고, 등록 승인 절차를 진행하세요." | 등록안은 Owner 답 1~4에 따른 master-plan 항목만 바꿔 등록했다 |
| A46 | Owner 결정 (원문, task 등록 승인) | "등록 후에는 아직 구현하지 말고, 등록 결과와 등록된 task의 범위를 보고해 주세요." | 등록 뒤 구현 없이 등록 결과와 범위를 보고했다 |
| A47 | Owner 결정 (원문, task 등록 승인) | "문서 수정은 별도의 범위 승인 후 진행합니다." | 범위 승인(A50) 뒤에 문서를 고쳤다 |
| A48 | Owner 결정 (원문, task 등록 승인) | "기존 제한 사항과 수동 SOP를 모두 준수하고, push는 하지 마세요." | 수동 SOP를 따르고 push하지 않았다 |
| A49 | Owner 결정 (원문, 범위 승인) | "문서 수정 범위를 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요." | A50 답의 질문이다 |
| A50 | Owner 결정 (원문, 범위 승인) | "범위 승인합니다." | 문서 수정이 승인됐다 |
| A51 | Owner 결정 (원문, 범위 승인) | "등록된 owned/deny 범위와 완료 조건을 그대로 따르세요." | 바뀐 파일은 owned 네 개뿐이다. 완료 조건은 아래 Implementer 검증과 QA로 확인한다 |
| A52 | Owner 결정 (원문, 범위 승인) | "D-1·D-3·D-8 및 Buzz 관련 대기 항목 2건의 종결 사유를 기록하고, 다음 패키지 ID를 `core-daemon-s1-sse-v0.1`로 변경하세요." | A35·A36의 2건과 D-1·D-3·D-8 종결 사유를 적었고 패키지 ID를 바꿨다(A37). "2건"은 bridge 확장과 supervisor 도입으로 읽었다(구현 절 Manager 해석 2) |
| A53 | Owner 결정 (원문, 범위 승인) | "작업 축 `jarvis-console`과 잠긴 기능은 유지하세요." | 작업 축 값과 잠긴 기능 목록을 바꾸지 않았다 |
| A54 | Owner 결정 (원문, 범위 승인) | "Core 데몬 방향 채택이 잠금 해제를 의미하지 않는다는 점도 명시하세요." | A43과 같다 |
| A55 | Owner 결정 (원문, 범위 승인) | "수동 SOP에 따라 진행하고, Reviewer와 QA까지 수행하세요." | 사전 점검, self-review, candidate, Reviewer, QA 순서로 진행한다 |
| A56 | Owner 결정 (원문, 범위 승인) | "승인된 문서 범위를 벗어나는 수정은 하지 마세요." | 코드, 감사 스키마와 테스트, 다른 task 기록, `reports/`를 바꾸지 않았다 |
| A57 | Owner 결정 (원문, 범위 승인) | "이번 승인에는 코드 구현, 봇 수정·재시작, 외부 연결, push는 포함되지 않습니다." | 코드 구현, 봇 수정·재시작, 외부 연결, push를 하지 않았다 |
| A58 | Owner 결정 (원문, 범위 승인) | "최종 결과를 보고하고 대기하세요." | QA 뒤 결과를 보고하고 기다린다 |
| A59 | Owner 결정 (원문, 최종 승인) | "task-0246을 최종 승인할지(승인), 보류할지(보류) 알려 주세요." | A60 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A60 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. Complete와 main ff-only 반영까지이며, push와 봇 재시작은 포함하지 않는다 |

## Reviewer 2차 (candidate `ac28198238043373d6dde7a977e0b5f72a1788a1`, repair 1)

- 판정: PASS, findings 없음.
- Reviewer가 스스로 밝힌 이탈 2건: 허용 형식 밖의 읽기 전용 `git grep`을 썼다(정규식 `|`로 패턴을 합침, `-m` 옵션). 둘 다 읽기만 했고 판정 근거에는 영향이 없다.

## QA 결과 (candidate `ac28198238043373d6dde7a977e0b5f72a1788a1`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD는 candidate였고, 실행 전 작업 트리는 깨끗했다(ignored 포함). baseline 대비 변경 파일은 4개로 owned 범위 안이었고, `jarvis.bat`은 트리에 없었다.
- 모두 통과했다.
  - `git diff --check`, 사전 점검 `--require-quotes` PASS, `check_summary_quotes` ALL_QUOTED, SOP validator PASS, `check_no_secrets.py` PASS
  - Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0
- Console `read_master_plan_snapshot()`은 next package를 `core-daemon-s1-sse-v0.1`로 읽었다. 500자에 가장 가까운 필드는 `Current milestone` 483자와 `Recent completed` 497자다. `Recent completed`는 이번 task에서 바꾸지 않았다.
- master-plan 크기는 candidate blob 기준 54,371바이트다(한도 128,000). "Implementer 검증"의 54,210바이트와 485자는 Self-review 수정 전에 잰 값이다.
- 문서만 바뀐 task라 가장 가벼운 충분한 방법에서 Worker smoke와 Research Council smoke는 뺐다.
- 실행 뒤 QA worktree에 새 파일이 없었고(ignored 포함), worktree를 지웠다.
- 실제 `claude` 호출, 봇 실행·재시작, 외부 연결, push, main 반영은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(결과물 자체가 문서다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0246을 최종 승인할지(승인), 보류할지(보류) 알려 주세요.

[Owner 답]
승인
```

## Complete

Owner 최종 승인에 따라 Record Completion Evidence로 completion_evidence를 남겼다(Preview 확인 뒤 Confirm). 이어서 Console Complete Preview(DOING → DONE)를 확인하고 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않았고, worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. push와 봇 재시작은 하지 않는다.
