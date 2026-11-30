/bmad-build review quick

# Task 4: Span names, outer spans, carrier and call spans in `_tracing`

Intent: do task 4 of `.kiro/specs/build-a-pipeline-library-with/tasks.md`, and only task 4.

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
- The local commit at the end of the build is allowed. Do not push.

Done when step 4.4 passes and the boxes of task 4 in tasks.md are ticked. At the end, report as the "Required report" of implementation-rules.md asks.
