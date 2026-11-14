# task-0231-studyroom-learn-tab-manager-1-add

- id: `task-0231-studyroom-learn-tab-manager-1-add`
- title: `studyroom: Studyroom Learn 탭에 Manager 전담 오케스트레이션 학습 주제 1건 추가`
- status: `DONE`
- repo: `jarvis-core`
- created_at: `2026-11-14 05:34 UTC`
- updated_at: `2026-11-14 05:58 UTC`
- summary: `목표 goal-20261114-051510-601 T1: Jarvis Multi-Agent SOP에서 Manager만 Worker 배정·순서·repair를 맡고 Director는 평가만 한다는 역할 분리를 학습 주제와 퀴즈로 정리한다.`
- source_command: `/task`
- goal_id: `goal-20261114-051510-601`
- goal_task: `T1`
- goal_plan_sha256: `ea837bc6faff8e657e6f0d80fe3902c45db2c81d33f59e1d9e9e70169faffcb3`
- execution_candidate: `true`
- execution_request: `{"action":"claude_worker_pipeline","execution_type":"claude_worker","requested_at":"2026-11-14 05:58 UTC","result_type":"execution_request","source":"/go","target":"studyroom_content","task_id":"task-0231-studyroom-learn-tab-manager-1-add"}`
- execution_result: `{"action":"claude_worker_pipeline","error_reason":"","executed":true,"execution_type":"claude_worker","result_type":"execution_result","success":true,"task_id":"task-0231-studyroom-learn-tab-manager-1-add"}`
- executed: `true`
- success: `true`
- dry_run: `false`
- execution_updated_at: `2026-11-14 05:58 UTC`
- execution_summary: `worker candidate 69cb276 accepted by the Owner after QA, Reviewer not called again`

## 목표 지시 묶음 (task-0229)

`/goal <goal-id> approve`가 승인한 계획에서 옮겨 쓴 실행 입력이다. `/go`가 이 블록을 읽어 Worker와 Reviewer에게 전달하므로 손으로 고치지 않는다. 고치면 `brief_sha256`이 맞지 않아 실행을 거절한다.

```json
{
  "goal_id": "goal-20261114-051510-601",
  "goal_task": "T1",
  "plan_sha256": "ea837bc6faff8e657e6f0d80fe3902c45db2c81d33f59e1d9e9e70169faffcb3",
  "approval_command": "/goal goal-20261114-051510-601 approve",
  "goal": "Studyroom 콘텐츠 하나를 만들고, 그 내용을 다룬 Daily AI Radar 요약을 이어서 만들어줘",
  "title": "Studyroom Learn 탭에 Manager 전담 오케스트레이션 학습 주제 1건 추가",
  "purpose": "Jarvis Multi-Agent SOP에서 Manager만 Worker 배정·순서·repair를 맡고 Director는 평가만 한다는 역할 분리를 학습 주제와 퀴즈로 정리한다.",
  "worker_request": "apps/studyroom/content/learn.json 끝에 id learn-manager-orchestration 항목 하나를 기존 스키마대로 추가하고, Manager 전담 Worker 오케스트레이션과 Director 역할 경계를 설명과 퀴즈로 담아라.",
  "acceptance": [
    "learn.json에 id가 learn-manager-orchestration인 항목이 정확히 1개 추가되어 있다",
    "새 항목에 id, title, developer_explanation, beginner_explanation, jarvis_example, quiz 키가 모두 있다",
    "quiz에 question, options, answer를 갖춘 문항이 1개 이상 있다",
    "기존 learn 항목은 바뀌지 않았다",
    "python -B apps/studyroom/run_smoke_tests.py가 통과한다"
  ],
  "paths": [
    "apps/studyroom/content/learn.json"
  ],
  "brief_sha256": "651dd8a2d1877f39a8dc52101fd7a02ef862988b7856145bdac51ccaf545007a"
}
```
