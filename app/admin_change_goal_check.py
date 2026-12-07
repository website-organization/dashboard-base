import json
import subprocess
import sys
from pathlib import Path

request = Path(sys.argv[0] + ".json")
source = """
const ts = require('typescript'), fs = require('fs');
const names = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
let failed = false;
for (const name of names) {
 const result = ts.transpileModule(fs.readFileSync(name, 'utf8'), {
  fileName: name, reportDiagnostics: true,
  compilerOptions: {jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ESNext, module: ts.ModuleKind.ESNext}
 });
 for (const diagnostic of result.diagnostics || []) {
  if (diagnostic.category !== ts.DiagnosticCategory.Error) continue;
  failed = true;
  console.error(name + ': TS' + diagnostic.code + ': ' + ts.flattenDiagnosticMessageText(diagnostic.messageText, '\\n'));
 }
}
process.exitCode = failed ? 1 : 0;
"""
process = subprocess.run(["node", "-e", source, str(request)], capture_output=True, text=True, errors="replace", check=False)
result = {"status": "PASSED" if process.returncode == 0 else "FAILED", "output": process.stdout + process.stderr}
Path(str(request) + ".result").write_text(json.dumps(result))
