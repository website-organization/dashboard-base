import type { AuthenticationApi } from "../admin/generated/apis/AuthenticationApi";
import type { UserSession } from "../admin/generated/models/UserSession";
import { element, onAction, showError } from "./elements";

export function startLogin(
  client: Pick<AuthenticationApi, "login" | "logout" | "getSession">,
  role: string,
  signedIn: (session: UserSession) => Promise<void>,
  tokenReceived: (token: string) => void,
): void {
  function loginForm(): void {
    element("#application").innerHTML = `
      <section class="login"><p class="eyebrow">Secret Webdesign · ${role === "ADMIN" ? "Administration" : "Freelancer"}</p>
      <h1>Schön, dass Sie da sind.</h1><p>Melden Sie sich an, um Ihre Projekte zu bearbeiten.</p>
      <form id="login"><label for="username">Nutzername</label><input id="username" autocomplete="username" required maxlength="80" />
      <label for="password">Passwort</label><input id="password" type="password" autocomplete="current-password" required maxlength="256" />
      <button type="submit">Anmelden</button></form><p id="notice" aria-live="polite"></p></section>`;
    onAction("#login", async () => {
      const session = await client.login({
        loginRequest: {
          username: element<HTMLInputElement>("#username").value,
          password: element<HTMLInputElement>("#password").value,
        },
      });
      await accept(session);
    });
  }
  async function accept(session: UserSession): Promise<void> {
    tokenReceived(session.csrf_token);
    if (session.role !== role) {
      element("#application").innerHTML = `<h1>Dieser Bereich ist für ${role === "ADMIN" ? "Administratoren" : "Freelancer"}.</h1>
        <button id="logout" type="button">Abmelden</button><p id="notice" aria-live="polite"></p>`;
      onAction("#logout", async () => {
        await client.logout();
        loginForm();
      });
      return;
    }
    await signedIn(session);
  }
  loginForm();
  void client
    .getSession()
    .then(accept)
    .catch((error: unknown) => {
      if (error instanceof Error && "status" in error && error.status === 401) return;
      showError(error);
    });
}
