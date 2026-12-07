export interface InspectionDiagnostic {
  code: string;
  url: string;
  message: string;
  status?: number;
}

export function inspectionDiagnostic(diagnostics: InspectionDiagnostic[], value: InspectionDiagnostic): void {
  const message = value.message
    .replace(/(^|\n)(\s*(?:-\s*)?)(authorization|proxy-authorization|cookie|set-cookie):[^\n]*/giu, "$1$2$3: [redacted]")
    .replace(/Inspection [A-Za-z0-9._-]+/gu, "Inspection [redacted]");
  const entry = { ...value, url: value.url.slice(0, 4096), message: message.slice(0, 8192) };
  if (diagnostics.length < 512 && !diagnostics.some((existing) => JSON.stringify(existing) === JSON.stringify(entry))) diagnostics.push(entry);
}
