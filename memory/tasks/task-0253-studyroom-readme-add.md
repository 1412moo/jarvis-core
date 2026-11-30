# task-0253-studyroom-readme-add

- id: `task-0253-studyroom-readme-add`
- title: `studyroom: Studyroom README 끝에 "예산 실사용 확인" 한 줄 추가`
- status: `CLOSED`
- closed_reason: `Owner closed the task-0252 live bot check goal task without running it.`
- repo: `jarvis-core`
- created_at: `2026-11-29 11:56 UTC`
- updated_at: `2026-11-30 08:12 UTC`
- summary: `목표 goal-20261129-115130-773 T1: Owner 목표에 따라 apps/studyroom/README.md 마지막 줄(스모크 테스트 코드 블록) 뒤에 "예산 실사용 확인"이라는 문장 한 줄을 넣는다. 다른 내용은 바꾸지 않는다. Owner 결정으로 보류(2026-11-30): task-0253은 task-0252의 실제 봇 확인을 위해 만든 목표 task다. 실제 실행 및 AI 호출은 하지 않고 종료하기로 결정했다. 재개 조건: 없음. Hold 처리 후 바로 Close한다.`
- source_command: `/task`
- goal_id: `goal-20261129-115130-773`
- goal_task: `T1`
- goal_plan_sha256: `80c798c4949d1d3bb9a4397827f89206f64a0a983d7ee2f0457f691e7c35d94e`

## 목표 지시 묶음 (task-0229)

`/goal <goal-id> approve`가 승인한 계획에서 옮겨 쓴 실행 입력이다. `/go`가 이 블록을 읽어 Worker와 Reviewer에게 전달하므로 손으로 고치지 않는다. 고치면 `brief_sha256`이 맞지 않아 실행을 거절한다.

```json
{
  "goal_id": "goal-20261129-115130-773",
  "goal_task": "T1",
  "plan_sha256": "80c798c4949d1d3bb9a4397827f89206f64a0a983d7ee2f0457f691e7c35d94e",
  "approval_command": "/goal goal-20261129-115130-773 approve",
  "goal": "apps/studyroom/README.md 끝에 \"예산 실사용 확인\" 한 줄 추가",
  "title": "Studyroom README 끝에 \"예산 실사용 확인\" 한 줄 추가",
  "purpose": "Owner 목표에 따라 apps/studyroom/README.md 마지막 줄(스모크 테스트 코드 블록) 뒤에 \"예산 실사용 확인\"이라는 문장 한 줄을 넣는다. 다른 내용은 바꾸지 않는다.",
  "worker_request": "apps/studyroom/README.md 맨 끝(마지막 코드 블록 뒤)에 빈 줄 하나를 두고 \"예산 실사용 확인\" 한 줄을 추가하고, 다른 내용은 바꾸지 말 것.",
  "acceptance": [
    "apps/studyroom/README.md의 마지막 비어 있지 않은 줄이 정확히 \"예산 실사용 확인\"이다",
    "git diff에서 이 파일의 변경은 추가된 줄뿐이고 기존 줄은 그대로다",
    "apps/studyroom/README.md 말고 바뀐 파일이 없다",
    "python -B apps/studyroom/run_smoke_tests.py가 통과한다"
  ],
  "paths": [
    "apps/studyroom/README.md"
  ],
  "brief_sha256": "985be72741117dd4b81041ad0a64204d201034ecc768d7627f5c6803d6ccde56"
}
```
