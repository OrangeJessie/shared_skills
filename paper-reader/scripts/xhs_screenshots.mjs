#!/usr/bin/env node
import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);

const DEFAULT_NODE_MODULES = path.join(
  os.homedir(),
  ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules",
);

function loadPackage(name, { optional = false } = {}) {
  const candidates = [
    name,
    path.join(DEFAULT_NODE_MODULES, name),
  ];
  for (const candidate of candidates) {
    try {
      return require(candidate);
    } catch {
      // Try the next candidate.
    }
  }
  if (optional) return null;
  throw new Error(
    `Cannot load ${name}. Run with the bundled Node runtime or set NODE_PATH to a node_modules directory containing ${name}.`,
  );
}

const { chromium } = loadPackage("playwright");
const sharp = loadPackage("sharp", { optional: true });

const DEFAULTS = {
  width: 1080,
  height: 1440,
  scale: 1,
  mode: "auto",
  max: 9,
  navOffset: 78,
  padBottom: 2200,
  contactSheet: true,
  archive: false,
  zip: true,
  prefix: "xhs",
};

function usage() {
  return `Usage:
  node scripts/xhs_screenshots.mjs <report.html|file://...> [options]

Options:
  --out-dir <dir>          Output directory. Default: <report-dir>/xhs_screenshots/<report-name>
  --mode <auto|sections|slices>
  --target <selector|text> Add one screenshot target. Can repeat.
  --config <json>          JSON with {"targets":[{"name","target","offset"}]}
  --width <px>             Default: 1080
  --height <px>            Default: 1440
  --scale <n>              Device scale factor. Default: 1
  --max <n>                Max screenshots. Default: 9
  --prefix <name>          File prefix for slice mode. Default: xhs
  --nav-offset <px>        Scroll offset for sticky nav. Default: 78
  --pad-bottom <px>        Extra bottom padding to avoid final-section clipping. Default: 2200
  --archive                Save 00_full_page.png as an archive screenshot.
  --no-contact-sheet       Do not create 00_contact_sheet.png.
  --no-zip                 Do not create a zip archive.
  --chrome <path>          Browser executable path.
  --help

Examples:
  node scripts/xhs_screenshots.mjs workspace/paper-reports/2601.05242_gdpo_paper_report.html
  node scripts/xhs_screenshots.mjs report.html --mode slices --max 8
  node scripts/xhs_screenshots.mjs report.html --target '#overview' --target '#method' --target 'Table 1'
`;
}

function parseArgs(argv) {
  const args = [...argv];
  const opts = { ...DEFAULTS, targets: [] };
  let report = null;

  while (args.length) {
    const arg = args.shift();
    if (!arg) continue;
    if (arg === "--help" || arg === "-h") {
      opts.help = true;
      continue;
    }
    if (!arg.startsWith("--") && !report) {
      report = arg;
      continue;
    }
    const readValue = () => {
      const value = args.shift();
      if (!value) throw new Error(`Missing value after ${arg}`);
      return value;
    };
    switch (arg) {
      case "--out-dir":
        opts.outDir = readValue();
        break;
      case "--mode":
        opts.mode = readValue();
        break;
      case "--target":
        opts.targets.push(readValue());
        break;
      case "--config":
        opts.config = readValue();
        break;
      case "--width":
        opts.width = Number(readValue());
        break;
      case "--height":
        opts.height = Number(readValue());
        break;
      case "--scale":
        opts.scale = Number(readValue());
        break;
      case "--max":
        opts.max = Number(readValue());
        break;
      case "--prefix":
        opts.prefix = readValue();
        break;
      case "--nav-offset":
        opts.navOffset = Number(readValue());
        break;
      case "--pad-bottom":
        opts.padBottom = Number(readValue());
        break;
      case "--archive":
        opts.archive = true;
        break;
      case "--no-contact-sheet":
        opts.contactSheet = false;
        break;
      case "--no-zip":
        opts.zip = false;
        break;
      case "--chrome":
        opts.chrome = readValue();
        break;
      default:
        throw new Error(`Unknown argument: ${arg}`);
    }
  }

  if (opts.help) return opts;
  if (!report) throw new Error("Missing report path or file URL.");
  if (!["auto", "sections", "slices"].includes(opts.mode)) {
    throw new Error("--mode must be auto, sections, or slices.");
  }
  for (const key of ["width", "height", "scale", "max", "navOffset", "padBottom"]) {
    if (!Number.isFinite(opts[key]) || opts[key] <= 0) throw new Error(`Invalid --${key}: ${opts[key]}`);
  }
  opts.report = report;
  return opts;
}

function slugify(value, fallback = "shot") {
  const ascii = String(value || "")
    .normalize("NFKD")
    .replace(/[^\w\s-]+/g, "")
    .trim()
    .replace(/[-\s]+/g, "_")
    .toLowerCase();
  return ascii || fallback;
}

function fileUrlFor(input) {
  if (input.startsWith("file://")) return input;
  if (/^https?:\/\//i.test(input)) return input;
  return pathToFileURL(path.resolve(input)).href;
}

function reportPathFor(input) {
  if (input.startsWith("file://")) {
    return decodeURIComponent(new URL(input).pathname);
  }
  if (/^https?:\/\//i.test(input)) return null;
  return path.resolve(input);
}

function defaultOutDir(reportInput) {
  const reportPath = reportPathFor(reportInput);
  if (!reportPath) return path.resolve("xhs_screenshots");
  const base = path.basename(reportPath, path.extname(reportPath));
  return path.join(path.dirname(reportPath), "xhs_screenshots", base);
}

async function pathExists(filePath) {
  try {
    await fs.access(filePath);
    return true;
  } catch {
    return false;
  }
}

async function findChromiumExecutable(explicitPath) {
  if (explicitPath) return explicitPath;
  const envPath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH || process.env.CHROME_PATH;
  if (envPath) return envPath;

  const cacheRoot = path.join(os.homedir(), "Library/Caches/ms-playwright");
  try {
    const entries = await fs.readdir(cacheRoot);
    const chromiumDirs = entries.filter((entry) => entry.startsWith("chromium-")).sort().reverse();
    for (const dir of chromiumDirs) {
      const candidate = path.join(
        cacheRoot,
        dir,
        "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
      );
      if (await pathExists(candidate)) return candidate;
    }
  } catch {
    // Playwright can still use its own default if browsers are installed.
  }

  const macChrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  if (await pathExists(macChrome)) return macChrome;
  return null;
}

async function cleanOutputDir(outDir) {
  await fs.mkdir(outDir, { recursive: true });
  const entries = await fs.readdir(outDir);
  await Promise.all(
    entries
      .filter((entry) => entry.endsWith(".png") || entry === "manifest.json")
      .map((entry) => fs.rm(path.join(outDir, entry), { force: true })),
  );
}

async function loadConfigTargets(configPath) {
  if (!configPath) return [];
  const data = JSON.parse(await fs.readFile(configPath, "utf8"));
  return (data.targets || []).map((target, index) => ({
    name: target.name || target.title || target.target || `target_${index + 1}`,
    target: target.target || target.selector || target.text,
    offset: Number(target.offset || 0),
  }));
}

async function autoSectionTargets(page, opts) {
  const sections = await page.evaluate((navOffset) => {
    const clamp = (value) => Math.max(0, Math.floor(value - navOffset));
    const labelFor = (el, fallback) => {
      const heading = el.querySelector("h1,h2,h3");
      return (heading?.textContent || el.id || fallback).trim();
    };
    const targets = [];
    const hero = document.querySelector(".hero, .multi-hero, header, .hero-card");
    if (hero) {
      targets.push({
        name: "cover_tldr",
        y: 0,
        target: "cover",
      });
    }
    for (const el of Array.from(document.querySelectorAll("section[id]"))) {
      const rectTop = el.getBoundingClientRect().top + window.scrollY;
      targets.push({
        name: el.id || labelFor(el, "section"),
        y: clamp(rectTop),
        target: `#${el.id}`,
      });
    }
    return targets;
  }, opts.navOffset);

  const unique = [];
  const seen = new Set();
  for (const target of sections) {
    const key = Math.round(target.y / 10);
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push(target);
  }
  return unique.slice(0, opts.max);
}

async function yForTarget(page, target, navOffset) {
  if (target.startsWith("#") || target.startsWith(".") || target.startsWith("[")) {
    return page.locator(target).evaluate((el, offset) => {
      return Math.max(0, Math.floor(el.getBoundingClientRect().top + window.scrollY - offset));
    }, navOffset);
  }
  return page.evaluate(
    ({ text, offset }) => {
      const candidates = Array.from(document.querySelectorAll("h1,h2,h3,h4,p,strong,th,td,caption"));
      const hit = candidates.find((el) => (el.textContent || "").trim().includes(text));
      if (!hit) throw new Error(`Cannot find target text: ${text}`);
      const parent = hit.closest(".table-block, .figure-block, .section-card, article, section, header") || hit;
      return Math.max(0, Math.floor(parent.getBoundingClientRect().top + window.scrollY - offset));
    },
    { text: target, offset: navOffset },
  );
}

async function explicitTargets(page, opts, configTargets) {
  const cliTargets = opts.targets.map((target, index) => ({
    name: target,
    target,
    offset: index === 0 && target === "cover" ? 0 : 0,
  }));
  const targets = [...configTargets, ...cliTargets];
  const resolved = [];
  for (const item of targets.slice(0, opts.max)) {
    const target = String(item.target || item.name || "");
    const y = target === "cover" ? 0 : await yForTarget(page, target, opts.navOffset);
    resolved.push({
      name: item.name || target,
      target,
      y: Math.max(0, Math.floor(y + Number(item.offset || 0))),
    });
  }
  return resolved;
}

async function sliceTargets(page, opts) {
  const totalHeight = await page.evaluate(() => {
    return Math.max(
      document.body.scrollHeight,
      document.documentElement.scrollHeight,
      document.body.offsetHeight,
      document.documentElement.offsetHeight,
    );
  });
  const maxStart = Math.max(0, totalHeight - opts.height);
  const starts = [];
  for (let y = 0; y <= maxStart && starts.length < opts.max; y += opts.height) {
    starts.push(y);
  }
  if (starts.length && starts[starts.length - 1] !== maxStart && starts.length < opts.max) {
    starts.push(maxStart);
  }
  if (!starts.length) starts.push(0);
  return starts.map((y, index) => ({
    name: `${opts.prefix}_${String(index + 1).padStart(2, "0")}`,
    target: "slice",
    y,
  }));
}

async function makeContactSheet(outDir, pages) {
  if (!sharp || pages.length === 0) return null;
  const thumbWidth = 216;
  const thumbHeight = 288;
  const gap = 12;
  const cols = Math.min(3, pages.length);
  const rows = Math.ceil(pages.length / cols);
  const sheetWidth = cols * thumbWidth + (cols + 1) * gap;
  const sheetHeight = rows * thumbHeight + (rows + 1) * gap;
  const composites = [];

  for (const [idx, page] of pages.entries()) {
    const input = await sharp(page.file)
      .resize(thumbWidth, thumbHeight, { fit: "cover", position: "top" })
      .png()
      .toBuffer();
    composites.push({
      input,
      left: gap + (idx % cols) * (thumbWidth + gap),
      top: gap + Math.floor(idx / cols) * (thumbHeight + gap),
    });
  }

  const contactSheet = path.join(outDir, "00_contact_sheet.png");
  await sharp({
    create: {
      width: sheetWidth,
      height: sheetHeight,
      channels: 4,
      background: "#f6f9fd",
    },
  })
    .composite(composites)
    .png()
    .toFile(contactSheet);
  return contactSheet;
}

async function zipDirectory(outDir) {
  const zipPath = `${outDir}.zip`;
  await fs.rm(zipPath, { force: true });
  return new Promise((resolve) => {
    const child = spawn("zip", ["-qr", zipPath, "."], { cwd: outDir, stdio: "ignore" });
    child.on("error", () => resolve(null));
    child.on("close", (code) => resolve(code === 0 ? zipPath : null));
  });
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) {
    console.log(usage());
    return;
  }

  const outDir = path.resolve(opts.outDir || defaultOutDir(opts.report));
  const reportUrl = fileUrlFor(opts.report);
  const configTargets = await loadConfigTargets(opts.config);
  await cleanOutputDir(outDir);
  await fs.rm(`${outDir}.zip`, { force: true });

  const executablePath = await findChromiumExecutable(opts.chrome);
  const launchOptions = {
    headless: true,
    args: ["--allow-file-access-from-files", "--disable-gpu", "--no-sandbox"],
  };
  if (executablePath) launchOptions.executablePath = executablePath;

  const browser = await chromium.launch(launchOptions);
  const context = await browser.newContext({
    viewport: { width: opts.width, height: opts.height },
    deviceScaleFactor: opts.scale,
    locale: "zh-CN",
    colorScheme: "light",
  });
  const page = await context.newPage();
  await page.goto(reportUrl, { waitUntil: "networkidle" });
  await page.emulateMedia({ media: "screen" });
  await page.addStyleTag({
    content: `
      html { scroll-behavior: auto !important; }
      body { background: #f7f8fb !important; }
      body::after { content: ""; display: block; height: ${opts.padBottom}px; }
      .glossary-popover { display: none !important; }
    `,
  });
  await page.waitForTimeout(800);

  let targets;
  if (configTargets.length || opts.targets.length) {
    targets = await explicitTargets(page, opts, configTargets);
  } else if (opts.mode === "sections") {
    targets = await autoSectionTargets(page, opts);
  } else if (opts.mode === "slices") {
    targets = await sliceTargets(page, opts);
  } else {
    const sectionTargets = await autoSectionTargets(page, opts);
    targets = sectionTargets.length >= 3 ? sectionTargets : await sliceTargets(page, opts);
  }

  const pages = [];
  for (const [idx, target] of targets.entries()) {
    const index = String(idx + 1).padStart(2, "0");
    const fileName = `${index}_${slugify(target.name, `${opts.prefix}_${index}`)}.png`;
    const file = path.join(outDir, fileName);
    await page.evaluate((scrollY) => window.scrollTo(0, scrollY), target.y);
    await page.waitForTimeout(280);
    const actualScrollY = await page.evaluate(() => window.scrollY);
    await page.screenshot({ path: file, fullPage: false });
    pages.push({
      index: idx + 1,
      file,
      width: opts.width,
      height: opts.height,
      target: target.target,
      scrollY: target.y,
      actualScrollY,
    });
  }

  let archiveFile = null;
  if (opts.archive) {
    archiveFile = path.join(outDir, "00_full_page.png");
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(200);
    await page.screenshot({ path: archiveFile, fullPage: true });
  }

  await browser.close();

  const contactSheet = opts.contactSheet ? await makeContactSheet(outDir, pages) : null;
  let zipPath = opts.zip ? `${outDir}.zip` : null;
  const manifest = {
    report: opts.report,
    reportUrl,
    outDir,
    width: opts.width,
    height: opts.height,
    scale: opts.scale,
    mode: opts.mode,
    archiveFile,
    contactSheet,
    zipPath,
    pages,
  };
  await fs.writeFile(path.join(outDir, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
  if (opts.zip) {
    zipPath = await zipDirectory(outDir);
    if (zipPath !== manifest.zipPath) {
      manifest.zipPath = zipPath;
      await fs.writeFile(path.join(outDir, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
    }
  }
  console.log(JSON.stringify(manifest, null, 2));
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});
