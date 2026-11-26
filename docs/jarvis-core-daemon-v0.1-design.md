# Jarvis Core 데몬 전환 설계 v0.1 (task-0245)

이 문서는 작성 당시의 설계 기록이다(AGENTS.md 기준 지도의 History). 현재 동작은 코드와 smoke가,
현재 규칙은 AGENTS.md, SOP, master-plan이 정한다. 이 문서의 어떤 제안도 그 자체로 규칙이나 승인이
되지 않으며, 10절의 기준 문서 변경안은 각각 별도 task와 Owner 승인을 거쳐야 효력이 생긴다.

코드 근거의 줄 번호는 baseline `77e419070682154e42b91c58384aca097da59b24` 기준이다.

2026-11-25 Owner 결정(task-0246)으로 D-1·D-3·D-8이 정해져 1·4·6.2·10·11·12절을 고쳤다. 바꾼 위치와 결정 내용은
14절에 있다. 나머지 결정 항목은 잠정 참고안이다.

## 1. 목표와 비목표

최종 방향은 PC에서 Jarvis가 계속 실행되고, Owner가 자체 앱·Web UI·모바일·Discord 중 어느 것으로든
AI 팀과 대화하고, 작업을 지시하고, 진행 상황을 보고, 승인하는 구조다. Discord는 첫 인터페이스였고,
앞으로는 여러 클라이언트 중 하나로 낮춘다.

| 한다 (이 설계) | 하지 않는다 (이 설계) |
| --- | --- |
| 명령 처리와 Worker 실행을 소유할 Core 데몬의 책임과 경계를 정한다 | 코드 작성, 파일 이동, 봇 수정·재시작 |
| 클라이언트와 데몬 사이의 HTTP 명령·이벤트 스트림(S1은 SSE, D-8) 계약을 정한다 | 기준 문서(AGENTS.md, SOP, master-plan, task-model) 수정 |
| 인증·기기 권한·승인 근거 이전의 선택지를 정리한다 | 새 승인 예외나 잠금 해제 |
| 단계별 slice와 Owner 결정 목록을 낸다 | Discord 제거, 외부 네트워크 노출, 패키지·로컬 LLM 설치 |

변하지 않는 원칙: 관찰·제안·승인·실행은 서로 다른 단계다. Worker 실행은 Owner의 명시적 시작으로만,
main 반영은 Owner의 최종 승인으로만 일어난다. 클라이언트가 늘어도 이 두 지점은 하나씩만 있다.

## 2. 현재 구조와 Discord 종속 지점

### 2.1 현재 구조

Discord 봇 프로세스 하나가 입력 수신, 권한 판정, 명령 처리, Worker 실행, 진행 보고를 모두 맡는다.
봇은 로그온 예약 작업과 supervisor로 상시 실행된다(`scripts/discord_bot_service.ps1:8`, `:241`).

```text
Discord 메시지
  └ on_message (adapters/discord/bot_minimal.py:6513)
      ├ 자연어·호출 → 명령 문자열 (resolve_intent :6525, resolve_llm_fallback :6527)
      ├ 권한 게이트 _authorize_command (:246, 호출 :6560)
      ├ 명령 처리 _run_command (:4464) → 결과 dict
      ├ 응답 _format_reply (:4496)
      └ 긴 작업 asyncio.to_thread(_run_worker_job …) (:6583), 팀장 (:6608), 목표 (:6620)
           └ orchestrator/worker/claude_worker.py (worktree, Worker, Reviewer, QA)
```

### 2.2 이미 transport와 분리된 것

| 부분 | 근거 | 판단 |
| --- | --- | --- |
| 명령 처리 | `_run_command(command_text) -> dict` (`bot_minimal.py:4464`) | 입력은 문자열, 출력은 dict. Discord 객체를 받지 않는다 |
| 승인 파이프라인의 신원 | 게이트만 `author_id`를 보고 `_run_command`는 받지 않는다(`bot_minimal.py:6559` 주석, master-plan P2-4 서술) | 신원 판정은 게이트 한 곳에 모여 있다 |
| Worker·팀장·Reviewer·QA | `orchestrator/worker/claude_worker.py`, `claude_lead.py` | Discord를 import하지 않는다(`claude_lead.py:19-35`의 import는 표준 라이브러리, `claude_worker`, `goal_plan`, `policy_gate`뿐). Discord는 주석과 `SAFETY_KERNEL_PATHS`(`claude_worker.py:173`)에만 나온다 |
| 목표 예산 | `goal_budget.RunGate` (`orchestrator/worker/goal_budget.py:539`) | 봇은 RunGate를 만들어 넘길 뿐이다(`bot_minimal.py:3594`) |
| task 상태 | `memory/tasks/*.md`, `orchestrator/discord-intake/task_file_writer.py` | 파일 기준. Console도 같은 writer를 import해 쓴다(`apps/jarvis-console/run_web_app.py:65`) |
| 사용량 기록 | `USAGE_LOG` (`claude_worker.py:317`) | 저장소 밖 JSONL |

### 2.3 Discord에 묶인 것

| 종속 | 근거 | 데몬 전환 때 필요한 것 |
| --- | --- | --- |
| 권한 근거가 Discord 사용자 ID | `OWNER_IDS_ENV = "JARVIS_OWNER_DISCORD_USER_IDS"` (`bot_minimal.py:172`), `PRIVILEGED_COMMANDS` (`:167`) | 클라이언트별 인증을 같은 게이트 계약으로 일반화(5·6절) |
| Worker 실행 프로세스가 봇 | `_run_worker_job` (`:3438`)을 봇 이벤트 루프의 스레드로 실행(`:6583`), `_BACKGROUND_TASKS` (`:1809`) | 실행을 데몬으로 옮기고 봇은 클라이언트가 된다(3·7절) |
| 진행 보고가 Discord 스레드 | `_make_progress` (`:3734`), `_task_thread` (`:3785`) | 진행 단계를 이벤트로 발행하고 각 클라이언트가 표시(4절) |
| 응답 형식이 Discord 길이에 맞춤 | `DISCORD_MESSAGE_CHARS = 2000` (`:3996`), `_format_reply` (`:4496`) | 결과 dict를 그대로 계약으로 두고 문자열화는 클라이언트 몫 |
| 기동 점검이 Owner DM | `_startup_check_once` (`:3963`), `_stalled_doing_scan` (`:3896`) | 점검 결과를 이벤트와 상태 API로 노출 |
| 승인 예외의 주체가 Discord 봇 | SOP §10 첫 문단 "Discord 봇이 Worker 파이프라인 … 실행한다" (`docs/jarvis-multi-agent-sop-v0.1.md:303`) | 기준 문서 변경(10절) |

결론: AI 팀의 작동 원리는 바꿀 필요가 없다. 바꿀 것은 그 팀을 실행하고 인터페이스에 연결하는
중심 프로세스다.

## 3. Core 데몬의 책임과 프로세스 모델

### 3.1 책임

| 계층 | 책임 | 재사용 |
| --- | --- | --- |
| Gateway | 연결 수락, 기기 인증, scope 판정, Origin·크기 검사, idempotency | Console의 local-only(`run_web_app.py:4681`)·Origin 검사(`:4248-4252`)·1회용 토큰(`TaskTransitionRegistry` `:3170`) 패턴 |
| Command | 명령 문자열 → 결과 dict | `_run_command`와 `_run_*` 핸들러 (추출) |
| Approval | 승인이 필요한 명령의 최종 판정 지점 | `_authorize_command`의 fail-closed 계약 |
| Job | Worker·팀장·목표 작업의 실행, 잠금, 복구 | `_run_worker_job`, `_acquire_worker_locks` (`:1816`), 프로세스 잠금 (`claude_worker.py:464`), worker marker (`:527`) |
| Event | 진행 단계·결과·점검을 순서 있는 이벤트로 기록·발행 | 단계 정의 `PROGRESS_STAGES` (`orchestrator/worker/claude_worker.py:1872`), 봇의 전달부 `_make_progress` (`bot_minimal.py:3734`) |

### 3.2 프로세스 모델

- 데몬은 PC마다 하나다. 지금의 프로세스 잠금(`PROCESS_LOCK_NAME`, `claude_worker.py:464`)과 같은
  방식의 단일 인스턴스 잠금을 데몬 기동에도 둔다.
- 감독은 `discord_bot_service.ps1`의 방식(로그온 예약 작업, supervisor 재시작, heartbeat)을 그대로
  쓴다. Windows 서비스(SYSTEM 계정)는 쓰지 않는다. Claude Code 로그인과 사용자 프로필이 필요하기 때문이다.
- UI를 닫아도 데몬은 계속 돈다. UI는 데몬의 수명에 관여하지 않는다.
- Discord 봇은 전환 기간에 두 형태가 가능하다. (A) 데몬과 같은 프로세스 안에서 클라이언트 모듈로
  돌린다. (B) 별도 프로세스로 데몬 API를 부른다. S1·S2에서는 지금 봇을 그대로 두고, S3에서 (A) 또는
  (B)를 Owner가 정한다(12절 D-6).
- PC 절전·종료 중에는 작업이 멈춘다. 데몬이어도 같다.

## 4. 프로토콜

### 4.1 원칙

- 명령과 승인은 HTTP다. 진행과 상태 변화는 S1에서 표준 라이브러리 SSE(Server-Sent Events)로 보낸다(D-8,
  task-0246). 읽기 전용 단방향 스트림이라 SSE로 충분하고, Python 표준 라이브러리에는 WebSocket 서버가 없어
  설치 없이 만들 수 있다. WebSocket은 S1에서 만들지 않고, 양방향 통신이 실제로 필요해지는 단계에서
  별도로 검토한다(4.5).
- WebRTC·PeerJS는 쓰지 않는다. 텍스트와 이벤트에는 필요 없고, PeerJS는 외부 시그널링 서버에 의존한다.
  참고한 세 프로젝트는 제어 통신에 WebSocket을, 음성에만 WebRTC를 쓴다(13절).
- 바인드는 `127.0.0.1`만이다. Console과 같다(`apps/jarvis-console/run_web_app.py:87`).
- 스키마는 버전이 있는 문서(`protocol_version`)로 고정하고, 모르는 필드·버전은 거부한다.

### 4.2 HTTP 명령

| 요청 | 목적 | 비고 |
| --- | --- | --- |
| `GET /v1/status` | 데몬·잠금·Worker 실행 여부, 기동 점검 결과 | 읽기 scope |
| `GET /v1/tasks`, `GET /v1/tasks/{id}` | task 목록과 기록 | 파일 기준값 그대로 |
| `POST /v1/commands/preview` | 명령 문자열의 결과 미리보기, 쓰기 없음 | 응답에 1회용 confirm 토큰과 정확한 확인 문구 |
| `POST /v1/commands/confirm` | 토큰 + 확인 문구로 실행 | `Idempotency-Key` 필수 |
| `GET /v1/events/stream` | 이벤트 스트림(SSE, `text/event-stream`) | 읽기 scope. S1은 루프백 한정 |
| `GET /v1/events?after=<seq>` | 놓친 이벤트 다시 받기 | 스트림 재연결 보조 |

- Preview·Confirm 형식은 Console의 server-held snapshot과 1회용 토큰 방식(`TaskTransitionRegistry`,
  `run_web_app.py:3170`)을 따른다. Confirm은 Preview 당시 snapshot과 현재 상태가 다르면 거부한다.
- 같은 `Idempotency-Key`의 재요청은 처음 결과를 돌려주고 다시 실행하지 않는다. 다른 내용에 같은 key면
  거부한다.
- 읽기 전용 명령(`/status`, `/report`, `/help`)은 Preview 없이 바로 실행할 수 있다.

### 4.3 이벤트 스트림 (S1: SSE)

연결: `GET /v1/events/stream`. 응답은 `Content-Type: text/event-stream`이고 연결을 열어 둔다.

- 이벤트 하나는 `id: <seq>`, `event: <kind>`, `data: <JSON 한 줄>` 세 줄과 빈 줄이다. `data`는
  `{seq, at, kind, task_id?, goal_id?, payload}`이다.
- 다시 연결할 때 클라이언트는 마지막 `seq`를 `Last-Event-ID` 헤더로 보낸다. 데몬은 그 뒤의 이벤트부터
  보낸다. 오래 끊겼으면 `GET /v1/events?after=`로 메운다. 다시 보낼 수 있는 범위는 아래 `seq` 항목의 S1
  기준을 따른다.
- 일정 간격으로 `:` 주석 줄(keep-alive)을 보내 끊긴 연결을 알아챈다.
- 바인드는 `127.0.0.1`만이다. `Origin`이 있으면 데몬 자신의 origin만 받는다. 동시 연결 수·버퍼 같은
  자원 상한은 S1 task가 정한다.
- 스트림은 읽기만 한다. 이 연결로 명령을 받지 않는다.

| kind | 내용 | 출처 |
| --- | --- | --- |
| `job.accepted` | 시작된 작업의 job id | `work_started`·`lead_started`·`goal_started` 결과 |
| `job.progress` | 단계(worker, resume, reviewer, repair, qa, integrate)와 detail | 지금 `_make_progress`로 보내는 줄과 같은 정보 |
| `job.finished` | 결과 dict | 지금 `_format_reply(job)`의 입력 |
| `task.changed` | task id, 이전·현재 상태 | task 기록 writer |
| `daemon.check` | 기동 점검 결과 | `_stalled_doing_scan` |

- `seq`는 데몬이 단조 증가로 매긴다. S1 기준: 다시 보낼 수 있는 범위는 메모리 버퍼에 남은 이벤트로
  제한하고, 그 크기는 S1 task가 정한다. 이벤트 로그(8절)에 먼저 쓴 뒤 보내는 방식은 로그를 두는 단계에서
  정한다.
- 이벤트에는 프롬프트, 모델 답변 원문, 파일 내용, 비밀값을 넣지 않는다. 지금 Discord에 보내는 수준과 같다.

S1에서 정한 값(task-0248 Owner 결정, 구현 `orchestrator/core-daemon/event_stream.py`):

- 엔드포인트는 `GET /v1/events/stream` 하나다. `GET /v1/events?after=`, `task.changed`, `daemon.check`는 S1에서 만들지
  않고, 다시 받기는 `Last-Event-ID`로만 한다. 봇 재시작으로 `seq`가 다시 1부터 시작해 `Last-Event-ID`가 최신 `seq`보다
  크면 버퍼 전체를 보낸다. `GET`이 아닌 메서드는 모두 `405`, 다른 경로는 `404`, 다른 `Host`·`Origin`은 `403`이다.
- 발행은 버퍼 잠금과 연결별 잠금을 각각 0.1초까지만 기다린다. 버퍼 잠금을 못 얻으면 그 이벤트를 버리고, 연결별 잠금을
  못 얻으면 그 연결을 끊는다(클라이언트는 `Last-Event-ID`로 다시 붙는다). `job.accepted`와 `job.finished`는 이벤트 루프에서,
  `job.progress`는 Worker 스레드에서 발행하며, 어느 쪽이든 최악의 대기는 잠금 0.1초 × (동시 연결 4개 + 1)이다.
- 버퍼는 메모리만 쓴다. 전체 1,000개(가장 오래된 것을 버린다), 연결별 송신 대기 100개(넘친 연결은 끊는다), 동시 연결
  4개(넘는 새 연결은 `503`과 `Retry-After: 5`, 열린 연결은 그대로)다. keep-alive는 15초마다 보낸다.
- 리스너는 늘 켜고 새 환경 변수를 두지 않는다. 포트를 열지 못하면 로그만 남기고 봇은 계속 돈다.
- payload는 허용 필드만 담고, 목록 밖 값은 `unknown`으로 바꾼다. `job.accepted`: `work_kind`, `mode`, `retry`·`resume`·
  `accept`·`read_only`. `job.progress`: `stage`, `repairs`(0 이상의 정수), `review_pass`(`review` 단계만, 봇이 판정이 PASS인지만 넘긴다).
  `job.finished`: `ok`, `result_type`, `stage`, `reason`. Discord 진행 줄과 달리 Reviewer 지적 발췌, 파일 목록, 테스트 요약,
  Owner 요청 원문, 예외 메시지는 넣지 않는다. S1은 `/work`·`/go` Worker 작업만 보내고 팀장·목표 작업은 보내지 않는다.

### 4.4 오류

오류는 `{ok:false, error:<코드>, detail?}`이다. 코드는 지금 결과의 `reason` 값을 그대로 쓴다.
인증 실패는 지금처럼 `unauthorized` 하나로만 답하고 이유를 밝히지 않는다(`bot_minimal.py:246` 주석).

### 4.5 WebSocket (S1에서 만들지 않음)

양방향 통신(예: 스트림 위의 명령, 음성)이 실제로 필요해지면 그 단계에서 별도로 검토한다(D-8). 표준
라이브러리로 직접 구현할지 외부 패키지를 들일지도 그때 정하며, 외부 패키지를 들이는 일은 별도 Owner 결정이 필요하다(12절 D-8 추천: 의존성 추가는 별도 결정).
이 설계의 이전 판에 있던 연결 형식(`GET /v1/ws`, 첫 프레임 `hello{protocol_version, device_token}`,
`hello_ok{seq_head, snapshot}`)은 그 검토의 참고안으로만 남긴다.

## 5. 인증과 기기 권한

### 5.1 기기 페어링

1. Owner가 PC에서 이미 인증된 화면으로 페어링 코드를 만든다. 코드는 짧은 수명(예: 5분), 1회용이다.
2. 새 기기가 코드를 내고 device token을 받는다. 데몬은 token의 해시만 저장소 밖에 저장한다.
3. 기기 목록에서 언제든 폐기할 수 있다. 폐기된 token의 다음 요청은 `unauthorized`다.
4. 루프백에서 온 첫 연결만 PC 화면 자신으로 인정하고, 그 밖의 기기는 항상 페어링을 거친다.

token과 해시는 비밀 정보다. AGENTS.md 원칙 5에 따라 저장소에 두지 않고 로그·이벤트·오류에 남기지 않는다.

### 5.2 scope

| scope | 허용 | 예 |
| --- | --- | --- |
| `read` | 상태·task·이벤트 읽기 | `/status`, `/report`, 진행 화면 |
| `operate` | task 만들기, 계획 요청 | `/task`, `/work`, `/plan`, `/goal <목표>` |
| `approve` | 실행 시작과 최종 승인 | `/go`, `/go <id> accept`, `/approve`, `/goal <id> approve` |
| 없음 | 폐기된 명령 | `/run`, `/retry` (task-0179에서 폐기, 아무것도 바꾸지 않음) |

`approve`는 PC 화면에 먼저만 준다. 모바일 기기는 S4까지 `read`만 받는다. 지금 `PRIVILEGED_COMMANDS`
(`bot_minimal.py:167`)에는 `/approve`, `/run`, `/retry`, `/task`, `/work`, `/go`, `/goal`이 있다.
`/run`·`/retry`는 폐기된 명령이라(`bot_minimal.py:165-166` 주석) 데몬은 어떤 scope에도 열지 않는다.
`/goal`은 접두 전체가 privileged라 읽기만 하는 `/goal <id> status`도 지금은 Owner 인증이 필요하다.
이 명령을 `read`에 둘지 `operate`에 둘지는 D-9로 넘긴다. 정하기 전에는 `operate`로 본다.

### 5.3 원격 접속

- 데몬은 계속 `127.0.0.1`에만 바인드한다. 포트를 공유기나 공용망에 열지 않는다.
- 외부에서는 Tailscale Serve(tailnet 전용 HTTPS)로만 붙는다. 공개 노출(Funnel)은 쓰지 않는다.
- Tailscale 신원은 보조 신호일 뿐이고, 권한은 언제나 device token과 scope가 정한다.
- 원격 접속은 master-plan의 "모바일 원격 실행" 잠금에 닿으므로 S4 전에 Owner 결정이 필요하다(12절 D-4).

## 6. 승인 체계

### 6.1 승인 근거 이전

지금 Owner 승인의 근거는 "Owner Discord ID가 보낸 privileged 명령"이다. 데몬에서는 다음 세 가지를 모두
만족할 때만 승인으로 본다.

1. `approve` scope를 가진 유효한 device token.
2. Preview로 받은 1회용 토큰과 정확한 확인 문구의 Confirm.
3. Confirm 시점의 task 상태가 Preview snapshot과 같음.

Discord에서 보낸 명령도 S3부터는 같은 데몬 게이트를 지난다. 그때 Discord 사용자 ID 목록은
"Discord 클라이언트의 `approve` scope"로 해석한다.

### 6.2 P2-4 불변식과 감사 신원

- 지금 감사 기록은 신원을 남기지 않는다. `KIND_ACTOR_MAP`은 역할 상수만 두고(`orchestrator/audit-chain/audit_entry.py:34`),
  `FORBIDDEN_PAYLOAD_KEYS`는 `user_id`, `author_id`, `owner_id` 등을 금지한다(`:44`). 회귀 검사
  `audit_payload_has_no_owner_identity`(`bot_minimal.py:5761`)가 이를 지킨다.
- **결정(D-3, 2026-11-25 Owner 결정, task-0246): (가).** 감사 기록에는 역할(`owner`, `orchestrator`)만
  남기고 Discord user ID나 기기 ID를 넣지 않는다. 아래 선택지는 결정 전 기록이다.
- 선택지(결정 전):
  - **(가) 불변식 유지 (추천, 채택).** 감사 기록에는 지금처럼 역할(`owner`)만 남기고, 어느 기기가 승인했는지는
    감사 체인 밖의 데몬 기기 기록에만 둔다. 감사 스키마와 회귀 검사는 바꾸지 않는다.
  - **(나) 기기 식별자 기록.** 감사 payload에 기기 id(사람 신원이 아닌 무작위 id)를 넣는다.
    `FORBIDDEN_PAYLOAD_KEYS`, payload 키 집합 검사, 회귀 검사를 함께 바꿔야 한다.
- 어느 쪽이든 Discord 사용자 ID, token, 해시는 감사 기록에 넣지 않는다. 결정은 12절 D-3.
- 이 결정은 master-plan에 대기 중이던 "승인 감사 기록에 승인자 ID 추가 여부"와 같은 결정이며, 그 항목은
  이 결정으로 닫혔다(task-0246).
- 결정에 따른 제약: 데몬의 승인 경로도 지금 게이트 계약을 따라 `_run_command`에 명령 문자열만 넘긴다.
  기기 id, 토큰 해시, 페어링 정보는 감사 payload에 넣지 않는다. `device_id`는 `FORBIDDEN_PAYLOAD_KEYS`에
  글자 그대로 있지 않으므로 이 키를 막는 것은 payload 키 집합 완전 일치 검사다. 이 검사를 느슨하게
  바꾸면 D-3 위반이다. 결정을 뒤집으려면 P2-4 불변식, 감사 스키마 3곳, 회귀 검사를 함께 바꾸는 새 Owner
  결정이 필요하다.

### 6.3 Console D1과의 관계

Console은 D1 결정으로 승인 화면이 아니다(`docs/master-plan.md:110`). 이 설계의 Web UI가 승인을 하려면
D1을 개정해야 한다. S1·S2의 Web UI는 승인 동작 없이 읽기와 task 생성·전이(지금 Console 범위)만 한다.

## 7. 작업 지속성

| 상황 | 지금 | 데몬 설계 |
| --- | --- | --- |
| UI를 닫음 | 영향 없음(봇이 실행 주체) | 영향 없음(데몬이 실행 주체) |
| 실행 프로세스가 죽음 | 스레드와 함께 실행 종료. 기동 시 `_stalled_doing_scan`이 DOING을 찾아 DM, `/go <id> recover`로 수동 복구 | 같다. 점검 결과는 `daemon.check` 이벤트와 `/v1/status`로 보인다 |
| 동시 시작 요청 | 프로세스 안 잠금 + 프로세스 간 잠금(`bot_minimal.py:1816`, `claude_worker.py:471`) | 같은 잠금 + `Idempotency-Key`로 중복 Confirm 차단 |
| 실행 중 데몬 재시작 | 해당 없음 | 자동 재개 없음. 지금 recover 경로를 그대로 쓴다 |

- job 기록: 시작·단계·끝을 이벤트 로그에 남긴다. 실행 상태의 기준은 계속 task 기록과 worker marker
  (`claude_worker.py:527`, `worker_marker_state` `:770`)이며 이벤트 로그는 보조다.
- 자동 재개를 넣지 않는 이유: 중단된 실행을 다시 시작하는 것은 새 실행이고, 실행은 Owner의 시작으로만
  일어난다.

## 8. 기록 위치

| 기록 | 위치 | 기준 여부 |
| --- | --- | --- |
| task 상태와 이력 | `memory/tasks/*.md` (git) | 기준 (AGENTS.md task 상태 영역) |
| 대화(팀장과의 채팅) | 저장소 밖 SQLite (예: `%LOCALAPPDATA%\jarvis-core\daemon\jarvis.db`) | 보조 |
| 이벤트 로그 | 같은 SQLite의 append 전용 표 | 보조 |
| 기기와 token 해시 | 같은 위치, 사용자 전용 권한 | 비밀 |
| 사용량·예산 장부 | 지금 위치 그대로 (`USAGE_LOG`, goal-budgets) | 지금 기준 유지 |

- 대화는 팀장 대화 하나로 둔다. 어떤 클라이언트에서 쓰든 같은 대화에 이어진다. 대화 기록은 task 상태의
  근거가 되지 않는다. 대화에서 나온 지시는 task 기록으로 옮겨야 효력이 있다.
- 대화를 저장소에 두지 않는 이유: 개인 대화가 git 이력에 남지 않게 하고(원칙 5), task 기록과 섞이지
  않게 하기 위해서다.
- 보존 기간과 삭제 방법은 12절 D-7.

## 9. 예산과 사용량

- 예산 검사는 이미 Discord 밖에 있다. 목표 task 실행은 `RunGate`(`goal_budget.py:539`)가 호출마다
  `before`(`:553`)로 장부와 사용량 기록을 다시 읽어 예약하고, `after`(`:589`)로 정산한다(task-0244).
- 데몬은 지금 봇이 하는 것(`bot_minimal.py:3594`)과 똑같이 목표 brief가 있는 실행에만 `RunGate`를
  만들어 넘긴다. 다른 경로를 새로 만들지 않는다.
- 사용량 기록 형식은 바꾸지 않는다. 클라이언트 화면의 예산 표시는 지금 `/goal <id> status`
  결과를 그대로 보여준다. 이 명령의 scope가 정해지기 전(D-9)에는 `read`만 받은 기기에
  예산을 보여주지 않는다.
- 표시할 때 `cost_usd`가 API 가격 추정치이지 구독 청구액이 아니라는 점을 함께 적는다
  (`goal_budget.py:17-18` 모듈 주석).

## 10. 기준 문서 변경안 (제안만, 이번 task에서 바꾸지 않음)

"이번 task"는 task-0245다. task-0246에서 끝난 두 행은 시점 칸에 표시했고, 나머지 행은 그대로 각 시점의 task가
다룬다.

| 문서 | 바꿀 곳 | 제안 | 시점 |
| --- | --- | --- | --- |
| SOP §10 | 첫 문단의 실행 주체 "Discord 봇" (`docs/jarvis-multi-agent-sop-v0.1.md:303`) | 실행 주체를 "Jarvis Core 데몬(및 전환 기간의 Discord 봇)"으로 넓히고, 시작과 최종 승인 지점이 하나씩이라는 문장을 더한다 | S3 전 |
| SOP §10.1 | 표와 안전 핵심 목록 | 데몬 파일을 안전 핵심에 더한다 | S1 전 |
| `SAFETY_KERNEL_PATHS` | `orchestrator/worker/claude_worker.py:173` | 데몬 모듈 경로(예: `orchestrator/core-daemon/`)를 더한다. `scripts/validate_multi_agent_sop.py`도 맞춘다 | S1 전 |
| master-plan | 잠긴 고위험 기능(`docs/master-plan.md:126`, `:129`) | background worker와 모바일 원격 실행 잠금은 유지하되, 데몬이 Worker 예외의 실행 주체가 될 수 있다는 문장을 Worker 예외 문단에 더한다 | S3 전 |
| master-plan | Current reason (`docs/master-plan.md:175`) | task-0038의 "자체 협업 UI는 Buzz와 중복" 판단을 재검토한 결과를 기록한다 | 완료(task-0246) |
| master-plan | D1 (`docs/master-plan.md:110`, `:174`) | Web UI 승인을 허용하려면 D1을 개정한다. 허용 전까지는 그대로 | S3 전 |
| 감사 스키마 | `audit_entry.py:34`, `:44` | 6.2 (가)면 변경 없음, (나)면 변경 | (가) 결정, 변경 없음(task-0246) |
| task-model | — | 변경 없음 예상. 새 상태를 만들지 않는다 | — |

모든 변경은 safety kernel 파일을 건드리므로 Worker 파이프라인이 아니라 수동 SOP로 한다.

## 11. 단계 계획

각 단계는 별도 task와 Owner 승인이 필요하다. 앞 단계가 실사용으로 안정된 뒤에 다음 단계로 간다.
Discord는 S4까지 그대로 유지한다.

| 단계 | 내용 | 하지 않는 것 | 선행 조건 |
| --- | --- | --- | --- |
| S1 | 읽기 전용 이벤트 스트림. 지금 봇이 Worker 진행 단계를 Discord에 보낼 때 같은 정보를 `127.0.0.1` SSE(4.3)로도 발행한다. 인증은 루프백 한정. 다음 패키지 ID `core-daemon-s1-sse-v0.1` | 명령 수신, 승인, 실행 이전, 원격, WebSocket | D-1·D-8 결정(완료, task-0246), `bot_minimal.py` 안전 핵심 변경의 수동 SOP, SOP §10.1·안전 핵심 목록 변경, 봇 재시작 Owner 승인(11.1) |
| S2 | Web UI의 채팅·진행 화면. 팀장 대화 저장(SQLite), `read`·`operate` 명령 | 승인(`approve`), 실행 시작 | D-1(결정됨), D-7, D-9 |
| S3 | 승인 이전. `approve` scope, Preview·Confirm, 실행 주체를 데몬으로(봇은 클라이언트) | 원격 접속 | D-2, D-3(결정됨), D-5, D-6, SOP §10·master-plan·D1 개정 |
| S4 | 모바일 읽기 전용. 기기 페어링, Tailscale Serve | 모바일 승인·실행 | D-4 |
| S5 이후 | 모바일 승인, 데스크톱 셸·알림, Discord를 선택 인터페이스로 낮춤 | — | 각각 Owner 결정 |

S1을 첫 slice로 두는 이유: 승인과 실행 경로를 전혀 바꾸지 않고, 데몬과 이벤트 계약을 실제로 검증할 수 있다.

Core 데몬 방향 채택(D-1)은 master-plan의 잠긴 기능을 풀지 않는다. 각 단계가 잠긴 기능에 닿으면 그 단계
task에서 별도 Owner 승인을 받는다.

### 11.1 S1 봇 재시작 절차

S1은 봇 프로세스 안에서 진행 이벤트를 내보내므로 안전 핵심 경로인 `adapters/discord/bot_minimal.py`를 바꾼다.
Worker 파이프라인으로는 할 수 없고 수동 SOP로만 한다. 바뀐 코드는 봇을 재시작해야 적용된다.

1. S1 task의 완료 조건을 둘로 나눈다. (가) candidate가 Reviewer·QA를 통과해 main에 반영됨, (나) 봇 재시작
   뒤 실사용 확인. (나)가 끝나기 전에는 스트림이 동작한다고 기록하지 않는다.
2. 재시작은 운영 영향 작업이라 승인 없이 하지 않는다(AGENTS.md 원칙 3). Manager는 (가) 뒤에 재시작 승인을
   따로 묻고, Owner가 승인하거나 직접 재시작한다.
3. 재시작 전에 `DOING`·`NEEDS_APPROVAL` Worker 작업이 없는지 확인한다. 있으면 재시작하지 않는다.
4. 재시작은 지금의 로그온 세션 감독 루프(`scripts/discord_bot_service.ps1`)를 통해 한다.
5. 이벤트 송출 실패는 Worker 실행에 영향을 주지 않는다. 지금 Discord 진행 보고가 실패해도 실행이 계속되는
   것과 같은 원칙이다(SOP §10.1). HTTP 서버를 어디서 돌리고 `_make_progress`(`bot_minimal.py:3734`)의
   정보를 어떻게 넘길지는 S1 task가 정한다.

## 12. Owner 결정이 필요한 항목

상태 칸: "결정됨"은 2026-11-25 Owner 결정(task-0246)이고, "잠정 참고안"은 추천을 참고로만 남긴 것이며 결정
시점의 단계 task에서 Owner가 정한다.

| # | 결정 | 선택지 | 추천 | 상태 |
| --- | --- | --- | --- | --- |
| D-1 | task-0038의 "자체 UI는 Buzz와 중복" 판단을 재검토할지 | 재검토 후 Core 데몬 방향 채택 / Buzz 중심 유지 | 재검토 후 채택. Buzz는 알림 발행 경로로 남긴다 | 결정됨: 채택. task-0038 §6 ②④⑤와 Buzz Phase 2 대기 항목 2건 종결 |
| D-2 | Console D1(승인 화면 아님)을 개정할지 | S3에서 개정 / 승인은 Discord에만 둠 | S3에서 개정 | 잠정 참고안, S3 |
| D-3 | 감사 기록의 승인 신원 | (가) 역할만 유지 / (나) 기기 id 기록 | (가) | 결정됨: (가). master-plan 대기 항목도 종결 |
| D-4 | 원격 접속 방식과 시점 | Tailscale Serve / SSH 터널 / 하지 않음 | Tailscale Serve, S4에서 읽기 전용부터 | 잠정 참고안, S4 |
| D-5 | Worker 승인 예외의 실행 주체를 데몬으로 넓힐지 | 넓힘 / Discord 봇 한정 유지 | S3에서 넓힘 | 잠정 참고안, S3 |
| D-6 | 전환 기간 Discord 봇의 형태 | (A) 데몬 안 클라이언트 모듈 / (B) 별도 프로세스 | (B). 실패 범위가 나뉜다 | 잠정 참고안, S3 |
| D-7 | 대화 기록의 보존 기간과 삭제 | 기간 지정 / 무기한 + 수동 삭제 | 무기한 + Owner 수동 삭제 | 잠정 참고안, S2 |
| D-8 | 데몬 구현 언어와 HTTP 서버 | Python stdlib(지금 Console 방식) / 외부 패키지(FastAPI 등) | S1은 Python stdlib. 의존성 추가는 별도 결정 | 결정됨: S1은 표준 라이브러리 SSE, WebSocket은 S1에서 만들지 않음 |
| D-9 | `/goal <id> status`의 scope (5.2절, 9절) | `read` / `operate` | `read`. 읽기만 하는 명령이고 모바일 예산 표시에 필요하다. 게이트를 하위 명령 단위로 나눠야 하므로 S2 이후 별도 task | 잠정 참고안, S2 |

## 13. 참고한 오픈소스 근거

같은 세션의 읽기 전용 조사(2026-11-25)에서 확인했다. 코드를 가져오지 않고 설계만 참고한다.

| 프로젝트 | 저장소·라이선스·조사 커밋 | 참고한 것 | 따르지 않는 것 |
| --- | --- | --- | --- |
| OpenClaw | `openclaw/openclaw`, MIT, `4bb99fe9032f0157e1d0d377058e661b68cf8cc3` | Gateway 하나가 세션·채널·상태를 소유하고 모든 화면이 클라이언트인 구조, 첫 프레임 `connect`, 부작용 메서드의 idempotency key, 기기 페어링과 scope, Tailscale Serve (`docs/concepts/architecture.md`, `docs/gateway/tailscale.md`, `docs/gateway/operator-scopes.md`) | LLM auto-review 권한 모드, 공개 노출 |
| Dodaios | `Dodaios/Dodaios`, MIT, `00bb8c97ba75d0abeb4bec663ffce2ae6aff80c2` | 앱 종료 시 headless 서비스 유지(`docs/background-service.md`), 5분 1회용 페어링 코드와 token 해시 저장(`docs/mobile-companion.md`), 비루프백 바인드 시 키 필수, 미션 이벤트 append 로그(`dodaios/missions/missions_schema.sql`) | 낙관적 실행, bypass 승인 모드, 메모리상 예산 |
| OpenJarvis | `open-jarvis/OpenJarvis`, Apache-2.0, `ae36ac97e9adcd55e8cf6e98b6274948ab28134c` | 비루프백 바인드 시 API 키 필수(`src/openjarvis/server/auth_middleware.py`), 승인 큐 API, 로컬 엔진 추상화(후속 로컬 LLM 검토용) | 학습형 라우터, 자동 모델 선택 |

## 14. Owner 결정 기록 (task-0246)

2026-11-25 Owner가 D-1·D-3·D-8을 정했다. 결정 원문은
`memory/tasks/task-0246-core-daemon-owner-decisions-record.md`의 "Owner 결정 (원문, D-1·D-3·D-8)"과
"Owner 결정 (원문, task 등록 승인)" 절에 있다.

| 결정 | 내용 | 이 문서에서 바꾼 곳 |
| --- | --- | --- |
| D-1 | 장기 구조를 독립 Core 데몬 중심으로 바꾼다. PC·Web·모바일 앱은 클라이언트, Discord는 전환 기간의 클라이언트이자 선택적 보조 인터페이스, Buzz는 기존 선택적 알림 경로다. task-0038 §6 ②④⑤와 Buzz Phase 2 대기 항목(Codex/agy bridge 확장, bridge/relay supervisor 도입)을 종결했다. task-0038의 판단과 기록은 지우지 않는다 | 12절 상태 칸, 11절 S2 선행 조건, 11절 S1 선행 조건(D-1 결정 완료 표시), 11절 표 아래 잠금 유지 문장, 10절 master-plan Current reason 행 |
| D-3 | 감사 기록은 역할만 남긴다. master-plan의 승인자 ID 대기 항목을 닫았다 | 6.2, 10절 감사 스키마 행, 11절 S3 선행 조건, 12절 상태 칸 |
| D-8 | S1 이벤트 전달은 표준 라이브러리 SSE다. WebSocket은 S1에서 만들지 않는다 | 1절 표, 4.1, 4.2, 4.3, 4.5(새로 둠), 11절 S1 행과 11.1(새로 둠), 12절 상태 칸 |

D-2·D-4·D-5·D-6·D-7·D-9는 잠정 참고안이다. 이 결정들은 master-plan의 잠긴 기능을 풀지 않는다.
