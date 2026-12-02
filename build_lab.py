"""Publish guided experiments computed with the reference Python model."""
import ast
import html
import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import model
from lab_result import dashboard_result

PROCESS = {"T_g_in_C": [10, 15, 20, 25], "R_LG": [4, 8, 12]}
GEOMETRY = {"Z_m": [0.4, 0.45, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.25, 1.5, 1.75, 2, 2.5, 3], "D_m": [0.65, 0.8, 1.2],
            "packing": list(model.PACKINGS)}

def compute(experiment):
    name, params = experiment
    try:
        r = model.solve_case(model.CaseInputs(**params))
    except model.ModelError as exc:
        return [name, params, {"error": type(exc).__name__, "message": str(exc)}]
    return [name, params, dashboard_result(r)]

def main():
    jobs = [(name, dict(zip(grid, vals))) for name, grid in
            [("Process", PROCESS), ("Geometry", GEOMETRY)]
            for vals in itertools.product(*grid.values())]
    with ProcessPoolExecutor(max_workers=4) as pool:
        cases = list(pool.map(compute, jobs))
    source = Path("model.py").read_text()
    funcs = {f.name: [ast.get_docstring(f) or "Internal model calculation.", ast.get_source_segment(source, f)]
             for f in ast.parse(source).body if isinstance(f, ast.FunctionDef)}
    case = json.loads(Path("worked_reference_case.json").read_text())
    data = dict(cases=cases, functions=funcs, status=case["parameter_status"], grid={"Process":PROCESS,"Geometry":GEOMETRY},
                threshold=model.TARGET_PPM_MASS)
    Path("lab/data.js").write_text("const DATA = "+json.dumps(data,allow_nan=False)+";")
    Path("lab/source.html").write_text('<meta name="viewport" content="width=device-width"><title>Annotated reference model</title><link rel="stylesheet" href="style.css"><main><a href="../index.html#code">Return to Code</a><h1>Python reference model</h1><pre>'+html.escape(source)+'</pre></main>')

if __name__ == "__main__":
    main()
