# Design: by-name function replace + ast.parse restore (#94)

Approved hybrid CPU estimate from UC spans (no repo clones).

## Measures per edit_file

1. Failure kind: `not_found` / `ambiguous` / `other` / `ok` (from span status + outputs).
2. Single-function + line count via AST on `old_string` / enclosing prior `read_file`.
3. Syntax break: next `run_command` syntax signal, else in-memory apply on last read of that path + `ast.parse`.
4. By-name avoidable: failed ∧ single-function ∧ function ≤ 80 lines.
5. Per task-run: first failed edit never followed by a success.

## Outputs

`analysis/by_name_edit_ast_check.csv`, finding in `docs/findings.md` labelled CPU estimate from recorded runs.
