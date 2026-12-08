// Use the existing WCAG configuration and thresholds with a proven local subset.
const config = require("../../.pa11yci.cjs");
const allowed = new Set(["/", "/en/", "/es/", "/publicacoes/", "/en/publications/", "/es/publicaciones/"]
  .map((route) => "http://127.0.0.1:8080" + route));
const urls = JSON.parse(process.env.EDITORIAL_URLS || "null");
if (!Array.isArray(urls) || !urls.length || new Set(urls).size !== urls.length
    || urls.some((url) => !allowed.has(url) || !config.urls.includes(url))) {
  throw new Error("Invalid proven editorial accessibility scope");
}
module.exports = { ...config, urls };
