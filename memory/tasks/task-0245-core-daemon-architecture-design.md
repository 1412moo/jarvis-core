# task-0245-core-daemon-architecture-design

- id: `task-0245-core-daemon-architecture-design`
- title: `Jarvis Core 데몬 전환 설계 (앱·Web UI·모바일·Discord 공통 core, 설계 문서만)`
- status: `TODO`
- repo: `jarvis-core`
- created_at: `2026-11-25 07:24 UTC`
- updated_at: `2026-11-25 07:24 UTC`
- summary: `Discord 봇 프로세스가 품고 있는 명령 처리와 Worker 실행을 독립 Core 데몬으로 옮기고 자체 앱·Web UI·모바일·Discord를 그 클라이언트로 두는 구조를 설계 문서 하나로 정리한다. 코드와 기준 문서는 바꾸지 않고, 기준 문서 변경은 제안으로만 남긴다. 지금은 TODO 등록만 했고 설계 작성은 별도의 범위 승인 뒤에 시작한다.`
- source_command: `Owner 지시: Core 데몬 전환 설계 task 등록안 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `50cb38f` (등록 시점 main HEAD = origin/main) |
| 선행 조사 | 같은 세션의 읽기 전용 오픈소스 비교 조사(Dodaios `00bb8c9`, OpenClaw `4bb99fe`, OpenJarvis `ae36ac9`). 저장소 변경 없음 |
| 중복 task | `memory/tasks/`에서 Core 데몬, 게이트웨이, 자체 앱, WebSocket을 검색했고 Buzz/Nostr 관련 기록 외에는 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL`, `DOING` 상태 task 없음 |
| 승인 범위 | TODO 등록만. 설계 작성, Start, 기준 문서 수정, 코드 변경, 봇 재시작, push는 승인되지 않았다 |

## Owner 결정 (원문, task 등록 승인)

```text
[Manager 질문]
이 등록안대로 task-0245를 TODO로 등록할지(등록 승인), 고칠 곳이 있는지(수정 후 등록) 알려 주세요.

[Owner 답]
등록 승인
```

질문 바로 앞의 등록안은 이 기록의 범위안, 범위, 완료 조건과 같다. 그 등록안은 Owner가 전달한 검토 의견("Core 데몬 전환 방향을 설계 문서 task로 채택하는 것", "구현은 아직 시작하지 않습니다", "첫 구현부터 Discord를 제거하지 않는 것이 중요합니다")을 바탕으로 했고, master-plan에 방향을 기록하는 일은 설계 승인 뒤 별도 task로 두자는 추천을 포함했다.

## 범위안 (등록 시점, 설계 착수 전 범위 승인 필요)

결과물: `docs/jarvis-core-daemon-v0.1-design.md` 한 건. 담을 내용:

1. 목표와 비목표. Discord는 계속 병행하고, 이번에는 구현하지 않는다.
2. 현재 Discord 종속 지점을 기준 HEAD의 파일과 줄 근거로 정리한다(`_authorize_command` 인증 게이트, 진행 전달, 봇 프로세스 안의 Worker 스레드).
3. 데몬의 책임과 프로세스 모델: 감독, 단일 인스턴스, 크래시 후 복구.
4. 프로토콜: HTTP 명령(Preview/Confirm, idempotency key), WebSocket 이벤트(seq, 재연결), 오류 코드.
5. 인증과 기기 권한: 페어링, 토큰 해시 저장과 폐기, read·operate·approve scope, 127.0.0.1 바인드, 원격 접속 단계(Tailscale Serve).
6. 승인 체계: Discord ID에서 기기·scope·Confirm 문구로 승인 근거를 옮기는 방법, P2-4 불변식과 감사 기록 신원 정책의 선택지.
7. 작업 지속성: job 기록, Worker 잠금, stalled scan과 recover.
8. 기록 위치: 대화와 이벤트는 저장소 밖 SQLite, task 상태는 `memory/tasks/*.md`를 기준으로 유지.
9. 예산·사용량: task-0244 RunGate와 사용량 기록을 데몬 경로에서 같게 통과시키는 방법.
10. 기준 문서 변경안(제안만): SOP §10·§10.1, `SAFETY_KERNEL_PATHS`와 validator, master-plan(잠긴 기능, task-0038 판단), Console D1.
11. 단계 계획: S1 Worker 진행 상황의 읽기 전용 WebSocket 송출(Discord 병행) → Web UI → 승인 이전 → 모바일 읽기.
12. Owner 결정이 필요한 항목 목록과 참고 오픈소스 근거(커밋 고정).

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `docs/jarvis-core-daemon-v0.1-design.md`, 이 task 기록 |
| deny | 코드 전부, `AGENTS.md`, `docs/jarvis-multi-agent-sop-v0.1.md`, `docs/master-plan.md`, `docs/master-plan-history.md`, `docs/task-model.md`, `docs/codex-operating-rules.md`, 다른 task 기록, 봇 수정·재시작, 패키지·로컬 LLM 설치, 외부 네트워크 연결, `jarvis.bat`, `.env`, push |

## 완료 조건 (등록 시점)

- 설계 문서에 범위안 1~12가 모두 있다.
- 현재 코드에 관한 서술은 모두 기준 HEAD에서 확인한 파일과 줄을 근거로 든다.
- 미결정 항목은 Owner 결정 목록으로 분리돼 있다.
- 수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과한다.

## 예상 위험 (등록 시점)

- 설계가 SOP §10 승인 예외(Discord 봇 한정), safety kernel, 감사 신원 불변식, Console D1, master-plan 잠긴 기능에 닿으므로 제안이 기준 문서와 다를 수 있다. 이번 task는 제안까지만 하고 기준 문서는 바꾸지 않는다.
- 오픈소스 프로젝트는 빠르게 바뀌므로 근거는 조사 커밋에 고정한다.

## 다음 단계

Owner가 설계 범위를 승인하면 baseline을 정하고 설계 문서를 작성한다. 그 전에는 설계 작성, Start, 코드·기준 문서 변경을 하지 않는다.
