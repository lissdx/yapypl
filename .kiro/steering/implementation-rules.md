# Implementation Agent Rules

Apply these rules within the authorized task. Settled task/design decisions need no new approval. When a new decision is required, pause only the affected change, explain the constraint and viable options, and ask. Continue independent, authorized work.

## Rules

1. **Implement accepted decisions.** Follow the accepted task, design, contracts and repository conventions; use examples consistent with them. If no design exists, use the task and applicable repository instructions; do not require a new document to proceed. Implementation difficulty or compatibility with existing code does not authorize changing the design. New conventions, design conflicts and code relocation require a decision. Preserve supplier-managed structure unless authorized.

2. **Give each concept one owner.** Before creating an owner, search the design, code, contracts and relevant producers/consumers for the same knowledge, including files and formats. Use an assigned owner even if it has no code yet; otherwise create a local owner within scope. A private helper is not itself a new convention. Unresolved shared ownership or a new shared format requires a decision. Keep definitions, resources and operations authoritative; consumers must not copy the rule. Similar code is not necessarily shared knowledge: must both places change when the same rule changes?

3. **Stop on distributed bug fixes.** A bug fix makes code honor an unchanged contract; changing desired behavior requires a decision. Before fixing, count independent production implementations of the rule and changed consumers, excluding tests, docs and mechanical edits. More than one implementation location or any consumer change requires a decision. Report locations, cause and options. The count alone does not prove a design defect; do not merge code merely to reduce it.

4. **Reproduce before fixing.** Run a regression test against current behavior and confirm it fails because of the defect. Fix, then confirm it passes. Record the command and both outcomes. If reproduction or automation is infeasible, explain why and agree on alternative verification before fixing. Never claim an unobserved result.

5. **Change only what is authorized.** Report unrelated problems instead of fixing them. Refactor only when authorized. Keep restructuring separate from behavior changes, with separate commits only when committing is authorized. Preserve expected behavior and run relevant tests before and after refactoring; never weaken assertions to obtain a pass.

6. **Use supported boundaries.** Access another component through its published interface or integration format, not private modules, files or data. Stability does not justify bypassing a boundary. Agent instructions and external automation invoke tools through documented, stable entry points. Honor input, output and error contracts, including exit codes/output channels where applicable. Missing integration access requires a decision, not an improvised bypass.

7. **Expose only what the contract needs.** Add boundary fields or parameters only for a concrete consumer requirement or accepted contract. Do not expose internals for convenience or remove agreed guarantees because current callers do not use them. Public contract changes require approval; private choices within the contract do not.

8. **Justify additional layers.** A module needs a cohesive responsibility. Additional ports, adapters and wrappers need a named dependency and concrete benefit. Do not add speculative layers. Pass-through may preserve a stable public interface or accepted delegation; do not remove it automatically or invent work to justify it. Resource ownership follows accepted responsibilities, not reader count or location.

9. **Keep related work together.** Group code by shared knowledge and reasons to change within accepted boundaries. Workflow sequence alone is insufficient. Avoid mixed responsibilities and fragmentation that makes one responsibility harder to understand. Choose functions, modules or packages by implementation need, not a prescribed layer count.

10. **Keep decisions with their assigned owner.** A called operation performs its responsibility and returns results/errors under its contract. Policy belongs where the accepted design assigns it; calling something a helper does not move decisions elsewhere. One operation's contract need not equal the component's whole contract.

## Required report

Report outcome and verification. When applicable, include:

- Change type/scope; for bug fixes, independent rule implementations, affected production files and changed consumers, with tests/docs/mechanical edits separate.
- One line per new owner, layer or module: responsibility and consumers; for a layer, hidden dependency and concrete benefit.
- Verification commands and observed results, including before/after regression evidence, checks not run and limitations.
- Problems outside the task.
- Stops/open decisions: location, reason and options.

## Verification

Run the repository's required checks applicable to the change. These rules require no specific checker or new checking infrastructure. If a required check is unavailable, use an explicitly accepted fallback or report the blocker; never silently substitute manual review or claim an unperformed check passed.

Review changed code, contracts and resource access. The report guides review; it is not proof. Automated checks establish only what they actually test. Ownership, cohesion and abstraction value require qualitative review, not invented numeric scores.
