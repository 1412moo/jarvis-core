# Daily AI Radar Report

## Executive Summary

- Radar date: 2026-11-14
- Items reviewed: 1
- Candidate count: 1
- Human approval required count: 1
- Recommended next action: Review high-risk candidates with a human before implementation planning.
- Safety note: This report is a deterministic local summary of curated metadata, not implementation approval or verified external research.

## Candidate Highlights

| ID | Topic | Area | Relevance | Risk | Recommendation |
| --- | --- | --- | --- | --- | --- |
| `radar-001` | Manager 전담 오케스트레이션과 Director의 역할 경계 | `orchestration` | 4 | 4 | `NEEDS_HUMAN_REVIEW` |

## Candidate Details

### radar-001

- What changed: Manager만 Worker orchestration 책임을 갖고, work package, dependency, file ownership, Worker 생성·배정·순서, retry·repair와 실제 Git evidence 대조를 관리합니다. Director는 Manager의 계획과 최종 결과를 평가하고 Owner에게 최종 Director Report 한 번만 제출하며, Worker의 assignment, 순서, retry 또는 repair를 직접 결정하지 않습니다. Director가 Manager의 확정된 assignment plan을 기계적으로 실행하는 fallback은 작업 생성 위치만 바꾸며 orchestration 판단 책임은 Manager에 남습니다.
- Why it matters for Jarvis: The curated metadata appears closely related to Jarvis memory, skills, orchestration, evaluation, safety, or self-improvement goals.
- Evidence reference: `studyroom:learn-manager-orchestration`
- Claimed capability: 오케스트레이션 책임과 평가 책임을 서로 다른 역할에 나눕니다. budget 안의 처리는 Manager가 Owner 개입 없이 수행하고, budget이 소진됐으면 Manager → Director로 escalation하며, budget 증액은 Owner만 결정합니다.
- Scores: relevance_to_jarvis=4, implementation_effort=4, risk=4, urgency=3, maturity=2
- Risk: High (4/5). Treat this as review-only until human approval and any needed Research Council analysis are complete.
- Suggested next step: Run human policy or security review before any implementation task is created.
- Human approval required: yes
- Recommendation: `NEEDS_HUMAN_REVIEW`

## Watch / Ignored Items

- No items were classified as `WATCH` or `IGNORE`.

## Unknowns

- Whether manually supplied metadata represents a current real-world release, discussion, or fixture is outside this renderer.
- Whether candidates have enough evidence for adoption requires separate review.
- Security, permission, autonomy, or orchestration risk requires human approval before implementation.

## Governance Notes

- This report is not implementation approval.
- Human approval is required before code changes.
- Vendor claims are treated as unverified until reviewed.
- Full source bodies are not stored by this v0.2 renderer.
- No web crawling, scheduler, LLM/API call, task creation, commit, push, or live agent integration is performed by this renderer.
