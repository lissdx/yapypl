/bmad-build review quick

# Task 1: Lay out the approved structure, tooling and entry points

Intent: do task 1 of `.kiro/specs/build-a-pipeline-library-with/tasks.md`, and only task 1. Task 1 is one goal: keep all of its subtasks in one plan.

Read first:
@.kiro/steering/architecture.md
@.kiro/steering/python.md
@.kiro/steering/implementation-rules.md
@.kiro/specs/build-a-pipeline-library-with/requirements.md
@.kiro/specs/build-a-pipeline-library-with/design.md
@.kiro/specs/build-a-pipeline-library-with/tasks.md
@docs/PROJECT_MAP.md

These seven files are the approved spec and the project rules. List all seven in the plan's `context:`, so that the implementer and the reviewers read them directly.

Facts for this build:
- This work belongs to no BMad initiative.
- Subagents are allowed for this build.
- Follow bmad-build's own workflow; do not load other workflow skills, such as superpowers.
- bmad-build's own files in `_bmad-output/` are not project files: the file rule of design §3.3 and the `git status` check of step 1.5 do not apply to them.
- The local commit at the end of the build is allowed. Do not push.

Done when step 1.5 passes and the boxes of task 1 in tasks.md are ticked. At the end, report as the "Required report" of implementation-rules.md asks.
