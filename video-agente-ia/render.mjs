// Renderiza scene.html quadro a quadro e monta o MP4 com a trilha.
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';

const FPS = 30, DUR = 15, W = 1080, H = Number(process.env.H || 1350);
const SCENE = process.env.SCENE || 'scene.html', OUT = process.env.OUT || 'willweb-agente-ia.mp4';
const dir = path.dirname(new URL(import.meta.url).pathname);
// argumento opcional: lista de tempos para exportar só alguns quadros
const only = process.argv[2];
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: W, height: H } });
await page.goto('file://' + path.join(dir, SCENE));
await page.evaluate(() => document.fonts.ready);
await page.evaluate((v) => window.setVoice(v), JSON.parse(readFileSync(path.join(dir, 'voice_env.json'))));

if (only) {
  for (const t of only.split(',').map(Number)) {
    await page.evaluate((t) => window.render(t), t);
    await page.screenshot({ path: path.join(dir, 'preview', `t${t.toFixed(2)}.png`) });
  }
  await browser.close();
  process.exit(0);
}

const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
  '-i', path.join(dir, 'audio/mix.wav'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p',
  '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', path.join(dir, OUT)], { stdio: ['pipe', 'inherit', 'inherit'] });
const total = FPS * DUR;
for (let f = 0; f < total; f++) {
  await page.evaluate((t) => window.render(t), f / FPS);
  const buf = await page.screenshot({ type: 'jpeg', quality: 95 });
  if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
  if (f % 60 === 0) console.log(`quadro ${f}/${total}`);
}
ff.stdin.end();
await new Promise((r) => ff.on('close', r));
await browser.close();
console.log('pronto');
