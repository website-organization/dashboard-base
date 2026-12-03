import json
import re


def finding_path(value):
    return value.split("/website-code/", 1)[-1].split("/all_websites/", 1)[-1]


def result_findings(result):
    findings = []
    for entry in result["results"]:
        count = len(findings)
        if "command" not in entry:
            findings.append({**entry, "rule": entry.get("rule") or result["tool"]})
            continue
        text = "\n".join(entry.get(key, "") for key in ("stdout", "stderr"))
        for start in re.finditer(r'\[\s*\{\s*"filePath"\s*:', text):
            try:
                files, _ = json.JSONDecoder().raw_decode(text[start.start() :])
            except ValueError:
                files = []
            for file in files:
                for message in file.get("messages", []):
                    findings.append(
                        {
                            "path": finding_path(file["filePath"]),
                            "rule": message.get("ruleId") or "lint",
                            "message": message["message"],
                            "line": message.get("line"),
                            "column": message.get("column"),
                        }
                    )
        current_path = None
        for line in text.splitlines():
            if re.fullmatch(r"\S.*\.(?:ts|tsx|html|css)", line.strip()):
                current_path = finding_path(line.strip())
            match = re.match(r"^(.+?): (\d+ Zeilen, längste Zeile .+|Formatierung stimmt .+)$", line)
            typescript = re.match(r"^(.+?)\((\d+),(\d+)\): error (TS\d+): (.+)$", line)
            style = re.match(r"^(.+?\.(?:css|html)):(\d+):(\d+): (.+)$", line)
            eslint = re.match(r"^\s*(\d+):(\d+)\s+(?:error|warning)\s+(.+?)\s{2,}(\S+)\s*$", line)
            if match:
                findings.append({"path": finding_path(match[1]), "rule": result["tool"], "message": match[2]})
            elif typescript:
                findings.append(
                    {
                        "path": finding_path(typescript[1]),
                        "rule": typescript[4],
                        "message": typescript[5],
                        "line": int(typescript[2]),
                        "column": int(typescript[3]),
                    }
                )
            elif style:
                findings.append({"path": finding_path(style[1]), "rule": "css", "message": style[4], "line": int(style[2]), "column": int(style[3])})
            elif eslint and current_path:
                findings.append({"path": current_path, "rule": eslint[4], "message": eslint[3], "line": int(eslint[1]), "column": int(eslint[2])})
        if entry.get("returncode") and len(findings) == count:
            findings.append({"path": "Website", "rule": result["tool"], "message": text.strip() or "Werkzeug ohne Diagnose abgebrochen."})
    return findings
