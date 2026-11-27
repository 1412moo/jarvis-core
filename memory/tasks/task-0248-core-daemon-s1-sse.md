# task-0248-core-daemon-s1-sse

- id: `task-0248-core-daemon-s1-sse`
- title: `Core 데몬 S1(core-daemon-s1-sse-v0.1): Discord 봇 안의 127.0.0.1:8792 표준 라이브러리 SSE 리스너로 Worker 진행 이벤트를 읽기 전용 송출`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-26 12:38 UTC`
- updated_at: `2026-11-27 07:57 UTC`
- summary: `패키지 core-daemon-s1-sse-v0.1. Discord 봇 프로세스 안에 127.0.0.1:8792에만 바인드하는 표준 라이브러리 SSE 리스너 하나를 두고, /work·/go Worker 작업의 job.accepted·job.progress·job.finished 이벤트를 크기 제한 메모리 버퍼로 읽기 전용 송출한다. 이벤트 실패는 로그만 남기고 Worker 실행을 바꾸지 않는다. Owner 범위 승인 뒤 구현했고 Reviewer와 QA를 거친다. 봇 재시작은 Owner가 따로 승인하고 직접 한다.`
- completion_evidence: `condition (ga) only: candidate 7d82aca22a4b90189a063e0e078b454c38176c59 (retry 1, repair 1): Reviewer PASS; QA PASS in a fresh detached worktree (preflight, quotes, SOP validator, no-secrets, core-daemon smoke x3, self-check suite 116, Worker smoke 958/0, Console, intake, Radar, Studyroom, Research Council); Owner final approval. Condition (na), live check after an Owner-approved bot restart, not done`
- source_command: `Owner 지시: task-0248 등록 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `d8746f6` (task-0247 DONE checkpoint, main. origin/main `50cb38f`보다 11커밋 앞섬, push 안 함) |
| 선행 작업 | task-0246 DONE(D-1·D-3·D-8), task-0247 DONE(데몬 폴더 안전 핵심 경로 추가, SOP §10.1 S1 이벤트 리스너 제한적 예외 행). 같은 세션의 읽기 전용 S1 구현 범위 조사와 등록안 작성. 저장소 변경 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL`, `DOING` 상태 task 없음 |
| 포트 | 등록 시점 `netstat`에서 8790~8799 LISTEN 없음, 저장소 코드·문서에 `8792` 사용처는 SOP §10.1 S1 행뿐 |
| 승인 범위 | TODO 등록과 로컬 checkpoint commit만. 코드·문서 수정, Start, 봇 재시작, push는 승인되지 않았다 |

## 조사 근거 (등록 시점, main `d8746f6`)

- `adapters/discord/bot_minimal.py:6574-6599`: `/work`·`/go`의 `work_started` 결과 뒤에 작업 스레드를 만들고, `asyncio.to_thread(_run_worker_job, ..., _make_progress(...))`로 Worker를 돌린 뒤 `_format_reply(job)`를 채널에 보낸다. 설계 4.3의 `job.accepted`·`job.progress`·`job.finished`가 이 세 지점에 대응한다.
- `bot_minimal.py:3734-3755`: `_make_progress`는 단계마다 진행 줄을 만들어 `send`에 넘기고, 실패는 예외 이름만 로그에 남긴 채 실행을 계속한다. Worker 스레드에서 불린다(`_line_sender`, `:3815`).
- `bot_minimal.py:6680`: 봇은 `asyncio.run(_start_discord_bot())` 하나로 돈다. `apps/jarvis-console/run_web_app.py:4697`의 Console은 `ThreadingHTTPServer`를 쓴다.
- `bot_minimal.py:39-78`: `orchestrator/` 아래 하이픈 폴더는 `sys.path`에 넣어 절대 import한다. `orchestrator/audit-chain/`에는 `run_smoke_tests.py`가 있다.
- `bot_minimal.py:6310-6330`: `--self-check-suite`가 진행 보고 단계와 전송 실패 격리를 검사한다.
- `docs/jarvis-core-daemon-v0.1-design.md` 4.3(이벤트 형식, `Last-Event-ID`, keep-alive, `Origin`, 자원 상한은 S1 task가 정함), 11절 S1 행, 11.1(완료 조건 둘로 나눔, 재시작 절차).
- `docs/jarvis-multi-agent-sop-v0.1.md` §10.1 S1 이벤트 리스너 행(task-0247): 형태, 금지, 버퍼 상한(1,000 / 100 / 4), 보장, 확장 조건. 동시 연결 상한 초과 처리는 S1 task가 정한다. 코드 칸은 "없음(S1 task에서 `orchestrator/core-daemon/`에 둠)"이다.
- `bot_minimal.py`와 `orchestrator/core-daemon/`은 안전 핵심 경로라 Worker 파이프라인으로는 바꿀 수 없다.

## Owner 결정 (원문, 등록 승인)

```text
[Manager 질문]
task-0248을 이 등록안대로 등록할지, 아니면 B-1~B-4 중 고칠 곳을 알려 주실지 정해 주세요.

[Owner 답]
추천대로 등록
```

## Owner 결정 (등록안 B-1~B-4, 위 원문의 "추천대로"에 따름)

| # | 항목 | 결정 |
| --- | --- | --- |
| B-1 | 동시 연결 상한(4개)을 넘는 새 연결 | `503`과 `Retry-After`로 거절한다. 기존 연결은 끊지 않는다 |
| B-2 | 이벤트 종류 | S1은 `job.accepted`·`job.progress`·`job.finished`만 보낸다. `task.changed`·`daemon.check`와 `GET /v1/events?after=`는 S1에서 만들지 않고, 다시 받기는 `Last-Event-ID`로만 한다 |
| B-3 | `job.finished` 필드 | `task_id`, `ok`, `result_type`, `stage`, `reason`만 허용 목록으로 둔다. 프롬프트, 모델 답변 원문, 파일 내용, 비밀값과 그 밖의 필드는 넣지 않는다. (2026-11-26 보완, 아래 "보안 보완" 절) `result_type`·`stage`·`reason`은 코드에 정의된 허용값만 보내고 그 밖의 값은 `unknown`으로 바꾼다. `ok`는 참/거짓만 보낸다 |
| B-4 | 켜고 끄기 | 늘 켠다. 새 환경 변수를 두지 않는다. 포트를 열지 못하면 로그만 남기고 봇은 계속 돈다 |

이 결정은 구현 범위를 승인하지 않는다. B-3 보완과 B-5·B-6은 아래 "Owner 결정 (보안 보완)" 절의 결정이다.

## Owner 결정 (원문, 보안 보완 승인)

Owner가 등록 기록 확인 결과와 보완안을 받고 보낸 메시지의 2·3절이다. 1절(작업 요약)은 이 기록에 옮기지 않았다. 2절의 정정은 이 세션에 앞선 enum 승인 조건이 없었다는 확인과 같다.

```text
[Manager 질문]
task-0248 기록에 이 보완안을 넣을지(보완 승인), 고칠 곳을 알려 주실지 정해 주세요.

[Owner 답]
내 생각 / assessment
보완안에 동의합니다. 특히 `job.progress`에서 `detail` 자체를 허용하지 않는 방향이 좋습니다. 민감한 정보가 섞일 가능성을 원천적으로 줄일 수 있습니다.
다만 두 가지를 추가로 명확히 하면 좋겠습니다.

1. `repairs`는 0 이상의 정수만 허용합니다.
2. `job.accepted`도 payload 허용 필드를 명시해야 합니다. 이벤트 이름만 정하고 데이터 구조를 열어 두면 같은 문제가 생길 수 있습니다.

그리고 한 가지 정정하겠습니다. 제가 앞서 enum 제한을 이미 승인된 조건처럼 설명한 것은 부정확했습니다. 이번에 새로 제안하는 보안 보완 조건으로 다루는 게 맞습니다.
다음작업 어떻게하면 좋을지
보완 승인 권장
다음 조건으로 task 기록 보완을 승인합니다.

* B-3: `result_type`, `stage`, `reason`은 코드에 정의된 허용값만 전송하고, 그 외 값은 `unknown` 처리
* B-5: 제안한 `job.progress` 4개 필드와 stage enum 적용
* `repairs`: 0 이상의 정수만 허용
* `job.accepted`: payload 허용 필드도 명시하고 원문·예외 메시지는 금지
* self-check: 허용 목록 밖 값의 변환, `detail` 미전송, 각 이벤트 payload 검증 추가

승인 범위는 task 기록 보완과 별도 로컬 커밋까지만입니다. Start, 코드 구현, 봇 재시작, push는 승인하지 않습니다.
보완 커밋 후 task 기록을 다시 확인하고, 그다음 구현 범위를 승인하면 됩니다.
```

## Owner 결정 (보안 보완, 위 원문에 따름)

세 이벤트 모두 `payload`에는 아래 허용 필드만 담는다. 그 밖의 필드는 버린다. 어느 이벤트에도 프롬프트, Owner 요청 원문, 모델 답변 원문, Reviewer 지적 발췌, 파일 내용·목록, 테스트 요약, 예외 메시지, 비밀값을 넣지 않는다. 허용값 목록은 구현에서 상수로 둔다. 목록 밖 값은 `unknown`으로 바꾸고, 형식이 맞지 않는 참/거짓·정수 값은 그 필드를 보내지 않는다.

| # | 이벤트 | 허용 필드 |
| --- | --- | --- |
| B-3 | `job.finished` | `task_id`, `ok`(참/거짓), `result_type`·`stage`·`reason`(코드에 정의된 허용값, 그 밖은 `unknown`) |
| B-5 | `job.progress` | `task_id`, `stage`(`worker`, `resume`, `reviewer`, `repair`, `repaired`, `review`, `qa`, `integrate` 중 하나, 그 밖은 `unknown`), `repairs`(0 이상의 정수만), `review_pass`(`review` 단계에서만, 참/거짓). `detail`은 받지 않고 보내지 않는다 |
| B-6 | `job.accepted` | `task_id`, `work_kind`(Worker 작업 종류 상수의 값, 그 밖은 `unknown`), `mode`(빈 값, `revise`, `recheck` 중 하나, 그 밖은 `unknown`), `retry`·`resume`·`accept`·`read_only`(참/거짓). `work_started` 결과의 `request`, `command`, `instruction`, 목표 정보(`goal_brief` 등), `audit_error`는 넣지 않는다 |

근거(등록 확인, main `38d1abb`): Discord 진행 줄(`bot_minimal.py:3703-3731`)은 `review` 단계에 Reviewer 지적 발췌를, `repaired` 단계에 바뀐 파일 목록과 테스트 요약(`claude_worker.py:2205`)을 담는다. `work_started` 결과(`bot_minimal.py:3114-3124, 3139-3152, 3218-3231`)는 Owner 요청 원문(`request`), 명령 문자열(`command`), 수정 지시(`instruction`)를 담는다.

이 결정은 구현 범위를 승인하지 않는다.

## 범위안 (등록 시점, 구현 전 범위 승인 필요)

방식: 수동 SOP(사전 점검 → self-review → Reviewer → QA). 대상 파일이 안전 핵심 경로라 Worker 파이프라인으로는 하지 않는다.

1. `orchestrator/core-daemon/event_stream.py`(새로 둠): 표준 라이브러리만 쓴다.
   - 크기 제한 메모리 버퍼: 전체 1,000개, 연결별 송신 대기 100개, 동시 연결 4개. 넣는 일은 기다리지 않는다. 전체가 가득 차면 가장 오래된 이벤트를 버리고, 연결별 대기가 넘친 연결은 끊는다. 버린 일은 로그만 남긴다. 디스크에 쓰지 않는다.
   - `seq`는 단조 증가. 이벤트는 `id: <seq>`, `event: <kind>`, `data: <JSON 한 줄>`과 빈 줄이다(`data`는 `{seq, at, kind, task_id, payload}`).
   - `127.0.0.1:8792`에만 바인드하는 HTTP 서버를 데몬 스레드로 돌린다. `GET /v1/events/stream` 하나만 받고, 다른 메서드·경로는 거부한다. `Origin`이 있으면 자기 origin만 받는다. `Last-Event-ID` 뒤의 버퍼 이벤트부터 보낸다. 일정 간격으로 `:` keep-alive 줄을 보낸다. 동시 연결 상한을 넘으면 `503`과 `Retry-After`로 거절한다.
2. `orchestrator/core-daemon/run_smoke_tests.py`(새로 둠): 아래 테스트 항목 중 리스너·버퍼 쪽.
3. `adapters/discord/bot_minimal.py`:
   - 봇 시작 때 리스너를 시작한다. 실패하면 로그만 남기고 계속한다.
   - `work_started` 뒤 `job.accepted`(B-6 허용 필드만), `_make_progress` 안에서 `job.progress`(B-5 허용 필드만, `detail` 없음, 같은 `try` 격리), 결과 응답 때 `job.finished`(B-3 허용 필드와 허용값만)를 발행한다. 발행 실패는 진행 줄 전송·결과 응답·Worker 실행을 바꾸지 않는다.
   - `--self-check-suite`에 이벤트 발행 검사를 더한다.
4. `docs/jarvis-multi-agent-sop-v0.1.md` §10.1 S1 행: 코드 칸을 실제 모듈로 바꾸고, "동시 연결 상한을 넘는 새 연결의 처리는 S1 task가 정한다"를 B-1 결정으로 바꾼다.
5. `docs/jarvis-core-daemon-v0.1-design.md` 4.3: S1에서 정한 값(B-1~B-4, 버퍼 상한)을 기록한다.
6. `docs/master-plan-history.md`: 끝에 한 줄을 붙인다.

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `orchestrator/core-daemon/event_stream.py`(새로 둠), `orchestrator/core-daemon/run_smoke_tests.py`(새로 둠), `adapters/discord/bot_minimal.py`(리스너 시작, 세 발행 지점, self-check만), `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1 S1 행만), `docs/jarvis-core-daemon-v0.1-design.md`(4.3만), `docs/master-plan-history.md`, 이 task 기록 |
| deny | `jarvis.bat`, `.env`, `orchestrator/audit-chain/`(감사 스키마), P2-4 불변식, `orchestrator/worker/`, 다른 Worker 경로, Console, `scripts/discord_bot_service.ps1`, `docs/master-plan.md`, SOP §9 본문, 다른 task 기록, 기존 안전 핵심 항목 삭제, 회귀 테스트 약화, 외부 패키지 설치, 외부 네트워크 연결, 봇 실행·재시작, push |
| 범위 밖 | 팀장(`lead_started`)·목표(`goal_started`) 작업 이벤트, `task.changed`·`daemon.check`, `GET /v1/events?after=`, 명령 수신·승인, 인증 토큰, 원격 접속, WebSocket, 클라이언트 UI |

## 완료 조건 (등록 시점)

- (가) candidate가 수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과하고 main에 ff-only로 반영된다.
- (나) Owner가 따로 승인하고 직접 봇을 재시작한 뒤 실사용으로 스트림을 확인한다. 재시작 전에 `DOING`·`NEEDS_APPROVAL` Worker 작업이 없는지 확인한다. (나)가 끝나기 전에는 스트림이 동작한다고 기록하지 않는다.
- 테스트:
  - smoke: SSE 응답 형식, `Last-Event-ID` 다시 받기, 전체 버퍼 초과 때 가장 오래된 것 버림과 `seq` 공백, 연결별 대기 초과 때 연결 끊기, 동시 연결 상한 초과 때 `503`, `GET`이 아닌 요청과 다른 경로 거부, 루프백 바인드
  - self-check: 이벤트 쪽이 막혀도 `_make_progress`가 바로 돌아옴, 이벤트 쪽 예외가 진행 줄과 결과 응답을 바꾸지 않음, 포트가 이미 쓰이고 있어도 봇 시작이 계속됨, 세 이벤트 각각의 payload가 허용 필드만 담음(B-3·B-5·B-6), 허용값 밖의 값이 `unknown`으로 바뀜, 음수·정수 아닌 `repairs`가 보내지지 않음, `detail`과 `request`·`command`·`instruction`이 이벤트에 실리지 않음
  - 기존 smoke 전체(Worker smoke 포함), SOP validator, Console `--self-test`·smoke, Discord `--self-check-suite`, `check_no_secrets`
- 감사 스키마와 P2-4 불변식, `jarvis.bat`, `.env`는 바뀌지 않는다.

## 예상 위험 (등록 시점)

- `bot_minimal.py`는 실행 중인 봇의 코드다. 바뀐 동작은 재시작 뒤에만 적용되고, 재시작은 운영 영향 작업이라 Owner가 따로 승인한다.
- Worker 스레드와 HTTP 스레드가 버퍼를 함께 쓴다. 락을 짧게 잡고 Worker 쪽은 기다리지 않게 해야 한다.
- SSE 연결은 오래 열려 있다. 스레드 수는 동시 연결 상한으로 묶인다.
- 리스너가 실패해도 봇 시작과 Discord 명령 처리가 바뀌지 않아야 한다.

## 다음 단계 (등록 시점)

Owner가 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 구현한다. 그 전에는 Start, 코드·문서 변경을 하지 않는다.

## Owner 결정 (원문, 범위 승인)

```text
[Manager 질문]
task-0248 구현 범위를 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요.

[Owner 답]
범위 승인
```

## 기준선

- baseline: `d7985df` (task-0248 보안 보완, main)
- worktree: 저장소 밖 `jarvis-core-worktrees/task-0248-core-daemon-s1-sse`
- branch: `work/task-0248-core-daemon-s1-sse`
- 시작 전 확인: `NEEDS_APPROVAL`, `DOING` 상태 task 없음

## Start

worktree에서 Console 모듈의 `preview_task_transition`(action `start`, TODO → DOING, 실행 없음)을 확인한 뒤 `confirm_task_transition`에 `START TASK`로 Confirm했다. 서버는 띄우지 않았다.

## 구현

- `orchestrator/core-daemon/event_stream.py` (새로 둠, 표준 라이브러리만)
  - 상수: `127.0.0.1`, `8792`, `/v1/events/stream`, 전체 1,000개, 연결별 100개, 동시 연결 4개, `Retry-After` 5초, keep-alive 15초.
  - `EventBuffer`: 메모리 버퍼(`deque(maxlen=1000)`)와 연결별 대기(`Subscriber`). `publish`는 예외를 내지 않고 False로 버림을 알린다. 전체가 가득 차면 가장 오래된 것을 버리고, 연결별 대기가 넘친 연결은 닫고 목록에서 뺀다. `subscribe`는 동시 연결 상한에서 None을 돌려준다.
  - 서버: `ThreadingHTTPServer` 하위 클래스, 데몬 스레드. `GET /v1/events/stream`만 받는다. `GET`이 아닌 메서드는 정의 여부와 관계없이 `parse_request`에서 모두 `405`, 다른 경로는 `404`, 다른 `Host`·`Origin`은 `403`, 상한 초과는 `503`과 `Retry-After`다. `Last-Event-ID` 뒤의 버퍼 이벤트를 먼저 보내고, 그 뒤 실시간 이벤트와 keep-alive 주석 줄을 보낸다.
  - payload 함수: `accepted_payload`(B-6), `progress_payload`(B-5, `detail` 대신 `review_pass` 참/거짓만 받는다), `finished_payload`(B-3). 허용값 목록은 상수다(`PROGRESS_STAGES`, `WORK_MODES`, `FINISHED_RESULT_TYPES`, `FINISHED_STAGES`, `FINISHED_REASONS`). `work_kind` 허용값은 봇이 Worker 작업 종류 상수에서 이름을 넘긴다.
  - 디스크에 쓰지 않는다. 로그는 예외 이름과 seq·개수만 담는다.
- `orchestrator/core-daemon/run_smoke_tests.py` (새로 둠): 임시 루프백 포트(8792 아님)에서 9개 항목을 검사한다.
- `adapters/discord/bot_minimal.py`
  - import: `orchestrator/core-daemon`을 `sys.path`에 넣고 `event_stream`을 불러온다. 불러오지 못하면 로그만 남기고 스트림 없이 돈다.
  - `_EVENTS`(프로세스의 버퍼 하나), `_publish_event`(payload 생성과 발행을 함께 감싸 예외를 내지 않음), `_start_event_listener`(시작 실패는 None과 로그).
  - `main()`: 감사 체인 점검 뒤, `asyncio.run` 전에 리스너를 시작한다. `--self-check`, `--self-check-suite`에서는 시작하지 않는다.
  - 발행 지점 세 곳: `work_started` 답장 뒤 `job.accepted`, `_make_progress` 안에서 진행 줄이 있을 때 보내기 전에 `job.progress`, `_run_worker_job` 결과 뒤 답장 전에 `job.finished`.
  - `--self-check-suite`에 4개 검사를 더했다: `event_progress_allowed_fields_only`, `event_accepted_and_finished_allowed_fields_only`, `event_failure_never_changes_progress`, `event_listener_busy_port_does_not_raise`.
  - `import socket`, `import time`을 더했다(self-check에서 씀).
- `docs/jarvis-multi-agent-sop-v0.1.md` §10.1 S1 행: 상한 초과 연결 처리를 B-1로 바꾸고, 이벤트 종류와 payload 원칙 문장을 더했다. 코드 칸을 실제 위치로 바꿨다. validator가 읽는 다른 행과 §9 본문은 바꾸지 않았다.
- `docs/jarvis-core-daemon-v0.1-design.md` 4.3: "S1에서 정한 값" 목록을 더했다.
- `docs/master-plan-history.md`: 끝에 한 줄을 붙였다.
- Manager 해석 1: `task_id`는 허용 필드이지만 값의 형식은 정하지 않았다. task id 형식(`task-0000-...`)이 아니면 `unknown`으로 보낸다. 승인 범위보다 좁히는 쪽이다.
- Manager 해석 2: `Origin` 검사에 더해 `Host` 머리글도 `127.0.0.1:<포트>`·`localhost:<포트>`만 받는다. DNS rebinding을 막는 좁히는 쪽이다.
- Manager 해석 3: `Last-Event-ID`가 없거나 숫자가 아니면 실시간 이벤트만 보낸다. 최신 seq보다 크면(봇 재시작으로 seq가 1부터 다시 시작) 버퍼 전체를 보낸다.
- Manager 해석 4: "기다리게 하지 않는다"는 버퍼 잠금과 연결별 잠금을 각각 최대 0.1초만 기다리는 것으로 구현했다(Self-review 3 반영). 버퍼 잠금을 못 얻으면 그 이벤트를 버리고, 연결별 잠금을 못 얻으면 그 연결을 끊는다. 잠금 안에서는 소켓 쓰기를 하지 않는다. `job.accepted`와 `job.finished`는 이벤트 루프에서, `job.progress`는 Worker 스레드에서 발행하며 모두 같은 상한을 따른다(Reviewer 지적 1 반영). 최악의 대기는 0.1초 × (동시 연결 4개 + 1)이다.
- Manager 해석 5: 전체 버퍼 초과 로그는 첫 버림과 그 뒤 100개마다 한 줄이다. 이벤트마다 남기면 봇 로그가 넘친다.
- Manager 해석 6: `job.progress`는 Discord 진행 줄이 만들어지는 단계에서만 보낸다. 줄이 없는 단계는 지금처럼 아무것도 보내지 않는다. `_run_worker_job`이 예외로 끝나면 지금처럼 결과 답장이 없고 `job.finished`도 없다.
- Manager 해석 7: 끊긴 클라이언트는 다음 쓰기(최대 keep-alive 15초 뒤)에 알아채고, 그때까지 연결 한 자리를 차지한다. 읽지 않는 클라이언트는 소켓 시간 제한 30초 뒤 끊긴다. 설계 4.3의 keep-alive 방식 그대로다.
- Manager 해석 8: `FINISHED_REASONS`는 baseline의 `claude_worker.py`·`goal_budget.py`에 있는 결과 코드를 모은 것이다(`reviewer_findings`, `reviewer_blocked` 포함). 나중에 새 코드가 생기면 목록을 고치기 전까지 `unknown`으로 나간다.
- `jarvis.bat`, `.env`, 감사 스키마, `orchestrator/worker/`, Console, `scripts/discord_bot_service.ps1`, `docs/master-plan.md`, SOP §9 본문은 바꾸지 않았다. 봇은 실행하거나 재시작하지 않았다.

## Self-review

Owner가 `/jarvis-self-review task-0248-core-daemon-s1-sse d7985dfed9d04d0b256834c745dd7ddc71f8b369`를 실행했다. read-only self-reviewer가 major 1건, minor 4건을 냈다. Reviewer 판정이 아니다. 5건 모두 고쳤다.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | major. SOP §10.1 S1 행이 허용 필드의 근거로 task 기록(History)을 가리킨다 | 고침. S1 행에 세 이벤트의 허용 필드를 직접 적고, 허용값은 코드 칸 모듈의 상수가 기준이라고 적었다. validator PASS |
| 2 | minor. 정의한 메서드만 `405`이고 TRACE·CONNECT·임의 메서드는 `501`인데 문서는 "그 밖의 메서드는 405"다 | 고침. `parse_request`에서 `GET`이 아닌 모든 메서드를 `405`로 답한다. smoke가 POST·PUT·DELETE·PATCH·OPTIONS·HEAD·TRACE·CONNECT·FOO를 본다. 설계 문서 문구도 맞췄다 |
| 3 | minor. "최대 0.1초" 서술과 달리 연결별 잠금은 시간 제한 없이 잡고, `job.accepted`는 이벤트 루프에서 발행된다 | 고침. `Subscriber.offer`도 0.1초 시간 제한 잠금을 쓰고, 못 얻으면 그 연결을 끊는다. smoke에 다른 스레드가 연결 잠금을 쥔 경우를 더했다. 해석 4, 모듈 docstring, SOP 보장 항목, 설계 문서에 실제 동작(두 잠금, 이벤트 루프 발행, 최악 대기)을 적었다 |
| 4 | minor. self-check가 결과 응답이 바뀌지 않는지 직접 보지 않는다 | 고침. `event_failure_never_changes_progress`가 깨진 버퍼로 `job.finished`를 보낸 뒤 `_format_reply(job)`와 job dict가 같은지 본다(`reply_same`) |
| 5 | minor. `docs/master-plan-history.md` 새 줄이 Reviewer·QA 전인데 끝난 일처럼 읽힌다 | 고침. 줄 머리에 완료 조건 (가) 표시와 "main 반영 때만 main에 들어가고, 실사용 확인 (나)는 봇 재시작 뒤이며 그 전에는 동작한다고 기록하지 않는다"를 적었다 |

## Reviewer 1차 (candidate `73d3c8004486ab2578a3dbeeb7efe75dc9c10d4f`)

- 첫 호출: BLOCKED. Manager 호출문에 Reviewer 계약의 표시 줄 `=== OWNER APPROVAL (verbatim) ===`이 없었다. source 변경 없이 원문 블록 세 개를 표시 줄 아래에 그대로 넣어 다시 불렀다(retry 1, `retry_budget` 소진).
- 다시 부른 결과: FINDINGS, minor 2건.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | 설계 4.3, SOP S1 행, 해석 4가 이벤트 루프 발행을 `job.accepted`만으로 적었다. `job.finished`도 `_report_worker` 코루틴에서 이벤트 루프로 발행된다 | 고침(repair 1). 세 곳에 `job.accepted`·`job.finished`는 이벤트 루프, `job.progress`는 Worker 스레드라고 적었다 |
| 2 | B-5는 "`detail`은 받지 않고 보내지 않는다"인데 `progress_payload`가 `detail`을 받아 PASS를 읽었다. A8이 이를 해석으로 적지 않고 충족으로 적었다 | 고침(repair 1). `progress_payload`는 `detail` 대신 `review_pass` 참/거짓만 받는다. 봇의 `_make_progress`가 판정 토큰만 보고 참/거짓을 만든다. smoke에 참/거짓이 아닌 `review_pass`와 `review` 밖 단계를 거르는 검사를 더했다. A8을 고쳤다 |

- Reviewer가 스스로 밝힌 이탈 1건: 허용 형식 밖의 `git grep`(정규식 `\|`로 패턴을 합침)을 썼다. 읽기만 했다.
- Reviewer `unverified`: 테스트 실행(Reviewer는 실행할 수 없다, QA가 다시 돌린다), 실행 중 리스너 동작, `FINISHED_REASONS`의 결과 코드 전체 대조, worktree 상태.
- repair 1로 candidate가 바뀌므로 이 Reviewer 결과는 무효다. 새 candidate에 Reviewer → QA를 다시 돌린다. `repair_count=1`, `repair_budget` 소진.

## Implementer 검증 (작업 트리, candidate 전)

- core-daemon smoke 3회 연속 rc=0(9 passed, Self-review 반영 뒤와 repair 1 뒤에 다시 실행).
- Discord `--self-check-suite` rc=0, 116개 모두 ok(새 4개 포함).
- repair 1 뒤 `FINISHED_REASONS`·`FINISHED_STAGES`를 baseline의 `claude_worker.py`(`StageFailure`, `.reason`·`.stage` 대입, `reason or` 기본값, 판정 `reviewer_findings`·`reviewer_blocked`)와 `goal_budget.py`의 `goal_budget_*` 코드에 스크립트로 대조했다. 빠진 값과 남는 값이 없다(Reviewer `unverified` 3).
- 봇 모듈에서 임시 포트로 리스너를 띄워 `_make_progress`와 `_publish_event`로 이벤트 3개를 보냈다. SSE로 받은 `review` 이벤트의 payload는 `{"stage":"review","repairs":0,"review_pass":false}`였고, Discord 줄에 있던 지적 요지 글은 이벤트에 없었다. 이 확인용 스크립트는 저장소에 남기지 않았다.

## 사전 점검 (staged, candidate 전, Self-review 반영 뒤와 repair 1 뒤에 다시 실행)

| 검사 | 결과 |
| --- | --- |
| `scripts/check_task_record.py --require-quotes` | PASS (staged 파일 7개) |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_summary_quotes.py` | ALL_QUOTED |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | PASS |
| `orchestrator/core-daemon/run_smoke_tests.py` | rc=0 3회, 9 passed |
| `orchestrator/worker/run_smoke_tests.py` | rc=0, total=958 failed=0 |
| Console `--self-test`, Console smoke | rc=0, rc=0 (repair 1 뒤 첫 smoke는 rc=1이었다. 실행 중에 Manager가 이 task 기록을 고쳐 `_test_task_transition_vertical_slice`의 실행 전후 task 목록 비교가 어긋났다. 기록을 건드리지 않고 다시 돌려 rc=0) |
| discord-intake smoke | rc=0 |
| Discord `--self-check-suite` | rc=0, 116개 ok |

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 등록 승인) | "[Manager 질문]" | 블록 구분 라벨이다. 조건이 아니며, 다른 원문 블록의 같은 라벨에도 해당한다 |
| A2 | Owner 결정 (원문, 등록 승인) | "task-0248을 이 등록안대로 등록할지, 아니면 B-1~B-4 중 고칠 곳을 알려 주실지 정해 주세요." | A4 답의 질문 |
| A3 | Owner 결정 (원문, 등록 승인) | "[Owner 답]" | 블록 구분 라벨이다. 조건이 아니며, 다른 원문 블록의 같은 라벨에도 해당한다 |
| A4 | Owner 결정 (원문, 등록 승인) | "추천대로 등록" | B-1~B-4를 추천안대로 정하고 `38d1abb`로 TODO 등록했다. B-1(`503`·`Retry-After`), B-2(이벤트 3종, `Last-Event-ID`만), B-4(늘 켬, 새 환경 변수 없음)를 구현했다 |
| A5 | Owner 결정 (원문, 보안 보완 승인) | "task-0248 기록에 이 보완안을 넣을지(보완 승인), 고칠 곳을 알려 주실지 정해 주세요." | A7~A27 답의 질문 |
| A6 | Owner 결정 (원문, 보안 보완 승인) | "내 생각 / assessment" | Owner 메시지의 절 제목이다. 조건이 아니다 |
| A7 | Owner 결정 (원문, 보안 보완 승인) | "보완안에 동의합니다." | 보완안을 `d7985df`로 기록에 넣었다 |
| A8 | Owner 결정 (원문, 보안 보완 승인) | "특히 `job.progress`에서 `detail` 자체를 허용하지 않는 방향이 좋습니다." | 이벤트 쪽(`progress_payload`)은 `detail`을 받지 않는다. 봇이 `review` 단계에서 판정이 PASS인지(참/거짓)만 넘긴다(Reviewer 지적 2 반영). smoke와 self-check가 발췌·파일 목록이 없는지 본다 |
| A9 | Owner 결정 (원문, 보안 보완 승인) | "민감한 정보가 섞일 가능성을 원천적으로 줄일 수 있습니다." | A8의 이유다 |
| A10 | Owner 결정 (원문, 보안 보완 승인) | "다만 두 가지를 추가로 명확히 하면 좋겠습니다." | A11·A12다 |
| A11 | Owner 결정 (원문, 보안 보완 승인) | "`repairs`는 0 이상의 정수만 허용합니다." | 음수, bool, 문자열, 실수, None이면 `repairs`를 보내지 않는다(smoke `test_payload_allow_lists`) |
| A12 | Owner 결정 (원문, 보안 보완 승인) | "`job.accepted`도 payload 허용 필드를 명시해야 합니다." | B-6으로 기록하고 `accepted_payload`로 구현했다 |
| A13 | Owner 결정 (원문, 보안 보완 승인) | "이벤트 이름만 정하고 데이터 구조를 열어 두면 같은 문제가 생길 수 있습니다." | A12의 이유다. 세 이벤트 모두 허용 필드만 만든다 |
| A14 | Owner 결정 (원문, 보안 보완 승인) | "그리고 한 가지 정정하겠습니다." | A15·A16이다 |
| A15 | Owner 결정 (원문, 보안 보완 승인) | "제가 앞서 enum 제한을 이미 승인된 조건처럼 설명한 것은 부정확했습니다." | 정정이다. 이 세션에 앞선 enum 승인 조건은 없었다 |
| A16 | Owner 결정 (원문, 보안 보완 승인) | "이번에 새로 제안하는 보안 보완 조건으로 다루는 게 맞습니다." | enum 제한은 이 보완 승인에서 생긴 조건으로 기록했다 |
| A17 | Owner 결정 (원문, 보안 보완 승인) | "다음작업 어떻게하면 좋을지" | Owner 메시지의 절 제목이다. 조건이 아니다 |
| A18 | Owner 결정 (원문, 보안 보완 승인) | "보완 승인 권장" | A19의 보완 승인과 같은 뜻이다 |
| A19 | Owner 결정 (원문, 보안 보완 승인) | "다음 조건으로 task 기록 보완을 승인합니다." | A20~A24다 |
| A20 | Owner 결정 (원문, 보안 보완 승인) | "B-3: `result_type`, `stage`, `reason`은 코드에 정의된 허용값만 전송하고, 그 외 값은 `unknown` 처리" | `FINISHED_RESULT_TYPES`·`FINISHED_STAGES`·`FINISHED_REASONS` 상수로 구현했다(구현 절 Manager 해석 8) |
| A21 | Owner 결정 (원문, 보안 보완 승인) | "B-5: 제안한 `job.progress` 4개 필드와 stage enum 적용" | `task_id`(데이터 최상위), `stage`(8개 값, 밖은 `unknown`), `repairs`, `review_pass`만 보낸다 |
| A22 | Owner 결정 (원문, 보안 보완 승인) | "`repairs`: 0 이상의 정수만 허용" | A11과 같다 |
| A23 | Owner 결정 (원문, 보안 보완 승인) | "`job.accepted`: payload 허용 필드도 명시하고 원문·예외 메시지는 금지" | `request`, `command`, `instruction`, 목표 정보, `audit_error`를 넣지 않는다. self-check가 확인한다 |
| A24 | Owner 결정 (원문, 보안 보완 승인) | "self-check: 허용 목록 밖 값의 변환, `detail` 미전송, 각 이벤트 payload 검증 추가" | `--self-check-suite`의 `event_progress_allowed_fields_only`, `event_accepted_and_finished_allowed_fields_only`(목록 밖 `reason`이 `unknown`), smoke `test_payload_allow_lists` |
| A25 | Owner 결정 (원문, 보안 보완 승인) | "승인 범위는 task 기록 보완과 별도 로컬 커밋까지만입니다." | 보완은 기록 한 파일의 `d7985df`였다. 구현은 범위 승인(A29) 뒤에 했다 |
| A26 | Owner 결정 (원문, 보안 보완 승인) | "Start, 코드 구현, 봇 재시작, push는 승인하지 않습니다." | 보완 때는 지켰다. Start와 구현은 A29 뒤에 했다. 봇 재시작과 push는 하지 않았다 |
| A27 | Owner 결정 (원문, 보안 보완 승인) | "보완 커밋 후 task 기록을 다시 확인하고, 그다음 구현 범위를 승인하면 됩니다." | 보완 뒤 기록을 다시 확인해 보고했고, 범위 승인을 받았다 |
| A28 | Owner 결정 (원문, 범위 승인) | "task-0248 구현 범위를 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요." | A29 답의 질문 |
| A29 | Owner 결정 (원문, 범위 승인) | "범위 승인" | 등록된 범위안(B-1~B-6 반영)의 승인으로 읽었다. 완료 조건 (가)까지이며 봇 재시작과 push는 포함하지 않는다 |
| A30 | Owner 결정 (원문, 최종 승인) | "task-0248을 최종 승인할지(승인), 보류할지(보류) 알려 주세요." | A31 답의 질문. Reviewer 2차 PASS와 QA PASS 뒤에 물었다 |
| A31 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. 완료 조건 (가)의 Complete와 main ff-only 반영까지이며, 봇 재시작·완료 조건 (나)와 push는 포함하지 않는다 |
| A32 | Owner 결정 (원문, 완료 조건 (나) 기록) | "완료 조건 (나) 결과를 task-0248 기록에 적을지(기록해 줘), 나중에 할지(나중에) 알려 주세요." | A33 답의 질문. 실사용 확인 결과를 보고한 뒤 물었다 |
| A33 | Owner 결정 (원문, 완료 조건 (나) 기록) | "기록해 줘" | 이 기록에 "완료 조건 (나)" 절을 더하고 main에 로컬 커밋한다. push는 포함하지 않는다 |

## Reviewer 2차 (candidate `7d82aca22a4b90189a063e0e078b454c38176c59`, repair 1)

- 판정: PASS, findings 없음, 스스로 밝힌 이탈 없음.
- `unverified`: 테스트 실행(Reviewer는 실행할 수 없다), 실행 중 봇의 리스너 동작과 완료 조건 (나), `FINISHED_REASONS`·`FINISHED_STAGES` 전체 대조(Reviewer는 `StageFailure` 값만 대조), worktree 상태. 테스트와 대조는 QA가 다시 했다.

## QA 결과 (candidate `7d82aca22a4b90189a063e0e078b454c38176c59`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD는 candidate였고, 실행 전 작업 트리는 깨끗했다(ignored 포함). baseline 대비 변경 파일은 7개로 owned 범위 안이었고, `jarvis.bat`은 트리에 없었다.
- 모두 통과했다.
  - `git diff --check`, 사전 점검 `--require-quotes` PASS, `check_summary_quotes` ALL_QUOTED, SOP validator PASS, `check_no_secrets.py` PASS
  - core-daemon smoke 3회 연속 rc=0(9 passed)
  - Discord `--self-check-suite` rc=0, 116개 ok
  - Worker smoke total=958 failed=0
  - Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0
- 읽기 전용 확인: `SAFETY_KERNEL_PATHS` 17개이고 `orchestrator/core-daemon/event_stream.py`와 `bot_minimal.py`를 안전 핵심으로 판정한다. `FINISHED_REASONS`·`FINISHED_STAGES`가 baseline 코드의 결과 코드·단계와 빠짐없이 같다. 상수는 `127.0.0.1`, `8792`, 1,000 / 100 / 4, 이벤트 3종이다. `event_stream.py`의 import는 표준 라이브러리뿐이고 파일 열기·하위 프로세스·환경 변수·외부 연결 호출이 없다.
- 실행 뒤 QA worktree에는 gitignore 대상인 Research Council smoke 산출물(`apps/research-council/artifacts/`)만 남았고, worktree와 함께 지웠다.
- 실제 `claude` 호출, 봇 실행·재시작, 8792 포트 사용, 외부 연결, push, main 반영은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(SOP·설계·history 문서는 candidate에 들어 있다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0248을 최종 승인할지(승인), 보류할지(보류) 알려 주세요.

[Owner 답]
승인
```

## Complete

Owner 최종 승인에 따라 Record Completion Evidence로 completion_evidence를 남겼다(Preview 확인 뒤 Confirm). 첫 Preview는 값이 500자를 넘어 `completion_evidence_invalid_value`로 거부됐고, 줄인 값으로 다시 했다. 이어서 Console Complete Preview(DOING → DONE)를 확인하고 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않았고, worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다.

이 DONE은 완료 조건 (가)까지다. 완료 조건 (나)(Owner가 따로 승인하고 직접 하는 봇 재시작 뒤 실사용 확인)는 하지 않았고, completion_evidence에도 그렇게 적었다. (나) 전에는 스트림이 동작한다고 기록하지 않는다. 재시작 전에는 `DOING`·`NEEDS_APPROVAL` Worker 작업이 없는지 확인한다(설계 11.1). 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. push와 봇 재시작은 하지 않는다.

## 완료 조건 (나): 봇 재시작 뒤 실사용 확인 (2026-11-27)

- 재시작: Owner가 직접 했다. 봇 프로세스(PID 33184, `adapters/discord/bot_minimal.py`)가 `127.0.0.1:8792`에서만 LISTENING이었다. 봇 출력 로그(`%LOCALAPPDATA%\jarvis-core\logs\discord-bot.out.log`, 저장소 밖)에 `[audit] chain ok`, `[events] listening on 127.0.0.1:8792/v1/events/stream`, `[discord] connected`가 차례로 찍혔고 에러 로그는 비어 있었다.
- 연결 확인: Manager가 읽기 전용 SSE 클라이언트로 붙어 `200 text/event-stream`과 keep-alive를 받았다. 첫 40분 대기에는 작업이 없어 keep-alive만 약 160번 받았고 연결은 끊기지 않았다.
- 실사용 확인: 두 번째 대기 중 Owner가 Discord에서 돌린 task-0249 읽기 전용 보고 작업(07:41 UTC)의 이벤트 3개를 받았다.

| seq | 이벤트 | payload |
| --- | --- | --- |
| 1 | `job.accepted` | `{"work_kind":"studyroom_content","mode":"","retry":false,"resume":false,"read_only":true}` |
| 2 | `job.progress` | `{"stage":"worker","repairs":0}` |
| 3 | `job.finished` | `{"result_type":"work_result","stage":"done","reason":"","ok":true}` |

- 세 이벤트 모두 허용 필드만 담았고(B-6·B-5·B-3), 요청 원문·명령·보고 본문·예외 메시지는 없었다. `seq`는 1부터 빈틈없이 이어졌다. `job.accepted`에 `accept`가 없는 것은 이 시작 결과에 그 값이 없어서이며 B-6 동작 그대로다. `work_kind`의 `studyroom_content`는 봇의 기존 작업 종류 기본값이고 이벤트 쪽 동작이 아니다.
- 클라이언트는 받은 내용을 Manager scratchpad에만 남겼다. 저장소와 리스너 쪽에는 아무것도 쓰지 않았다.
- completion_evidence는 한 번만 쓰는 값이라 "(나) not done" 문구가 그대로 남는다. (나)의 결과는 이 절이 기록이다.

## Owner 결정 (원문, 완료 조건 (나) 기록)

```text
[Manager 질문]
완료 조건 (나) 결과를 task-0248 기록에 적을지(기록해 줘), 나중에 할지(나중에) 알려 주세요.

[Owner 답]
기록해 줘
```
