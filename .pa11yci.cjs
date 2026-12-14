const fs = require("node:fs");
const path = require("node:path");

const localOrigin = "http://127.0.0.1:8080";
const languageRoots = ["", "en", "es"];
const pageUrls = languageRoots
  .map((root) => `${localOrigin}/${root ? `${root}/` : ""}`);
const servicePageUrls = [
  `${localOrigin}/servicos/`,
  `${localOrigin}/en/services/`,
  `${localOrigin}/es/servicios/`,
];
const caseStudyUrls = languageRoots
  .map((root) => path.join(root, "case-studies"))
  .filter((root) => fs.existsSync(root))
  .flatMap((root) => fs.readdirSync(root, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && fs.existsSync(path.join(root, entry.name, "index.html")))
    .map((entry) => `${localOrigin}/${root.split(path.sep).join("/")}/${entry.name}/`))
  .sort();
const authorialUrls = ["artigos", "en/articles", "es/articulos"]
  .flatMap((root) => {
    const index = `${localOrigin}/${root}/`;
    const children = fs.existsSync(root) ? fs.readdirSync(root, { withFileTypes: true })
      .filter((entry) => entry.isDirectory() && fs.existsSync(path.join(root, entry.name, "index.html")))
      .map((entry) => `${index}${entry.name}/`) : [];
    return [index, ...children];
  });

module.exports = {
  defaults: {
    standard: "WCAG2AA",
    runners: ["axe", "htmlcs"],
    timeout: 30000,
    wait: 250,
    chromeLaunchConfig: {
      args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    },
  },
  urls: [
    ...pageUrls,
    ...servicePageUrls,
    `${localOrigin}/biblioteca-offline/`,
    `${localOrigin}/en/offline-library/`,
    `${localOrigin}/es/biblioteca-offline/`,
    `${localOrigin}/publicacoes/`,
    `${localOrigin}/en/publications/`,
    `${localOrigin}/es/publicaciones/`,
    ...authorialUrls,
    `${localOrigin}/notificacoes/`,
    `${localOrigin}/privacidade-web-push/`,
    ...[
      ['curriculo/index.html', `${localOrigin}/curriculo/`],
      ['en/resume/index.html', `${localOrigin}/en/resume/`],
      ['es/curriculo/index.html', `${localOrigin}/es/curriculo/`],
    ].filter(([file]) => fs.existsSync(file)).map(([, url]) => url),
    ...caseStudyUrls,
    ...languageRoots.map((root) => `${localOrigin}/${root ? `${root}/` : ""}offline.html`),
    ...languageRoots.map((root) => `${localOrigin}/${root ? `${root}/` : ""}__test_not_found__/`),
  ],
};
