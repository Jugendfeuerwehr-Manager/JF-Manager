import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Access to the running demo: common password and authenticator codes of the fictitious accounts. */
const directory = process.env.E2E_DEMO_DIRECTORY!
const backend = fileURLToPath(new URL('../../backend', import.meta.url))

export const ACCOUNTS = ['admin', 'jugendwart', 'leitung.nord', 'betreuer.mitte'] as const
export type Account = (typeof ACCOUNTS)[number]

export const sessionFile = (account: Account) => join(directory, `${account}.session.json`)

export const password = () => (JSON.parse(readFileSync(join(directory, 'login.json'), 'utf8')) as { password: string }).password

export function authenticatorCode(account: Account): string {
  const lines = readFileSync(join(directory, 'demo.env'), 'utf8').trim().split('\n')
  const env = Object.fromEntries(lines.map((line) => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]))
  const python = process.env.E2E_PYTHON ?? 'python'
  return execFileSync(python, ['manage.py', 'demo_totp', account], { cwd: backend, env: { ...process.env, ...env } }).toString().trim()
}
