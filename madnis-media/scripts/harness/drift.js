#!/usr/bin/env node

const path = require('node:path')

const { getRepoRoot, validateRepoSurface } = require('./lib')

const repoRoot = getRepoRoot()
const agentsPath = path.resolve(repoRoot, '..', 'AGENTS.md')
const issues = validateRepoSurface({ repoRoot, agentsPath })

if (issues.length > 0) {
  console.error('[harness] repo surface drift detected:')
  for (const issue of issues) {
    console.error(`- ${issue}`)
  }
  process.exit(1)
}

console.log('[harness] repo surface is in sync.')
