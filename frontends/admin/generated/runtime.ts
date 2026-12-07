export interface ClientOptions {
  baseUrl?: string;
  keepalive?: boolean;
  csrfToken?: () => string;
  authorization?: () => string;
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function request<T>(
  options: ClientOptions,
  path: string,
  method: string,
  query: URLSearchParams,
  body?: unknown,
  extraHeaders: Record<string, string> = {},
): Promise<T> {
  const suffix = query.size ? `?${query.toString()}` : "";
  const headers: Record<string, string> = { ...extraHeaders };
  const authorization = options.authorization?.();
  if (authorization) headers.Authorization = authorization;
  const csrfToken = options.csrfToken?.();
  if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  const response = await fetch(`${options.baseUrl ?? ""}${path}${suffix}`, {
    method,
    credentials: "same-origin",
    headers,
    keepalive: options.keepalive,
    body:
      body === undefined ? undefined : isForm ? body : JSON.stringify(body, (_key, value: unknown) => (value instanceof Set ? [...value] : value)),
  });
  if (!response.ok) {
    let message = `Anfrage fehlgeschlagen (${response.status}).`;
    const problem: unknown = await response.json().catch(() => undefined);
    if (problem && typeof problem === "object" && "message" in problem && typeof problem.message === "string") message = problem.message;
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get("Content-Type")?.split(";")[0] ?? "";
  if (contentType.startsWith("text/")) return (await response.text()) as T;
  if (contentType === "application/pdf" || contentType === "application/octet-stream" || contentType.startsWith("image/")) {
    return (await response.blob()) as T;
  }
  return response.json() as Promise<T>;
}
