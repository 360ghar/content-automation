const fs = require('node:fs')
const path = require('node:path')

function getRepoRoot(fromPath = __dirname) {
  return path.resolve(fromPath, '..', '..')
}

function getWorkspaceRoot(repoRoot) {
  return path.resolve(repoRoot, '..')
}

function loadScenarioManifest(repoRoot = getRepoRoot()) {
  const manifestPath = path.join(repoRoot, 'scripts', 'harness', 'scenarios.json')
  return JSON.parse(fs.readFileSync(manifestPath, 'utf8'))
}

function normalizePath(filePath) {
  return filePath.replace(/\\/g, '/')
}

function uniqueScenarios(scenarios) {
  const seen = new Set()
  return scenarios.filter((scenario) => {
    if (seen.has(scenario.id)) {
      return false
    }
    seen.add(scenario.id)
    return true
  })
}

function selectScenariosForPaths(paths, scenarios) {
  if (!paths.length) {
    return scenarios.filter((scenario) => scenario.defaultOnEmpty !== false)
  }

  const normalizedPaths = paths.map(normalizePath)
  const selected = scenarios.filter((scenario) =>
    normalizedPaths.some((filePath) =>
      (scenario.pathPrefixes || []).some((prefix) => filePath.startsWith(prefix)),
    ),
  )

  return uniqueScenarios(selected)
}

function getSmokeEnvironmentStatus(env) {
  const required = ['RUN_PERSISTENT_SMOKE', 'TEST_AUTH_TOKEN', 'TEST_PROJECT_ID']
  const missing = required.filter((key) => !env[key])
  return {
    shouldRun: missing.length === 0 && env.RUN_PERSISTENT_SMOKE === '1',
    missing,
  }
}

function extractMarkdownCodeSpans(text) {
  return Array.from(text.matchAll(/`([^`]+)`/g), (match) => match[1])
}

function extractRelativePaths(text) {
  return extractMarkdownCodeSpans(text).filter((token) => {
    if (token.startsWith('npm run ')) {
      return false
    }
    return token.startsWith('madnis-media/') || token.startsWith('apps/') || token.startsWith('packages/') || token.startsWith('supabase/') || token.startsWith('scripts/')
  })
}

function extractNpmCommands(text) {
  return extractMarkdownCodeSpans(text)
    .filter((token) => token.startsWith('npm run '))
    .map((token) => token.slice('npm run '.length).trim().split(/\s+/)[0])
}

function resolveDocPath(token, repoRoot, workspaceRoot) {
  const normalized = normalizePath(token)
  if (normalized.startsWith('madnis-media/')) {
    return path.join(workspaceRoot, normalized)
  }
  return path.join(repoRoot, normalized)
}

function validateRepoSurface({ repoRoot = getRepoRoot(), agentsPath = path.join(getWorkspaceRoot(repoRoot), 'AGENTS.md') } = {}) {
  const issues = []
  const workspaceRoot = getWorkspaceRoot(repoRoot)
  const packageJsonPath = path.join(repoRoot, 'package.json')
  const readmePath = path.join(repoRoot, 'README.md')
  const scenarioManifestPath = path.join(repoRoot, 'scripts', 'harness', 'scenarios.json')

  const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, 'utf8'))
  const readme = fs.readFileSync(readmePath, 'utf8')
  const agents = fs.readFileSync(agentsPath, 'utf8')
  const scenarios = JSON.parse(fs.readFileSync(scenarioManifestPath, 'utf8'))

  for (const [name, command] of Object.entries(packageJson.scripts || {})) {
    if (typeof command === 'string' && command.includes('../')) {
      issues.push(`package.json script "${name}" must not reference parent-relative helpers`)
    }
  }

  for (const command of extractNpmCommands(readme)) {
    if (!packageJson.scripts?.[command]) {
      issues.push(`README.md references missing npm script "${command}"`)
    }
  }

  for (const command of extractNpmCommands(agents)) {
    if (!packageJson.scripts?.[command]) {
      issues.push(`AGENTS.md references missing npm script "${command}"`)
    }
  }

  for (const docPath of extractRelativePaths(readme)) {
    if (!fs.existsSync(resolveDocPath(docPath, repoRoot, workspaceRoot))) {
      issues.push(`README.md references missing path "${normalizePath(docPath)}"`)
    }
  }

  for (const docPath of extractRelativePaths(agents)) {
    if (!fs.existsSync(resolveDocPath(docPath, repoRoot, workspaceRoot))) {
      issues.push(`AGENTS.md references missing path "${normalizePath(docPath)}"`)
    }
  }

  for (const scenario of scenarios) {
    for (const checkPath of scenario.checks || []) {
      const absoluteCheckPath = path.join(repoRoot, checkPath)
      if (!fs.existsSync(absoluteCheckPath)) {
        issues.push(`Scenario "${scenario.id}" references missing check "${normalizePath(checkPath)}"`)
      }
    }
  }

  return issues
}

module.exports = {
  getRepoRoot,
  getSmokeEnvironmentStatus,
  loadScenarioManifest,
  selectScenariosForPaths,
  validateRepoSurface,
}
