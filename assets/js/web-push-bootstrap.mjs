import { WEB_PUSH_CONFIG } from "./web-push-config.mjs";
import { WebPushLifecycle } from "./web-push-lifecycle.mjs";
import { WebPushApiClient, WebPushApiError, WebPushBrowserGateway, WebPushStorage } from "./web-push-platform.mjs";
import { WebPushView } from "./web-push-view.mjs";
import { WebPushTurnstile } from "./web-push-turnstile.mjs";

export const createWebPushBootstrap = ({
  root,
  baseConfig = WEB_PUSH_CONFIG,
  createApi = (baseUrl) => new WebPushApiClient({ baseUrl }),
  createBrowser = () => new WebPushBrowserGateway(),
  createStorage = () => new WebPushStorage(),
  createView = (config) => new WebPushView(root, { config }),
  createChallenge = () => new WebPushTurnstile(root),
  createLifecycle = (dependencies) => new WebPushLifecycle(dependencies),
  wait = (delay) => new Promise((resolve) => globalThis.setTimeout(resolve, delay)),
  configurationRetryDelays = [750],
}) => {
  const disabledApi = Object.freeze({
    register: async () => { throw new Error("Web Push is disabled"); },
    revoke: async () => { throw new Error("Web Push is disabled"); },
  });
  let lifecycle;
  let starting;
  let view;
  let challenge;

  const readPublicConfiguration = async (api) => {
    for (let attempt = 0; ; attempt += 1) {
      try {
        return await api.getPublicConfiguration();
      } catch (error) {
        const delay = configurationRetryDelays[attempt];
        if (!(error instanceof WebPushApiError) || !error.transient || !Number.isFinite(delay)) throw error;
        await wait(delay);
      }
    }
  };

  const safeDiagnostics = new Set([
    "configuration-invalid",
    "configuration-network",
    "configuration-rejected",
    "configuration-temporary",
    "configuration-timeout",
  ]);
  const safeDiagnostic = (error) => error instanceof WebPushApiError && safeDiagnostics.has(error.code)
    ? error.code
    : "configuration-unavailable";

  const bootstrap = async () => {
    if (!lifecycle || lifecycle.config?.availability === "unreachable") {
      starting ??= (async () => {
        let config;
        let api = disabledApi;
        try {
          api = createApi(baseConfig.apiBaseUrl);
          const remote = await readPublicConfiguration(api);
          config = Object.freeze({
            ...baseConfig,
            ...remote,
            availability: remote.enabled ? "available" : "disabled",
            availabilityDiagnostic: remote.enabled ? "available" : "remote-disabled",
          });
        } catch (error) {
          config = Object.freeze({
            ...baseConfig,
            availability: "unreachable",
            availabilityDiagnostic: safeDiagnostic(error),
          });
          api = disabledApi;
        }
        view ??= createView(config);
        challenge ??= createChallenge();
        challenge.configure?.(config.turnstileSiteKey);
        view.challenge = challenge;
        challenge.onChange = () => view.updateActivateButton?.();
        view.configure?.(config);
        lifecycle = createLifecycle({
          config,
          browser: createBrowser(),
          api: config.enabled ? api : disabledApi,
          storage: createStorage(),
          view,
          challenge,
          retryAvailability: bootstrap,
        });
      })().finally(() => {
        starting = undefined;
      });
      await starting;
    }
    await lifecycle.initialize();
  };
  return bootstrap;
};
