# task-0247-core-daemon-s1-prep-sop-kernel

- id: `task-0247-core-daemon-s1-prep-sop-kernel`
- title: `S1 사전 준비: SOP §10.1 worktree 경로 표기, 데몬 폴더 보호 목록 추가, S1 리스너 제한적 예외와 진행 이벤트 실패 원칙 명문화`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-25 15:59 UTC`
- updated_at: `2026-11-26 12:12 UTC`
- summary: `core-daemon-s1-sse-v0.1 착수 전제조건을 정리한다. SOP §10.1의 worktree 위치 행을 코드 기준으로 고치고, orchestrator/core-daemon/을 안전 핵심 경로 세 곳(SAFETY_KERNEL_PATHS, SAFETY_KERNEL_REQUIRED, SOP §10.1)에 더하고, §9 본문은 유지한 채 §10.1에 S1 SSE 리스너 하나만의 제한적 예외(127.0.0.1:8792, 크기 제한 메모리 버퍼)와 진행 이벤트 실패 원칙을 적는다. 코드 동작은 바꾸지 않는다. Owner 범위 승인 뒤 수정했고 Reviewer와 QA를 거친다.`
- completion_evidence: `candidate edcce0a642e4c3f0cbfd1e8bdbac154f598fe582 (retry 0, repair 0): Reviewer PASS (no findings); QA PASS in a fresh detached worktree (diff check, preflight, summary quotes, SOP validator, no-secrets, Worker smoke total=958 failed=0, Console self-test and smoke, intake smoke, Discord self-check suite, Radar, Studyroom and Research Council smoke, safety kernel 17 entries); Owner final approval`
- source_command: `Owner 지시: task-0247 등록 승인 (Claude Code 세션)`

## 등록 시 확인

| 항목 | 결과 |
| --- | --- |
| 기준 HEAD | `f70f161` (task-0246 DONE checkpoint, main. origin/main `50cb38f`보다 8커밋 앞섬, push 안 함) |
| 선행 작업 | task-0246 DONE. 같은 세션의 읽기 전용 S1 사전 조사 두 번(SOP §10.1·`SAFETY_KERNEL_PATHS`, 포트와 §9 경계)과 등록안 작성. 저장소 변경 없음 |
| 대기 중인 Worker task | `NEEDS_APPROVAL`, `DOING` 상태 task 없음 |
| 승인 범위 | TODO 등록과 로컬 checkpoint commit만. 문서·코드 수정, Start, S1 코드 구현, 봇 재시작, push는 승인되지 않았다 |

## 조사 근거 (등록 시점, main `f70f161`)

- `docs/jarvis-multi-agent-sop-v0.1.md:324`: worktree 위치 행은 `저장소 밖 C:\work\jarvis-core-worktrees\`다.
- `orchestrator/worker/claude_worker.py:44-47`: `WORKTREE_ROOT`는 `JARVIS_WORKTREE_ROOT`, 없으면 `REPO_ROOT.parent / "jarvis-core-worktrees"`다. `REPO_ROOT`는 `resolve()`로 구하므로 junction 경로로 열어도 실제 경로 기준이다. 지금 PC에서는 두 표기가 같은 폴더를 가리키지만 문서는 PC별 절대경로를 적고 있다. validator는 이 행을 검사하지 않는다.
- `claude_worker.py:173-189`: `SAFETY_KERNEL_PATHS` 16개. `adapters/discord/bot_minimal.py`는 이미 들어 있고 `orchestrator/core-daemon/`은 없다.
- `scripts/validate_multi_agent_sop.py:142-157, 1088-1120`: `SAFETY_KERNEL_REQUIRED` 16개. 최소 목록 포함, §10.1 행과 코드 목록 일치, 허용 경로 비중첩을 검사한다. 폴더가 실제로 있는지는 보지 않는다.
- `docs/jarvis-multi-agent-sop-v0.1.md:290-293` (§9): background execution 등은 별도 승인 전까지 금지이며 §10의 승인된 예외는 제외된다.
- `adapters/discord/bot_minimal.py:3734-3755`: 진행 줄 전송 실패는 예외 이름만 로그에 남기고 실행을 계속한다. SOP는 진입 명령 행에 "보고 실패는 실행에 영향 없음"으로 짧게, 팀장 문단(:349)에 최종 결과 알림의 같은 원칙을 적는다. 등록 시점 조사("최종 결과 알림에 대해서만")는 진입 명령 행을 놓쳤다.
- 포트: Console 기본 `8790`(`apps/jarvis-console/run_web_app.py:88`), `8791`은 Console README(:51)와 과거 QA가 대체 포트로 쓴다. 등록 시점 `netstat`에서 8790~8809 LISTEN 없음, 저장소에 `8792` 사용처 없음.

## Owner 결정 (원문, 등록 승인)

같은 세션에서 Owner가 결정 후보 5건과 등록안을 받고 보낸 메시지의 2·3절이다. 1절(작업 요약)은 이 기록에 옮기지 않았다.

```text
[Manager 질문]
결정 5건을 위 내용으로 확정하고 task-0247을 이 등록안대로 TODO로 등록할지, 고칠 곳을 알려 주실지 정해 주세요.

[Owner 답]
2. 내 생각 / assessment
등록 승인 권장
제안한 5건 모두 확정해도 좋겠습니다. 특히 §9 본문을 수정하지 않고 §10.1의 기존 예외 구조를 활용한 것은 적절합니다.
다만 등록 전에 한 가지를 보완했으면 합니다.
SSE 이벤트를 메모리 버퍼에만 보관한다고 했는데, 버퍼 크기와 초과 시 동작도 명시해야 합니다.
다음 조건을 추가하는 것을 권합니다.

* 메모리 버퍼는 크기 제한이 있는 bounded buffer로 운영
* 버퍼가 가득 차면 오래된 이벤트 또는 새 이벤트를 버리는 정책을 명시
* 이벤트 유실은 로그로만 남기고 Worker 실행에는 영향을 주지 않음
* 디스크 저장이나 무제한 메모리 누적은 금지

이것은 나중에 Worker 진행 이벤트가 급증하거나 SSE 클라이언트가 느리게 읽는 상황에서 중요합니다.
그 외에는 등록안에 동의합니다.
`master-plan.md`의 다음 패키지 ID를 변경하지 않는 것도 괜찮습니다. 사전 준비 task는 S1 패키지 자체가 아니라 S1 착수 전제조건이기 때문입니다.
3. 다음작업 어떻게하면 좋을지
5건의 Owner 결정을 확정하고, 버퍼 제한 조건만 보완한 뒤 task-0247을 TODO로 등록하는 것을 승인합니다.
등록 승인 범위는 다음과 같습니다.

1. 위 5건을 Owner 결정으로 기록
2. SSE 버퍼 크기 제한 및 overflow 정책 추가
3. 제안된 owned/deny 범위 유지
4. master-plan은 수정하지 않음
5. task-0247 기록만 TODO로 등록하고 로컬 checkpoint commit
6. push하지 않고 문서 수정이나 Start도 하지 않음

task 등록이 끝나면 별도로 보고받고, 그때 실제 문서·보호 목록 변경 범위를 승인하면 됩니다.
중요한 경계: 이번 승인은 사전 준비 task의 등록 승인이지, task-0247의 구현 범위 승인이나 S1 코드 구현 승인은 아닙니다.
```

## Owner 결정 (확정 5건, 위 원문에 따름)

| # | 항목 | 결정 |
| --- | --- | --- |
| 1 | S1 SSE 리스너와 §9 | §9 본문과 금지는 그대로 둔다. §10.1에 S1 task(`core-daemon-s1-sse-v0.1`) 승인 범위 안의 리스너 하나만 제한적 예외로 적는다 |
| 2 | 데몬 폴더 | `orchestrator/core-daemon/`. 끝이 `/`라 그 아래 전체가 안전 핵심 경로다 |
| 3 | 보호 목록 | `SAFETY_KERNEL_PATHS`, `SAFETY_KERNEL_REQUIRED`, SOP §10.1 안전 핵심 경로 행 세 곳에 함께 더한다(16개 → 17개) |
| 4 | SSE 포트 | `8792`. 실제로 쓰기 직전의 점유 확인은 S1 구현에 둔다 |
| 5 | 봇 재시작 | Owner가 따로 승인하고 직접 수행한다 |

이 결정은 S1 코드 구현이나 task-0247 구현 범위를 승인하지 않는다.

## 범위안 (등록 시점, 수정 전 범위 승인 필요)

방식: 수동 SOP(사전 점검 → self-review → Reviewer → QA). 대상 파일 대부분이 안전 핵심 경로라 Worker 파이프라인으로는 하지 않는다.

1. `docs/jarvis-multi-agent-sop-v0.1.md` §10.1만
   - worktree 위치 행: "저장소 밖, 저장소 상위 폴더의 `jarvis-core-worktrees`(`JARVIS_WORKTREE_ROOT`로 바꿀 수 있음)"처럼 코드 기준으로 적는다. PC별 절대경로를 적지 않는다.
   - 안전 핵심 경로 행: `orchestrator/core-daemon/`을 더한다.
   - S1 이벤트 리스너 행(새로 둠, §9의 제한적 예외):
     - §9의 금지는 그대로 유지하고, S1 task의 Owner 승인 범위 안에서 리스너 하나만 허용한다.
     - 형태: Discord 봇 프로세스 안에서 `127.0.0.1:8792`에만 바인드하는 표준 라이브러리 SSE 리스너 하나. 이미 일어난 진행 이벤트를 읽기 전용으로 내보낸다.
     - 금지: 명령 수신, 승인 처리, Worker·팀장·git 실행, 디스크 저장.
     - 버퍼: 크기 제한이 있는 메모리 버퍼(bounded buffer)만 쓴다. 가득 차면 가장 오래된 이벤트를 버린다(재연결 클라이언트는 `seq` 공백으로 유실을 안다). 연결별 송신 대기에도 상한을 두고, 넘은 연결은 끊는다(클라이언트는 `Last-Event-ID`로 다시 붙는다). 무제한 메모리 누적과 디스크 저장은 금지다. 상한 값(등록안: 전체 이벤트 1,000개, 연결별 대기 100개, 동시 연결 4개)은 범위 승인 때 확정한다.
     - 보장: 이벤트를 넣거나 보내다 실패하거나 버려도 로그만 남기고, Worker 실행, Reviewer·QA 판정, 반영, task 기록은 바뀌지 않는다. 버퍼에 넣는 일은 막히지 않는다(Worker 스레드를 기다리게 하지 않는다).
     - 확장: 리스너를 더 두거나 범위를 넓히려면 새 Owner 승인과 이 행의 갱신이 필요하다.
   - 진행 이벤트 실패 원칙: 지금 Discord 진행 줄 전송 실패가 실행을 막지 않는다는 원칙(`bot_minimal.py:3750-3753`)을 §10.1에 적는다.
2. `orchestrator/worker/claude_worker.py`: `SAFETY_KERNEL_PATHS`에 `orchestrator/core-daemon/` 한 개와 그 주석만 더한다.
3. `scripts/validate_multi_agent_sop.py`: `SAFETY_KERNEL_REQUIRED`에 같은 항목 한 개만 더한다.
4. `adapters/discord/README.md:124`: 옛 worktree 경로 표기를 고친다(선택).
5. `docs/master-plan-history.md`: 끝에 결정 항목 한 줄을 붙인다.

## 범위 (등록 시점 예정, 범위 승인 때 확정)

| 구분 | 경로 |
| --- | --- |
| owned | `docs/jarvis-multi-agent-sop-v0.1.md`(§10.1만), `orchestrator/worker/claude_worker.py`(`SAFETY_KERNEL_PATHS`와 그 주석만), `scripts/validate_multi_agent_sop.py`(`SAFETY_KERNEL_REQUIRED`만), `adapters/discord/README.md`(선택), `docs/master-plan-history.md`, 이 task 기록 |
| deny | `adapters/discord/bot_minimal.py`, `orchestrator/core-daemon/` 생성과 그 안의 코드, `docs/master-plan.md`, SOP §9 본문, `orchestrator/audit-chain/`(감사 스키마), P2-4 불변식, Console, `scripts/discord_bot_service.ps1`, 다른 task 기록, 기존 안전 핵심 항목 삭제, 회귀 테스트 약화, 봇 실행·재시작, 패키지 설치, 외부 네트워크 연결, `jarvis.bat`, `.env`, push |

## 완료 조건 (등록 시점)

- 안전 핵심 경로 세 곳이 같은 17개(기존 16개 + `orchestrator/core-daemon/`)를 담고 validator가 PASS다.
- SOP §9 본문은 바뀌지 않았고, §10.1의 S1 리스너 행이 범위안 1의 다섯 항목(제한적 예외, 형태, 금지, 버퍼, 보장)과 확장 조건을 담는다.
- worktree 위치 행이 코드(`REPO_ROOT.parent / "jarvis-core-worktrees"`, `JARVIS_WORKTREE_ROOT`)와 일치하고 PC별 절대경로가 없다.
- 코드 동작은 바뀌지 않는다(목록 상수 한 개씩만 늘어난다). 감사 스키마와 P2-4 불변식, `jarvis.bat`, `.env`는 바뀌지 않는다.
- 수동 SOP(사전 점검 → self-review → Reviewer → QA)를 통과하고, QA는 Worker smoke, SOP validator, Console `--self-test`·smoke, Discord `--self-check-suite`, `check_no_secrets`를 포함한다.

## 예상 위험 (등록 시점)

- `claude_worker.py`와 validator는 안전 핵심 경로라 수동 SOP로만 바꾼다.
- 세 곳 중 하나라도 빠지면 validator가 실패한다(의도한 강제 장치).
- §10.1 예외 행이 S1 구현 승인처럼 읽히지 않도록, 효력이 S1 task의 Owner 승인 범위 안에서만 생긴다고 적어야 한다.
- validator가 §10.1 표 형식을 파싱하므로 새 행이 표를 깨면 실패한다.

## 다음 단계 (등록 시점)

Owner가 범위를 승인하면 baseline을 정하고 저장소 밖 worktree에서 수정한다. 그 전에는 Start, 문서·코드 변경을 하지 않는다. master-plan의 다음 패키지 ID(`core-daemon-s1-sse-v0.1`)는 바꾸지 않는다.

## Owner 결정 (원문, 범위 승인)

```text
[Manager 질문]
task-0247 범위안을 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요.

[Owner 답]
범위 승인
```

## 기준선

- baseline: `c4ee574` (task-0247 TODO 등록, main)
- worktree: 저장소 밖 `jarvis-core-worktrees/task-0247-core-daemon-s1-prep`
- branch: `work/task-0247-core-daemon-s1-prep`

## Start

worktree에서 Console 모듈의 `preview_task_transition`(action `start`, TODO → DOING, 실행 없음)을 확인한 뒤 `confirm_task_transition`에 `START TASK`로 Confirm했다. 서버는 띄우지 않았다.

## 구현

- `docs/jarvis-multi-agent-sop-v0.1.md` (§10.1만, §9 본문은 그대로)
  - 머리말 문단: task-0247 Owner 승인이 데몬 폴더와 S1 리스너 예외 행을 더했다는 문장.
  - 안전 핵심 경로 행: `orchestrator/core-daemon/`을 더했다(17개).
  - worktree 위치 행: PC별 절대경로를 지우고 코드 기준(상위 폴더의 `jarvis-core-worktrees`, `JARVIS_WORKTREE_ROOT`, `resolve()`, `worktree_inside_repo`)으로 적었다. 코드 위치 칸에 `_ensure_outside_repo`를 더했다.
  - S1 이벤트 리스너 행(새로 둠): 제한적 예외, S1 task 승인 전 효력 없음, 형태, 금지, 버퍼(상한 값과 overflow 동작), 보장, 확장 조건, 봇 재시작.
  - 진행 보고 문단(새로 둠): 진행 줄 전송 실패는 실행을 막지 않는다는 원칙(`bot_minimal._make_progress`). 새 원칙이 아니라 같은 표 진입 명령 행의 "보고 실패는 실행에 영향 없음"을 풀어 적은 것이다.
- `orchestrator/worker/claude_worker.py`: `SAFETY_KERNEL_PATHS`에 `orchestrator/core-daemon/` 한 개와 주석 두 줄만 더했다. 다른 코드는 바꾸지 않았다.
- `scripts/validate_multi_agent_sop.py`: `SAFETY_KERNEL_REQUIRED`에 같은 항목 한 개만 더했다.
- `adapters/discord/README.md`: 3항의 옛 worktree 경로 표기를 코드 기준으로 고쳤다.
- `docs/master-plan-history.md`: 끝에 `[2026-11-25 Owner 결정]` 항목 한 줄을 붙였다.
- Manager 해석 1: 범위 승인 원문은 "범위 승인" 한 마디라 등록된 범위안을 그대로 승인한 것으로 읽었다. 그래서 등록안의 버퍼 상한 값(전체 1,000개, 연결별 100개, 동시 연결 4개)을 확정 값으로 적었다.
- Manager 해석 2: 등록안에서 "선택"이었던 `adapters/discord/README.md` 수정도 승인된 범위안에 있어 포함했다.
- 코드 동작, `bot_minimal.py`, `orchestrator/core-daemon/`(만들지 않음), `docs/master-plan.md`, 감사 스키마, Console, `scripts/discord_bot_service.ps1`, `jarvis.bat`, `.env`는 바꾸지 않았다.

## Self-review

Owner가 `/jarvis-self-review task-0247-core-daemon-s1-prep-sop-kernel c4ee5742002c214d2ce4f4f34b4741a9621c9426`를 실행했다. read-only self-reviewer가 minor 지적 2건을 냈다. Reviewer 판정이 아니다. 2건 모두 고쳤다.

| # | 지적 | 처리 |
| --- | --- | --- |
| 1 | §10.1 S1 리스너 행과 A12의 "상한을 넘는 새 연결은 끊는다"는 등록안에 없던 동작이라 승인 범위보다 넓게 읽힌다 | 고침. §10.1 행과 A12에서 그 구절을 빼고 "동시 연결 상한을 넘는 새 연결의 처리는 S1 task가 정한다"로 바꿨다. 동시 연결 4개 상한 값은 등록안 그대로 남겼다 |
| 2 | 진행 줄 실패 원칙이 §10.1 진입 명령 행에 이미 짧게 있는데, 기록과 새 문단이 이를 처음 적는 것처럼 읽힌다 | 고침. SOP 진행 보고 문단과 구현 절에 진입 명령 행의 "보고 실패는 실행에 영향 없음"을 풀어 쓴 것이라고 적고, 조사 근거의 서술도 바로잡았다 |

## Implementer 검증 (작업 트리, candidate 전)

- `claude_worker.SAFETY_KERNEL_PATHS`는 17개다. `in_safety_kernel`은 `orchestrator/core-daemon/server.py`와 대소문자·역슬래시가 다른 `Orchestrator\Core-Daemon`을 안전 핵심으로 보고, `orchestrator/core-daemonx.py`는 보지 않는다.
- 이 worktree에서 읽은 `WORKTREE_ROOT`는 `<worktrees 폴더>/jarvis-core-worktrees`다. worktree 체크아웃은 저장소 폴더 자체가 worktrees 폴더 안에 있기 때문이다. 이는 §10.1 행의 "저장소 폴더와 같은 상위 폴더"와 맞는다. main 체크아웃 기준 값은 등록 시점 조사 근거와 같다.
- SOP §10.1에 PC별 절대경로 `C:\work`가 남지 않았다.

## 사전 점검 (staged, candidate 전, Self-review 반영 뒤 다시 실행)

| 검사 | 결과 |
| --- | --- |
| `scripts/check_task_record.py --require-quotes` | PASS (staged 파일 6개) |
| `git diff --cached --check` | 출력 없음 |
| `scripts/check_no_secrets.py` | PASS |
| `scripts/validate_multi_agent_sop.py` | PASS |
| `orchestrator/worker/run_smoke_tests.py` | rc=0, total=958 failed=0 |
| Console `--self-test`, Console smoke | rc=0, rc=0 |
| Discord `--self-check-suite` | rc=0 |

## Manager 요약

각 행의 "출처" 칸이 인용한 원문 블록의 제목이다. 인용은 그 블록의 문장을 그대로 옮겼고, 해석은 오른쪽 칸에만 적는다.

| # | 출처 | 원문 인용 | Manager 해석과 충족 |
| --- | --- | --- | --- |
| A1 | Owner 결정 (원문, 등록 승인) | "[Manager 질문]" | 블록 구분 라벨이다. 조건이 아니며, 범위 승인 블록의 같은 라벨에도 해당한다 |
| A2 | Owner 결정 (원문, 등록 승인) | "결정 5건을 위 내용으로 확정하고 task-0247을 이 등록안대로 TODO로 등록할지, 고칠 곳을 알려 주실지 정해 주세요." | A20 답의 질문 |
| A3 | Owner 결정 (원문, 등록 승인) | "[Owner 답]" | 블록 구분 라벨이다. 조건이 아니며, 범위 승인 블록의 같은 라벨에도 해당한다 |
| A4 | Owner 결정 (원문, 등록 승인) | "내 생각 / assessment" | Owner 메시지의 절 제목이다. 조건이 아니다 |
| A5 | Owner 결정 (원문, 등록 승인) | "등록 승인 권장" | A20의 등록 승인과 같은 뜻이다 |
| A6 | Owner 결정 (원문, 등록 승인) | "제안한 5건 모두 확정해도 좋겠습니다." | 확정 5건 표로 기록했다. SOP §10.1 S1 리스너 행과 안전 핵심 경로 행에 반영했다 |
| A7 | Owner 결정 (원문, 등록 승인) | "특히 §9 본문을 수정하지 않고 §10.1의 기존 예외 구조를 활용한 것은 적절합니다." | §9 본문은 바꾸지 않았고 예외는 §10.1 행에만 두었다 |
| A8 | Owner 결정 (원문, 등록 승인) | "다만 등록 전에 한 가지를 보완했으면 합니다." | A9~A14의 버퍼 조건을 뜻한다 |
| A9 | Owner 결정 (원문, 등록 승인) | "SSE 이벤트를 메모리 버퍼에만 보관한다고 했는데, 버퍼 크기와 초과 시 동작도 명시해야 합니다." | §10.1 S1 리스너 행의 버퍼 항목에 상한 값과 초과 시 동작을 적었다 |
| A10 | Owner 결정 (원문, 등록 승인) | "다음 조건을 추가하는 것을 권합니다." | A11~A14를 모두 반영했다 |
| A11 | Owner 결정 (원문, 등록 승인) | "메모리 버퍼는 크기 제한이 있는 bounded buffer로 운영" | 전체 1,000개, 연결별 100개, 동시 연결 4개 상한으로 적었다 |
| A12 | Owner 결정 (원문, 등록 승인) | "버퍼가 가득 차면 오래된 이벤트 또는 새 이벤트를 버리는 정책을 명시" | 가장 오래된 이벤트를 버리는 정책으로 정했다. 연결별 대기가 넘친 연결은 끊는다(등록안 그대로). 동시 연결 상한을 넘는 새 연결의 처리는 등록안에 없어 S1 task에 남겼다 |
| A13 | Owner 결정 (원문, 등록 승인) | "이벤트 유실은 로그로만 남기고 Worker 실행에는 영향을 주지 않음" | 보장 항목과 진행 보고 문단에 적었다 |
| A14 | Owner 결정 (원문, 등록 승인) | "디스크 저장이나 무제한 메모리 누적은 금지" | 금지 항목과 버퍼 항목에 적었다 |
| A15 | Owner 결정 (원문, 등록 승인) | "이것은 나중에 Worker 진행 이벤트가 급증하거나 SSE 클라이언트가 느리게 읽는 상황에서 중요합니다." | 조건의 이유다. 느린 연결은 연결별 상한으로 끊는다 |
| A16 | Owner 결정 (원문, 등록 승인) | "그 외에는 등록안에 동의합니다." | 나머지 등록안을 그대로 썼다 |
| A17 | Owner 결정 (원문, 등록 승인) | "`master-plan.md`의 다음 패키지 ID를 변경하지 않는 것도 괜찮습니다." | `docs/master-plan.md`는 바꾸지 않았다 |
| A18 | Owner 결정 (원문, 등록 승인) | "사전 준비 task는 S1 패키지 자체가 아니라 S1 착수 전제조건이기 때문입니다." | A17의 이유다. S1 코드는 만들지 않았다 |
| A19 | Owner 결정 (원문, 등록 승인) | "다음작업 어떻게하면 좋을지" | Owner 메시지의 절 제목이다. 조건이 아니다 |
| A20 | Owner 결정 (원문, 등록 승인) | "5건의 Owner 결정을 확정하고, 버퍼 제한 조건만 보완한 뒤 task-0247을 TODO로 등록하는 것을 승인합니다." | 등록 승인. `c4ee574`로 TODO 등록했다 |
| A21 | Owner 결정 (원문, 등록 승인) | "등록 승인 범위는 다음과 같습니다." | A22~A27이다 |
| A22 | Owner 결정 (원문, 등록 승인) | "위 5건을 Owner 결정으로 기록" | "Owner 결정 (확정 5건)" 절에 기록했다 |
| A23 | Owner 결정 (원문, 등록 승인) | "SSE 버퍼 크기 제한 및 overflow 정책 추가" | 등록안과 §10.1 행에 넣었다 |
| A24 | Owner 결정 (원문, 등록 승인) | "제안된 owned/deny 범위 유지" | 변경 파일은 owned 6개뿐이다 |
| A25 | Owner 결정 (원문, 등록 승인) | "master-plan은 수정하지 않음" | 등록과 이번 수정 모두 `docs/master-plan.md`를 바꾸지 않았다 |
| A26 | Owner 결정 (원문, 등록 승인) | "task-0247 기록만 TODO로 등록하고 로컬 checkpoint commit" | 등록 commit `c4ee574`는 이 기록 한 파일만 담았다 |
| A27 | Owner 결정 (원문, 등록 승인) | "push하지 않고 문서 수정이나 Start도 하지 않음" | 등록 때는 지켰다. 문서 수정과 Start는 범위 승인(A31) 뒤에 했다. push는 하지 않는다 |
| A28 | Owner 결정 (원문, 등록 승인) | "task 등록이 끝나면 별도로 보고받고, 그때 실제 문서·보호 목록 변경 범위를 승인하면 됩니다." | 등록 결과를 보고한 뒤 범위 승인을 받았다 |
| A29 | Owner 결정 (원문, 등록 승인) | "중요한 경계: 이번 승인은 사전 준비 task의 등록 승인이지, task-0247의 구현 범위 승인이나 S1 코드 구현 승인은 아닙니다." | S1 코드 구현은 하지 않았고, §10.1 S1 리스너 행에도 S1 task 승인 전 효력이 없다고 적었다 |
| A30 | Owner 결정 (원문, 범위 승인) | "task-0247 범위안을 지금 승인할지(범위 승인), 나중에 할지(나중에) 알려 주세요." | A31 답의 질문 |
| A31 | Owner 결정 (원문, 범위 승인) | "범위 승인" | 등록된 범위안 전체 승인으로 읽었다(구현 절 Manager 해석 1·2). 코드 구현, 봇 재시작, push는 포함하지 않는다 |
| A32 | Owner 결정 (원문, 최종 승인) | "task-0247을 최종 승인할지(승인), 보류할지(보류) 알려 주세요." | A33 답의 질문. Reviewer PASS와 QA PASS 뒤에 물었다 |
| A33 | Owner 결정 (원문, 최종 승인) | "승인" | 최종 승인. Complete와 main ff-only 반영까지이며, push, 봇 재시작과 S1 코드 구현은 포함하지 않는다 |

## Reviewer (candidate `edcce0a642e4c3f0cbfd1e8bdbac154f598fe582`)

- 판정: PASS, findings 없음.
- Reviewer가 스스로 밝힌 이탈 4건: 허용 형식 밖의 읽기 전용 git 명령을 썼다(`git grep`에서 `\|`로 패턴을 합침 2건, baseline 해시 대상 `git show` 1건, 경로 없는 `git diff` 1건). 모두 읽기만 했고 판정 근거에는 영향이 없다.

## QA 결과 (candidate `edcce0a642e4c3f0cbfd1e8bdbac154f598fe582`)

- 저장소 밖 새 detached worktree를 candidate에 두고 돌렸다. HEAD는 candidate였고, 실행 전 작업 트리는 깨끗했다. baseline 대비 변경 파일은 6개로 owned 범위 안이었고, `jarvis.bat`은 트리에 없었다.
- 모두 통과했다.
  - `git diff --check`, 사전 점검 `--require-quotes` PASS, `check_summary_quotes` ALL_QUOTED, SOP validator PASS, `check_no_secrets.py` PASS
  - Worker smoke total=958 failed=0
  - Console `--self-test` rc=0, Console smoke rc=0, discord-intake smoke rc=0, Discord `--self-check-suite` rc=0, Daily AI Radar smoke rc=0, Studyroom smoke rc=0, Research Council smoke rc=0
- `SAFETY_KERNEL_PATHS`는 17개이고 `orchestrator/core-daemon/` 아래 경로를 안전 핵심 경로로 판정했다.
- 실행 뒤 QA worktree에는 gitignore 대상인 Research Council smoke 산출물(`apps/research-council/artifacts/`)만 남았고, worktree와 함께 지웠다.
- 실제 `claude` 호출, 봇 실행·재시작, 외부 연결, push, main 반영은 하지 않았다.
- QA 판정: PASS. Docs는 `not_required`(결과물 자체가 문서와 보호 목록이다).

## Owner 결정 (원문, 최종 승인)

```text
[Manager 질문]
task-0247을 최종 승인할지(승인), 보류할지(보류) 알려 주세요.

[Owner 답]
승인
```

## Complete

Owner 최종 승인에 따라 Record Completion Evidence로 completion_evidence를 남겼다(Preview 확인 뒤 Confirm). 이어서 Console Complete Preview(DOING → DONE)를 확인하고 `COMPLETE TASK`로 Confirm했다. 서버는 띄우지 않았고, worktree에서 Console 모듈의 같은 Preview·Confirm 함수를 불렀다. 이 기록 한 파일을 DONE checkpoint로 커밋하고 main에 ff-only로 반영한다. push, 봇 재시작과 S1 코드 구현은 하지 않는다.
