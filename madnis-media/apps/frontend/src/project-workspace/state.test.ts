import test from 'node:test'
import assert from 'node:assert/strict'

import { PipelinePhase, PipelineStatus, ProjectStatus } from '@madnis-media/shared'

import type { DashboardData, PipelineResponse, PromptContract } from '@/services/pipelineService.ts'
import type { ProjectDetails } from '@/components/pipeline/types.ts'
import type { Message } from '@/types'

import {
  buildProjectWorkspaceModel,
  workspaceModeFromPath,
} from './state.ts'
import type {
  GenerationWorkspaceNode,
  GenerationWorkspaceStage,
  WorkspaceAssetEntry,
  WorkspaceBriefEntry,
  WorkspaceClarificationEntry,
  WorkspacePhaseProgressEntry,
  WorkspacePromptEntry,
  WorkspaceShotEntry,
  WorkspaceStageBoundaryEntry,
} from './types.ts'

function createMessage(overrides: Partial<Message> = {}): Message {
  return {
    id: overrides.id || 'message-1',
    role: overrides.role || 'assistant',
    content: overrides.content || 'Message',
    created_at: overrides.created_at || '2026-03-07T10:00:00.000Z',
    metadata: overrides.metadata || {},
  }
}

function createPipeline(overrides: Partial<PipelineResponse> = {}): PipelineResponse {
  return {
    project_id: overrides.project_id || 'project-1',
    status: overrides.status || PipelineStatus.RUNNING,
    current_phase: overrides.current_phase || PipelinePhase.SCRIPT_GENERATION,
    progress: overrides.progress ?? 46,
    phases: overrides.phases || {
      ideation: { status: 'completed', progress: 1 },
      script_generation: { status: 'running', progress: 0.46 },
    },
    checkpoint_required: overrides.checkpoint_required ?? null,
    error_message: overrides.error_message ?? null,
    live_generations: overrides.live_generations || [],
    current_stage: overrides.current_stage || 'scripts',
    completed_stages: overrides.completed_stages || [],
    scope: overrides.scope || {},
  }
}

function createDashboard(overrides: Partial<DashboardData> = {}): DashboardData {
  return {
    pipeline: overrides.pipeline || createPipeline(),
    phases: overrides.phases || [],
    recent_activity: overrides.recent_activity || [],
    metrics: overrides.metrics || {
      total_assets: 0,
      approved_assets: 0,
      total_shots: 0,
      completed_shots: 0,
    },
  }
}

function createPrompt(overrides: Partial<PromptContract> = {}): PromptContract {
  return {
    id: overrides.id || 'prompt-1',
    shot_id: overrides.shot_id || 'shot-1',
    text: overrides.text || 'Positive prompt',
    negative_prompt: overrides.negative_prompt || 'No blur',
    generation_params: overrides.generation_params || { seed: 7 },
    references: overrides.references || {
      style_frame: ['asset-1'],
      character_ref: { url: 'https://example.com/character-ref.jpg', weight: 0.5 },
    },
    updated_at: overrides.updated_at || '2026-03-07T10:03:00.000Z',
    prompt_type: overrides.prompt_type || 'shot',
    phase: overrides.phase || 'shot_prompt_building',
    entity_id: overrides.entity_id || 'shot-1',
    entity_type: overrides.entity_type || 'shot',
    editable: overrides.editable ?? true,
  }
}

function createProjectDetails(
  overrides: Partial<ProjectDetails> = {}
): ProjectDetails {
  return {
    projectId: overrides.projectId || 'project-1',
    projectName: overrides.projectName || 'Workspace project',
    ideaDocument: overrides.ideaDocument || {
      rawIdea: 'Raw idea',
      clarifications: [],
      creativeSummary: 'Summary',
      dimensionScores: {},
      totalConfidence: 0.82,
    },
    creativeBrief: overrides.creativeBrief || {
      title: 'Creative Brief',
      logline: 'A cinematic launch spot.',
      mainCharacters: [],
      setting: 'Studio',
      visualTone: 'Bold',
      targetDuration: 30,
      technicalSpecs: { aspectRatio: '16:9' },
    },
    masterScript: overrides.masterScript || {
      metadata: { title: 'Workspace project' },
      styleGuide: {},
      characters: {},
      locations: {},
      props: {},
      shots: [],
    },
    phases: overrides.phases || [],
    assets: overrides.assets || [
      {
        id: 'asset-1',
        type: 'style_frame',
        name: 'Hero frame',
        status: 'complete',
        thumbnail: 'https://example.com/frame.jpg',
        fileUrl: 'https://example.com/frame.jpg',
        prompt: {
          positive: 'Cinematic portrait lighting',
          negative: 'blurry',
          full: 'Cinematic portrait lighting, not blurry',
        },
        generationParams: { seed: 9 },
        references: [],
        generationHistory: [],
        createdAt: '2026-03-07T10:04:00.000Z',
        updatedAt: '2026-03-07T10:04:00.000Z',
      },
    ],
    shots: overrides.shots || [
      {
        id: 'shot-1',
        number: 1,
        status: 'complete',
        duration: 4,
        shotType: 'close_up',
        actionDescription: 'Hero reveal',
        emotionalBeat: 'confident',
        dialogue: [],
        charactersPresent: ['hero'],
        continuityNotes: ['Keep the jacket consistent'],
        prompt: {
          text: 'Hero reveal in profile',
          negative: 'soft focus',
          params: { seed: 11 },
          references: {},
        },
        frameAsset: {
          id: 'asset-frame-1',
          type: 'start_frame',
          name: 'Shot 1 frame',
          status: 'complete',
          thumbnail: 'https://example.com/shot-frame.jpg',
          fileUrl: 'https://example.com/shot-frame.jpg',
          prompt: {
            positive: 'Hero reveal in profile',
            negative: 'soft focus',
            full: 'Hero reveal in profile, no soft focus',
          },
          generationParams: { seed: 11 },
          references: [],
          generationHistory: [],
          createdAt: '2026-03-07T10:04:30.000Z',
          updatedAt: '2026-03-07T10:04:30.000Z',
        },
        audioAssets: [],
        characterRefs: [],
        continuityChain: {},
      },
    ],
    generationStats: overrides.generationStats || {
      totalAssets: 1,
      successful: 1,
      failed: 0,
      avgQcScore: 92,
      successRate: 1,
    },
    livePacket: overrides.livePacket || {
      currentPhase: 'script_generation',
      overallProgress: 46,
      liveGenerations: [],
      artifacts: [
        {
          id: 'artifact-1',
          phase: 'script_generation',
          sourceType: 'phase',
          sourceId: 'script_generation',
          artifactKind: 'text_stream',
          title: 'Refining script',
          status: 'generating',
          createdAt: '2026-03-07T10:02:00.000Z',
          updatedAt: '2026-03-07T10:02:00.000Z',
          previewText: 'Streaming preview',
          fullText: 'Streaming preview',
          metadata: {},
        },
      ],
    },
  }
}

test('workspaceModeFromPath preserves project aliases as real modes', () => {
  assert.equal(workspaceModeFromPath('/project/123'), 'chat')
  assert.equal(workspaceModeFromPath('/project/123/details'), 'review')
  assert.equal(workspaceModeFromPath('/project/123/dashboard'), 'monitor')
})

test('buildProjectWorkspaceModel creates structured timeline cards from chat metadata and media state', () => {
  const workspace = buildProjectWorkspaceModel({
    mode: 'chat',
    connectionStatus: 'connected',
    project: {
      id: 'project-1',
      name: 'Workspace project',
      description: null,
      status: ProjectStatus.DRAFT,
      created_at: '2026-03-07T09:59:00.000Z',
      updated_at: '2026-03-07T10:06:00.000Z',
    },
    messages: [
      createMessage({
        id: 'user-1',
        role: 'user',
        content: 'Make me a launch film.',
        created_at: '2026-03-07T10:00:00.000Z',
      }),
      createMessage({
        id: 'assistant-1',
        role: 'assistant',
        content: 'I need a bit more clarity.',
        created_at: '2026-03-07T10:01:00.000Z',
        metadata: {
          type: 'clarification_required',
          questions: [
            {
              question: 'Which audience matters most?',
              options: ['Founders', 'Developers'],
            },
          ],
        },
      }),
      createMessage({
        id: 'assistant-2',
        role: 'assistant',
        content: 'Great, I have enough clarity now.',
        created_at: '2026-03-07T10:02:30.000Z',
        metadata: {
          type: 'brief_ready',
          creative_brief: {
            title: 'Creative Brief',
            logline: 'A cinematic launch spot.',
            setting: 'Studio',
            visual_tone: 'Bold',
            main_characters: [],
            target_duration: 30,
            technical_specs: { aspect_ratio: '16:9' },
          },
        },
      }),
    ],
    details: createProjectDetails(),
    prompts: [createPrompt()],
    dashboard: createDashboard({
      recent_activity: [
        {
          id: 'activity-1',
          type: 'system',
          message: 'Frames are rendering',
          timestamp: '2026-03-07T10:05:00.000Z',
        },
      ],
    }),
    pipeline: createPipeline({
      current_stage: 'images',
      completed_stages: ['scripts', 'prompts'],
    }),
  })

  assert.equal(workspace.timeline[0]?.type, 'chat_message')
  assert.equal(workspace.timeline[1]?.type, 'chat_message')
  assert.equal(workspace.timeline[2]?.type, 'clarification_card')
  assert.equal(workspace.timeline[3]?.type, 'streaming_artifact')
  assert.equal(workspace.timeline[4]?.type, 'chat_message')
  assert.equal(workspace.timeline[5]?.type, 'brief_card')
  assert.equal(workspace.timeline[6]?.type, 'prompt_card')
  assert.equal(workspace.timeline[7]?.type, 'asset_card')
  assert.equal(workspace.timeline[8]?.type, 'shot_card')
  assert.equal(workspace.timeline[9]?.type, 'activity_event')
  assert.equal(workspace.timeline[10]?.type, 'stage_boundary')
  assert.equal(workspace.timeline[11]?.type, 'phase_progress')
  assert.equal((workspace.timeline[2] as WorkspaceClarificationEntry).questions[0]?.question, 'Which audience matters most?')
  assert.equal((workspace.timeline[5] as WorkspaceBriefEntry).brief.title, 'Creative Brief')
  assert.equal((workspace.timeline[6] as WorkspacePromptEntry).prompt.negativePrompt, 'No blur')
  assert.equal((workspace.timeline[7] as WorkspaceAssetEntry).asset.name, 'Hero frame')
  assert.equal((workspace.timeline[8] as WorkspaceShotEntry).shot.number, 1)
  assert.equal((workspace.timeline[10] as WorkspaceStageBoundaryEntry).stage, 'images')
  assert.equal((workspace.timeline[11] as WorkspacePhaseProgressEntry).progress, 46)
  assert.equal(workspace.monitor.shots[0]?.thumbnail, 'https://example.com/shot-frame.jpg')
  assert.equal(workspace.monitor.prompts[0]?.negativePrompt, 'No blur')
  assert.equal(workspace.monitor.prompts[0]?.references.length, 2)
  assert.equal(
    workspace.monitor.prompts[0]?.references[0]?.thumbnail,
    'https://example.com/frame.jpg'
  )
})

test('buildProjectWorkspaceModel builds a unified generation workspace with stage-grouped nodes', () => {
  const workspace = buildProjectWorkspaceModel({
    mode: 'chat',
    connectionStatus: 'connected',
    project: {
      id: 'project-1',
      name: 'Workspace project',
      description: null,
      status: ProjectStatus.DRAFT,
      created_at: '2026-03-07T09:59:00.000Z',
      updated_at: '2026-03-07T10:06:00.000Z',
    },
    messages: [
      createMessage({
        id: 'assistant-brief',
        role: 'assistant',
        content: 'Great, I have enough clarity now.',
        created_at: '2026-03-07T10:02:30.000Z',
        metadata: {
          type: 'brief_ready',
          creative_brief: {
            title: 'Creative Brief',
            logline: 'A cinematic launch spot.',
            setting: 'Studio',
            visual_tone: 'Bold',
            main_characters: [],
            target_duration: 30,
            technical_specs: { aspect_ratio: '16:9' },
          },
        },
      }),
    ],
    details: createProjectDetails({
      livePacket: {
        currentPhase: 'asset_generation',
        overallProgress: 46,
        liveGenerations: [
          {
            key: 'asset_generation:asset:style_frame_1',
            phase: 'asset_generation',
            itemType: 'asset',
            itemId: 'style_frame_1',
            itemName: 'Generating style frame',
            status: 'generating',
            progress: 46,
            promptText: 'Cinematic portrait lighting',
            streamText: 'Cinematic portrait lighting with crisp edge light',
            updatedAt: '2026-03-07T10:05:30.000Z',
          },
        ],
        artifacts: [
          {
            id: 'artifact-images-1',
            phase: 'asset_generation',
            sourceType: 'phase_item',
            sourceId: 'style_frame_1',
            artifactKind: 'text_stream',
            title: 'Generating style frame',
            status: 'generating',
            createdAt: '2026-03-07T10:05:00.000Z',
            updatedAt: '2026-03-07T10:05:30.000Z',
            previewText: 'Cinematic portrait lighting with crisp edge light',
            fullText: 'Cinematic portrait lighting with crisp edge light',
            metadata: {},
          },
        ],
      },
    }),
    prompts: [createPrompt()],
    dashboard: createDashboard(),
    pipeline: createPipeline({
      current_phase: PipelinePhase.ASSET_GENERATION,
      current_stage: 'images',
      completed_stages: ['scripts', 'prompts'],
      checkpoint_required: 'asset_generation',
    }),
  })

  assert.equal(workspace.generation.currentStage, 'images')
  assert.equal(workspace.generation.activeNodeId, 'artifact:artifact-images-1')
  assert.equal(workspace.generation.stages.length, 6)

  const scriptsStage = workspace.generation.stages.find(
    (stage): stage is GenerationWorkspaceStage => stage.id === 'scripts'
  )
  const imagesStage = workspace.generation.stages.find(
    (stage): stage is GenerationWorkspaceStage => stage.id === 'images'
  )
  const activeNode = imagesStage?.nodes.find(
    (node): node is GenerationWorkspaceNode => node.id === workspace.generation.activeNodeId
  )

  assert.equal(scriptsStage?.status, 'complete')
  assert.equal(imagesStage?.status, 'checkpoint')
  assert.equal(imagesStage?.defaultCollapsed, false)
  assert.equal(activeNode?.kind, 'stream')
  assert.equal(activeNode?.selection?.type, 'artifact')
  assert.equal(imagesStage?.nodes.some((node) => node.kind === 'checkpoint'), true)
  assert.equal(imagesStage?.nodes.some((node) => node.kind === 'asset'), true)
  assert.equal(scriptsStage?.nodes.some((node) => node.kind === 'brief'), true)
})

test('buildProjectWorkspaceModel prefers sequenced live-generation nodes and preserves lineage fields', () => {
  const workspace = buildProjectWorkspaceModel({
    mode: 'chat',
    connectionStatus: 'connected',
    project: {
      id: 'project-1',
      name: 'Workspace project',
      description: null,
      status: ProjectStatus.DRAFT,
      created_at: '2026-03-07T09:59:00.000Z',
      updated_at: '2026-03-07T10:06:00.000Z',
    },
    messages: [],
    details: createProjectDetails({
      livePacket: {
        runId: 'run-structured-workspace',
        currentPhase: 'asset_generation',
        overallProgress: 46,
        liveGenerations: [
          {
            key: 'asset_generation:asset:style_frame_1',
            runId: 'run-structured-workspace',
            nodeId: 'node-style-frame-1',
            sequence: 10,
            phase: 'asset_generation',
            itemType: 'asset',
            itemId: 'style_frame_1',
            itemName: 'Generating style frame',
            status: 'generating',
            progress: 46,
            promptText: 'Cinematic portrait lighting',
            streamText: 'Cinematic portrait lighting with crisp edge light',
            visibility: 'default',
            updatedAt: '2026-03-07T10:05:00.000Z',
          },
          {
            key: 'asset_generation:asset:style_frame_2',
            runId: 'run-structured-workspace',
            nodeId: 'node-style-frame-2',
            sequence: 9,
            phase: 'asset_generation',
            itemType: 'asset',
            itemId: 'style_frame_2',
            itemName: 'Generating alternate frame',
            status: 'generating',
            progress: 21,
            promptText: 'Alternate portrait lighting',
            visibility: 'default',
            updatedAt: '2026-03-07T10:05:30.000Z',
          },
        ],
        artifacts: [
          {
            id: 'artifact-images-primary',
            runId: 'run-structured-workspace',
            nodeId: 'node-style-frame-1',
            sequence: 11,
            phase: 'asset_generation',
            sourceType: 'phase_item',
            sourceId: 'style_frame_1',
            artifactKind: 'text_stream',
            title: 'Generating style frame',
            status: 'generating',
            createdAt: '2026-03-07T10:04:45.000Z',
            updatedAt: '2026-03-07T10:05:00.000Z',
            previewText: 'Cinematic portrait lighting with crisp edge light',
            fullText: 'Cinematic portrait lighting with crisp edge light',
            visibility: 'default',
            parentArtifactId: 'artifact-seed-style-frame',
            metadata: {},
          },
        ],
      },
    }),
    prompts: [
      createPrompt({
        id: 'prompt-lineage',
        entity_id: 'shot-1',
        entity_type: 'shot',
      }),
    ],
    dashboard: createDashboard(),
    pipeline: createPipeline({
      current_phase: PipelinePhase.ASSET_GENERATION,
      current_stage: 'images',
      completed_stages: ['scripts', 'prompts'],
    }),
  })

  const imagesStage = workspace.generation.stages.find(
    (stage): stage is GenerationWorkspaceStage => stage.id === 'images'
  )
  const primaryNode = imagesStage?.nodes.find(
    (node): node is GenerationWorkspaceNode => node.id === 'node-style-frame-1'
  )
  const secondaryNode = imagesStage?.nodes.find(
    (node): node is GenerationWorkspaceNode => node.id === 'node-style-frame-2'
  )
  const promptNode = workspace.generation.stages
    .flatMap((stage) => stage.nodes)
    .find((node): node is GenerationWorkspaceNode => node.id === 'prompt:prompt-lineage')

  assert.equal(workspace.generation.currentStage, 'images')
  assert.equal(workspace.generation.activeNodeId, 'node-style-frame-1')
  assert.equal(primaryNode?.runId, 'run-structured-workspace')
  assert.equal(primaryNode?.sequence, 11)
  assert.equal(primaryNode?.parentArtifactId, 'artifact-seed-style-frame')
  assert.equal(primaryNode?.summary, 'Cinematic portrait lighting with crisp edge light')
  assert.equal(secondaryNode?.sequence, 9)
  assert.equal(promptNode?.selection, undefined)
})
