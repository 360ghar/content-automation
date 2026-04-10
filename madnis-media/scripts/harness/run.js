#!/usr/bin/env node

const { spawnSync } = require('node:child_process')

const {
  getRepoRoot,
  getSmokeEnvironmentStatus,
  loadScenarioManifest,
  selectScenariosForPaths,
} = require('./lib')

function fail(message) {
  console.error(message)
  process.exit(1)
}

function runCommand(command, cwd) {
  const result = spawnSync(command, {
    cwd,
    env: process.env,
    shell: true,
    stdio: 'inherit',
  })

  if (result.status !== 0) {
    process.exit(result.status || 1)
  }
}

function runScenarios(scenarios, cwd) {
  if (!scenarios.length) {
    console.log('No harness scenarios selected.')
    return
  }

  for (const scenario of scenarios) {
    const scenarioCwd = scenario.cwd ? require('node:path').join(cwd, scenario.cwd) : cwd
    console.log(`\n[harness] ${scenario.id}: ${scenario.description}`)
    for (const command of scenario.commands) {
      console.log(`[harness] running: ${command}`)
      runCommand(command, scenarioCwd)
    }
  }
}

function main() {
  const repoRoot = getRepoRoot()
  const scenarios = loadScenarioManifest(repoRoot)
  const mode = process.argv[2]

  if (!mode) {
    fail('Usage: node scripts/harness/run.js <backend|frontend|smoke|changed> [paths...]')
  }

  if (mode === 'backend') {
    runScenarios(
      scenarios.filter((scenario) =>
        ['backend-api-contracts', 'backend-pipeline-contracts', 'backend-migration-contracts'].includes(
          scenario.id,
        ),
      ),
      repoRoot,
    )
    return
  }

  if (mode === 'frontend') {
    runScenarios(
      scenarios.filter((scenario) => scenario.id === 'frontend-boundary-contracts'),
      repoRoot,
    )
    return
  }

  if (mode === 'smoke') {
    const status = getSmokeEnvironmentStatus(process.env)
    if (!status.shouldRun) {
      console.log(
        `[harness] skipping persistent smoke checks; missing ${status.missing.join(', ')} or RUN_PERSISTENT_SMOKE is not "1".`,
      )
      return
    }

    runScenarios(
      scenarios.filter((scenario) => scenario.id === 'persistent-smoke-contracts'),
      repoRoot,
    )
    return
  }

  if (mode === 'changed') {
    const changedPaths = process.argv.slice(3)
    const selected = selectScenariosForPaths(changedPaths, scenarios)
    console.log(
      `[harness] selected scenarios: ${selected.map((scenario) => scenario.id).join(', ') || 'none'}`,
    )
    runScenarios(selected, repoRoot)
    return
  }

  fail(`Unknown harness mode "${mode}"`)
}

main()
