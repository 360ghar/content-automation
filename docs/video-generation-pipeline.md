# Video Generation Pipeline Architecture

This document provides a comprehensive overview of the Madnis Media video generation pipeline flow.

## Pipeline Overview

The Madnis Media platform generates AI-powered videos through an 8-phase pipeline orchestrated by a central state machine. Each phase is handled by specialized agents and services that interact with external AI providers for content generation.

## Architecture Diagram

```mermaid
flowchart TB
    subgraph Frontend["Frontend Layer (React + Zustand)"]
        UI[ProjectWorkspace UI]
        PipelineStore[PipelineStore<br/>status/checkpoints]
        WebSocket[WebSocket Client]
    end

    subgraph API["Backend API Layer (FastAPI)"]
        PipelineAPI["/projects/{id}/pipeline/*<br/>start|resume|pause|status"]
        CheckpointAPI["/projects/{id}/checkpoints/*<br/>approve"]
    end

    subgraph Orchestrator["Pipeline Orchestrator"]
        PO[PipelineOrchestrator<br/>lifecycle management]
        ContextStore[(Context Store<br/>in-memory)]
        BundleSnapshot[(Bundle Snapshots<br/>persistent)]
    end

    subgraph Phases["8-Phase Pipeline"]
        direction TB
        P0[Phase 0: IDEATION]
        P1[Phase 1: SCRIPT_GENERATION]
        P2[Phase 2: ASSET_GENERATION]
        P3[Phase 3: SHOT_PROMPT_BUILDING]
        P4[Phase 4: FRAME_GENERATION]
        P5[Phase 5: VIDEO_GENERATION]
        P6[Phase 6: AUDIO_PRODUCTION]
        P7[Phase 7: ASSEMBLY_EXPORT]
    end

    subgraph Agents["AI Agents (pydantic-ai)"]
        IdeationAgent[IdeationAgent<br/>idea analysis + brief]
        ScriptAgent[ScriptAgent<br/>script + shots]
        QCAgent[QCAgent<br/>asset validation]
    end

    subgraph Services["Business Services"]
        ImageService[ImageGenerationService]
        MediaService[MediaPipelineService<br/>video/audio generation]
        ExportService[ExportSnapshot]
    end

    subgraph Storage["Data Layer (Supabase)"]
        DB[(PostgreSQL<br/>projects, shots, assets)]
        Bucket[Storage Bucket<br/>media files]
    end

    subgraph External["External Providers"]
        OpenAI[OpenAI LLM<br/>structured outputs]
        Veo3[Veo3 API<br/>video generation]
        ElevenLabs[ElevenLabs<br/>TTS]
        Suno[Suno<br/>music generation]
        FFmpeg[FFmpeg<br/>final assembly]
    end

    %% Frontend connections
    UI --> PipelineStore
    PipelineStore <--> WebSocket
    WebSocket -->|"phase_changed, artifact_delta,<br/>checkpoint_reached"| UI

    %% API connections
    UI -->|"POST /pipeline/start"| PipelineAPI
    PipelineAPI --> PO
    CheckpointAPI --> PO

    %% Orchestrator connections
    PO --> ContextStore
    PO <--> BundleSnapshot
    PO -->|"execute phase"| Phases

    %% Phase 0-1: Agents
    P0 --> IdeationAgent
    IdeationAgent --> OpenAI
    P1 --> ScriptAgent
    ScriptAgent --> OpenAI

    %% Phase 2-4: Image generation
    P2 --> ImageService
    P2 --> QCAgent
    P4 --> ImageService
    QCAgent -->|"quality check"| ImageService

    %% Phase 3: Prompt building
    P3 --> ScriptAgent

    %% Phase 5-6: Media generation
    P5 --> MediaService
    P6 --> MediaService
    MediaService --> Veo3
    MediaService --> ElevenLabs
    MediaService --> Suno

    %% Phase 7: Assembly
    P7 --> FFmpeg
    P7 --> ExportService

    %% Storage connections
    PO <--> DB
    ImageService --> Bucket
    MediaService --> Bucket
    ExportService --> Bucket

    %% Checkpoint gates (user approval)
    P0 -.->|"checkpoint_reached"| WebSocket
    P2 -.->|"checkpoint_reached<br/>(optional QC)"| WebSocket

    %% Stage grouping
    subgraph StageScripts["Stage: scripts"]
        P0
        P1
    end

    subgraph StagePrompts["Stage: prompts"]
        P3
    end

    subgraph StageImages["Stage: images"]
        P2
        P4
    end

    subgraph StageVideos["Stage: videos"]
        P5
    end

    subgraph StageAudio["Stage: audio"]
        P6
    end

    subgraph StageAssembly["Stage: assembly"]
        P7
    end
```

## Pipeline Phases

| Phase | Name | Description | Key Components |
|-------|------|-------------|----------------|
| 0 | IDEATION | Analyze user idea, generate clarification questions, create creative brief | IdeationAgent, OpenAI |
| 1 | SCRIPT_GENERATION | Generate MasterScript with shot sequence and continuity | ScriptAgent, OpenAI |
| 2 | ASSET_GENERATION | Generate style frames, character refs, locations, props | ImageService, QCAgent |
| 3 | SHOT_PROMPT_BUILDING | Create detailed prompts for each shot | ScriptAgent |
| 4 | FRAME_GENERATION | Generate frame images for each shot | ImageService |
| 5 | VIDEO_GENERATION | Create video clips from frames | MediaService, Veo3 |
| 6 | AUDIO_PRODUCTION | Generate dialogue (TTS), music, SFX | MediaService, ElevenLabs, Suno |
| 7 | ASSEMBLY_EXPORT | Final video assembly with FFmpeg | ExportService, FFmpeg |

## User-Facing Stages

Phases are grouped into stages for progress tracking:

| Stage | Phases | Description |
|-------|--------|-------------|
| `scripts` | 0-1 | Ideation and script generation |
| `prompts` | 3 | Shot prompt building |
| `images` | 2, 4 | Asset and frame generation |
| `videos` | 5 | Video clip generation |
| `audio` | 6 | Audio production |
| `assembly` | 7 | Final assembly and export |

## Checkpoint Gates

The pipeline pauses at configurable checkpoints for human review:

1. **Brief Approval** (after Phase 0): User approves the creative brief before script generation
2. **Asset Approval** (after Phase 2): Optional QC check on generated assets

## WebSocket Events

Real-time updates are streamed to the frontend:

| Event | Description |
|-------|-------------|
| `pipeline_started` | Pipeline execution begun |
| `phase_changed` | Transition to new phase |
| `artifact_delta` | Streaming text output |
| `asset_generated` | New asset uploaded |
| `checkpoint_reached` | User approval needed |
| `stage_complete` | Stage boundary reached |
| `scope_reached` | Target stage completed |

## Data Flow

```
ProjectConfig → MasterScript → ShotDefinitions → GeneratedAssets → FinalVideo
```

### Key Data Models

- **ProjectConfig**: User preferences (aspect ratio, resolution, frame rate, target stage)
- **MasterScript**: Central production document with characters, locations, shots
- **ShotDefinition**: Individual shot with dialogue, camera movement, continuity notes
- **GeneratedAssets**: Images, videos, audio files stored in Supabase Storage

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/projects/{id}/pipeline/start` | POST | Start pipeline from ideation |
| `/projects/{id}/pipeline/resume` | POST | Resume paused pipeline |
| `/projects/{id}/pipeline/pause` | POST | Pause running pipeline |
| `/projects/{id}/pipeline/status` | GET | Get current status |
| `/projects/{id}/checkpoints/brief/approve` | POST | Approve creative brief |
| `/projects/{id}/checkpoints/assets/approve` | POST | Approve generated assets |
| `/projects/{id}/pipeline/extend-scope` | POST | Extend target stage |