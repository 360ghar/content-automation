import { api, snakeToCamel, unwrapResponseData } from '../../../services/api.ts'
import type {
  AssetDetails,
  AssetPrompt,
  LiveGeneration,
  LivePacket,
  ProjectArtifact,
  CreativeBrief,
  DialogueLine,
  GenerationAttempt,
  GenerationStats,
  IdeaDocument,
  MasterScript,
  PhaseDetails,
  ProjectDetails,
  PromptDetails,
  QCResult,
  ReferenceImage,
  ShotDetails,
} from '@madnis-media/contracts'

export interface DetailsApiResponse<T> {
  data: T
  success: boolean
}

// ============================================================================
// Specific Transformers (for type safety and default values)
// ============================================================================

function transformIdeaDocument(data: Record<string, unknown> | undefined): IdeaDocument {
  if (!data) {
    return {
      rawIdea: '',
      clarifications: [],
      creativeSummary: '',
      dimensionScores: {},
      totalConfidence: 0,
    }
  }
  return {
    rawIdea: String(data.raw_idea ?? data.rawIdea ?? ''),
    clarifications: Array.isArray(data.clarifications)
      ? (data.clarifications as Record<string, unknown>[]).map((c) => ({
          question: String(c.question ?? ''),
          answer: String(c.answer ?? ''),
        }))
      : [],
    creativeSummary: String(data.creative_summary ?? data.creativeSummary ?? ''),
    dimensionScores: (data.dimension_scores ?? data.dimensionScores ?? {}) as Record<string, number>,
    totalConfidence: Number(data.total_confidence ?? data.totalConfidence ?? 0),
  }
}

function transformCreativeBrief(data: Record<string, unknown> | undefined): CreativeBrief {
  if (!data) {
    return {
      title: '',
      logline: '',
      mainCharacters: [],
      setting: '',
      visualTone: '',
      targetDuration: 60,
      technicalSpecs: {},
    }
  }
  return {
    title: String(data.title ?? ''),
    logline: String(data.logline ?? ''),
    mainCharacters: Array.isArray(data.main_characters)
      ? (data.main_characters as Record<string, unknown>[]).map((c) => ({
          characterId: String(c.character_id ?? c.characterId ?? ''),
          name: String(c.name ?? ''),
          role: String(c.role ?? ''),
          description: String(c.description ?? ''),
        }))
      : [],
    setting: String(data.setting ?? ''),
    visualTone: String(data.visual_tone ?? data.visualTone ?? ''),
    targetDuration: Number(data.target_duration ?? data.targetDuration ?? 60),
    technicalSpecs: (data.technical_specs ?? data.technicalSpecs ?? {}) as Record<string, unknown>,
  }
}

function transformQCResult(data: Record<string, unknown> | undefined): QCResult | undefined {
  if (!data) return undefined
  return {
    score: Number(data.score ?? 0),
    passed: Boolean(data.passed),
    issues: Array.isArray(data.issues) ? (data.issues as unknown[]).map(String) : [],
    suggestions: Array.isArray(data.suggestions) ? (data.suggestions as unknown[]).map(String) : [],
  }
}

function transformReferenceImage(data: Record<string, unknown> | undefined): ReferenceImage | undefined {
  if (!data) return undefined
  return {
    id: String(data.id ?? ''),
    url: String(data.url ?? ''),
    thumbnail: String(data.thumbnail ?? ''),
    type: String(data.type ?? '') as ReferenceImage['type'],
    name: String(data.name ?? ''),
    weight: Number(data.weight ?? 1),
  }
}

function transformAssetPrompt(data: Record<string, unknown> | undefined): AssetPrompt {
  if (!data) {
    return { positive: '', negative: '', full: '' }
  }
  return {
    positive: String(data.positive ?? ''),
    negative: String(data.negative ?? ''),
    full: String(data.full ?? ''),
  }
}

function transformGenerationAttempt(data: Record<string, unknown>): GenerationAttempt {
  const qcIssuesRaw = (data.qc_issues ?? data.qcIssues) as unknown[] | undefined
  const qcSuggestionsRaw = (data.qc_suggestions ?? data.qcSuggestions) as unknown[] | undefined

  return {
    id: String(data.id ?? ''),
    attemptNumber: Number(data.attempt_number ?? data.attemptNumber ?? 1),
    status: String(data.status ?? 'pending') as GenerationAttempt['status'],
    promptText: data.prompt_text !== undefined || data.promptText !== undefined
      ? String(data.prompt_text ?? data.promptText)
      : undefined,
    negativePrompt: data.negative_prompt !== undefined || data.negativePrompt !== undefined
      ? String(data.negative_prompt ?? data.negativePrompt)
      : undefined,
    fullPrompt: data.full_prompt !== undefined || data.fullPrompt !== undefined
      ? String(data.full_prompt ?? data.fullPrompt)
      : undefined,
    generationParams: (data.generation_params ?? data.generationParams ?? {}) as Record<string, unknown>,
    provider: data.provider !== undefined ? String(data.provider) : undefined,
    model: data.model !== undefined ? String(data.model) : undefined,
    seed: data.seed !== undefined ? Number(data.seed) : undefined,
    inferenceTimeMs: data.inference_time_ms !== undefined || data.inferenceTimeMs !== undefined
      ? Number(data.inference_time_ms ?? data.inferenceTimeMs)
      : undefined,
    errorMessage: data.error_message !== undefined || data.errorMessage !== undefined
      ? String(data.error_message ?? data.errorMessage)
      : undefined,
    qcScore: data.qc_score !== undefined || data.qcScore !== undefined
      ? Number(data.qc_score ?? data.qcScore)
      : undefined,
    qcIssues: Array.isArray(qcIssuesRaw) ? qcIssuesRaw.map(String) : [],
    qcSuggestions: Array.isArray(qcSuggestionsRaw) ? qcSuggestionsRaw.map(String) : [],
    createdAt: data.created_at !== undefined || data.createdAt !== undefined
      ? String(data.created_at ?? data.createdAt)
      : '',
    assetUrl: data.asset_url !== undefined || data.assetUrl !== undefined
      ? String(data.asset_url ?? data.assetUrl)
      : undefined,
    assetThumbnail: data.asset_thumbnail !== undefined || data.assetThumbnail !== undefined
      ? String(data.asset_thumbnail ?? data.assetThumbnail)
      : undefined,
  }
}

function optionalString(...values: unknown[]): string | undefined {
  for (const value of values) {
    if (typeof value === 'string') {
      const trimmed = value.trim()
      if (trimmed && trimmed !== 'null' && trimmed !== 'undefined') {
        return trimmed
      }
    }
  }
  return undefined
}

function transformAssetDetails(data: Record<string, unknown>): AssetDetails {
  const metadata = (data.metadata as Record<string, unknown>) || {}
  const generationHistoryRaw = (data.generation_history ?? data.generationHistory) as Record<string, unknown>[] | undefined
  const fileUrl = optionalString(
    data.file_url,
    data.fileUrl,
    data.url,
    metadata.file_url,
    metadata.fileUrl,
    metadata.url
  )
  const thumbnail = optionalString(
    data.thumbnail,
    data.thumbnail_url,
    data.thumbnailUrl,
    metadata.thumbnail,
    metadata.thumbnail_url,
    metadata.thumbnailUrl
  )

  return {
    id: String(data.id ?? ''),
    type: String(data.type ?? ''),
    name: String(data.name ?? metadata.name ?? ''),
    status: String(data.status ?? 'pending') as AssetDetails['status'],
    thumbnail: thumbnail ?? fileUrl,
    fileUrl,
    prompt: transformAssetPrompt((data.prompt as Record<string, unknown>) || (metadata.prompt as Record<string, unknown>)),
    generationParams: (data.generation_params ?? data.generationParams ?? metadata.generation_params ?? metadata.generationParams ?? {}) as AssetDetails['generationParams'],
    references: Array.isArray(data.references)
      ? (data.references as Record<string, unknown>[])
          .map((r) => transformReferenceImage(r))
          .filter((r): r is ReferenceImage => r !== undefined)
      : [],
    qcResult: transformQCResult(
      (data.qc_result ?? data.qcResult ?? metadata.qc_result ?? metadata.qcResult) as Record<string, unknown> | undefined
    ),
    generationHistory: Array.isArray(generationHistoryRaw)
      ? generationHistoryRaw.map(transformGenerationAttempt)
      : [],
    createdAt: data.created_at !== undefined || data.createdAt !== undefined
      ? String(data.created_at ?? data.createdAt)
      : undefined,
    updatedAt: data.updated_at !== undefined || data.updatedAt !== undefined
      ? String(data.updated_at ?? data.updatedAt)
      : undefined,
    inferenceTimeMs: data.inference_time_ms !== undefined || data.inferenceTimeMs !== undefined ||
      metadata.inference_time_ms !== undefined || metadata.inferenceTimeMs !== undefined
      ? Number(data.inference_time_ms ?? data.inferenceTimeMs ?? metadata.inference_time_ms ?? metadata.inferenceTimeMs)
      : undefined,
    shotId: data.shot_id !== undefined || data.shotId !== undefined || metadata.shot_id !== undefined || metadata.shotId !== undefined
      ? String(data.shot_id ?? data.shotId ?? metadata.shot_id ?? metadata.shotId)
      : undefined,
    characterId: data.character_id !== undefined || data.characterId !== undefined || metadata.character_id !== undefined || metadata.characterId !== undefined
      ? String(data.character_id ?? data.characterId ?? metadata.character_id ?? metadata.characterId)
      : undefined,
    locationId: data.location_id !== undefined || data.locationId !== undefined || metadata.location_id !== undefined || metadata.locationId !== undefined
      ? String(data.location_id ?? data.locationId ?? metadata.location_id ?? metadata.locationId)
      : undefined,
  }
}

function transformDialogueLine(data: Record<string, unknown>): DialogueLine {
  return {
    characterId: String(data.character_id ?? data.characterId ?? ''),
    characterName: String(data.character_name ?? data.characterName ?? ''),
    line: String(data.line ?? ''),
    emotion: data.emotion !== undefined ? String(data.emotion) : undefined,
    deliveryNote: data.delivery_note !== undefined || data.deliveryNote !== undefined
      ? String(data.delivery_note ?? data.deliveryNote)
      : undefined,
  }
}

function transformShotDetails(data: Record<string, unknown>): ShotDetails {
  const assets = Array.isArray(data.assets)
    ? (data.assets as Record<string, unknown>[]).map((a) => transformAssetDetails(a))
    : []

  const shotId = String(data.id ?? '')
  const shotAssets = assets.filter((a) => a.shotId === shotId)
  const frameAssetPayload =
    data.frame_asset && typeof data.frame_asset === 'object'
      ? (data.frame_asset as Record<string, unknown>)
      : data.frameAsset && typeof data.frameAsset === 'object'
        ? (data.frameAsset as Record<string, unknown>)
        : undefined
  const videoAssetPayload =
    data.video_asset && typeof data.video_asset === 'object'
      ? (data.video_asset as Record<string, unknown>)
      : data.videoAsset && typeof data.videoAsset === 'object'
        ? (data.videoAsset as Record<string, unknown>)
        : undefined
  const audioAssetsPayload = Array.isArray(data.audio_assets ?? data.audioAssets)
    ? ((data.audio_assets ?? data.audioAssets) as Record<string, unknown>[])
    : undefined
  const frameAsset =
    frameAssetPayload
      ? transformAssetDetails(frameAssetPayload)
      : shotAssets.find((a) => a.type === 'start_frame' || a.type === 'frame')
  const videoAsset =
    videoAssetPayload
      ? transformAssetDetails(videoAssetPayload)
      : shotAssets.find((a) => a.type === 'video_clip' || a.type === 'video')
  const audioAssets =
    audioAssetsPayload?.map((asset) => transformAssetDetails(asset)) ||
    shotAssets.filter((a) => a.type.startsWith('audio_') || a.type.startsWith('audio'))
  const promptData = (data.prompt as Record<string, unknown>) || {}

  return {
    id: shotId,
    number: Number(data.number ?? data.order_index ?? data.orderIndex ?? 0),
    status: String(data.status ?? 'pending') as ShotDetails['status'],
    duration: Number(data.duration ?? data.duration_seconds ?? data.durationSeconds ?? 0),
    shotType: String(data.shot_type ?? data.shotType ?? 'medium_shot'),
    cameraMovement: data.camera_movement !== undefined || data.cameraMovement !== undefined
      ? String(data.camera_movement ?? data.cameraMovement)
      : undefined,
    actionDescription: data.action_description !== undefined || data.actionDescription !== undefined
      ? String(data.action_description ?? data.actionDescription)
      : undefined,
    emotionalBeat: data.emotional_beat !== undefined || data.emotionalBeat !== undefined
      ? String(data.emotional_beat ?? data.emotionalBeat)
      : undefined,
    dialogue: Array.isArray(data.dialogue)
      ? (data.dialogue as Record<string, unknown>[]).map((d) => transformDialogueLine(d))
      : [],
    charactersPresent: Array.isArray(data.characters_present ?? data.charactersPresent)
      ? ((data.characters_present ?? data.charactersPresent) as unknown[]).map(String)
      : [],
    locationId: data.location_id !== undefined || data.locationId !== undefined
      ? String(data.location_id ?? data.locationId)
      : undefined,
    continuityNotes: Array.isArray(data.continuity_notes ?? data.continuityNotes)
      ? ((data.continuity_notes ?? data.continuityNotes) as unknown[]).map(String)
      : [],
    prompt: {
      text: String(promptData.text ?? promptData.prompt ?? ''),
      negative: String(promptData.negative ?? promptData.negative_prompt ?? ''),
      params: (promptData.params ?? promptData.generation_params ?? {}) as Record<string, unknown>,
      references: (promptData.references ?? promptData.asset_references ?? {}) as Record<string, unknown>,
    },
    frameAsset,
    videoAsset,
    audioAssets,
    characterRefs: Array.isArray(data.character_refs ?? data.characterRefs)
      ? ((data.character_refs ?? data.characterRefs) as Record<string, unknown>[]).map((a) => transformAssetDetails(a))
      : [],
    locationRef: data.location_ref !== undefined || data.locationRef !== undefined
      ? transformAssetDetails((data.location_ref ?? data.locationRef) as Record<string, unknown>)
      : undefined,
    continuityChain: data.continuity_chain !== undefined || data.continuityChain !== undefined
      ? (snakeToCamel(data.continuity_chain ?? data.continuityChain) as ShotDetails['continuityChain'])
      : {},
  }
}

function transformPhaseDetails(data: Record<string, unknown>): PhaseDetails {
  return {
    phase: String(data.phase ?? ''),
    phaseNumber: Number(data.phase_number ?? data.phaseNumber ?? 0),
    status: String(data.status ?? 'pending') as PhaseDetails['status'],
    startedAt: data.started_at !== undefined || data.startedAt !== undefined
      ? String(data.started_at ?? data.startedAt)
      : undefined,
    completedAt: data.completed_at !== undefined || data.completedAt !== undefined
      ? String(data.completed_at ?? data.completedAt)
      : undefined,
    durationSeconds: data.duration_seconds !== undefined || data.durationSeconds !== undefined
      ? Number(data.duration_seconds ?? data.durationSeconds)
      : undefined,
    inputs: (data.inputs as Record<string, unknown>) || {},
    outputs: (data.outputs as Record<string, unknown>) || {},
    events: Array.isArray(data.events)
      ? (snakeToCamel(data.events) as PhaseDetails['events'])
      : [],
    error: data.error !== undefined ? String(data.error) : undefined,
  }
}

function transformLiveGeneration(data: Record<string, unknown>): LiveGeneration {
  const rawOutputUrl = data.output_url ?? data.outputUrl
  const rawThumbnailUrl = data.thumbnail_url ?? data.thumbnailUrl
  return {
    key: String(data.key ?? ''),
    runId:
      data.run_id !== undefined || data.runId !== undefined
        ? String(data.run_id ?? data.runId)
        : undefined,
    nodeId:
      data.node_id !== undefined || data.nodeId !== undefined
        ? String(data.node_id ?? data.nodeId)
        : undefined,
    sequence: data.sequence !== undefined ? Number(data.sequence) : undefined,
    phase: String(data.phase ?? ''),
    itemType: String(data.item_type ?? data.itemType ?? 'item'),
    itemId: String(data.item_id ?? data.itemId ?? ''),
    itemName: String(data.item_name ?? data.itemName ?? data.label ?? 'Generation'),
    status: String(data.status ?? 'pending'),
    progress: Number(data.progress ?? 0),
    promptText:
      data.prompt_text !== undefined || data.promptText !== undefined
        ? String(data.prompt_text ?? data.promptText)
        : undefined,
    streamText:
      data.stream_text !== undefined || data.streamText !== undefined
        ? String(data.stream_text ?? data.streamText)
        : undefined,
    outputUrl: typeof rawOutputUrl === 'string' ? rawOutputUrl : undefined,
    thumbnailUrl: typeof rawThumbnailUrl === 'string' ? rawThumbnailUrl : undefined,
    metadata:
      data.metadata && typeof data.metadata === 'object'
        ? (snakeToCamel(data.metadata) as Record<string, unknown>)
        : undefined,
    startedAt:
      data.started_at !== undefined || data.startedAt !== undefined
        ? String(data.started_at ?? data.startedAt)
        : undefined,
    updatedAt:
      data.updated_at !== undefined || data.updatedAt !== undefined
        ? String(data.updated_at ?? data.updatedAt)
        : undefined,
    shotId:
      data.shot_id !== undefined || data.shotId !== undefined
        ? String(data.shot_id ?? data.shotId)
        : undefined,
    shotIndex:
      data.shot_index !== undefined || data.shotIndex !== undefined
        ? Number(data.shot_index ?? data.shotIndex)
        : undefined,
    totalShots:
      data.total_shots !== undefined || data.totalShots !== undefined
        ? Number(data.total_shots ?? data.totalShots)
        : undefined,
    label: data.label !== undefined ? String(data.label) : undefined,
    visibility: data.visibility === 'debug' ? 'debug' : 'default',
  }
}

export function transformProjectArtifact(data: Record<string, unknown>): ProjectArtifact {
  const rawUrl = data.url
  const rawThumbnailUrl = data.thumbnail_url ?? data.thumbnailUrl
  const rawMimeType = data.mime_type ?? data.mimeType
  return {
    id: String(data.id ?? ''),
    runId:
      data.run_id !== undefined || data.runId !== undefined
        ? String(data.run_id ?? data.runId)
        : undefined,
    nodeId:
      data.node_id !== undefined || data.nodeId !== undefined
        ? String(data.node_id ?? data.nodeId)
        : undefined,
    sequence: data.sequence !== undefined ? Number(data.sequence) : undefined,
    phase: String(data.phase ?? ''),
    sourceType: String(data.source_type ?? data.sourceType ?? ''),
    sourceId: String(data.source_id ?? data.sourceId ?? ''),
    artifactKind: String(data.artifact_kind ?? data.artifactKind ?? 'text_stream'),
    title: String(data.title ?? 'Artifact'),
    status: String(data.status ?? 'pending'),
    createdAt: String(data.created_at ?? data.createdAt ?? ''),
    updatedAt: String(data.updated_at ?? data.updatedAt ?? ''),
    previewText:
      data.preview_text !== undefined || data.previewText !== undefined
        ? String(data.preview_text ?? data.previewText)
        : undefined,
    fullText:
      data.full_text !== undefined || data.fullText !== undefined
        ? String(data.full_text ?? data.fullText)
        : undefined,
    url: typeof rawUrl === 'string' ? rawUrl : undefined,
    thumbnailUrl: typeof rawThumbnailUrl === 'string' ? rawThumbnailUrl : undefined,
    mimeType: typeof rawMimeType === 'string' ? rawMimeType : undefined,
    metadata:
      data.metadata && typeof data.metadata === 'object'
        ? (snakeToCamel(data.metadata) as Record<string, unknown>)
        : {},
    parentArtifactId:
      data.parent_artifact_id !== undefined || data.parentArtifactId !== undefined
        ? String(data.parent_artifact_id ?? data.parentArtifactId)
        : undefined,
    visibility: data.visibility === 'debug' ? 'debug' : 'default',
  }
}

function transformLivePacket(data: Record<string, unknown> | undefined): LivePacket {
  if (!data) {
    return {
      runId: undefined,
      currentPhase: null,
      overallProgress: 0,
      liveGenerations: [],
      artifacts: [],
    }
  }

  const rawOverallProgress = Number(data.overall_progress ?? data.overallProgress ?? 0)

  return {
    runId:
      data.run_id !== undefined || data.runId !== undefined
        ? String(data.run_id ?? data.runId)
        : undefined,
    currentPhase:
      data.current_phase !== undefined || data.currentPhase !== undefined
        ? String(data.current_phase ?? data.currentPhase)
        : null,
    overallProgress: rawOverallProgress > 0 && rawOverallProgress < 1 ? rawOverallProgress * 100 : rawOverallProgress,
    liveGenerations: Array.isArray(data.live_generations ?? data.liveGenerations)
      ? ((data.live_generations ?? data.liveGenerations) as Record<string, unknown>[]).map((item) =>
          transformLiveGeneration(item)
        )
      : [],
    artifacts: Array.isArray(data.artifacts)
      ? (data.artifacts as Record<string, unknown>[]).map((artifact) =>
          transformProjectArtifact(artifact)
        )
      : [],
  }
}

function transformMasterScript(data: Record<string, unknown> | undefined): MasterScript {
  if (!data) {
    return {
      metadata: { title: '', targetDuration: 0, targetFps: 24, aspectRatio: '16:9', primaryLanguage: 'en' },
      styleGuide: {},
      characters: {},
      locations: {},
      props: {},
      shots: [],
    }
  }

  const characters: MasterScript['characters'] = {}
  if (data.characters && typeof data.characters === 'object') {
    for (const [key, value] of Object.entries(data.characters)) {
      const char = value as Record<string, unknown>
      characters[key] = {
        characterId: String(char.character_id ?? char.characterId ?? key),
        name: String(char.name ?? ''),
        role: String(char.role ?? ''),
        demographics: char.demographics as MasterScript['characters'][string]['demographics'],
        facialFeatures: (char.facial_features ?? char.facialFeatures) as MasterScript['characters'][string]['facialFeatures'],
        hair: char.hair as MasterScript['characters'][string]['hair'],
        voiceProfile: (char.voice_profile ?? char.voiceProfile) as MasterScript['characters'][string]['voiceProfile'],
      }
    }
  }

  const locations: MasterScript['locations'] = {}
  if (data.locations && typeof data.locations === 'object') {
    for (const [key, value] of Object.entries(data.locations)) {
      const loc = value as Record<string, unknown>
      const keyVisualElementsRaw = (loc.key_visual_elements ?? loc.keyVisualElements) as unknown[] | undefined
      locations[key] = {
        locationId: String(loc.location_id ?? loc.locationId ?? key),
        name: String(loc.name ?? ''),
        category: String(loc.category ?? 'interior') as MasterScript['locations'][string]['category'],
        defaultTimeOfDay: loc.default_time_of_day !== undefined || loc.defaultTimeOfDay !== undefined
          ? String(loc.default_time_of_day ?? loc.defaultTimeOfDay)
          : undefined,
        defaultWeather: loc.default_weather !== undefined || loc.defaultWeather !== undefined
          ? String(loc.default_weather ?? loc.defaultWeather)
          : undefined,
        ambientMood: loc.ambient_mood !== undefined || loc.ambientMood !== undefined
          ? String(loc.ambient_mood ?? loc.ambientMood)
          : undefined,
        keyVisualElements: Array.isArray(keyVisualElementsRaw) ? keyVisualElementsRaw.map(String) : [],
        lightingNotes: (loc.lighting_notes ?? loc.lightingNotes) as MasterScript['locations'][string]['lightingNotes'],
      }
    }
  }

  const metadata = (data.metadata as Record<string, unknown>) || {}

  return {
    metadata: {
      title: String(metadata.title ?? ''),
      logline: String(metadata.logline ?? ''),
      genre: String(metadata.genre ?? ''),
      subGenre: String(metadata.sub_genre ?? metadata.subGenre ?? ''),
      overallTone: String(metadata.overall_tone ?? metadata.overallTone ?? ''),
      targetDuration: Number(metadata.target_duration ?? metadata.targetDuration ?? 0),
      targetFps: Number(metadata.target_fps ?? metadata.targetFps ?? 24),
      aspectRatio: String(metadata.aspect_ratio ?? metadata.aspectRatio ?? '16:9'),
      primaryLanguage: String(metadata.primary_language ?? metadata.primaryLanguage ?? 'en'),
    },
    styleGuide: (snakeToCamel(data.style_guide ?? data.styleGuide) as MasterScript['styleGuide']) || {},
    characters,
    locations,
    props: (data.props as MasterScript['props']) || {},
    shots: Array.isArray(data.shots) ? data.shots : [],
  }
}

function transformGenerationStats(data: Record<string, unknown> | undefined): GenerationStats {
  if (!data) {
    return {
      totalAssets: 0,
      successful: 0,
      failed: 0,
      avgQcScore: 0,
      successRate: 0,
    }
  }
  return {
    totalAssets: Number(data.total_assets ?? data.totalAssets ?? 0),
    successful: Number(data.successful ?? data.success ?? 0),
    failed: Number(data.failed ?? 0),
    avgQcScore: Number(data.avg_qc_score ?? data.avgQcScore ?? 0),
    successRate: Number(data.success_rate ?? data.successRate ?? 0),
  }
}

function transformProjectDetails(data: Record<string, unknown>): ProjectDetails {
  return {
    projectId: String(data.project_id ?? data.projectId ?? ''),
    projectName: String(data.project_name ?? data.projectName ?? 'Untitled Project'),
    ideaDocument: transformIdeaDocument((data.idea_document ?? data.ideaDocument) as Record<string, unknown> | undefined),
    creativeBrief: transformCreativeBrief((data.creative_brief ?? data.creativeBrief) as Record<string, unknown> | undefined),
    masterScript: transformMasterScript((data.master_script ?? data.masterScript) as Record<string, unknown> | undefined),
    phases: Array.isArray(data.phases)
      ? (data.phases as Record<string, unknown>[]).map((p) => transformPhaseDetails(p))
      : [],
    assets: Array.isArray(data.assets)
      ? (data.assets as Record<string, unknown>[]).map((a) => transformAssetDetails(a))
      : [],
    shots: Array.isArray(data.shots)
      ? (data.shots as Record<string, unknown>[]).map((s) => transformShotDetails(s))
      : [],
    generationStats: transformGenerationStats((data.generation_stats ?? data.generationStats) as Record<string, unknown> | undefined),
    livePacket: transformLivePacket((data.live_packet ?? data.livePacket) as Record<string, unknown> | undefined),
  }
}

function transformPromptDetails(data: Record<string, unknown>): PromptDetails {
  const current = (data.current as Record<string, unknown>) || {}
  const versionsRaw = data.versions as Record<string, unknown>[] | undefined
  const generatedAssetsRaw = (data.generated_assets ?? data.generatedAssets) as Record<string, unknown>[] | undefined

  return {
    current: {
      id: String(current.id ?? ''),
      text: String(current.text ?? current.prompt ?? ''),
      negativePrompt: String(current.negative_prompt ?? current.negativePrompt ?? ''),
      generationParams: (current.generation_params ?? current.generationParams ?? {}) as Record<string, unknown>,
      assetReferences: (current.asset_references ?? current.assetReferences ?? {}) as Record<string, unknown>,
      updatedAt: current.updated_at !== undefined || current.updatedAt !== undefined
        ? String(current.updated_at ?? current.updatedAt)
        : undefined,
    },
    versions: Array.isArray(versionsRaw)
      ? versionsRaw.map((v) => ({
          versionNumber: Number(v.version_number ?? v.versionNumber ?? 1),
          promptText: String(v.prompt_text ?? v.promptText ?? ''),
          negativePrompt: v.negative_prompt !== undefined || v.negativePrompt !== undefined
            ? String(v.negative_prompt ?? v.negativePrompt)
            : undefined,
          generationParams: (v.generation_params ?? v.generationParams ?? {}) as Record<string, unknown>,
          referencesUsed:
            Array.isArray(v.references_used ?? v.referencesUsed)
              ? ((v.references_used ?? v.referencesUsed) as unknown[]).map(String)
              : ((v.references_used ?? v.referencesUsed) as Record<string, unknown> | undefined) || [],
          changeReason: v.change_reason !== undefined || v.changeReason !== undefined
            ? String(v.change_reason ?? v.changeReason)
            : undefined,
          userFeedback: v.user_feedback !== undefined || v.userFeedback !== undefined
            ? String(v.user_feedback ?? v.userFeedback)
            : undefined,
          createdAt: String(v.created_at ?? v.createdAt ?? ''),
        }))
      : [],
    generatedAssets: Array.isArray(generatedAssetsRaw)
      ? generatedAssetsRaw.map((a) => ({
          id: String(a.id ?? ''),
          type: String(a.type ?? ''),
          name: String(a.name ?? ''),
          thumbnail: a.thumbnail !== undefined ? String(a.thumbnail) : undefined,
          status: String(a.status ?? ''),
          createdAt: a.created_at !== undefined || a.createdAt !== undefined
            ? String(a.created_at ?? a.createdAt)
            : undefined,
        }))
      : [],
  }
}

// ============================================================================
// Service
// ============================================================================

/**
 * Service for retrieving comprehensive project details about pipeline generations
 */
export const projectDetailsService = {
  transformProjectArtifact,
  /**
   * Get complete details for a project including all phases, assets, and shots
   */
  async getProjectDetails(projectId: string): Promise<ProjectDetails> {
    const response = await api.get<unknown>(`/projects/${projectId}/details`)
    const payload = unwrapResponseData<Record<string, unknown>>(response)
    return transformProjectDetails(payload)
  },

  /**
   * Get detailed information for a specific asset including prompts, references, and history
   */
  async getAssetDetails(projectId: string, assetId: string): Promise<AssetDetails> {
    const response = await api.get<unknown>(`/projects/${projectId}/assets/${assetId}/details`)
    const payload = unwrapResponseData<Record<string, unknown>>(response)
    return transformAssetDetails(payload)
  },

  /**
   * Get detailed information for a specific shot including all related assets
   */
  async getShotDetails(projectId: string, shotId: string): Promise<ShotDetails> {
    const response = await api.get<unknown>(`/projects/${projectId}/shots/${shotId}/details`)
    const payload = unwrapResponseData<Record<string, unknown>>(response)
    return transformShotDetails(payload)
  },

  /**
   * Get the details and evolution of a prompt
   */
  async getPromptDetails(projectId: string, promptId: string): Promise<PromptDetails> {
    const response = await api.get<unknown>(`/projects/${projectId}/prompts/${promptId}/details`)
    const payload = unwrapResponseData<Record<string, unknown>>(response)
    return transformPromptDetails(payload)
  },

  /**
   * Export project details data
   */
  async exportDetails(projectId: string, format: 'json' | 'pdf' = 'json'): Promise<Blob> {
    const response = await api.fetchResponse(`/projects/${projectId}/export-all`, {
      method: 'POST',
      params: {
        format,
      },
    })
    if (!response.ok) {
      throw new Error(`Failed to export project details (HTTP ${response.status})`)
    }
    return response.blob()
  },
}
