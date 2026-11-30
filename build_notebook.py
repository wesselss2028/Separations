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
4. builds the Code-tab contents cell, jump display, and listings
   cell: for every function named in code_annotations.py it extracts
   that function's exact source from the same stripped model source
   (so the displayed code is the code that runs), pairs it with the
   hand-written annotation, and puts one collapsible accordion
   section per function or group; the notebook wiring listings are
   extracted from the template cells by unique markers. The
   contents cell is a dropdown of the section titles; choosing one
   shows that listing in the jump display directly below it, from
   the same composed listing texts as the accordion (checked
   identical at build time). The accordion's `expanded` parameter
   cannot do the jumping: it only sets which items start open, and
   the mounted accordion does not react when it changes (verified
   in the browser: the dropdown value changed and the accordion
   received the new `expanded` prop, but the section stayed
   closed). Plain jump links cannot target the sections either:
   the tab panels live in the shadow DOM of <marimo-tabs>, which
   fragment navigation cannot reach. Every section ends with a
   "Back to top" link to the #tabs-top anchor — a span placed
   immediately before the tabs widget — and so does the bottom of
   the Code tab;
5. substitutes the model cell for the __MODEL_CELL__ placeholder,
   the contents cell for the __CODE_JUMP__ placeholder, the jump
   display for the __CODE_JUMP_DISPLAY__ placeholder, and the
   listings cell for the __CODE_LISTINGS__ placeholder in the
   template and writes chlorine-drying-tower.py.

Build-time checks (the build fails rather than shipping a stale
listing):
  * every function named in code_annotations.py exists as a
    top-level definition in the stripped model source, and the
    source extracted for the listing is identical to the source
    extracted from the generated model cell;
  * every function in the Code-tab summary table has a listing;
  * every wiring marker occurs exactly once in the template;
  * every displayed listing appears verbatim in the generated
    notebook file;
  * the contents dropdown entries are exactly the accordion
    section titles, in order, the jump display shows exactly the
    composed listing texts, and every listing ends with the
    "Back to top" link to the #tabs-top anchor.

Usage: .venv/bin/python build_notebook.py
"""

import ast
import importlib.util
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE / "model.py"
TEMPLATE = HERE / "notebook_template.py"
ANNOTATIONS_FILE = HERE / "code_annotations.py"
OUT = HERE / "chlorine-drying-tower.py"

# Every function named in the Code-tab summary table (the table in
# the code_md cell). Each must have an annotated listing.
SUMMARY_TABLE_FUNCTIONS = [
    "p_sat_water_Pa",
    "p_star_water_Pa",
    "acid_density_kg_m3",
    "acid_viscosity_Pa_s",
    "acid_cp_J_kg_K",
    "acid_enthalpy_J_kg",
    "onda_wetted_area",
    "onda_kG_m_s",
    "gpdc_flooding",
    "ergun_dp_per_m",
    "_column_once",
    "solve",
    "solve_case",
    "fill_flooding",
]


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


def top_level_sources(text: str) -> dict:
    """Map each top-level name to its exact source text.

    The source is sliced from `text` using the AST node line range,
    so it is the code as written, byte for byte.
    """
    tree = ast.parse(text)
    lines = text.splitlines(keepends=True)
    sources = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            name = node.name
        elif isinstance(node, ast.Assign):
            names = [n.id for target in node.targets
                     for n in ast.walk(target)
                     if isinstance(n, ast.Name)]
            if not names:
                continue
            name = names[0]
        elif isinstance(node, ast.AnnAssign):
            if not isinstance(node.target, ast.Name):
                continue
            name = node.target.id
        else:
            continue
        src = "".join(lines[node.lineno - 1:node.end_lineno])
        sources[name] = src.rstrip("\n") + "\n"
    return sources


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


def load_annotations():
    """Load the ANNOTATIONS list from code_annotations.py."""
    spec = importlib.util.spec_from_file_location(
        "code_annotations", ANNOTATIONS_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ANNOTATIONS


def split_template_cells(template: str) -> list:
    """Split the template into its @app.cell chunks.

    Returns a list of cell texts; each starts with the '@app.cell'
    line, except the first chunk, which is the file preamble.
    """
    lines = template.splitlines(keepends=True)
    chunks = []
    current = []
    for line in lines:
        if line.rstrip("\n") == "@app.cell" and current:
            chunks.append("".join(current))
            current = [line]
        else:
            current.append(line)
    if current:
        chunks.append("".join(current))
    return chunks


def extract_wiring_cell(template: str, marker: str) -> str:
    """Return the template cell containing `marker`.

    The marker must occur exactly once in the template, and the
    cell is returned whole (including its @app.cell line), so the
    listing is the cell as written.
    """
    count = template.count(marker)
    assert count == 1, (
        f"wiring marker {marker!r} occurs {count} times in the "
        "template (expected exactly once)")
    for chunk in split_template_cells(template):
        if marker in chunk:
            return chunk.rstrip("\n") + "\n"
    raise AssertionError(f"wiring marker {marker!r} not found in any cell")


BACK_TO_TOP = "[Back to top ↑](#tabs-top)"


def build_jump_cell(annotations):
    """Build the generated Code-tab contents cell.

    A dropdown of the section titles. Choosing a title opens that
    section in the accordion below, through its `expanded`
    parameter; choosing the placeholder entry closes them all.
    The titles are taken from the same ANNOTATIONS list as the
    accordion keys, so the two can never disagree.
    """
    titles = [entry["title"] for entry in annotations]
    options = {"Choose a listing…": None}
    for title in titles:
        options[title] = title
    lines = [
        "@app.cell",
        "def _(mo):",
        "    # Code-tab contents, generated by build_notebook.py from",
        "    # the annotation titles (the same titles as the accordion",
        "    # sections below). Choosing a listing opens that section;",
        "    # choosing the placeholder closes them all again.",
        "    code_jump = mo.ui.dropdown(",
        f"        {options!r},",
        "        label=\"Jump to a listing\",",
        "    )",
        "    code_jump_md = mo.md(",
        "        \"Choose a listing to show it here, without scrolling \"",
        "        \"through the others. The full list of listings stays \"",
        "        \"below, in the accordion. Each listing also ends with \"",
        "        \"a Back to top link, and there is one at the bottom \"",
        "        \"of the tab.\"",
        "    )",
        "    code_jump_box = mo.vstack([code_jump_md, code_jump])",
        "    return (code_jump, code_jump_box,)",
    ]
    return "\n".join(lines) + "\n", titles


def build_listings_cell(annotations, model_sources, template: str) -> str:
    """Build the generated Code-tab listings cell.

    Returns the cell source text. The markdown for each section is
    composed at build time: the hand-written annotation, then one
    fenced python block per listed function (exact source from
    model.py), plus data blocks and wiring cells where the
    annotation asks for them, and a "Back to top" link at the end
    of the section. The accordion opens the section named by the
    contents dropdown (code_jump); with no choice made, every
    section starts closed, as before.
    """
    items = []
    for entry in annotations:
        parts = [entry["body"].rstrip("\n")]
        for name in entry.get("functions", []):
            assert name in model_sources, (
                f"annotation {entry['id']!r} names {name!r}, which is "
                "not a top-level definition in model.py")
            parts.append("```python\n" + model_sources[name].rstrip("\n")
                         + "\n```")
        for name in entry.get("data", []):
            assert name in model_sources, (
                f"annotation {entry['id']!r} names data {name!r}, "
                "which is not a top-level definition in model.py")
            parts.append("**Data the function reads**\n\n```python\n"
                         + model_sources[name].rstrip("\n") + "\n```")
        for wiring in entry.get("wiring", []):
            cell_src = extract_wiring_cell(template, wiring["marker"])
            parts.append("#### " + wiring["label"] + "\n\n```python\n"
                         + cell_src.rstrip("\n") + "\n```")
        parts.append(BACK_TO_TOP)
        markdown = "\n\n".join(parts) + "\n"
        # The displayed text must contain the exact source of every
        # function and data block it shows, and end with the
        # "Back to top" link.
        for name in entry.get("functions", []) + entry.get("data", []):
            assert model_sources[name].rstrip("\n") in markdown, (
                f"listing for {name!r} is not verbatim in its "
                "annotation markdown")
        assert markdown.rstrip("\n").endswith(BACK_TO_TOP), (
            f"listing {entry['id']!r} does not end with the "
            "Back to top link")
        items.append((entry["title"], markdown))
    # Compose the cell. The markdown strings are embedded with
    # repr() so that docstrings, quotes and backslashes in the
    # displayed code cannot break the generated source.
    lines = [
        "@app.cell",
        "def _(mo):",
        "    # Code-tab listings, generated by build_notebook.py from",
        "    # model.py (function sources) and notebook_template.py",
        "    # (notebook wiring cells). The annotations are hand-written",
        "    # in code_annotations.py; the code is not — it is extracted",
        "    # from the sources at build time and checked verbatim.",
        "    code_listings = mo.accordion({",
    ]
    for title, markdown in items:
        lines.append(f"        {title!r}: mo.md({markdown!r}),")
    lines.append("    })")
    lines.append("    return (code_listings,)")
    return "\n".join(lines) + "\n", dict(items)


def build_jump_display_cell(listing_items):
    """Build the generated Code-tab jump display cell.

    The contents dropdown names a listing; this cell shows that
    listing's text directly below the dropdown, from the same
    composed listing texts as the accordion (checked identical at
    build time), so the reader reaches it without scrolling through
    the accordion. Choosing the placeholder clears the display.
    The texts are embedded a second time here rather than shared
    with the accordion cell, because the accordion cell embeds
    them as mo.md(...) literals; the build-time check below
    guarantees the two copies are identical.
    """
    lines = [
        "@app.cell",
        "def _(code_jump, mo):",
        "    # Jump display, generated by build_notebook.py from the",
        "    # same composed listing texts as the accordion below.",
        "    # The accordion's `expanded` parameter cannot show a",
        "    # chosen section: it only sets which items start open,",
        "    # and the mounted accordion does not react when it",
        "    # changes (verified in the browser).",
        "    _jump_texts = {",
    ]
    for title, markdown in listing_items.items():
        lines.append(f"        {title!r}: {markdown!r},")
    lines.append("    }")
    lines.append("    code_jump_display = (")
    lines.append("        mo.md(_jump_texts[code_jump.value])")
    lines.append("        if code_jump.value in _jump_texts")
    lines.append("        else mo.md(\"\")")
    lines.append("    )")
    lines.append("    return (code_jump_display,)")
    return "\n".join(lines) + "\n"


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

    # Listings: extract every top-level definition from the same
    # stripped source the model cell is built from, and check the
    # extraction against the generated model cell body (the two
    # paths must agree, so the displayed code is the running code).
    model_sources = top_level_sources(stripped)
    cell_sources = top_level_sources(recovered)
    assert model_sources == cell_sources, (
        "listing extraction differs between model.py and the "
        "generated model cell")
    annotations = load_annotations()

    # Every summary-table function must have a listing, and every
    # listed function must exist.
    covered = set()
    for entry in annotations:
        for name in entry.get("functions", []):
            covered.add(name)
    missing = [n for n in SUMMARY_TABLE_FUNCTIONS if n not in covered]
    assert not missing, (
        "summary-table functions without a listing: "
        + ", ".join(missing))

    template = TEMPLATE.read_text(encoding="utf-8")
    assert "__MODEL_CELL__" in template, "placeholder missing"
    assert template.count("__MODEL_CELL__") == 1, "placeholder not unique"
    assert "__CODE_JUMP__" in template, "jump placeholder missing"
    assert template.count("__CODE_JUMP__") == 1, (
        "jump placeholder not unique")
    assert "__CODE_JUMP_DISPLAY__" in template, (
        "jump display placeholder missing")
    assert template.count("__CODE_JUMP_DISPLAY__") == 1, (
        "jump display placeholder not unique")
    assert "__CODE_LISTINGS__" in template, "listings placeholder missing"
    assert template.count("__CODE_LISTINGS__") == 1, (
        "listings placeholder not unique")
    jump_cell, jump_titles = build_jump_cell(annotations)
    ast.parse(jump_cell)  # the generated cell must parse
    # The contents entries must be exactly the accordion section
    # titles, in the same order (the dropdown names sections by
    # title, and the display looks them up by title).
    assert jump_titles == [entry["title"] for entry in annotations], (
        "contents titles differ from the annotation titles")
    listings_cell, listing_items = build_listings_cell(
        annotations, model_sources, template)
    ast.parse(listings_cell)  # the generated cell must parse
    display_cell = build_jump_display_cell(listing_items)
    ast.parse(display_cell)  # the generated cell must parse

    out = template.replace("__MODEL_CELL__", cell.rstrip("\n"))
    out = out.replace("__CODE_JUMP__", jump_cell.rstrip("\n"))
    out = out.replace("__CODE_JUMP_DISPLAY__", display_cell.rstrip("\n"))
    out = out.replace("__CODE_LISTINGS__", listings_cell.rstrip("\n"))
    ast.parse(out)

    # Verbatim check on the generated file: parse the listings cell
    # back out of the notebook and confirm the markdown strings it
    # will display are exactly the ones composed above (so the
    # repr() embedding did not mangle any listing).
    out_tree = ast.parse(out)
    found = None
    for node in ast.walk(out_tree):
        if (isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "code_listings"):
            found = node.value
            break
    assert found is not None, "generated listings cell not found"
    assert (isinstance(found, ast.Call)
            and isinstance(found.func, ast.Attribute)
            and found.func.attr == "accordion"), (
        "code_listings is not an mo.accordion call")
    accordion_dict = found.args[0]
    assert isinstance(accordion_dict, ast.Dict), (
        "mo.accordion argument is not a dict literal")
    file_items = {}
    for key, value in zip(accordion_dict.keys, accordion_dict.values):
        assert (isinstance(value, ast.Call)
                and isinstance(value.func, ast.Attribute)
                and value.func.attr == "md"
                and isinstance(value.args[0], ast.Constant)), (
            "accordion value is not an mo.md(string) call")
        file_items[key.value] = value.args[0].value
    assert file_items == listing_items, (
        "listings in the generated notebook differ from the composed "
        "listings")
    for title, markdown in listing_items.items():
        for entry in annotations:
            if entry["title"] == title:
                for name in (entry.get("functions", [])
                             + entry.get("data", [])):
                    assert model_sources[name].rstrip("\n") in markdown, (
                        f"listing for {name!r} is not verbatim in the "
                        "generated notebook")
                assert markdown.rstrip("\n").endswith(BACK_TO_TOP), (
                    f"listing {entry['id']!r} in the generated "
                    "notebook does not end with the Back to top link")
    # The jump display must take the contents dropdown as a
    # parameter, and the texts it shows must be exactly the
    # composed listing texts (the same texts as the accordion).
    display_fn = None
    display_dict = None
    for node in ast.walk(out_tree):
        if isinstance(node, ast.FunctionDef):
            for n in ast.walk(node):
                if (isinstance(n, ast.Assign)
                        and len(n.targets) == 1
                        and isinstance(n.targets[0], ast.Name)
                        and n.targets[0].id == "code_jump_display"):
                    display_fn = node
                if (isinstance(n, ast.Assign)
                        and len(n.targets) == 1
                        and isinstance(n.targets[0], ast.Name)
                        and n.targets[0].id == "_jump_texts"
                        and isinstance(n.value, ast.Dict)):
                    display_dict = {
                        k.value: v.value
                        for k, v in zip(n.value.keys, n.value.values)}
    assert display_fn is not None, "generated jump display cell not found"
    assert "code_jump" in [a.arg for a in display_fn.args.args], (
        "jump display cell does not take code_jump as a parameter")
    assert display_dict == listing_items, (
        "jump display texts differ from the composed listings")
    OUT.write_text(out, encoding="utf-8")
    print(f"wrote {OUT} ({len(out.splitlines())} lines)")


if __name__ == "__main__":
    main()
