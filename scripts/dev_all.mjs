import http from 'node:http';
import { spawn } from 'node:child_process';

const checkBackend = () => new Promise((resolve) => {
  const req = http.get('http://127.0.0.1:8000/api/health', { timeout: 1500 }, (res) => {
    res.resume();
    resolve(res.statusCode >= 200 && res.statusCode < 500);
  });
  req.on('error', () => resolve(false));
  req.on('timeout', () => { req.destroy(); resolve(false); });
});

async function main() {
  let backendProc = null;
  const alreadyUp = await checkBackend();
  if (!alreadyUp) {
    console.log('[dev] Starting FastAPI backend on http://127.0.0.1:8000 ...');
    backendProc = spawn(
      process.platform === 'win32' ? 'python' : 'python3',
      ['-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', '8000', '--reload', '--reload-dir', 'backend', '--reload-dir', 'AI', '--timeout-graceful-shutdown', '3'],
      { stdio: 'inherit', shell: false }
    );
    for (let i = 0; i < 30; i++) {
      if (await checkBackend()) break;
      await new Promise((r) => setTimeout(r, 500));
    }
  } else {
    console.log('[dev] Reusing running FastAPI backend on http://127.0.0.1:8000');
  }

  const viteProc = spawn(
    process.platform === 'win32' ? 'npm.cmd' : 'npm',
    ['--prefix', 'frontend', 'run', 'dev'],
    { stdio: 'inherit', shell: process.platform === 'win32' }
  );

  const shutdown = () => {
    viteProc.kill();
    if (backendProc) backendProc.kill();
    process.exit(0);
  };
  process.on('SIGINT', shutdown);
  process.on('SIGTERM', shutdown);
  viteProc.on('exit', (code) => {
    if (backendProc) backendProc.kill();
    process.exit(code || 0);
  });
}

main();
