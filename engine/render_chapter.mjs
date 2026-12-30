#!/usr/bin/env node
import { spawnSync } from "node:child_process";

const args = process.argv.slice(2);
if (args.length < 2) {
  console.error("Usage: node engine/render_chapter.mjs <input.html> <output.mp4> [--mode fast_720p_on_twos|full_1080p] [--duration SEC]");
  process.exit(1);
}

const inputHtml = args[0];
const outputMp4 = args[1];
let mode = "fast_720p_on_twos";
let duration = null;

for (let i = 2; i < args.length; i++) {
  if (args[i] === "--mode" && args[i + 1]) mode = args[++i];
  if (args[i] === "--duration" && args[i + 1]) duration = args[++i];
}

const isFast = mode === "fast_720p_on_twos";
const width = isFast ? "1280" : "1920";
const height = isFast ? "720" : "1080";
const fps = isFast ? "15" : "30";

const cmdArgs = [
  "-y", "seek2mp4", "render", inputHtml,
  "-o", outputMp4,
  "--width", width,
  "--height", height,
  "--fps", fps,
  "--preset", isFast ? "fast" : "balanced"
];
if (duration) cmdArgs.push("--duration", String(duration));

console.log(`[render] npx ${cmdArgs.join(" ")}`);
const res = spawnSync("npx", cmdArgs, { stdio: "inherit", shell: process.platform === "win32" });
process.exit(res.status ?? 1);
