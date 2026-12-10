import type { ProxyOptions } from "vite";

export function localSessionProxy(target: string, mode: string): ProxyOptions {
  const cookieName = `dashboard_${mode}_session`;
  return {
    target,
    xfwd: true,
    configure(proxy) {
      proxy.on("proxyReq", (upstream, request) => {
        const cookies = (request.headers.cookie ?? "")
          .split(";")
          .map((cookie) => cookie.trim())
          .filter((cookie) => cookie && !cookie.startsWith("session=") && !/^dashboard_(admin|freelancer)_session=/u.test(cookie));
        const selected = (request.headers.cookie ?? "").split(";").find((cookie) => cookie.trim().startsWith(`${cookieName}=`));
        if (selected) cookies.push(`session=${selected.trim().slice(cookieName.length + 1)}`);
        if (cookies.length) upstream.setHeader("cookie", cookies.join("; "));
        else upstream.removeHeader("cookie");
      });
      proxy.on("proxyRes", (response) => {
        const cookies = response.headers["set-cookie"];
        if (cookies) response.headers["set-cookie"] = cookies.map((cookie) => cookie.replace(/^session=/u, `${cookieName}=`));
      });
    },
  };
}
