// 書き出し: 127.0.0.1 のローカルサーバーでこのフォルダだけを公開し、ヘッドレスブラウザで scene.html を開いて
// setT を1フレームずつ進めて画像化 → ffmpeg で MP4 にする。
// 使い方: node render.mjs <制作フォルダ> [preview|full] [出力mp4]
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
const require = createRequire('/opt/npm-tools/node_modules/');
const { chromium } = require('playwright');

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const folder = path.resolve(process.argv[2]); const mode = process.argv[3] || 'full'; const outMp4 = process.argv[4];
const rel = path.relative(ROOT, folder);
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json; charset=utf-8', '.wav': 'audio/wav' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' }); fs.createReadStream(p).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] });
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
const errs = []; page.on('pageerror', e => errs.push(String(e))); page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
const url = `http://127.0.0.1:${port}/${rel.split(path.sep).map(encodeURIComponent).join('/')}/scene.html`;
await page.goto(url);
await page.waitForFunction(() => window.ready === true, null, { timeout: 120000 }).catch(e => { console.error('LOAD FAIL', errs.join('\n')); process.exit(1); });
const dur = await page.evaluate(() => window.DURATION);
const FPS = 30, N = Math.round(dur * FPS);
const qa = [];
async function check(t) {
  const L = await page.evaluate(() => window.getLayout());
  const issues = [];
  const inside = (b, nm) => { if (b && (b[0] < 0 || b[1] < 0 || b[2] > 1080 || b[3] > 1920)) issues.push(`${nm}が画面外`); };
  const ov = (a, b) => a && b && a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  inside(L.title, 'タイトル'); L.subs.forEach(s => inside(s, '字幕')); L.cards.forEach(c => inside(c, 'カード'));
  L.subs.forEach(s => { if (ov(s, L.title)) issues.push('字幕とタイトルが重なり'); L.cards.forEach(c => { if (ov(s, c)) issues.push('字幕とカードが重なり'); }); if (s[2] - s[0] > 1000) issues.push('字幕が長すぎ'); if (s[3] > 1500) issues.push('字幕が低すぎ'); });
  L.cards.forEach(c => { if (ov(c, L.title)) issues.push('カードとタイトルが重なり'); if (c[2] - c[0] > 1080 * 0.8 + 1) issues.push('カード幅80%超'); });
  if (!L.phoneOn) for (const h of L.heads) {
    for (const c of [...L.cards]) if (h.x > c[0] - 40 && h.x < c[2] + 40 && h.top > c[1] && h.top - c[3] < 38) issues.push(`カードと${h.id}の頭の間隔不足(${Math.round(h.top - c[3])}px)`);
    for (const c of [...L.cards, ...L.holos]) if (h.fz < 1 && h.face[0] > c[0] && h.face[0] < c[2] && h.face[1] > c[1] && h.face[1] < c[3]) issues.push(`演出が${h.id}の顔を隠す`);
    if (L.title && h.fz < 1 && h.face[0] > L.title[0] && h.face[0] < L.title[2] && h.face[1] > L.title[1] - 10 && h.face[1] < L.title[3] + 10) issues.push(`タイトルが${h.id}の顔に重なり`);
    if (h.facing > 0.35 && h.fz < 1 && h.face[0] > 60 && h.face[0] < 1020 && h.face[1] > 200 && h.face[1] < 1500) { const lum = await page.evaluate(([x, y]) => window.faceLum(x, y), h.face); if (lum < 70) issues.push(`${h.id}の顔が暗い(${Math.round(lum)})`); }
    if (/^(two)/.test(L.cam) && h.feet - h.top < 480 && h.feet - h.top > 0) issues.push(`${h.id}が小さい(${Math.round(h.feet - h.top)}px)`);
  }
  if (issues.length) qa.push({ t: +t.toFixed(2), issues: [...new Set(issues)] });
}
if (mode === 'preview' || mode === 'stills') {
  const times = JSON.parse(process.argv[4] || '[]');
  const pdir = path.join(folder, 'プレビュー'); fs.mkdirSync(pdir, { recursive: true });
  for (const [i, t] of times.entries()) { await page.evaluate(t => window.setT(t), t); await check(t); await page.screenshot({ path: path.join(pdir, `p${i + 1}_${t.toFixed(1)}s.png`) }); }
  console.log(JSON.stringify({ errs, qa }));
} else {
  const fdir = path.join(folder, 'frames'); fs.rmSync(fdir, { recursive: true, force: true }); fs.mkdirSync(fdir, { recursive: true });
  const t0 = Date.now();
  for (let f = 0; f < N; f++) {
    const t = f / FPS; await page.evaluate(t => window.setT(t), t);
    if (f % 15 === 0) await check(t);
    await page.screenshot({ path: path.join(fdir, `${String(f).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 92 });
    if (f % 300 === 0) console.error(`  frame ${f}/${N} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  const out = outMp4 || path.join(folder, 'out.mp4');
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', '30', '-i', path.join(fdir, '%05d.jpg'), '-i', path.join(folder, 'mix.wav'), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', '30', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', String(N / FPS), '-movflags', '+faststart', out]);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', out, '-vf', 'fps=1,scale=216:384,tile=8x5:padding=4:color=white', '-frames:v', '1', path.join(folder, 'コマ一覧.jpg')]);
  fs.rmSync(fdir, { recursive: true, force: true });
  fs.writeFileSync(path.join(folder, '品質チェック.json'), JSON.stringify({ errs, qa }, null, 1));
  console.log(JSON.stringify({ frames: N, sec: (Date.now() - t0) / 1000, errs: errs.slice(0, 5), qaCount: qa.length, qa: qa.slice(0, 12) }));
}
await browser.close(); server.close();
