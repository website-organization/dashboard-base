import type { APIResponse, Route } from "playwright";
import type { FunctionFormContract, FunctionFormSubmission } from "./form-types.js";
import type { SourceFunctionTask } from "./function-task.js";
import { submittedFormFields } from "./form-input.js";

interface ActiveFormSubmission {
  contract: FunctionFormContract;
  expected: Record<string, string>;
  resolve: (value: FunctionFormSubmission) => void;
  reject: (error: Error) => void;
  requested: boolean;
}

export class FunctionFormSession {
  private active?: ActiveFormSubmission;
  private readonly challenges = new Map<string, string>();

  constructor(private readonly contracts: FunctionFormContract[]) {}

  observe(url: URL, response: APIResponse): void {
    const code = response.headers()["x-website-form-verification-code"];
    if (response.status() !== 200 || !code || !/^[A-Z0-9]{6}$/.test(code)) return;
    const contract = this.contracts.find((entry) => url.pathname === entry.path + "/challenge.png");
    if (contract) this.challenges.set(contract.id, code);
  }

  code(contract: FunctionFormContract): string | undefined {
    return this.challenges.get(contract.id);
  }

  async intercept(route: Route, task: Pick<SourceFunctionTask, "origin" | "authorization">): Promise<boolean> {
    const active = this.active;
    const request = route.request();
    if (!active || request.method() !== "POST" || request.url() !== new URL(active.contract.path, task.origin).href) return false;
    if (active.requested) throw new Error("FUNCTION_FORM_SUBMISSION_DUPLICATE");
    active.requested = true;
    try {
      const fields = submittedFormFields(request, active.contract, active.expected);
      const response = await route.fetch({
        url: new URL(active.contract.path + "/verify", task.origin).href,
        headers: { ...(await request.allHeaders()), authorization: task.authorization },
        maxRedirects: 0,
        timeout: 30_000,
      });
      const receipt = response.headers()["x-website-form-verification"];
      if (response.status() !== 200 || !receipt || receipt.length > 8192) throw new Error("FUNCTION_FORM_SERVER_REJECTED");
      await route.fulfill({ response });
      active.resolve({ receipt, fields });
    } catch (error) {
      active.reject(error instanceof Error ? error : new Error("FUNCTION_FORM_SUBMISSION_FAILED"));
      await route.abort("failed").catch(() => undefined);
    }
    return true;
  }

  async perform(contract: FunctionFormContract, expected: Record<string, string>, submit: () => Promise<void>): Promise<FunctionFormSubmission> {
    if (this.active) throw new Error("FUNCTION_FORM_SUBMISSION_BUSY");
    const completion = new Promise<FunctionFormSubmission>((resolve, reject) => {
      this.active = { contract, expected, resolve, reject, requested: false };
    });
    void completion.catch(() => undefined);
    const timer = setTimeout(() => this.active?.reject(new Error("FUNCTION_FORM_SUBMISSION_MISSING")), 30_000);
    try {
      await submit();
      return await completion;
    } finally {
      clearTimeout(timer);
      this.active = undefined;
    }
  }
}
