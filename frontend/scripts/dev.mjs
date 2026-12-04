import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const frontendDirectory = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const projectDirectory = resolve(frontendDirectory, '..')
const backendDirectory = resolve(projectDirectory, 'backend')
const pythonPath = process.platform === 'win32'
  ? resolve(backendDirectory, '.venv', 'Scripts', 'python.exe')
  : resolve(backendDirectory, '.venv', 'bin', 'python')

if (!existsSync(pythonPath)) {
  console.error(`Python virtual environment not found at ${pythonPath}`)
  console.error('Create it with: cd backend; python -m venv .venv; pip install -r requirements.txt')
  process.exit(1)
}

const api = spawn(pythonPath, ['manage.py', 'runserver', '127.0.0.1:5001'], {
  cwd: backendDirectory,
  stdio: 'inherit',
})
const collector = spawn(pythonPath, ['manage.py', 'run_site24x7_sync'], {
  cwd: backendDirectory,
  stdio: 'inherit',
})
const vite = spawn(process.execPath, [resolve(frontendDirectory, 'node_modules', 'vite', 'bin', 'vite.js')], {
  cwd: frontendDirectory,
  stdio: 'inherit',
})

let stopping = false
const stop = (code = 0) => {
  if (stopping) return
  stopping = true
  api.kill()
  collector.kill()
  vite.kill()
  process.exit(code)
}

api.on('exit', (code) => stop(code ?? 1))
vite.on('exit', (code) => stop(code ?? 0))
process.on('SIGINT', () => stop())
process.on('SIGTERM', () => stop())
