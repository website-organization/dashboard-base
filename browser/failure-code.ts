export function browserFailureCode(error: unknown): string | undefined {
  if (!(error instanceof Error)) return undefined;
  return error.message.match(/^([A-Z_]{1,80})(?:\r?\n|$)/)?.[1];
}
