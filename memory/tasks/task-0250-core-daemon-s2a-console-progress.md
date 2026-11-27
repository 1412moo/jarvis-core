# task-0250-core-daemon-s2a-console-progress

- id: `task-0250-core-daemon-s2a-console-progress`
- title: `Core 데몬 S2a: Console Progress 탭과 S1 SSE 읽기 전용 중계(core-daemon-s2a-console-progress-v0.1)`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-27 11:18 UTC`
- updated_at: `2026-11-27 14:37 UTC`
- summary: `패키지 core-daemon-s2a-console-progress-v0.1. 기존 Console(127.0.0.1:8790)에 Progress 탭을 더하고, Console 서버의 GET /api/events/stream이 S1 스트림을 루프백으로 1:1 중계해 task별 진행을 읽기 전용으로 보여 준다. LLM 호출, 승인, 실행 시작, 안전 핵심 파일 변경, 새 포트, 봇 재시작은 없다. Owner 범위 승인 뒤 구현했고 Reviewer와 QA를 거친다. Console 재실행과 실사용 확인은 Owner가 직접 한다.`
- completion_evidence: `condition (ga): candidate 3f74e495576a5c83ad6f30deffd69f00e0e81c0b (repair 1). Reviewer 2nd minor finding accepted by the Owner under SOP 8. QA PASS in a fresh detached worktree (preflight, quotes, SOP validator, no-secrets, Console self-test and smoke, relay test x3, intake and core-daemon smoke, byte match against the real S1 module). Owner final approval, main 7bd2c30. Condition (na): after a Console restart the Owner saw task-0251 /work events on the Progress tab (last event 6)`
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

## Owner 결정 (원문, 범위 승인)

```text
[Manager 질문]
이 범위대로 task-0250 구현을 시작할까요, 아니면 나중에 할까요?

[Owner 답]
지금 구현을 시작하는 것을 추천합니다.
이유는 세 가지입니다.
1. task-0250이 TODO로 정상 등록됐고 로컬 커밋까지 완료됐습니다.
2. C-1~C-4의 설계 결정과 전송 원본 보존 테스트 기준이 정해졌습니다.
3. 지금 단계는 설계를 더 논의하기보다 실제 구현으로 검증할 시점입니다.
다만 다음 원칙으로 진행하는 게 좋겠습니다.
* task-0250에 기록된 범위만 구현합니다.
* C-1~C-4 결정을 임의로 변경하지 않습니다.
* 특히 SSE 이벤트 원본 바이트 보존 테스트를 중요하게 확인합니다.
* 구현 후 테스트 및 Reviewer 검증을 진행합니다.
* 테스트 통과 후 checkpoint commit까지 진행합니다.
* push는 하지 않습니다.
* 완료 판정은 Console Preview 확인 후 직접 진행합니다.
제 판단은 지금 시작입니다. 추가 설계 논의 때문에 미룰 필요는 없어 보입니다.
```

## 기준선

- baseline: `b36d1d9` (task-0250 TODO 등록, main)
- worktree: 저장소 밖 `jarvis-core-worktrees/task-0250-core-daemon-s2a-console-progress`
- branch: `work/task-0250-core-daemon-s2a-console-progress`
- 시작 전 확인: `NEEDS_APPROVAL`, `DOING` 상태 task 없음

## Start

worktree에서 Console 모듈의 `preview_task_transition`(action `start`, TODO → DOING, 실행 없음)을 확인한 뒤 `confirm_task_transition`에 `START TASK`로 Confirm했다. 서버는 띄우지 않았다.

## 구현

- `apps/jarvis-console/run_web_app.py`
  - 상수: 중계 경로 `/api/events/stream`, 업스트림 `127.0.0.1:8792` `/v1/events/stream`, 동시 중계 2개(C-1), `Retry-After` 5초, 줄 상한 4,096바이트(C-2), 묶음 상한 16줄, 업스트림 연결 제한 2초·읽기 제한 30초, 허용 종류 3개, keep-alive 줄 `: keep-alive`.
  - `relay_block_allowed(block)`: 묶음이 keep-alive 하나이거나, `id:`·`event:`·`data:` 줄만 있고 `event:`가 정확히 하나이며 그 값이 허용 종류일 때만 참이다.
  - `EventRelay`: 동시 중계 수를 잠금으로 센다. `open_upstream`은 `Accept`와 정수 `Last-Event-ID`만 보내고 `Origin`은 보내지 않는다(`Host`는 `http.client`가 `127.0.0.1:<포트>`로 넣는다). 응답이 `200`이고 `text/event-stream`일 때만 쓴다. `pump`는 줄을 읽은 그대로 묶음으로 모아 허용된 묶음만 그대로 쓴다. JSON을 해석하지 않고 아무것도 저장하지 않는다.
  - `JarvisConsoleHandler._relay_event_stream`: 기존 로컬 클라이언트 검사 뒤에 돈다. 상한을 넘으면 `503`과 `Retry-After`. 아니면 `200` `text/event-stream`을 보내고, 업스트림에 못 붙으면 꺼짐 상태 이벤트, 붙으면 켜짐 상태 이벤트 뒤 중계, 업스트림이 끝나면 이유를 담은 꺼짐 상태 이벤트를 보낸다. 브라우저가 떠나 쓰기가 실패하면 그 중계만 끝난다. 끝나면 업스트림을 닫고 중계 수를 돌려준다.
  - `do_POST`: 중계 경로는 `405`와 `Allow: GET`. `_send_json`에 생략 가능한 `extra_headers` 인자를 더했다(기존 호출은 그대로).
- `apps/jarvis-console/web/index.html`: 사이드바에 `Progress` 탭 버튼과 `tab-progress` 패널(연결 상태 줄, Reconnect 버튼, 목록)을 더했다. Chat / Command 탭은 그대로다.
- `apps/jarvis-console/web/app.js`: Progress 탭을 처음 열 때 `EventSource("/api/events/stream")`를 연다. task별 최근 접수·단계·결과와 연결 상태를 `textContent`와 `createElement`로만 그린다. 최근 20개 task만 페이지 메모리에 둔다.
- `apps/jarvis-console/web/styles.css`: Progress 탭 스타일만 더했다.
- `apps/jarvis-console/run_smoke_tests.py`: `_test_event_relay` 하나를 `main()` 맨 앞에 더했다. 임시 포트의 가짜 S1 서버로 완료 조건의 테스트 항목을 확인한다.
- `apps/jarvis-console/README.md`: `Progress (read-only, task-0250)` 절.
- `docs/master-plan-history.md`: 2026-11-27 한 줄("완료 조건 (가)" 표시).

### Manager 해석 (Owner 결정에 없는 세부)

1. C-3의 "스트림 꺼짐" 표시는 Console이 직접 쓰는 `relay.status` 이벤트로 한다. S1 이벤트가 아니므로 C-2의 허용 종류와 별개이고, `id`가 없어 브라우저의 `Last-Event-ID`는 마지막 S1 이벤트로 남는다. 값은 고정 목록(`online`/`offline`, 이유 `unavailable`·`ended`·`timeout`·`line_too_long`·`block_too_long`)뿐이다. 꺼짐 이벤트에는 `retry: 5000`을 붙여 브라우저 기본 재연결 간격을 정한다.
2. S1이 꺼져 있을 때도 중계는 `200`과 꺼짐 이벤트를 보낸다. `EventSource`는 `200`이 아닌 응답에는 다시 연결하지 않으므로, C-3의 "브라우저 기본 재연결"을 지키려는 것이다. 반대로 C-1 상한을 넘는 `503`에는 브라우저가 다시 연결하지 않고, 화면은 Reconnect 버튼을 안내한다. Console 서버는 어떤 경우에도 스스로 재시도하지 않는다.
3. C-2 "그 밖의 `:` 주석 줄은 버린다": 주석만 있는 묶음은 버리고, 이벤트 묶음 안에 주석 줄이나 `id`·`event`·`data` 밖의 필드가 섞이면 묶음 전체를 버린다. 묶음 일부만 빼면 원본이 바뀌기 때문이다.
4. 묶음 하나가 16줄을 넘으면 중계를 닫는다(`block_too_long`). 줄 상한만으로는 빈 줄 없는 긴 묶음이 메모리를 키울 수 있어서다. S1 묶음은 3줄이다.
5. 업스트림이 줄 중간에 끝나면 그 조각은 버리고 `ended`로 닫는다.
6. `GET`·`POST` 밖의 메서드(`PUT` 등)는 표준 라이브러리 기본 동작인 `501`로 거부된다. `POST`는 `405`다.
7. 범위 승인의 "테스트 통과 후 checkpoint commit"은 테스트를 통과한 candidate commit으로 해석한다. main 반영과 DONE checkpoint는 Owner 최종 승인 뒤에만 하고, Complete와 실사용 확인("완료 판정은 Console Preview 확인 후 직접 진행")은 Owner가 직접 한다.
8. C-2 세부 규칙 5의 "10진 정수"는 1~18자리로 한정한다(`EVENT_RELAY_LAST_EVENT_ID_PATTERN`). 19자리 이상은 64비트 정수 범위를 넘을 수 있어 넘기지 않는다. S1의 `seq`는 1부터 하나씩 늘어나므로 실제로 닿지 않는 상한이다(self-review 지적 1).
9. 4,096바이트를 넘는 이벤트는 `id`가 전달되지 않으므로, 브라우저가 5초 뒤 같은 `Last-Event-ID`로 다시 붙으면 S1이 그 이벤트를 다시 보내고 중계가 다시 닫힌다. 그 이벤트가 S1 버퍼(1,000개)에서 밀려날 때까지 되풀이되고, 그동안 뒤의 이벤트도 보이지 않는다. S1의 `data` 줄은 허용 목록 필드만 담아(`orchestrator/core-daemon/event_stream.py`의 `accepted_payload`·`progress_payload`·`finished_payload`) 수백 바이트라 실제로는 생기기 어렵다. 동작을 바꾸면 C-2 변경이라 바꾸지 않았다(self-review 지적 4).

## Self-review

Owner가 `/jarvis-self-review task-0250-core-daemon-s2a-console-progress b36d1d98939e533814c0dd0bd8072672285a7959`를 실행했다. read-only self-reviewer가 minor 4건을 냈다. Reviewer 판정이 아니다. 4건 모두 고쳤다.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | minor. `Last-Event-ID`를 18자리까지만 넘겨 C-2 세부 규칙 5보다 좁은데 기록에 없다 | 고침. Manager 해석 8에 상한과 이유를 적고 A28이 가리킨다. README에 "1 to 18 digits"를 적었다. 코드는 그대로다 |
| 2 | minor. 공용 `_send_json`의 인자가 늘었는데 요약은 파일 경로 기준으로만 범위를 충족했다고 적었다 | 고침. A16·A27에 `extra_headers` 인자 하나만 더했고 기존 호출의 응답은 같으며, 중계의 `503` `Retry-After`·`405` `Allow`를 보내려고 더했다고 적었다 |
| 3 | minor. smoke가 임시 포트만 보고 실제 기본값 `127.0.0.1:8792`는 확인하지 않는다 | 고침. `_test_event_relay`에 `EVENT_RELAY_UPSTREAM_HOST`·`EVENT_RELAY_UPSTREAM_PORT`, `EventRelay()`와 `EVENT_RELAY`의 기본 포트를 확인하는 줄을 더했다 |
| 4 | minor. 4,096바이트를 넘는 이벤트는 다시 붙어도 같은 이벤트에서 다시 닫히는데 README와 기록은 회복된다고 읽힌다 | 고침. Manager 해석 9와 README에 되풀이 동작과 실제로 생기기 어려운 근거를 적었다. 동작은 C-2 변경이라 바꾸지 않았다 |

## Implementer 검증 (작업 트리, candidate 전)

- `_test_event_relay` 단독 rc=0(8.2초). Self-review 반영 뒤와 repair 1 뒤 Console smoke 전체에서 다시 통과.
- Console `--self-test` rc=0, Console smoke 전체 rc=0(38초).
- Console 서버와 봇은 띄우지 않았고 실제 8792에는 붙지 않았다.

## Reviewer 1차 (candidate `59232a3a5628df823c0878353acc5b3fa7179db0`)

- 결과: FINDINGS, minor 1건. retry는 쓰지 않았다(`retry_count=0`).

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | `app.js`가 `(repairs ${entry.progress.repairs})`를 필드 확인 없이 그린다. S1의 `progress_payload`(`orchestrator/core-daemon/event_stream.py`)는 `repairs`가 0 이상의 정수가 아니면 payload에서 뺀다. 그때 화면에 `repairs undefined`가 나온다 | 고침(repair 1). `repairs`가 숫자일 때만 `(repairs N)`을 붙인다. `review_pass`를 다루는 방식과 같다. `_test_event_relay`에 그 확인과 옛 표현이 없는지 보는 줄을 더했다 |

- Reviewer가 스스로 밝힌 이탈 3건: 허용 형식 밖의 `git rev-parse`(전역 옵션 `-C`, 리다이렉션, 명령 연결)와 정규식 `\|`로 패턴을 합친 `git grep` 2건. 모두 읽기만 했다.
- Reviewer `unverified`: 테스트와 점검 스크립트 실행(Reviewer는 실행할 수 없다. QA가 다시 돌린다), 실제 S1·브라우저에서의 동작과 완료 조건 (나), push하지 않았다는 주장(원격 비교 형식이 없다).
- repair 1로 candidate가 바뀌므로 이 Reviewer 결과는 무효다. 새 candidate에 Reviewer → QA를 다시 돌린다. `repair_count=1`, `repair_budget` 소진.

## Reviewer 2차 (candidate `3f74e495576a5c83ad6f30deffd69f00e0e81c0b`, repair 1)

- 판정: FINDINGS, minor 1건. `repair_budget`이 소진돼 Manager → Owner로 escalation했다.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | A11과 등록 C-3 행은 "재연결은 `EventSource` 기본 동작만 쓴다"고 적었지만, candidate에는 수동 Reconnect 버튼(`index.html`의 `progressReconnectButton`, `app.js`의 `startProgressStream()` 재호출)도 있다. 이 경로는 Manager 해석 2와 구현 절에만 적혀 있다. 브라우저 쪽 스트림이 닫혀도 Console의 중계 자리는 다음 서버 쓰기가 실패할 때(keep-alive 15초 간격, 읽기 제한 30초) 풀리므로, Reconnect를 빠르게 여러 번 누르면 C-1의 두 자리가 그 페이지의 옛 중계로 잠시 차서 `503`이 날 수 있다 | Owner가 SOP §8에 따라 수용했다(아래 원문). 소스와 candidate는 바꾸지 않았다 |

- 수용에 따른 기록: Reconnect 버튼은 C-1 상한으로 거절된(`503`) 뒤 브라우저가 다시 붙지 않을 때를 위한 수동 경로이고, 자동 재시도가 아니다(Manager 해석 2). 닫힌 브라우저 연결의 중계 자리는 다음 keep-alive 쓰기가 실패할 때까지, 최대 15초쯤 남을 수 있다. 그동안 새 중계는 `503`을 받을 수 있고, 그 시간이 지나면 저절로 풀린다.
- Reviewer가 스스로 밝힌 이탈 1건: `cd`와 `&&`로 이은 `git rev-parse`. 읽기만 했고 같은 명령을 단독으로 다시 돌렸다.
- Reviewer `unverified`: 테스트와 점검 스크립트 실행, 실제 S1·브라우저에서의 동작과 완료 조건 (나), push하지 않았다는 주장, 기존 `_send_json` 호출의 실행 시 응답 바이트(diff로만 확인). QA가 테스트를 다시 돌렸다.

## Owner 결정 (원문, Reviewer 2차 minor 수용)

```text
[Manager 질문]
이 minor 지적을 수용하고 `3f74e49`로 QA를 진행할까요, 아니면 budget을 늘려 고칠까요?

[Owner 답]
Owner 결정: Reviewer 2차 minor FINDINGS 1건을 수용합니다.
- candidate 3f74e49를 유지합니다.
- repair budget은 증액하지 않습니다.
- 추가 수정 및 Reviewer 3차는 진행하지 않습니다.
- SOP §8의 minor 수용 규칙에 따라 QA를 진행합니다.
- QA 통과 후에도 Owner 승인 전까지 main 반영과 push는 하지 않습니다.
- DONE checkpoint 때 수용 원문과 Reviewer 지적 내용, 최대 15초간 중계 자리가 유지될 수 있다는 점을 task 기록에 남깁니다.
위 결정에 따라 QA만 진행하세요.
```

## QA 결과 (candidate `3f74e495576a5c83ad6f30deffd69f00e0e81c0b`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD는 candidate였고 실행 전 작업 트리는 깨끗했다(ignored 포함). baseline 대비 변경 파일은 8개로 owned 범위 안이었고, `jarvis.bat`은 트리에 없었다.
- 모두 통과했다.
  - 사전 점검 `--require-quotes` PASS, `check_summary_quotes` ALL_QUOTED, SOP validator PASS, `check_no_secrets.py` PASS
  - Console `--self-test` 통과, `_test_event_relay` 3회 연속 통과, Console smoke 전체 통과
  - discord-intake smoke rc=0, core-daemon smoke 통과(S1 코드는 바뀌지 않았다)
  - `node --check apps/jarvis-console/web/app.js` 통과
  - deny 경로(봇, `orchestrator/`, SOP, `docs/master-plan.md`, 감사 스키마, `jarvis.bat`, `.env`) 변경 없음
- 실제 S1 코드로 한 추가 확인: S1 모듈(`orchestrator/core-daemon/event_stream.py`)의 리스너를 임시 포트에 띄워 이벤트 4개를 발행했다. S1에 직접 붙은 연결과 Console 중계로 받은 바이트(786바이트)가 같았다. `repairs`가 빠진 `job.progress`도 그대로 전달됐다. 중계에 `Last-Event-ID: 2`로 다시 붙자 3·4번 이벤트만 다시 받았다.
- 실행 뒤 8790~8799에서 LISTEN은 원래 돌던 봇의 8792(PID 33184)뿐이었다. 임시 포트 리스너는 닫혔다. QA worktree는 지웠다.
- 실제 8792 사용, Console·봇 실행과 재시작, 외부 연결, push, main 반영은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(README와 history 줄은 candidate에 들어 있다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
candidate `3f74e49`를 최종 승인해 main에 반영할까요, 아니면 보류할까요?

[Owner 답]
최종 승인
```

## 최종 승인 뒤

- 이 기록과 함께 checkpoint commit을 만들고, task 브랜치를 main에 ff-only로 반영한다. push는 하지 않는다.
- status는 `DOING`으로 둔다. 범위 승인의 "완료 판정은 Console Preview 확인 후 직접 진행합니다."에 따라 Record Completion Evidence와 Complete(Preview + Confirm)는 Owner가 Console에서 직접 한다.
- 완료 조건 (나)(Owner가 Console을 다시 띄운 뒤 실제 `/work` 하나의 진행이 Progress 탭에 보이는지 확인)는 아직 하지 않았다. 그 전에는 화면이 동작한다고 기록하지 않는다.

## 완료 조건 (나): Console 재실행 뒤 실사용 확인 (2026-11-27)

- Owner가 직접 Console을 다시 띄우고 Progress 탭에서 실제 `/work`(task-0251) 하나의 진행을 확인했다. 봇은 재시작하지 않았다. 아래는 Owner가 보고한 화면 내용이다(Manager는 화면을 직접 보지 않았다).

| 항목 | 화면 표시 |
| --- | --- |
| 시작 | Accepted: `studyroom_content` |
| 단계 | Stage: Worker (repairs 0) |
| 결과 | Result: not ok, scope, no_changes |
| 마지막 이벤트 | #6 |

- 저장소 쪽 대조: task-0251 기록의 `execution_result`가 `success:false`, `error_reason:"scope:no_changes"`이고 `execution_request.target`이 `studyroom_content`다. 화면의 시작·결과 표시와 맞는다. 마지막 이벤트 #6은 S1 `seq`가 task-0248 (나)의 1~3 뒤로 이어진 값(4~6)과 맞는다.
- task-0251 자체의 실패(`scope:no_changes`)는 Worker 작업 결과이며 task-0250의 판정 대상이 아니다. 화면은 실패 결과도 그대로 보여 줬다.
- 이 확인으로 완료 조건 (나)를 충족했다. 이어서 Record Completion Evidence와 Complete를 Preview로 보이고, Confirm은 Owner 지시를 기다린다.

## Owner 결정 (원문, 완료 조건 (나) 확인)

```text
Owner가 Console을 재시작한 후 Progress 탭에서 task-0251의 실제 이벤트를 확인했습니다.
확인 내용:

* Accepted: studyroom_content
* Stage: Worker (repairs 0)
* Result: not ok, scope, no_changes
* Last event: #6

task-0250의 condition (나) 실사용 확인이 완료됐습니다.
이 확인 사실을 task 기록에 반영하고, Record Evidence와 Complete를 Preview로 보여주세요. 아직 Confirm하지 말고 변경 예정 내용을 먼저 보고해 주세요.
```

## DONE checkpoint (2026-11-27)

- Owner 지시에 따라 Owner가 띄운 Console(`127.0.0.1:8790`)의 HTTP API로 Record Completion Evidence Preview를 다시 받았다. 제안 값(486자)과 `existing_evidence: null`을 확인한 뒤 `RECORD EVIDENCE`로 Confirm했다(`updated_at` 14:36 UTC, status `DOING` 유지).
- 이어서 Complete Preview(DOING → DONE)를 다시 받아 `completion_evidence`에 방금 기록한 값이 들어 있는 것을 확인하고 `COMPLETE TASK`로 Confirm했다(`updated_at` 14:37 UTC, status `DONE`).
- 이 기록 한 파일을 DONE checkpoint로 main에 로컬 커밋한다. push는 하지 않는다. `jarvis.bat`과 task-0251 파일은 건드리지 않았다.

## Owner 결정 (원문, DONE checkpoint)

```text
Owner 최종 승인입니다.

1. Record Evidence Preview를 Console에서 다시 실행하고 내용을 확인한 뒤 `RECORD EVIDENCE`로 Confirm하세요.
2. Record Evidence 반영 후 Complete Preview를 다시 실행하세요. completion_evidence에 방금 기록한 값이 포함됐는지 확인한 뒤 `COMPLETE TASK`로 Confirm하세요.
3. task-0250 기록 파일만 DONE checkpoint로 main에 로컬 커밋하세요.
4. 커밋 전 task 상태와 사전 검사를 다시 확인하세요.

push는 하지 마세요.
jarvis.bat과 task-0251 파일은 건드리지 마세요.
완료 후 커밋 ID와 최종 task 상태를 보고하세요.
```

## 사전 점검 (staged, candidate 전, Self-review 반영 뒤와 repair 1 뒤에 다시 실행)

| 검사 | 결과 |
| --- | --- |
| `scripts/check_task_record.py --require-quotes` | PASS (staged 파일 8개) |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_summary_quotes.py` | ALL_QUOTED |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | PASS |
| Console `--self-test`, Console smoke | rc=0, rc=0 (34초) |
| discord-intake smoke | rc=0 |
| deny 경로 | 봇, `orchestrator/`, SOP, `docs/master-plan.md`, `jarvis.bat`, `.env` 변경 없음 |

## Manager 요약

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 등록 승인) | "[Manager 질문]" | 블록 구분 라벨이다. 조건이 아니며, 다른 원문 블록의 같은 라벨에도 해당한다 |
| A2 | Owner 결정 (원문, 등록 승인) | "C-1~C-4를 추천대로 확정하고 task-0250을 TODO로 등록할까요, 아니면 초안을 먼저 고칠까요?" | A4~A19 답의 질문 |
| A3 | Owner 결정 (원문, 등록 승인) | "[Owner 답]" | 블록 구분 라벨이다. 조건이 아니며, 다른 원문 블록의 같은 라벨에도 해당한다 |
| A4 | Owner 결정 (원문, 등록 승인) | "전체 방향과 범위에 동의합니다." | 등록안의 방향과 범위 그대로 구현했다. 바뀐 파일은 등록 때의 owned 경로 안이다 |
| A5 | Owner 결정 (원문, 등록 승인) | "task-0250 등록을 진행해도 좋겠습니다." | `b36d1d9`로 TODO 등록했다 |
| A6 | Owner 결정 (원문, 등록 승인) | "C-1: 동시 연결 2개 제한 동의합니다." | `EVENT_RELAY_CONNECTION_LIMIT = 2`. 3번째는 `503`과 `Retry-After: 5`, 기존 둘은 유지(smoke 확인) |
| A7 | Owner 결정 (원문, 등록 승인) | "C-2: 허용 이벤트 3종과 줄 길이 제한은 동의합니다." | `EVENT_RELAY_KINDS` 3종만 전달하고 다른 종류 묶음은 버린다(smoke 확인) |
| A8 | Owner 결정 (원문, 등록 승인) | "단, 줄 길이의 구체적인 최대값을 정해야 합니다." | 4,096바이트(줄바꿈 제외)로 정해 등록 때 C-2 세부 규칙 1에 적었다. 정확히 4,096바이트는 그대로, 4,097바이트는 자르지 않고 중계를 닫는다(smoke 확인) |
| A9 | Owner 결정 (원문, 등록 승인) | "또한 S1의 `: keep-alive` 주석 줄을 중계에서 버릴지 그대로 전달할지 명시해야 합니다." | C-2 세부 규칙 2에 "그대로 전달"로 적었다 |
| A10 | Owner 결정 (원문, 등록 승인) | "저는 그대로 전달하는 쪽을 권장합니다." | keep-alive 묶음은 받은 바이트 그대로 전달하고, 다른 주석 줄은 버린다(smoke 확인, Manager 해석 3) |
| A11 | Owner 결정 (원문, 등록 승인) | "C-3: 스트림이 꺼졌을 때 화면 표시와 EventSource 기본 재연결 동작을 사용하는 것에 동의합니다." | 꺼짐은 `relay.status` 이벤트로 화면에 표시하고, 재연결은 `EventSource` 기본 동작(`retry: 5000`)만 쓴다. Console 서버는 재시도하지 않는다(Manager 해석 1·2) |
| A12 | Owner 결정 (원문, 등록 승인) | "C-4: 기존 Chat / Command 탭을 건드리지 않는 것에 동의합니다." | `index.html`의 `tab-chat` 섹션과 관련 `app.js` 코드는 바꾸지 않았다 |
| A13 | Owner 결정 (원문, 등록 승인) | "한 가지 더, 중계 과정에서 원본 이벤트의 `id`, `event`, `data`가 변형되거나 누락되지 않는지 테스트해야 합니다." | `_test_event_relay`가 허용된 세 이벤트와 keep-alive의 바이트 열이 같은 순서로 그대로 도착하는지 전체 응답 본문을 바이트 단위로 비교한다 |
| A14 | Owner 결정 (원문, 등록 승인) | "C-1~C-4 확정" | 등록 기록의 C-1~C-4 표에 확정했다 |
| A15 | Owner 결정 (원문, 등록 승인) | "C-2의 최대 줄 길이와 keep-alive 전달 규칙 명시" | 등록 기록의 "C-2 세부 규칙" 1·2 |
| A16 | Owner 결정 (원문, 등록 승인) | "기존 승인된 파일 범위 유지" | 등록 때의 owned 경로를 바꾸지 않았다. `run_web_app.py`에서 중계 밖의 코드는 공용 `_send_json`에 생략 가능한 `extra_headers` 인자를 더한 것 하나뿐이다. 중계의 `503` `Retry-After`와 `405` `Allow` 헤더를 보내려고 더했고, 인자를 넘기지 않는 기존 호출의 응답 바이트는 같다(Console smoke 전체 통과) |
| A17 | Owner 결정 (원문, 등록 승인) | "task-0250 TODO 등록 및 로컬 기록 커밋" | `b36d1d9` (main, 로컬) |
| A18 | Owner 결정 (원문, 등록 승인) | "push 금지" | push하지 않았다 |
| A19 | Owner 결정 (원문, 등록 승인) | "실제 구현은 등록과 별도 승인 후 진행" | A21 범위 승인 뒤에 구현했다 |
| A20 | Owner 결정 (원문, 범위 승인) | "이 범위대로 task-0250 구현을 시작할까요, 아니면 나중에 할까요?" | A21~A35 답의 질문 |
| A21 | Owner 결정 (원문, 범위 승인) | "지금 구현을 시작하는 것을 추천합니다." | 범위 승인으로 보고 baseline `b36d1d9`에서 시작했다 |
| A22 | Owner 결정 (원문, 범위 승인) | "이유는 세 가지입니다." | A23~A25의 머리말이다. 조건이 아니다 |
| A23 | Owner 결정 (원문, 범위 승인) | "task-0250이 TODO로 정상 등록됐고 로컬 커밋까지 완료됐습니다." | 사실 확인이다. 조건이 아니다 |
| A24 | Owner 결정 (원문, 범위 승인) | "C-1~C-4의 설계 결정과 전송 원본 보존 테스트 기준이 정해졌습니다." | 사실 확인이다. 그 기준을 그대로 구현했다 |
| A25 | Owner 결정 (원문, 범위 승인) | "지금 단계는 설계를 더 논의하기보다 실제 구현으로 검증할 시점입니다." | 이유 설명이다. 조건이 아니다 |
| A26 | Owner 결정 (원문, 범위 승인) | "다만 다음 원칙으로 진행하는 게 좋겠습니다." | A27~A33의 머리말이다 |
| A27 | Owner 결정 (원문, 범위 승인) | "task-0250에 기록된 범위만 구현합니다." | 바뀐 파일 8개가 모두 owned 경로다. 중계 밖의 변경은 A16의 `_send_json` 인자 하나다. deny 경로(봇, `orchestrator/`, SOP, master-plan, `jarvis.bat`, `.env`)는 바뀌지 않았다 |
| A28 | Owner 결정 (원문, 범위 승인) | "C-1~C-4 결정을 임의로 변경하지 않습니다." | C-1~C-4와 C-2 세부 규칙 값을 그대로 상수로 옮겼다. 결정에 없는 세부는 Manager 해석 1~9에 따로 적었다. C-2 세부 규칙 5를 좁힌 `Last-Event-ID` 18자리 상한은 해석 8이다 |
| A29 | Owner 결정 (원문, 범위 승인) | "특히 SSE 이벤트 원본 바이트 보존 테스트를 중요하게 확인합니다." | A13과 같다. 전체 본문 바이트 일치를 검사한다 |
| A30 | Owner 결정 (원문, 범위 승인) | "구현 후 테스트 및 Reviewer 검증을 진행합니다." | 사전 점검, self-review, Reviewer, QA 순서로 진행한다 |
| A31 | Owner 결정 (원문, 범위 승인) | "테스트 통과 후 checkpoint commit까지 진행합니다." | Manager 해석 7: 테스트를 통과한 candidate commit까지 한다. main 반영과 DONE checkpoint는 Owner 최종 승인 뒤 |
| A32 | Owner 결정 (원문, 범위 승인) | "push는 하지 않습니다." | push하지 않는다 |
| A33 | Owner 결정 (원문, 범위 승인) | "완료 판정은 Console Preview 확인 후 직접 진행합니다." | Complete와 완료 조건 (나)는 Owner가 Console을 직접 띄워 확인한 뒤에 한다. Manager는 대신 판정하지 않는다 |
| A34 | Owner 결정 (원문, 범위 승인) | "제 판단은 지금 시작입니다." | A21과 같다 |
| A35 | Owner 결정 (원문, 범위 승인) | "추가 설계 논의 때문에 미룰 필요는 없어 보입니다." | 설계 논의 없이 구현했다 |
| A36 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "이 minor 지적을 수용하고 `3f74e49`로 QA를 진행할까요, 아니면 budget을 늘려 고칠까요?" | A37~A44 답의 질문 |
| A37 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "Owner 결정: Reviewer 2차 minor FINDINGS 1건을 수용합니다." | SOP §8 수용. 지적 1건 모두 minor였고, 수용은 candidate `3f74e49`에만 효력이 있다 |
| A38 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "candidate 3f74e49를 유지합니다." | candidate를 바꾸지 않고 그대로 QA했다 |
| A39 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "repair budget은 증액하지 않습니다." | `repair_budget=1`, `repair_count=1` 그대로다 |
| A40 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "추가 수정 및 Reviewer 3차는 진행하지 않습니다." | 소스 수정과 Reviewer 3차를 하지 않았다 |
| A41 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "SOP §8의 minor 수용 규칙에 따라 QA를 진행합니다." | 새 detached worktree에서 QA 전체를 돌려 PASS였다. 수용이 QA를 대신하지 않았다 |
| A42 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "QA 통과 후에도 Owner 승인 전까지 main 반영과 push는 하지 않습니다." | QA 뒤 Owner 최종 승인(A46)을 받기 전까지 main은 `b36d1d9`였다. push는 하지 않았다 |
| A43 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "DONE checkpoint 때 수용 원문과 Reviewer 지적 내용, 최대 15초간 중계 자리가 유지될 수 있다는 점을 task 기록에 남깁니다." | 이 checkpoint commit의 "Reviewer 2차" 절(지적 내용, 수용에 따른 기록의 최대 15초)과 이 원문 블록. status는 Owner Complete 전이라 `DOING`이다 |
| A44 | Owner 결정 (원문, Reviewer 2차 minor 수용) | "위 결정에 따라 QA만 진행하세요." | QA만 했다 |
| A45 | Owner 결정 (원문, 최종 승인) | "candidate `3f74e49`를 최종 승인해 main에 반영할까요, 아니면 보류할까요?" | A46 답의 질문 |
| A46 | Owner 결정 (원문, 최종 승인) | "최종 승인" | checkpoint commit 뒤 main에 ff-only로 반영한다. Complete와 완료 조건 (나)는 A33에 따라 Owner가 한다 |
| A47 | Owner 결정 (원문, 완료 조건 (나) 확인) | "Owner가 Console을 재시작한 후 Progress 탭에서 task-0251의 실제 이벤트를 확인했습니다." | "완료 조건 (나)" 절에 Owner 확인으로 적었다 |
| A48 | Owner 결정 (원문, 완료 조건 (나) 확인) | "확인 내용:" | A49~A52의 머리말이다. 조건이 아니다 |
| A49 | Owner 결정 (원문, 완료 조건 (나) 확인) | "Accepted: studyroom_content" | 화면 표 "시작". task-0251 `execution_request.target`과 맞는다 |
| A50 | Owner 결정 (원문, 완료 조건 (나) 확인) | "Stage: Worker (repairs 0)" | 화면 표 "단계". repairs는 S1이 보낸 값으로 표시됐다(repair 1 동작) |
| A51 | Owner 결정 (원문, 완료 조건 (나) 확인) | "Result: not ok, scope, no_changes" | 화면 표 "결과". task-0251 `execution_result`와 맞는다 |
| A52 | Owner 결정 (원문, 완료 조건 (나) 확인) | "Last event: #6" | 화면 표 "마지막 이벤트". S1 `seq` 4~6과 맞는다 |
| A53 | Owner 결정 (원문, 완료 조건 (나) 확인) | "task-0250의 condition (나) 실사용 확인이 완료됐습니다." | 완료 조건 (나) 충족으로 기록했다 |
| A54 | Owner 결정 (원문, 완료 조건 (나) 확인) | "이 확인 사실을 task 기록에 반영하고, Record Evidence와 Complete를 Preview로 보여주세요." | 이 기록에 반영했고 두 Preview를 실행해 보고한다 |
| A55 | Owner 결정 (원문, 완료 조건 (나) 확인) | "아직 Confirm하지 말고 변경 예정 내용을 먼저 보고해 주세요." | Confirm하지 않았다. 커밋도 Confirm 뒤 DONE checkpoint로 미룬다 |
| A56 | Owner 결정 (원문, DONE checkpoint) | "Owner 최종 승인입니다." | Confirm 두 개와 DONE checkpoint 커밋의 승인으로 읽었다 |
| A57 | Owner 결정 (원문, DONE checkpoint) | "Record Evidence Preview를 Console에서 다시 실행하고 내용을 확인한 뒤 `RECORD EVIDENCE`로 Confirm하세요." | 실행 중인 Console API로 Preview를 다시 받아 확인하고 Confirm했다 |
| A58 | Owner 결정 (원문, DONE checkpoint) | "Record Evidence 반영 후 Complete Preview를 다시 실행하세요." | 기록이 반영된 뒤 Complete Preview를 다시 받았다 |
| A59 | Owner 결정 (원문, DONE checkpoint) | "completion_evidence에 방금 기록한 값이 포함됐는지 확인한 뒤 `COMPLETE TASK`로 Confirm하세요." | Preview의 `completion_evidence`가 기록 값과 같음을 확인하고 Confirm했다. status `DONE` |
| A60 | Owner 결정 (원문, DONE checkpoint) | "task-0250 기록 파일만 DONE checkpoint로 main에 로컬 커밋하세요." | 이 파일 하나만 staged해 main에 커밋한다 |
| A61 | Owner 결정 (원문, DONE checkpoint) | "커밋 전 task 상태와 사전 검사를 다시 확인하세요." | 커밋 전에 `NEEDS_APPROVAL`·`DOING` task 유무와 사전 검사를 다시 실행했다 |
| A62 | Owner 결정 (원문, DONE checkpoint) | "push는 하지 마세요." | push하지 않는다 |
| A63 | Owner 결정 (원문, DONE checkpoint) | "jarvis.bat과 task-0251 파일은 건드리지 마세요." | 두 파일 모두 미추적 상태 그대로 두었다 |
| A64 | Owner 결정 (원문, DONE checkpoint) | "완료 후 커밋 ID와 최종 task 상태를 보고하세요." | 커밋 뒤 보고한다 |
