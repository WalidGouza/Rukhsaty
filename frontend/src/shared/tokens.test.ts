/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { expect, test } from 'vitest'

// docs/design/tokens.css is the source of truth; the app ships a copy because Vite only serves frontend/
test('the app tokens are an exact copy of docs/design/tokens.css', () => {
  const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8').replace(/\r\n/g, '\n')
  expect(read('./tokens.css')).toBe(read('../../../docs/design/tokens.css'))
})
