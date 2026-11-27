# task-0250-core-daemon-s2a-console-progress

- id: `task-0250-core-daemon-s2a-console-progress`
- title: `Core 데몬 S2a: Console Progress 탭과 S1 SSE 읽기 전용 중계(core-daemon-s2a-console-progress-v0.1)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-27 11:18 UTC`
- updated_at: `2026-11-27 11:18 UTC`
- summary: `패키지 core-daemon-s2a-console-progress-v0.1. 기존 Console(127.0.0.1:8790)에 Progress 탭을 더하고, Console 서버의 GET /api/events/stream이 S1 스트림을 루프백으로 1:1 중계해 task별 진행을 읽기 전용으로 보여 준다. LLM 호출, 승인, 실행 시작, 안전 핵심 파일 변경, 새 포트, 봇 재시작은 없다. 지금은 TODO 등록만 했고 구현은 별도의 범위 승인 뒤에 시작한다.`
- source_command: `Owner 지시: task-0250 등록 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `9501ea5` (task-0248 완료 조건 (나) 기록, main. origin/main보다 18커밋 앞섬, push 안 함) |
| 선행 작업 | task-0248 DONE(S1 SSE, 완료 조건 (가)·(나) 확인). 같은 세션의 읽기 전용 S2 목표·범위 조사와 S2a 등록안 작성. 저장소 변경 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL`, `DOING` 상태 task 없음 |
| 포트 | 등록 시점 `netstat`에서 8790~8799 중 LISTEN은 8792(봇 PID 33184, S1)뿐. Console 8790은 꺼져 있음. 저장소 코드·문서에 `/api/events` 사용처 없음 |
| 승인 범위 | TODO 등록과 로컬 commit만. 코드·문서 수정, Start, Console·봇 실행과 재시작, push는 승인되지 않았다 |

## 조사 근거 (등록 시점, main `9501ea5`)

- `docs/jarvis-core-daemon-v0.1-design.md` 11절 S2 행: Web UI의 채팅·진행 화면, 팀장 대화 SQLite 저장, `read`·`operate` 명령. 하지 않는 것은 승인과 실행 시작. 6.3절: S1·S2의 Web UI는 승인 없이 읽기와 task 생성·전이(지금 Console 범위)만 한다.
- `orchestrator/worker/claude_lead.py:1-16`: 지금 팀장은 `/work`·`/goal`에서 한 번 불리는 읽기 전용 계획기이고, 여러 차례 주고받는 대화 기능은 없다. Web UI에서 팀장(LLM)을 부르는 일은 master-plan의 잠긴 고위험 기능(외부 API/LLM)에 닿는다. 그래서 채팅은 S2b로 미룬다.
- `orchestrator/core-daemon/event_stream.py:327-331`: S1은 `Host`가 자기 포트일 때만 받고, `Origin`이 있으면 자기 origin만 받는다. CORS 헤더가 없다. 따라서 8790의 Console 페이지가 브라우저에서 8792에 직접 붙으면 403이다. Console 서버가 `Origin` 없이 루프백으로 붙으면 S1을 바꾸지 않고 받을 수 있다.
- `event_stream.py:141-142`, `:351`: S1이 보내는 줄은 `id: <seq>`, `event: <kind>`, `data: <ASCII JSON 한 줄>`, 빈 줄, keep-alive `: keep-alive`와 빈 줄뿐이다. keep-alive 간격 15초, 동시 연결 상한 4개.
- `apps/jarvis-console/run_web_app.py:4431-4466`, `:4688-4689`, `:4697`: Console은 `ThreadingHTTPServer`이고, 모든 요청에서 클라이언트가 `127.0.0.1`인지 먼저 본다. 정적 경로는 `STATIC_ROUTES`(`:584`)의 네 개뿐이다.
- `apps/jarvis-console/web/index.html:26-34`: 탭은 사이드바 버튼(`data-tab`)과 `tab-panel` 섹션으로 되어 있다. `Chat / Command` 탭(`:38-50`)은 결정론적 스킬 추천만 한다.
- `orchestrator/worker/claude_worker.py` `SAFETY_KERNEL_PATHS`: `apps/jarvis-console/`은 안전 핵심 경로가 아니다.

## Owner 결정 (원문, 등록 승인)

```text
[Manager 질문]
C-1~C-4를 추천대로 확정하고 task-0250을 TODO로 등록할까요, 아니면 초안을 먼저 고칠까요?

[Owner 답]
전체 방향과 범위에 동의합니다. task-0250 등록을 진행해도 좋겠습니다.
1. C-1: 동시 연결 2개 제한 동의합니다.
2. C-2: 허용 이벤트 3종과 줄 길이 제한은 동의합니다. 단, 줄 길이의 구체적인 최대값을 정해야 합니다. 또한 S1의 `: keep-alive` 주석 줄을 중계에서 버릴지 그대로 전달할지 명시해야 합니다. 저는 그대로 전달하는 쪽을 권장합니다.
3. C-3: 스트림이 꺼졌을 때 화면 표시와 EventSource 기본 재연결 동작을 사용하는 것에 동의합니다.
4. C-4: 기존 Chat / Command 탭을 건드리지 않는 것에 동의합니다.
한 가지 더, 중계 과정에서 원본 이벤트의 `id`, `event`, `data`가 변형되거나 누락되지 않는지 테스트해야 합니다.
* C-1~C-4 확정
* C-2의 최대 줄 길이와 keep-alive 전달 규칙 명시
* 기존 승인된 파일 범위 유지
* task-0250 TODO 등록 및 로컬 기록 커밋
* push 금지
* 실제 구현은 등록과 별도 승인 후 진행
```

## Owner 결정 (등록안 C-1~C-4, 위 원문에 따름)

| # | 항목 | 결정 |
| --- | --- | --- |
| C-1 | 동시 중계 연결 | Console의 중계 연결은 동시에 2개까지다. 넘는 새 연결은 `503`과 `Retry-After`로 거절하고 기존 연결은 끊지 않는다. S1 상한 4개의 절반을 넘지 않게 하려는 것이다 |
| C-2 | 전달 규칙 | 아래 "C-2 세부 규칙"을 따른다 |
| C-3 | S1이 꺼져 있을 때 | 8792에 연결하지 못하거나 연결이 끊기면 화면에 "스트림 꺼짐"을 표시한다. 재연결은 브라우저 `EventSource`의 기본 동작만 쓰고, Console 서버는 따로 재시도를 반복하지 않는다 |
| C-4 | 기존 Chat / Command 탭 | 이번 task에서 손대지 않는다. S2b에서 다룬다 |

### C-2 세부 규칙 (Owner가 보완을 요청한 값, Manager 제안)

1. 줄 하나의 최대 길이는 **4,096바이트**(줄바꿈 제외)다. S1의 가장 긴 줄은 `data:` 줄이고 지금 허용 목록 필드로는 수백 바이트다. 상한을 넘는 줄을 받으면 그 줄을 자르지 않고 해당 중계 연결을 닫는다. 자르면 원본이 바뀌기 때문이다.
2. **keep-alive는 그대로 전달한다.** S1의 `: keep-alive` 줄과 뒤따르는 빈 줄을 받은 그대로 브라우저에 보낸다. 그 밖의 `:` 주석 줄은 버린다.
3. 이벤트는 빈 줄까지를 한 묶음으로 받아, `event:` 값이 `job.accepted`·`job.progress`·`job.finished` 중 하나일 때만 묶음 전체를 받은 그대로 보낸다. 다른 종류이거나 `event:`가 없는 묶음은 통째로 버린다. 묶음 안의 `id:`·`event:`·`data:` 줄은 바꾸거나 빼거나 순서를 바꾸지 않는다.
4. Console 서버는 `data`의 JSON을 해석하거나 저장하지 않는다. 해석과 표시는 브라우저가 한다.
5. 브라우저가 보낸 `Last-Event-ID`는 10진 정수일 때만 S1로 넘기고, 아니면 넘기지 않는다.
6. 업스트림 연결 제한 시간은 2초, 읽기 제한 시간은 30초다(S1 keep-alive 15초의 두 배). 읽기 제한을 넘기면 중계 연결을 닫는다.

## 범위안 (등록 시점, 구현 전 범위 승인 필요)

방식: 수동 SOP(사전 점검 → self-review → Reviewer → QA). 안전 핵심 경로를 건드리지 않는다.

1. `apps/jarvis-console/run_web_app.py`: `GET /api/events/stream` 중계 엔드포인트. 기존 로컬 클라이언트 검사를 그대로 거치고, `GET` 말고는 받지 않는다. C-1·C-2·C-3을 따른다.
2. `apps/jarvis-console/web/index.html`, `app.js`, `styles.css`: 사이드바에 `Progress` 탭을 하나 더하고, `EventSource`로 task별 최근 상태(접수, 현재 stage, repairs, 결과의 ok·stage·reason)와 스트림 연결 상태를 보여 준다. 화면에 넣는 문자열은 `textContent`로만 넣고 `innerHTML`은 쓰지 않는다.
3. `apps/jarvis-console/run_smoke_tests.py`: 아래 테스트 항목.
4. `apps/jarvis-console/README.md`: Progress 탭 사용법 한 단락.
5. `docs/master-plan-history.md`: 끝에 한 줄을 붙인다.

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `apps/jarvis-console/run_web_app.py`(중계 엔드포인트만), `apps/jarvis-console/web/index.html`, `apps/jarvis-console/web/app.js`, `apps/jarvis-console/web/styles.css`(Progress 탭만), `apps/jarvis-console/run_smoke_tests.py`, `apps/jarvis-console/README.md`, `docs/master-plan-history.md`, 이 task 기록 |
| deny | `jarvis.bat`, `.env`, `adapters/discord/bot_minimal.py`, `orchestrator/core-daemon/`(S1의 `Origin`·CORS 규칙 포함), `orchestrator/worker/`, `orchestrator/audit-chain/`(감사 스키마), P2-4 불변식, 그 밖의 안전 핵심 경로, `docs/master-plan.md`, SOP, 다른 task 기록, 기존 Console 탭(Chat / Command 포함)과 기존 API·Preview·Confirm 동작, 회귀 테스트 약화, 외부 패키지 설치, 외부 네트워크 연결, 새 포트, Console·봇 실행과 재시작, push |
| 범위 밖 | 팀장 채팅, LLM 호출, SQLite 대화 저장(S2b), `read`·`operate` 명령, 승인, 실행 시작, task 전이 추가, D-7·D-9·LLM 잠금 예외 결정, 이벤트 저장, 기기 인증, 원격 접속 |

## 완료 조건 (등록 시점)

- (가) candidate가 수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과하고 main에 ff-only로 반영된다.
- (나) Owner가 직접 Console을 다시 띄운 뒤 실제 `/work` 하나의 진행이 Progress 탭에 보이는지 확인한다. 봇은 재시작하지 않는다. (나)가 끝나기 전에는 화면이 동작한다고 기록하지 않는다.
- 테스트(가짜 S1 서버를 임시 포트에 띄워 확인):
  - 원본 보존: 허용된 세 종류 이벤트의 `id`·`event`·`data` 줄이 바이트 단위로 같은 순서로 전달된다(변형·누락 없음)
  - keep-alive가 그대로 전달되고, 다른 주석 줄과 허용 밖 종류의 묶음은 통째로 버려진다
  - 4,096바이트를 넘는 줄이 오면 자르지 않고 연결을 닫는다
  - 동시 중계 3번째 연결은 `503`과 `Retry-After`, 기존 두 연결은 유지
  - S1이 꺼져 있거나 도중에 끊기면 오류 대신 꺼짐 상태가 전달된다
  - 정수가 아닌 `Last-Event-ID`는 넘기지 않고, 정수는 넘긴다
  - 업스트림 요청에 `Origin`이 없고 `Host`가 `127.0.0.1:8792`다
  - `GET`이 아닌 요청과 루프백 밖 클라이언트는 거부된다
  - Progress 탭 화면 코드에 `innerHTML`을 쓰지 않는다
  - 기존 Console `--self-test`·smoke 전체, SOP validator, `check_no_secrets`
- 감사 스키마와 P2-4 불변식, S1 코드, `jarvis.bat`, `.env`는 바뀌지 않는다.

## 예상 위험 (등록 시점)

- 중계 연결은 오래 열려 있어 Console 스레드를 붙잡는다. C-1 상한 2개와 읽기 제한 시간으로 묶는다.
- 업스트림이 느리거나 이상한 줄을 보내도 Console의 다른 화면과 API가 영향을 받지 않아야 한다.
- Console이 연결 2개를 쓰는 동안 S1에 남는 연결은 2개다. 다른 클라이언트가 붙으면 S1의 `503`이 날 수 있다.

## 다음 단계 (등록 시점)

Owner가 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 구현한다. 그 전에는 Start, 코드·문서 변경을 하지 않는다.
