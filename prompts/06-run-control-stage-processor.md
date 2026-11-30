/bmad-build review thorough

# Task 6: Run control, the Stage base and the processor stage

Intent: do task 6 of `.kiro/specs/build-a-pipeline-library-with/tasks.md`, and only task 6.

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
- Subagents are allowed for this build.
- Follow bmad-build's own workflow; do not load other workflow skills, such as superpowers.
- bmad-build's own files in `_bmad-output/` are not project files: the file rule of design §3.3 does not apply to them.
- `Stage`, `_call` and `RunControl` are the base that tasks 7–10 build on: the feeder, splitter and collector stages (design §6.3, §6.4) and the pipeline run (§5.2) use them as design §6.1 and §6.5 define. The plan checks that the base fits those uses; the build implements only what task 6 lists.
- The local commit at the end of the build, after the review, is allowed. Do not push.

Done when step 6.4 passes and the boxes of task 6 in tasks.md are ticked. At the end, report as the "Required report" of implementation-rules.md asks.
