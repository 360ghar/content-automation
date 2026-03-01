# Madnis Media - Video Generation Pipeline Architecture

## Overview

This diagram illustrates the complete video generation pipeline for Madnis Media, from user input through 8 sequential phases to final video export.

```mermaid
flowchart TB
    %% Main Flow
    Start([User Input<br/>Initial Idea]) --> Orchestrator

    subgraph ORCHESTRATOR["Pipeline Orchestrator"]
        Orchestrator[("PipelineOrchestrator")]
        StateStore[(Context Store)]
        BundleStore[(Production Bundle Store)]
        WSConn[WebSocket Connection Manager]

        Orchestrator --> StateStore
        Orchestrator --> BundleStore
        Orchestrator --> WSConn
    end

    Orchestrator --> Phase0

    subgraph PHASE0["Phase 0: Ideation"]
        Phase0[P0: Ideation Phase]
        direction TB
        P0_Input[Initial Idea /<br/>Conversation History]
        P0_Agent[IdeationAgent]
        P0_CheckConfidence[Check Confidence Threshold]
        P0_Questions[Generate Clarification Questions]
        P0_Brief[Generate Creative Brief]
        P0_Checkpoint{Checkpoint?<br/>User Approval Needed}

        P0_Input --> P0_Agent
        P0_Agent --> P0_CheckConfidence
        P0_CheckConfidence -->|Low Confidence| P0_Questions
        P0_Questions --> P0_Checkpoint
        P0_Checkpoint -->|User Responds| P0_Input
        P0_CheckConfidence -->|High Confidence| P0_Brief
        P0_Brief --> P0_Checkpoint
        P0_Checkpoint -->|Approved| Phase0_Out[Output:<br/>Creative Brief +<br/>Idea Document]

        style Phase0 fill:#e1f5ff
    end

    Phase0_Out --> Phase1

    subgraph PHASE1["Phase 1: Script Generation"]
        Phase1[P1: Script Generation Phase]
        direction TB
        P1_Input[Creative Brief]
        P1_Agent[ScriptAgent]
        P1_GenStructure[Generate Script Structure]
        P1_ExpandShots[Expand Shots with Details]
        P1_Validate[Validate Script]
        P1_Fix{Validation<br/>Passed?}
        P1_FixErrors[Fix Validation Errors]
        P1_MaxRetries{Max 3<br/>Retries?}

        P1_Input --> P1_Agent
        P1_Agent --> P1_GenStructure
        P1_GenStructure --> P1_ExpandShots
        P1_ExpandShots --> P1_Validate
        P1_Validate --> P1_Fix
        P1_Fix -->|No| P1_FixErrors
        P1_FixErrors --> P1_Validate
        P1_Fix -->|Yes| P1_Out[Output:<br/>Master Script with<br/>Shots/Characters/Locations/Props]
        P1_FixErrors --> P1_MaxRetries
        P1_MaxRetries -->|No| P1_Validate
        P1_MaxRetries -->|Yes| Error[Phase Failed]

        style Phase1 fill:#fff4e1
    end

    Phase1_Out --> Phase2

    subgraph PHASE2["Phase 2: Asset Generation"]
        Phase2[P2: Asset Generation Phase]
        direction TB
        P2_Input[Master Script]
        P2_StyleGen[Style Frame Generator]
        P2_StyleQC{QC<br/>Evaluation}
        P2_StyleRetry{Retry<br/>Loop}

        subgraph P2_Parallel["Parallel Asset Generation (max 4 concurrent)"]
            P2_CharGen[Character Reference Gen]
            P2_CharQC{QC Eval}
            P2_LocGen[Location Background Gen]
            P2_LocQC{QC Eval}
            P2_PropGen[Prop Reference Gen]
            P2_PropQC{QC Eval}
        end

        P2_Agent[Image Generation Service]

        P2_Input --> P2_StyleGen
        P2_StyleGen --> P2_Agent
        P2_Agent --> P2_StyleQC
        P2_StyleQC -->|Failed| P2_StyleRetry
        P2_StyleRetry -->|< Max Retries| P2_StyleGen
        P2_StyleQC -->|Passed| StyleFrame[Style Frame Asset]

        P2_Input --> P2_Parallel

        P2_CharGen --> P2_CharQC
        P2_CharQC --> CharRefs[Character References]
        P2_LocGen --> P2_LocQC
        P2_LocQC --> LocBg[Location Backgrounds]
        P2_PropGen --> P2_PropQC
        P2_PropQC --> PropRefs[Prop References]

        P2_Agent --> P2_CharGen
        P2_Agent --> P2_LocGen
        P2_Agent --> P2_PropGen

        StyleFrame --> P2_Out[Asset Registry +<br/>Generated Assets]
        CharRefs --> P2_Out
        LocBg --> P2_Out
        PropRefs --> P2_Out
        P2_Checkpoint{Checkpoint?<br/>User Review}
        P2_Out --> P2_Checkpoint
        P2_Checkpoint -->|Approved| NextPhase2

        style Phase2 fill:#e8f5e9
        style P2_Parallel fill:#c8e6c9
    end

    NextPhase2 --> Phase3

    subgraph PHASE3["Phase 3: Shot Prompt Building"]
        Phase3[P3: Shot Prompt Building Phase]
        direction TB
        P3_Input[Master Script +<br/>Asset Registry]
        P3_Loop[For Each Shot]
        P3_BuildPrompt[Build Generation Prompt]
        P3_AddRefs[Add Asset References<br/>(Characters/Locations)]
        P3_Finalize[Add Style Guide +<br/>Shot Type/Duration]

        P3_Input --> P3_Loop
        P3_Loop --> P3_BuildPrompt
        P3_BuildPrompt --> P3_AddRefs
        P3_AddRefs --> P3_Finalize
        P3_Finalize --> P3_Loop
        P3_Loop -->|All Shots| P3_Out[Output:<br/>Shot Prompts Array]

        style Phase3 fill:#f3e5f5
    end

    Phase3_Out --> Phase4

    subgraph PHASE4["Phase 4: Frame Generation"]
        Phase4[P4: Frame Generation Phase]
        direction TB
        P4_Input[Shot Prompts]
        P4_Parallel["Parallel Frame Generation (max 4 concurrent)"]

        subgraph P4_FrameLoop["For Each Shot"]
            P4_StyleRef[Get Style Frame URL]
            P4_GenFrame[Generate Shot Frame]
            P4_QC{QC Evaluation}
            P4_QCRetry{Retry Loop}
            P4_QCPass{Passed?}

            P4_StyleRef --> P4_GenFrame
            P4_GenFrame --> P4_QC
            P4_QC -->|Failed| P4_QCRetry
            P4_QCRetry -->|< Max Retries| P4_GenFrame
            P4_QC --> P4_QCPass
            P4_QCPass -->|Yes| FrameOut[Frame Asset<br/>(start frame)]
            P4_QCPass -->|No| P4_Error[Frame Failed]
        end

        P4_Input --> P4_Parallel
        P4_Parallel --> P4_StyleRef

        FrameOut --> P4_Out[Output:<br/>All Generated Frames]

        style Phase4 fill:#fff9c4
        style P4_Parallel fill:#fff59d
    end

    Phase4_Out --> Phase5

    subgraph PHASE5["Phase 5: Video Generation"]
        Phase5[P5: Video Generation Phase]
        direction TB
        P5_Input[Generated Frames]
        P5_Parallel["Parallel Video Generation (max 3 concurrent)"]
        P5_Service[Media Pipeline Service]

        subgraph P5_VideoLoop["For Each Frame"]
            P5_GetShot[Get Shot Definition]
            P5_CheckStatic{Static<br/>Shot?}
            P5_GenVideo[Generate Video Clip]
            P5_QC{QC Evaluation}
            P5_QCRetry{Retry Loop}
            P5_QCPass{Passed?}

            P5_GetShot --> P5_CheckStatic
            P5_CheckStatic -->|Yes| P5_GenVideo
            P5_CheckStatic -->|No| P5_GenVideo
            P5_GenVideo --> P5_QC
            P5_QC -->|Failed| P5_QCRetry
            P5_QCRetry -->|< Max Retries| P5_GenVideo
            P5_QC --> P5_QCPass
            P5_QCPass -->|Yes| VideoOut[Video Clip Asset]
            P5_QCPass -->|No| VideoFailed[Shot Failed]
        end

        P5_Input --> P5_Parallel
        P5_Parallel --> P5_Service
        P5_Service --> P5_GetShot

        VideoOut --> P5_Out[Output:<br/>Video Clips +<br/>Failed Shots]

        style Phase5 fill:#ffebee
        style P5_Parallel fill:#ffcdd2
    end

    Phase5_Out --> Phase6

    subgraph PHASE6["Phase 6: Audio Production"]
        Phase6[P6: Audio Production Phase]
        direction TB
        P6_Input[Video Clips +<br/>Master Script]
        P6_Service[Media Pipeline Service]

        subgraph P6_Dialogue["Dialogue Generation (TTS)"]
            P6_GetShot[Get Shot with Dialogue]
            P6_GenDialogue[Generate Dialogue Audio]
            P6_DialogueOut[Dialogue Audio Asset]
        end

        subgraph P6_Music["Background Music"]
            P6_GetSpec[Get Music Spec from Style Guide]
            P6_GenMusic[Generate Background Music]
            P6_MusicOut[Music Audio Asset]
        end

        subgraph P6_SFX["Sound Effects"]
            P6_GetCues[Get SFX Cues from Shots]
            P6_GenSFX[Generate SFX for Each Cue]
            P6_SFXOut[SFX Audio Assets]
        end

        P6_Input --> P6_Service
        P6_Service --> P6_GetSpec
        P6_Service --> P6_GetShot
        P6_Service --> P6_GetCues

        P6_GetSpec --> P6_GenMusic
        P6_GenMusic --> P6_MusicOut

        P6_GetShot --> P6_GenDialogue
        P6_GenDialogue --> P6_DialogueOut

        P6_GetCues --> P6_GenSFX
        P6_GenSFX --> P6_SFXOut

        P6_DialogueOut --> P6_Out[Output:<br/>Audio Assets<br/>(Dialogue/Music/SFX)]
        P6_MusicOut --> P6_Out
        P6_SFXOut --> P6_Out

        style Phase6 fill:#e0f2f1
    end

    Phase6_Out --> Phase7

    subgraph PHASE7["Phase 7: Assembly & Export"]
        Phase7[P7: Assembly & Export Phase]
        direction TB
        P7_Input[Video Clips +<br/>Audio Assets]
        P7_Service[Media Pipeline Service]

        P7_Assemble[Assemble Video<br/>(Concatenate Clips +<br/>Mix Audio Tracks)]
        P7_GetStyle[Get Color Grading<br/>from Style Guide]
        P7_ColorGrade[Apply Color Grading]
        P7_FinalExport[Final Export<br/>(Apply Resolution/FPS/Profile)]

        P7_Input --> P7_Assemble
        P7_Assemble --> P7_GetStyle
        P7_GetStyle --> P7_ColorGrade
        P7_ColorGrade --> P7_FinalExport
        P7_FinalExport --> FinalOutput[🎬 Final Video Export]

        style Phase7 fill:#f3e5f5
    end

    FinalOutput --> Complete((✅ Pipeline Complete))

    %% Error Handling
    Error --> OrchestratorError[Orchestrator Error Handler]
    P4_Error --> OrchestratorError
    VideoFailed --> OrchestratorError
    OrchestratorError --> Retry{Retry?<br/>(Max Retries)}
    Retry -->|Yes| Orchestrator
    Retry -->|No| FinalError((❌ Pipeline Failed))

    %% Checkpoint Handling
    P0_Checkpoint -.->|User Rejection| Retry
    P2_Checkpoint -.->|User Rejection| Retry

    %% Data Persistence
    Orchestrator -.-> Persist[Persist to<br/>Bundle Store + Database]
    Phase0_Out -.-> Persist
    Phase1_Out -.-> Persist
    P2_Out -.-> Persist
    Phase3_Out -.-> Persist
    Phase4_Out -.-> Persist
    Phase5_Out -.-> Persist
    Phase6_Out -.-> Persist
    FinalOutput -.-> Persist

    %% WebSocket Events
    Orchestrator -.-> EmitWS[Emit WebSocket Events]
    EmitWS -->|PHASE_CHANGED| WS_Phase[Phase Changed]
    EmitWS -->|PIPELINE_PROGRESS| WS_Progress[Progress Update]
    EmitWS -->|ASSET_GENERATED| WS_Asset[Asset Generated]
    EmitWS -->|CHECKPOINT_REACHED| WS_Checkpoint[Checkpoint Reached]
    EmitWS -->|PIPELINE_COMPLETE| WS_Complete[Pipeline Complete]
    EmitWS -->|PIPELINE_ERROR| WS_Error[Pipeline Error]

    %% External Services
    subgraph EXTERNAL["External Services"]
        AI_Provider[AI Providers<br/>OpenAI / Gemini / Custom]
        TTS_Service[Text-to-Speech<br/>ElevenLabs]
        Music_Service[Music Generation<br/>Suno]
        Video_Service[Video Generation<br/>Veo3]
    end

    P0_Agent -.-> AI_Provider
    P1_Agent -.-> AI_Provider
    P2_Agent -.-> AI_Provider
    P4_GenFrame -.-> AI_Provider
    P5_GenVideo -.-> Video_Service
    P6_GenDialogue -.-> TTS_Service
    P6_GenMusic -.-> Music_Service

    %% Styling
    style Orchestrator fill:#ffcc80,stroke:#e65100,stroke-width:2px
    style StateStore fill:#fff3e0,stroke:#e65100
    style BundleStore fill:#fff3e0,stroke:#e65100
    style WSConn fill:#fff3e0,stroke:#e65100
    style Start fill:#c8e6c9,stroke:#2e7d32
    style Complete fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px
    style FinalError fill:#ffcdd2,stroke:#c62828,stroke-width:3px
    style FinalOutput fill:#b3e5fc,stroke:#0277bd,stroke-width:3px
    style EXTERNAL fill:#f5f5f5,stroke:#757575
```

## Phase Summary

| Phase | Name | Description | Checkpoint |
|-------|------|-------------|------------|
| 0 | Ideation | Chat-based idea refinement with confidence checking | ✅ Yes |
| 1 | Script Generation | Generate master script with shots, characters, locations, props | ❌ No |
| 2 | Asset Generation | Generate style frame, character refs, locations, props (parallel) | ✅ Yes |
| 3 | Shot Prompt Building | Build generation prompts for each shot | ❌ No |
| 4 | Frame Generation | Generate image frames for each shot (parallel, QC) | ❌ No |
| 5 | Video Generation | Convert frames to video clips (parallel, QC) | ❌ No |
| 6 | Audio Production | Generate dialogue (TTS), music, and sound effects | ❌ No |
| 7 | Assembly & Export | Assemble, color grade, and export final video | ❌ No |

## Key Components

### Orchestrator
- Manages pipeline state and execution flow
- Handles checkpoints (pause/resume/approve/reject)
- Implements retry logic with exponential backoff
- Emits WebSocket events for real-time updates
- Persists state to Bundle Store and Database

### Parallel Execution Limits
- **Asset Generation**: 4 concurrent assets
- **Frame Generation**: 4 concurrent frames
- **Video Generation**: 3 concurrent videos (more resource-intensive)

### Quality Control (QC) Loop
For each generated asset (frames, videos):
1. Generate asset
2. Evaluate with QCAgent (vision-based QC)
3. Check if QC score meets threshold
4. If failed: regenerate with feedback, up to max retries
5. If passed: continue to next phase

### External Services Integration
- **AI Providers**: OpenAI, Gemini, custom proxy for text/image generation
- **Video Generation**: Veo3 for video clip generation
- **TTS**: ElevenLabs for dialogue voice generation
- **Music**: Suno for background music generation

### WebSocket Events
Real-time updates to frontend:
- `PHASE_CHANGED` - Phase transition
- `PIPELINE_PROGRESS` - Progress percentage
- `ASSET_GENERATED` - New asset created
- `ASSET_QC_RESULT` - QC evaluation result
- `CHECKPOINT_REACHED` - Needs user approval
- `SHOT_VIDEO_COMPLETE` - Shot video ready
- `SHOT_FAILED` - Shot generation failed
- `PIPELINE_COMPLETE` - Pipeline finished
- `PIPELINE_ERROR` - Pipeline error
- `TIME_ESTIMATE` - Time remaining estimate
- `COST_UPDATED` - Cost estimate update
