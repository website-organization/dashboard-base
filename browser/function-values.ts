export function record(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error("FUNCTION_PLAN_OBJECT");
  return value as Record<string, unknown>;
}

export function string(value: unknown, maximum: number, empty = false): value is string {
  return typeof value === "string" && value.length <= maximum && (empty || !!value.trim()) && !value.includes("\0");
}

export function digest(value: unknown): value is string {
  return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
}

export function functionPath(value: unknown): value is string {
  return (
    string(value, 150) &&
    /^[A-Za-z0-9][A-Za-z0-9_./-]*\.html$/.test(value) &&
    !value.split("/").some((part) => !part || part === "." || part === "..")
  );
}
