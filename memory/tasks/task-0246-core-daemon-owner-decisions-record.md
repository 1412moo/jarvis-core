# task-0246-core-daemon-owner-decisions-record

- id: `task-0246-core-daemon-owner-decisions-record`
- title: `Core 데몬 방향 Owner 결정(D-1·D-3·D-8)과 Buzz Phase 2 대기 항목 종결을 master-plan과 설계 문서에 반영 (문서만)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-25 11:53 UTC`
- updated_at: `2026-11-25 11:53 UTC`
- summary: `task-0245 설계의 Owner 결정 D-1(Core 데몬 방향 채택, task-0038 §6 ②④⑤ 종결), D-3(감사 기록은 역할만), D-8(S1은 표준 라이브러리 SSE)과 Buzz Phase 2 대기 항목 종결, Manager reporting next package ID 변경을 master-plan과 설계 문서에 반영한다. 코드·감사 스키마·테스트는 바꾸지 않는다. 지금은 TODO 등록만 했고 문서 수정은 별도의 범위 승인 뒤에 시작한다.`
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

## 다음 단계 (등록 시점)

Owner가 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 문서를 수정한다. 그 전에는 Start, 문서·코드 변경을 하지 않는다.
