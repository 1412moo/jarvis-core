# task-0248-core-daemon-s1-sse

- id: `task-0248-core-daemon-s1-sse`
- title: `Core 데몬 S1(core-daemon-s1-sse-v0.1): Discord 봇 안의 127.0.0.1:8792 표준 라이브러리 SSE 리스너로 Worker 진행 이벤트를 읽기 전용 송출`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-26 12:38 UTC`
- updated_at: `2026-11-26 14:00 UTC`
- summary: `패키지 core-daemon-s1-sse-v0.1. Discord 봇 프로세스 안에 127.0.0.1:8792에만 바인드하는 표준 라이브러리 SSE 리스너 하나를 두고, /work·/go Worker 작업의 job.accepted·job.progress·job.finished 이벤트를 크기 제한 메모리 버퍼로 읽기 전용 송출한다. 이벤트 실패는 로그만 남기고 Worker 실행을 바꾸지 않는다. 지금은 TODO 등록만 했고 구현은 별도의 범위 승인 뒤에 시작하며, 봇 재시작은 Owner가 따로 승인하고 직접 한다.`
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
