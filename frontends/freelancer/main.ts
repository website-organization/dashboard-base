import { liveView } from "../shared/live-view";
import { AuthenticationApi } from "./generated/apis/AuthenticationApi";
import { LeadsApi } from "./generated/apis/LeadsApi";
import { ProgressApi } from "./generated/apis/ProgressApi";
import { startLeadWorkspace } from "./lead-workspace";
import { workspaceLayout } from "./workspace-layout";
import { element, onAction } from "../shared/elements";
import { startLogin } from "../shared/login";
import "../shared/style.css";
import "./style.css";

let token = "";
const options = { csrfToken: () => token };
const authentication = new AuthenticationApi(options);
const leads = new LeadsApi(options);

startLogin(
  authentication,
  "FREELANCER",
  async (session) => {
    element("#application").innerHTML = workspaceLayout;
    element("#username").textContent = session.username;
    onAction("#logout", async () => {
      await authentication.logout();
      location.reload();
    });
    await startLeadWorkspace(leads, new ProgressApi(options));
    liveView({
      element: element("#application"),
      tables: ["users"],
      refresh: async () => {
        const current = await authentication.getSession();
        token = current.csrf_token;
        element("#username").textContent = current.username;
      },
    });
  },
  (value) => {
    token = value;
  },
);
