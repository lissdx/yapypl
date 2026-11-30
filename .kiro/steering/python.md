# Python rules

How this project applies the [architecture rules](architecture.md) in Python. The rule numbers follow the same shared rule set; PY-6 and PY-9 concern a multi-project layout and are not used here.

The implementer chooses detailed settings within these rules: the Ruff rule profile and formatting settings, compatible tool versions and the complete checker configurations. If a tool cannot meet a rule, the question returns to discussion; a rule is never weakened or a check silently suppressed to make a tool pass.

## PY-1 — Publish the API through the package interface

1. Each module publishes its public API through its package's `__init__.py`.
2. A public name has no leading underscore and is defined in `__init__.py` or re-exported there with a same-name alias: `from ._implementation import name as name`. `__all__` is optional; when present it agrees with the published names and is not the authority on access.
3. Implementation files and packages inside a module have underscore-prefixed names, such as `_helpers.py`. A name shared between files of one module is an ordinary name inside those private files; an underscore-prefixed module-level name is for its own file only. An ordinary name inside a private file is not public API.
4. Lazy re-export is allowed when it is needed and is not required.

## PY-2 — The package tree is the module hierarchy

1. Each independent module has its own package, and a nested module has a nested package. Other packages inside a module only organise its implementation (AD-4).
2. Above the shared lower level (`core` or `common`), modules are grouped by the consumer whose work they serve. Entry points form the top layer.
3. A module needed by several consumers sits at their shared scope, not inside one consumer's branch.
4. The shared lower level holds shared knowledge (AD-7). How many consumers use a piece of code does not by itself move it there.
5. When placement is unclear, ask: if X changes, what else must change with it?
6. A higher layer may depend on a lower layer through its published interface; reverse dependencies are forbidden. Siblings declared independent do not depend on each other.
7. A nested module hidden outside its parent has a private package path (`parent._child`). The parent imports the child's published names from the child's package: `from ._child import name`.
8. Files of one module import shared definitions directly from the files that define them, never through their own module's `__init__.py`.
9. Code outside `tests` never imports `tests`.

## PY-3 — A statically checkable boundary

1. The public boundary, expressed by paths, names and publication in `__init__.py`, is statically checkable: published names and their types are visible to static analysis. A lazy re-export whose fallback accepts unknown names as `Any` does not meet this.
2. import-linter contracts declare the modules, the layer order, the independent siblings and the forbidden dependencies; they are the module declaration of AD-6, and no separate registry exists. Imports under `TYPE_CHECKING` count as dependencies (`exclude_type_checking_imports = false`).
3. Each contract's name states the rule, why the dependency is not allowed and the allowed direction, for example `[PY-1] <module> internals are private; use <module>'s published API`.
4. Pyright type-checks production and test code, with `reportPrivateUsage = error` for production code.
5. Both checkers are configured in `pyproject.toml` (`[tool.importlinter]`, `[tool.pyright]`), without separate configuration files.
6. A boundary that cannot be determined or checked is not a passed check.

## PY-4 — One test scope

1. The repository-root `tests/` package is the only test-code scope, including fixtures, `conftest.py`, builders and helpers. A test-like file name outside it grants no test access.
2. import-linter analyses the production package and `tests`; the production contracts permit test access (AD-5).
3. Pyright includes `tests/`; inside it `reportPrivateUsage` and `reportPrivateImportUsage` are off, and the other checks stay on.
4. pytest runs the tests.
5. A test follows the project's rules where it can, and takes the next step only when the previous one cannot check the behaviour: first the production names and constants as they are; then the same constants with changed values, for example patched in the test; last a literal, a magic string or number, for example the written-out value of a constant it checks.

## PY-5 — Ruff

Ruff formats and lints the Python code.

## PY-7 — Bundled resources live inside their owning module

1. A module's bundled non-Python resources, such as schemas, data files, prompts and templates, live in a `resources/` folder of the owning module's package.
2. Placement follows ownership (AD-7); the folder name does not make its contents public.
3. Required runtime resources are included in the installed package, and the implementer checks they are available from the installed artifact.

## PY-8 — uv

uv's project workflow manages the development and verification environments and their dependencies (AD-8). Dependency requirements are declared in `pyproject.toml`, and resolved versions are recorded in a version-controlled `uv.lock`.

## PY-10 — CPython 3.14

CPython 3.14 is the supported Python branch for code, development and verification. `.python-version` names the branch (`3.14`), not a patch release: no patch release is pinned.
