import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

const nginxConf = readFileSync(resolve(process.cwd(), 'nginx.conf'), 'utf8')
const composeFile = readFileSync(
  resolve(process.cwd(), '../infra/docker-compose.yml'),
  'utf8',
)

describe('healthcheck del frontend', () => {
  it('expone /health en nginx sin depender del fallback de la SPA', () => {
    expect(nginxConf).toMatch(/location\s*=\s*\/health/)
    expect(nginxConf).toMatch(/return\s+200/)
  })

  it('comprueba /health en el contenedor web', () => {
    const webSection = composeFile.split('  web:')[1] ?? ''
    expect(webSection).toContain('http://127.0.0.1/health')
    expect(webSection).not.toContain('http://localhost/')
  })
})
