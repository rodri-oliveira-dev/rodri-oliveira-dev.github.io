import { createWebPushBootstrap } from "./web-push-bootstrap.mjs";

export { createWebPushBootstrap };

const root = globalThis.document?.querySelector("[data-web-push]");
if (root) {
  const bootstrap = createWebPushBootstrap({ root });
  void bootstrap().catch(() => {});
  globalThis.window?.addEventListener("pageshow", (event) => {
    if (event.persisted) void bootstrap().catch(() => {});
  });
}
