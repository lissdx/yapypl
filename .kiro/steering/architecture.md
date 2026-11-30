# Architecture rules

General, language-independent rules for how the code of this project is organised and checked. They constrain specs, designs, task plans and code. The Python choices that implement them are in [python.md](python.md); how an agent works on a task is in [implementation-rules.md](implementation-rules.md).

The rule numbers follow a shared rule set used across projects; AD-11–AD-14 and AD-16 cover review and acceptance procedure and are not used here.

## Vision

Every independent module is represented by its own package, whatever the size of its current implementation.

## AD-1 — Strict boundaries between modules

A consumer uses another module only through that module's declared public interface; tests are the exception (AD-5). An automated boundary check states its coverage and fails on every violation inside it. Access outside a check's coverage is still a violation.

## AD-2 — Boundaries hold throughout the module hierarchy

1. A parent uses only the interface of its nested module and has no privileged access to the child's internals.
2. A missing interface operation needs a contract change. If the parent must control the child's internals and no interface can hide that connection, the part belongs to the parent and is not an independent module.
3. A nested module is hidden outside its parent by default. A consumer outside the parent that needs the nested module's interface is a reason to move that module to the scope of its consumers.
4. A parent may publish an abstraction with several implementations. Consumers depend on the abstraction; publishing it does not expose the internals of the implementations.
5. Compromises inside a module keep its contract and responsibility; they never permit bypassing the boundaries of its independent nested modules.

## AD-3 — No cycles between independent modules

1. A dependency A → B exists when A's implementation or contract relies on a contract or definition owned by B, whatever connects them: an import, dynamic access or a published format.
2. Runtime call direction alone does not make a dependency. Example: A owns a callback contract; B implements it and hands the callback to A. Calls run B → A → B, but the dependency is B → A only. If A also needs a contract owned by B, A → B exists too; calling it a callback grants no exception.
3. Direct and indirect cycles between independent modules are forbidden. If a cycle cannot be removed through dependency direction or an abstraction, its participants are one module and the boundaries need rethinking.

## AD-4 — A module is defined by responsibility, not by packaging

An independent module is defined by the design through its own responsibility and contract, and has its own package. Inside that package the implementation may use more packages; creating a package does not by itself create an independent module.

## AD-5 — Tests may reach any module's internals

Tests, and code that exists only to support tests, may access the internals of any module and combine modules. The access restrictions of AD-1 and AD-2 do not apply to them. The privilege belongs to test code only.

## AD-6 — Declare modules, interfaces and test scope

Declare which packages are independent modules, what makes up each module's public interface, and which code is test code. Automated architectural checks use these declarations to enforce the rules, including the test access of AD-5.

## AD-7 — A resource belongs to the owner of its meaning

A resource, such as a schema, template, constant, reference data or a rule, belongs to the module that defines its meaning and how it changes. Several consumers do not make it shared or move it into a common module. The owner publishes the means of use, an interface operation or the resource itself as part of its contract, and consumers use that definition instead of keeping a copy.

Example: one module defines a size limit of 30, and another module defines its own limit of 30 to enforce the same rule. Both modules' tests pass and no import connects them, yet changing one limit breaks the other. The rule has two owners, which this decision forbids.

## AD-8 — Reproducible environments

Development and verification environments are reproducible from the same repository-maintained language requirement and pinned dependency versions, quality tools included. Necessary platform differences are explicit. Ordinary verification does not change pinned dependencies; updating them is a separate, deliberate change.

## AD-9 — Documented, stable entry points

Every supported development and verification operation has a documented, stable entry point shared by people, agents and automation. A tool's native command may serve as that entry point.

## AD-10 — The minimum of automated checks

Automated checks cover at least four areas:

1. Formatting: conformity to the agreed style.
2. Static checks: code errors, including type checking.
3. Architecture: the module boundaries of AD-1 and AD-2 and the absence of cycles of AD-3.
4. Tests: the agreed contracts and behaviour.

Every check states its coverage. A passing check proves the absence of violations only inside that coverage: an import-based cycle check, for example, does not see a dependency through a published format.

## AD-15 — A change is ready only when the checks pass across its whole impact

1. A change is ready only when the mandatory automated checks pass for everything the change may affect, not only for the places it modifies.
2. A check that did not run has not passed.
