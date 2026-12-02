// Run the same SciPy reference solver as the notebook, off the UI thread.
const runtime = (async () => {
  const cdn = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
  importScripts(cdn + 'pyodide.js');
  const py = await loadPyodide({indexURL: cdn});
  await py.loadPackage(['numpy', 'scipy']);
  for (const file of ['model.py', 'inlet_case.py', 'lab_result.py']) {
    const response = await fetch('../' + file);
    if (!response.ok) throw Error('Unable to load ' + file);
    py.FS.writeFile(file, await response.text());
  }
  py.runPython('import json\nfrom inlet_case import solve_inlets\nfrom lab_result import dashboard_result');
  return py;
})();
onmessage = async ({data}) => {
  try {
    const py = await runtime;
    py.globals.set('controls_json', JSON.stringify(data));
    const result = py.runPython('json.dumps(dashboard_result(solve_inlets(**json.loads(controls_json))))');
    postMessage({result: JSON.parse(result)});
  } catch (error) {
    postMessage({error: String(error.message || error).trim().split('\n').filter(Boolean).pop()});
  }
};
