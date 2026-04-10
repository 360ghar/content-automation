const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')

const {
  getSmokeEnvironmentStatus,
  loadScenarioManifest,
  selectScenariosForPaths,
  validateRepoSurface,
} = require('./lib')

test('selectScenariosForPaths selects frontend boundary checks for frontend-only changes', () => {
  const scenarios = loadScenarioManifest()
  const selected = selectScenariosForPaths(['apps/frontend/src/pages/ProjectPage.tsx'], scenarios)

  assert.deepEqual(selected.map((scenario) => scenario.id), ['frontend-boundary-contracts'])
})

test('selectScenariosForPaths selects backend api and pipeline checks for pipeline changes', () => {
  const scenarios = loadScenarioManifest()
  const selected = selectScenariosForPaths(
    ['apps/backend/app/pipeline/orchestrator.py'],
    scenarios,
  )

  assert.deepEqual(selected.map((scenario) => scenario.id), [
    'backend-api-contracts',
    'backend-pipeline-contracts',
  ])
})

test('selectScenariosForPaths selects migration checks for migration changes', () => {
  const scenarios = loadScenarioManifest()
  const selected = selectScenariosForPaths(['supabase/migrations/011_audit_and_function_hardening.sql'], scenarios)

  assert.deepEqual(selected.map((scenario) => scenario.id), ['backend-migration-contracts'])
})

test('selectScenariosForPaths treats shared-type changes as frontend and backend contract work', () => {
  const scenarios = loadScenarioManifest()
  const selected = selectScenariosForPaths(['packages/shared/src/types/index.ts'], scenarios)

  assert.deepEqual(selected.map((scenario) => scenario.id), [
    'backend-api-contracts',
    'frontend-boundary-contracts',
  ])
})

test('selectScenariosForPaths treats contracts-package changes as frontend and backend contract work', () => {
  const scenarios = loadScenarioManifest()
  const selected = selectScenariosForPaths(['packages/contracts/src/index.ts'], scenarios)

  assert.deepEqual(selected.map((scenario) => scenario.id), [
    'backend-api-contracts',
    'frontend-boundary-contracts',
  ])
})

test('getSmokeEnvironmentStatus reports missing required variables', () => {
  const result = getSmokeEnvironmentStatus({})

  assert.equal(result.shouldRun, false)
  assert.deepEqual(result.missing, [
    'RUN_PERSISTENT_SMOKE',
    'TEST_AUTH_TOKEN',
    'TEST_PROJECT_ID',
  ])
})

test('getSmokeEnvironmentStatus enables smoke checks when required variables are present', () => {
  const result = getSmokeEnvironmentStatus({
    RUN_PERSISTENT_SMOKE: '1',
    TEST_AUTH_TOKEN: 'token',
    TEST_PROJECT_ID: 'project-id',
  })

  assert.equal(result.shouldRun, true)
  assert.deepEqual(result.missing, [])
})

test('validateRepoSurface rejects package scripts that escape the repo', () => {
  const repoRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'harness-repo-'))
  const agentsPath = path.join(repoRoot, '..', 'AGENTS.md')
  fs.mkdirSync(path.join(repoRoot, 'scripts', 'harness'), { recursive: true })
  fs.writeFileSync(
    path.join(repoRoot, 'package.json'),
    JSON.stringify(
      {
        scripts: {
          'db:migrate': '../scripts/supabase-migrate.sh up',
          'harness:backend': 'node scripts/harness/run.js backend',
        },
      },
      null,
      2,
    ),
  )
  fs.writeFileSync(path.join(repoRoot, 'README.md'), 'Run `npm run harness:backend`.\n')
  fs.writeFileSync(agentsPath, 'Use `npm run harness:backend` and inspect `madnis-media/scripts/harness/run.js`.\n')
  fs.writeFileSync(
    path.join(repoRoot, 'scripts', 'harness', 'scenarios.json'),
    JSON.stringify(
      [
        {
          id: 'backend-api-contracts',
          checks: ['apps/backend/tests/test_api_contracts.py'],
        },
      ],
      null,
      2,
    ),
  )

  const issues = validateRepoSurface({
    repoRoot,
    agentsPath,
  })

  assert.match(issues.join('\n'), /must not reference parent-relative helpers/)
})

test('validateRepoSurface rejects missing commands, missing paths, and missing scenario targets', () => {
  const repoRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'harness-repo-'))
  const agentsPath = path.join(repoRoot, '..', 'AGENTS.md')
  fs.mkdirSync(path.join(repoRoot, 'scripts', 'harness'), { recursive: true })
  fs.writeFileSync(
    path.join(repoRoot, 'package.json'),
    JSON.stringify(
      {
        scripts: {
          'harness:backend': 'node scripts/harness/run.js backend',
        },
      },
      null,
      2,
    ),
  )
  fs.writeFileSync(
    path.join(repoRoot, 'README.md'),
    'Run `npm run harness:backend` and `npm run harness:frontend`.\n',
  )
  fs.writeFileSync(
    agentsPath,
    'Inspect `madnis-media/scripts/harness/run.js` and `madnis-media/apps/backend/tests/test_missing.py`.\n',
  )
  fs.writeFileSync(
    path.join(repoRoot, 'scripts', 'harness', 'scenarios.json'),
    JSON.stringify(
      [
        {
          id: 'backend-api-contracts',
          checks: ['apps/backend/tests/test_missing.py'],
        },
      ],
      null,
      2,
    ),
  )
  fs.writeFileSync(path.join(repoRoot, 'scripts', 'harness', 'run.js'), 'console.log("ok")\n')

  const issues = validateRepoSurface({
    repoRoot,
    agentsPath,
  })

  assert.match(issues.join('\n'), /README.md references missing npm script "harness:frontend"/)
  assert.match(issues.join('\n'), /AGENTS.md references missing path "madnis-media\/apps\/backend\/tests\/test_missing.py"/)
  assert.match(issues.join('\n'), /Scenario "backend-api-contracts" references missing check/)
})
