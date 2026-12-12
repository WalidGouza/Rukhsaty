/// <reference types="node" />
import { existsSync, readFileSync } from 'node:fs'
import { expect, test } from 'vitest'

// docs/design/tokens.css is the source of truth; the app ships a copy because Vite only serves frontend/
const source = new URL('../../../docs/design/tokens.css', import.meta.url)

// docs/ is never pushed, so this only runs where the docs are (not in CI)
test.skipIf(!existsSync(source))('the app tokens are an exact copy of docs/design/tokens.css', () => {
  const read = (path: URL) => readFileSync(path, 'utf8').replace(/\r\n/g, '\n')
  expect(read(new URL('./tokens.css', import.meta.url))).toBe(read(source))
})
