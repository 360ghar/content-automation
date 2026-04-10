import test from 'node:test'
import assert from 'node:assert/strict'

import { api } from './api.ts'
import { projectDetailsService } from './projectDetailsService.ts'

test('getProjectDetails normalizes media fallbacks, direct shot assets, and live packet progress', async (t) => {
  const apiClient = api as unknown as {
    get: <T>(endpoint: string) => Promise<T>
  }
  const originalGet = apiClient.get

  apiClient.get = async <T>(endpoint: string) => {
    assert.equal(endpoint, '/projects/project-1/details')

    return {
      project_id: 'project-1',
      project_name: 'Workspace project',
      idea_document: {
        raw_idea: 'Raw idea',
        clarifications: [],
        creative_summary: 'Summary',
        dimension_scores: {},
        total_confidence: 0.9,
      },
      creative_brief: {
        title: 'Creative Brief',
        logline: 'A launch spot',
        main_characters: [],
        setting: 'Studio',
        visual_tone: 'Bold',
        target_duration: 30,
        technical_specs: {},
      },
      master_script: {
        metadata: {
          title: 'Workspace project',
          target_duration: 30,
          target_fps: 24,
          aspect_ratio: '16:9',
          primary_language: 'en',
        },
      },
      phases: [],
      assets: [
        {
          id: 'asset-1',
          type: 'style_frame',
          name: 'Hero frame',
          status: 'complete',
          url: 'https://example.com/assets/hero.png',
          thumbnail: null,
          metadata: {
            thumbnail_url: 'https://example.com/assets/hero-thumb.png',
            shot_id: 'shot-1',
          },
          prompt: {
            positive: 'Cinematic hero portrait',
            negative: 'blurry',
            full: 'Cinematic hero portrait, not blurry',
          },
        },
      ],
      shots: [
        {
          id: 'shot-1',
          number: 1,
          status: 'complete',
          duration: 4,
          shot_type: 'close_up',
          action_description: 'Hero reveal',
          prompt: {
            text: 'Hero reveal in profile',
            negative_prompt: 'soft focus',
            generation_params: { seed: 11 },
            references: { style_frame: ['asset-1'] },
          },
          frame_asset: {
            id: 'frame-1',
            type: 'start_frame',
            name: 'Shot 1 frame',
            status: 'complete',
            file_url: 'https://example.com/frames/shot-1.png',
            thumbnail: 'https://example.com/frames/shot-1-thumb.png',
            prompt: {
              positive: 'Hero reveal in profile',
              negative: 'soft focus',
              full: 'Hero reveal in profile, no soft focus',
            },
          },
          video_asset: {
            id: 'video-1',
            type: 'video_clip',
            name: 'Shot 1 video',
            status: 'complete',
            file_url: 'https://example.com/videos/shot-1.mp4',
            thumbnail: null,
            metadata: {
              thumbnail_url: 'https://example.com/videos/shot-1-thumb.jpg',
            },
          },
          audio_assets: [
            {
              id: 'audio-1',
              type: 'audio_dialogue',
              name: 'Shot 1 audio',
              status: 'complete',
              file_url: 'https://example.com/audio/shot-1.mp3',
            },
          ],
        },
      ],
      generation_stats: {
        total_assets: 1,
        successful: 1,
        failed: 0,
        avg_qc_score: 95,
        success_rate: 1,
      },
      live_packet: {
        run_id: 'run-project-details',
        current_phase: 'video_generation',
        overall_progress: 0.46,
        live_generations: [
          {
            key: 'video_generation:video:shot-1',
            run_id: 'run-project-details',
            node_id: 'node-video-shot-1',
            sequence: 8,
            phase: 'video_generation',
            item_type: 'video',
            item_id: 'shot-1',
            item_name: 'Generating shot 1',
            status: 'generating',
            progress: 80,
            visibility: 'default',
          },
        ],
        artifacts: [
          {
            id: 'artifact-1',
            run_id: 'run-project-details',
            node_id: 'node-video-shot-1',
            sequence: 9,
            phase: 'video_generation',
            source_type: 'shot',
            source_id: 'shot-1',
            artifact_kind: 'video_stream',
            title: 'Generating shot 1',
            status: 'generating',
            created_at: '2026-03-07T10:00:00.000Z',
            updated_at: '2026-03-07T10:00:00.000Z',
            visibility: 'default',
            parent_artifact_id: 'artifact-parent',
            metadata: {
              stage_name: 'videos',
            },
          },
        ],
      },
    } as T
  }

  t.after(() => {
    apiClient.get = originalGet
  })

  const details = await projectDetailsService.getProjectDetails('project-1')

  assert.equal(details.assets[0]?.fileUrl, 'https://example.com/assets/hero.png')
  assert.equal(details.assets[0]?.thumbnail, 'https://example.com/assets/hero-thumb.png')
  assert.equal(details.assets[0]?.shotId, 'shot-1')
  assert.notEqual(details.assets[0]?.thumbnail, 'null')

  assert.equal(details.shots[0]?.frameAsset?.fileUrl, 'https://example.com/frames/shot-1.png')
  assert.equal(details.shots[0]?.videoAsset?.fileUrl, 'https://example.com/videos/shot-1.mp4')
  assert.equal(
    details.shots[0]?.videoAsset?.thumbnail,
    'https://example.com/videos/shot-1-thumb.jpg'
  )
  assert.equal(details.shots[0]?.audioAssets[0]?.fileUrl, 'https://example.com/audio/shot-1.mp3')

  assert.equal(details.livePacket.overallProgress, 46)
  assert.equal(details.livePacket.runId, 'run-project-details')
  assert.equal(details.livePacket.liveGenerations[0]?.nodeId, 'node-video-shot-1')
  assert.equal(details.livePacket.liveGenerations[0]?.sequence, 8)
  assert.equal(details.livePacket.artifacts[0]?.runId, 'run-project-details')
  assert.equal(details.livePacket.artifacts[0]?.nodeId, 'node-video-shot-1')
  assert.equal(details.livePacket.artifacts[0]?.sequence, 9)
  assert.equal(details.livePacket.artifacts[0]?.visibility, 'default')
  assert.equal(details.livePacket.artifacts[0]?.parentArtifactId, 'artifact-parent')
  assert.equal(details.livePacket.artifacts[0]?.metadata.stageName, 'videos')
})

test('getShotDetails preserves direct shot media payloads without legacy assets array', async (t) => {
  const apiClient = api as unknown as {
    get: <T>(endpoint: string) => Promise<T>
  }
  const originalGet = apiClient.get

  apiClient.get = async <T>(endpoint: string) => {
    assert.equal(endpoint, '/projects/project-1/shots/shot-1/details')

    return {
      id: 'shot-1',
      number: 1,
      status: 'complete',
      duration: 4,
      shot_type: 'close_up',
      prompt: {
        text: 'Hero reveal in profile',
        negative_prompt: 'soft focus',
      },
      frame_asset: {
        id: 'frame-1',
        type: 'start_frame',
        status: 'complete',
        file_url: 'https://example.com/frames/shot-1.png',
      },
      video_asset: {
        id: 'video-1',
        type: 'video_clip',
        status: 'complete',
        file_url: 'https://example.com/videos/shot-1.mp4',
      },
      audio_assets: [
        {
          id: 'audio-1',
          type: 'audio_dialogue',
          status: 'complete',
          file_url: 'https://example.com/audio/shot-1.mp3',
        },
      ],
    } as T
  }

  t.after(() => {
    apiClient.get = originalGet
  })

  const shot = await projectDetailsService.getShotDetails('project-1', 'shot-1')

  assert.equal(shot.frameAsset?.fileUrl, 'https://example.com/frames/shot-1.png')
  assert.equal(shot.videoAsset?.fileUrl, 'https://example.com/videos/shot-1.mp4')
  assert.equal(shot.audioAssets[0]?.fileUrl, 'https://example.com/audio/shot-1.mp3')
})
