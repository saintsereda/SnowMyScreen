// Puts the public part of the repo into dist/site for Cloudflare.
// New folders in the repo root are published unless they are listed in PRIVATE.
import { cpSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync, copyFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = dirname(here);
const dist = join(repo, "dist/site");
const sizesFile = join(repo, "dist/worker/video-sizes.json");
const PRIVATE = new Set(["cloudflare", "content", "scripts", "src", "tests", "node_modules", "dist", "CNAME", "README.md",
  "package.json", "package-lock.json", "wrangler.jsonc"]);
const LIMIT = 25 * 1024 * 1024; // Cloudflare refuses larger files
const PART = 1 << 20; // keep in step with worker.js

rmSync(dist, { recursive: true, force: true });
mkdirSync(dist, { recursive: true });
for (const name of readdirSync(repo)) {
  if (name.startsWith(".") || PRIVATE.has(name)) continue;
  cpSync(join(repo, name), join(dist, name), {
    recursive: true,
    filter: (path) => {
      const info = statSync(path);
      if (info.isFile() && info.size > LIMIT) {
        console.warn(`Skipped, over 25 MiB: ${path}`);
        return false;
      }
      return !path.endsWith(".DS_Store");
    },
  });
}
copyFileSync(join(here, "_headers"), join(dist, "_headers"));

const sizes = {};
for (const name of readdirSync(join(dist, "videos")).filter((file) => file.endsWith(".mp4")).sort()) {
  const video = readFileSync(join(dist, "videos", name));
  sizes[`/videos/${name}`] = video.length;
  mkdirSync(join(dist, "_video-parts", name), { recursive: true });
  for (let i = 0; i * PART < video.length; i++) {
    writeFileSync(join(dist, "_video-parts", name, `${i}.bin`), video.subarray(i * PART, (i + 1) * PART));
  }
}
mkdirSync(dirname(sizesFile), { recursive: true });
writeFileSync(sizesFile, JSON.stringify(sizes, null, 2) + "\n");
console.log(`Built ${dist}: ${Object.keys(sizes).length} videos`);
