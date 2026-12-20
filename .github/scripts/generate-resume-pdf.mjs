// Gera as versões PDF dos currículos a partir dos HTMLs publicados.
import { chromium } from 'playwright';
import { execFileSync } from 'node:child_process';
import { stat, readFile, mkdir, writeFile } from 'node:fs/promises';
import { resolve, dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);

const resumes = [
  { language: 'pt-BR', html: 'curriculo/index.html', pdf: 'curriculo/rodrigo-de-oliveira.pdf' },
  { language: 'en', html: 'en/resume/index.html', pdf: 'en/resume/rodrigo-de-oliveira.pdf' },
  { language: 'es-419', html: 'es/curriculo/index.html', pdf: 'es/curriculo/rodrigo-de-oliveira.pdf' },
];

async function verifyPaper(raster, pdf, language) {
  const info = execFileSync('pdfinfo', [pdf], { encoding: 'utf8' });
  const pages = Number(info.match(/^Pages:\s*([1-3])\s*$/m)?.[1]);
  if (!pages) throw new Error(`Paginação inválida no currículo ${language}.`);
  for (let number = 1; number <= pages; number++) {
    const image = execFileSync('pdftocairo', [
      '-png', '-transp', '-r', '36', '-f', String(number), '-l', String(number), '-singlefile', pdf, '-',
    ]).toString('base64');
    const white = await raster.evaluate(async (image) => {
      const preview = new Image();
      preview.src = 'data:image/png;base64,' + image;
      await preview.decode();
      const canvas = document.createElement('canvas');
      canvas.width = preview.width;
      canvas.height = preview.height;
      const context = canvas.getContext('2d');
      context.drawImage(preview, 0, 0);
      const right = canvas.width - 3;
      const bottom = canvas.height - 3;
      const middleX = Math.floor(canvas.width / 2);
      const middleY = Math.floor(canvas.height / 2);
      const margins = [[2, 2], [middleX, 2], [right, 2], [2, middleY], [right, middleY],
        [2, bottom], [middleX, bottom], [right, bottom]];
      return margins.every(([x, y]) => context.getImageData(x, y, 1, 1).data.every(channel => channel === 255));
    }, image);
    if (!white) throw new Error(`Margens do currículo ${language} sem fundo branco opaco na página ${number}.`);
  }
}

const browser = await chromium.launch({ headless: true });
try {
  if (process.env.RUNNER_TEMP) {
    const version = require('playwright/package.json').version;
    const core = require('playwright-core/package.json').version;
    const browserManifest = JSON.parse(await readFile(
      resolve(dirname(require.resolve('playwright-core/package.json')), 'browsers.json'), 'utf8'));
    const bundled = browserManifest.browsers.find(item => item.name === 'chromium-headless-shell');
    if (version !== '1.65.0' || core !== version || bundled?.revision !== '1254'
        || bundled?.browserVersion !== '158.0.8127.18' || browser.version() !== bundled.browserVersion) {
      throw new Error('Unexpected Playwright/Chromium toolchain');
    }
    await writeFile(resolve(process.env.RUNNER_TEMP, 'resume-browser.json'),
      JSON.stringify({ playwright: version, chromium: browser.version(), revision: bundled.revision }));
  }
  const raster = await browser.newPage();
  for (const resume of resumes) {
    const htmlPath = resolve(resume.html);
    const pdfPath = resolve(resume.pdf);
    await mkdir(dirname(pdfPath), { recursive: true });
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    try {
      // PDF builds must not depend on external runtime downloads.
      await page.route(/^https?:\/\//, route => route.abort());
      // Load the linked stylesheet as a resource so the page's CSP stays enforced.
      await page.goto(pathToFileURL(htmlPath).href, { waitUntil: 'domcontentloaded' });
      // Validate the actual print stylesheet, independent of the screen theme.
      await page.emulateMedia({ media: 'print' });
      const stylesheetLoaded = await page.evaluate(() =>
        getComputedStyle(document.body).backgroundColor === 'rgb(255, 255, 255)' &&
        getComputedStyle(document.body).color === 'rgb(21, 37, 55)' &&
        getComputedStyle(document.querySelector('.sheet')).backgroundColor === 'rgb(255, 255, 255)' &&
        getComputedStyle(document.querySelector('.site-header')).display === 'none');
      if (!stylesheetLoaded) throw new Error(`CSS do currículo ${resume.language} não carregou.`);
      await page.evaluate(() => document.fonts.ready);
      await page.pdf({
        path: pdfPath,
        format: 'A4',
        preferCSSPageSize: true,
        printBackground: true,
        tagged: true,
        outline: true,
      });
    } finally {
      await page.close();
    }

    const { size } = await stat(pdfPath);
    const signature = (await readFile(pdfPath)).subarray(0, 5).toString('ascii');
    if (size < 10_000 || signature !== '%PDF-') {
      throw new Error(`PDF ${resume.language} gerado está vazio ou inválido.`);
    }
    await verifyPaper(raster, pdfPath, resume.language);
    console.log(`Currículo PDF ${resume.language} gerado: ${pdfPath} (${size} bytes)`);
  }
} finally {
  await browser.close();
}
