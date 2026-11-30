#!/usr/bin/env python3
"""Build chlorine-drying-tower.py from notebook_template.py + model.py.

The reference model (model.py) is the source of truth. The notebook is
the generated, self-contained variant: the model code is inlined into a
single marimo cell, so the exported WASM site runs with no local module
to load. The generator:

1. strips the module docstring and the `from __future__` line from
   model.py (neither is valid inside a cell function);
2. indents the remainder into one @app.cell function, with a return
   tuple computed from the top-level names in the module;
3. verifies the round trip: dedenting the generated cell body must
   reproduce the stripped model source exactly;
4. substitutes the cell for the __MODEL_CELL__ placeholder in the
   template and writes chlorine-drying-tower.py.

Usage: .venv/bin/python build_notebook.py
"""

import ast
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE / "model.py"
TEMPLATE = HERE / "notebook_template.py"
OUT = HERE / "chlorine-drying-tower.py"


def strip_model_source(text: str) -> str:
    """Remove the module docstring and the future import line."""
    lines = text.splitlines(keepends=True)
    tree = ast.parse(text)
    # Module docstring: first statement is a bare string constant.
    if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(
            tree.body[0].value, ast.Constant):
        node = tree.body[0]
        del lines[node.lineno - 1:node.end_lineno]
    out = []
    for line in lines:
        if line.strip().startswith("from __future__ import"):
            continue
        out.append(line)
    return "".join(out).strip("\n") + "\n"


def top_level_names(text: str) -> list:
    """Names defined at module level, in definition order."""
    tree = ast.parse(text)
    names = []

    def add(name):
        if name not in names:
            names.append(name)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                for n in ast.walk(target):
                    if isinstance(n, ast.Name):
                        add(n.id)
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name):
                add(node.target.id)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                add(alias.asname or alias.name)
    return names


def build_model_cell(source: str) -> str:
    names = top_level_names(source)
    indented = textwrap.indent(source.rstrip("\n"), "    ")
    returns = ", ".join(names)
    cell = (
        "@app.cell\n"
        "def _():\n"
        "    # Reference model, inlined from model.py by "
        "build_notebook.py.\n"
        "    # model.py is the source of truth; do not edit this cell "
        "by hand.\n"
        f"{indented}\n"
        f"    return ({returns},)\n"
    )
    return cell


def main() -> None:
    model_text = MODEL.read_text(encoding="utf-8")
    stripped = strip_model_source(model_text)
    cell = build_model_cell(stripped)

    # Round-trip verification: dedenting the cell body must reproduce
    # the stripped model source exactly. The cell header is 4 lines
    # (@app.cell, def, two comment lines).
    body_lines = cell.splitlines()[4:]  # drop the 4-line cell header
    body = "\n".join(body_lines)
    body = body[: body.rfind("    return (")]
    body = body.rstrip("\n") + "\n"
    recovered = textwrap.dedent(body)
    assert recovered == stripped, (
        "model cell round trip failed: inlined code differs from "
        "model.py")
    ast.parse(cell)  # the generated cell must parse

    template = TEMPLATE.read_text(encoding="utf-8")
    assert "__MODEL_CELL__" in template, "placeholder missing"
    assert template.count("__MODEL_CELL__") == 1, "placeholder not unique"
    out = template.replace("__MODEL_CELL__", cell.rstrip("\n"))
    ast.parse(out)
    OUT.write_text(out, encoding="utf-8")
    print(f"wrote {OUT} ({len(out.splitlines())} lines)")


if __name__ == "__main__":
    main()
