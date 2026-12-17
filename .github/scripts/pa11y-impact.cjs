const config = require("../../.pa11yci.cjs");
const { selectedUrls } = require("./accessibility-urls.cjs");

if (!process.env.ACCESSIBILITY_URLS) throw new Error("Missing incremental accessibility URLs");
module.exports = { ...config, urls: selectedUrls() };
