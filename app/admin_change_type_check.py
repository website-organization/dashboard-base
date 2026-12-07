import subprocess
import sys
from pathlib import Path

source = """
const ts = require('typescript'), fs = require('fs'), path = require('path');
const names = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const selected = new Set(names.map(name => path.resolve(name)));
const config = ts.readConfigFile('tsconfig.json', ts.sys.readFile);
if (config.error) {
 console.error(ts.flattenDiagnosticMessageText(config.error.messageText, '\\n'));
 process.exit(1);
}
const parsed = ts.parseJsonConfigFileContent(config.config, ts.sys, process.cwd());
const declarations = parsed.fileNames.filter(name => name.endsWith('.d.ts'));
const program = ts.createProgram([...new Set([...declarations, ...selected])], {...parsed.options, noEmit: true});
const diagnostics = [...parsed.errors, ...program.getOptionsDiagnostics(), ...program.getGlobalDiagnostics()];
for (const name of selected) {
 const file = program.getSourceFile(name);
 if (!file) throw new Error('Geänderte TypeScript-Datei wurde nicht geladen: ' + name);
 diagnostics.push(...program.getSyntacticDiagnostics(file), ...program.getSemanticDiagnostics(file));
}
const host = {getCanonicalFileName: value => value, getCurrentDirectory: () => process.cwd(), getNewLine: () => '\\n'};
console.error(ts.formatDiagnostics(diagnostics, host));
process.exitCode = diagnostics.some(item => item.category === ts.DiagnosticCategory.Error) ? 1 : 0;
"""
process = subprocess.run(
    ["node", "-e", source, str(Path(sys.argv[0] + ".json"))],
    capture_output=True,
    text=True,
    errors="replace",
    check=False,
)
print(process.stdout + process.stderr, end="")
sys.exit(process.returncode)
