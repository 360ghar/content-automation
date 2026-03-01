**PRODUCT REQUIREMENTS DOCUMENT**

**Madnis Media**

Agentic Long-Form Video Generation Platform

| Version: | 1.0 — Initial Release |
| --- | --- |
| Date: | February 2026 |
| Classification: | Confidential — Internal Use Only |

# 1\. Executive Summary

Madnis Media is an agentic, chat-first platform that transforms a raw creative idea into a fully produced, long-form video — typically two to ten minutes in length — with no manual video editing required. The platform orchestrates a chain of specialized AI models: a large language model (gemini 3.1 pro) acts as the creative director and scriptwriter, Nano Banana Pro (gemini-3.1-flash-image) produces visually consistent reference assets, and Google's Veo 3 generates cinematic video clips from those references. The assembled clips, dialogue audio, background music, and sound effects are then stitched into a final export by a deterministic FFmpeg post-production layer.

The platform's defining advantage over existing text-to-video tools is its multi-phase consistency architecture. Rather than generating video from a single prompt — which inevitably produces incoherent characters, unstable environments, and tonal inconsistency across shots — Madnis Media first constructs a canonical asset library (character reference sheets, environment backgrounds, prop images, style frames) before a single video frame is generated. Every subsequent shot is anchored to these references, making the platform the first viable solution for AI-generated narrative video at feature-length quality.

| Product VisionTo become the premier end-to-end AI video production studio for creators, marketers, educators, and storytellers — enabling anyone to produce cinematic, consistent, multi-minute videos from a single idea in under 60 minutes. |
| --- |

## 1.1 Problem Statement

Current AI video tools suffer from three fundamental limitations that prevent professional-grade long-form output:

*   **Character inconsistency:** A character generated in shot 1 looks like a different person in shot 5. There is no mechanism to anchor a character's visual identity across multiple generations.
*   **Environment drift:** Locations change in lighting, architecture, and mood between shots, breaking narrative immersion.
*   **No production pipeline:** Existing tools generate individual clips in isolation. Assembling a coherent multi-minute video still requires a human editor, defeating the purpose of AI generation.

Madnis Media addresses all three by introducing a structured pre-production phase, a canonical asset registry, and a reference-injected generation pipeline — all orchestrated automatically by an agentic AI system.

## 1.2 Target Users

| User Segment | Description |
| --- | --- |
| Independent Creators | YouTubers, storytellers, and content creators who want to produce short films, explainer videos, or narrative content without a production team or budget. |
| Marketing Teams | Brand and agency teams that need high-quality video ads, product stories, or campaign content rapidly at scale. |
| Educators & Course Creators | Instructors producing animated or cinematic educational content for online courses, e-learning platforms, or training programs. |
| Game & Narrative Studios | Small indie studios using the platform to produce cinematics, trailers, and concept videos for games and interactive stories. |
| Enterprise Communications | Internal communications teams producing video content for announcements, onboarding, and training at scale. |

# 2\. Product Goals & Success Metrics

## 2.1 Primary Goals

1.  Reduce time-to-video from idea to a finalized 2–5 minute output to under 60 minutes for a standard use case.
2.  Achieve character visual consistency across shots at a rate of 90% or above, as measured by human evaluation panels.
3.  Deliver a zero-editing-required output — the final export must be a ready-to-publish video file with integrated audio.
4.  Build a chat-first UX that requires no technical knowledge from the user — the system asks questions, the user answers, and the video is produced.
5.  Enable full agentic operation with human-in-the-loop checkpoints at key confirmation stages, not throughout the entire pipeline.

## 2.2 Key Performance Indicators

| KPI | Target (V1) | Measurement Method |
| --- | --- | --- |
| Idea-to-Export Time | < 60 min for 3-min video | Pipeline telemetry timestamps |
| Character Consistency Score | > 90% across shots | Human evaluation panel (5 raters, 20-point scale) |
| Script Generation Accuracy | > 95% valid JSON on first pass | Schema validation pass rate |
| Shot Generation Success Rate | > 85% approved on first attempt | Auto-QC + retry logs |
| User Confirmation Rate | > 80% accept brief without major edits | Session event logs |
| End-to-End Pipeline Completion | > 95% of started projects complete | Completion vs. failure rate |
| User Satisfaction (CSAT) | > 4.2 / 5.0 | Post-export survey |

# 3\. System Architecture Overview

Madnis Media is built as a stateful, graph-based agentic pipeline implemented in Python. The orchestration layer is modeled on a LangGraph-style directed state machine, where each phase of production is a discrete node with defined inputs, outputs, and retry logic. The state object — called the Production Bundle — is the single source of truth that flows through every node and accumulates data as the pipeline progresses.

## 3.1 High-Level Pipeline Phases

| Phase | Description |
| --- | --- |
| Phase 0 — Ideation | Chat-based brainstorming session. Gemini acts as a creative consultant, asking clarifying questions and building a structured idea document from user responses. |
| Phase 1 — Script Generation | Multi-pass generation of the Master JSON Script — a comprehensive document encoding every character, location, prop, shot, dialogue line, and audio cue in the production. |
| Phase 2 — Asset Generation | Parallel generation of the canonical asset library: character reference sheets, environment backgrounds, prop images, and style frames. All assets are stored in the Asset Registry. |
| Phase 3 — Shot Prompt Building | Per-shot, Gemini assembles a structured generation prompt that references canonical assets from the registry, ensuring every shot is anchored to consistent references. |
| Phase 4 — Frame Generation | Start frames (and optionally end frames) for each shot are generated via the image generation API with reference injection active. |
| Phase 5 — Video Generation | Each shot's start frame is passed to Veo 3 (image-to-video) with a motion description. The resulting video clip is validated for quality and stored. |
| Phase 6 — Audio Production | Dialogue synthesis (TTS per character voice profile), background music generation, and sound effect generation. All audio assets are timed and stored. |
| Phase 7 — Assembly & Export | FFmpeg-based deterministic assembly: clip sequencing, transition rendering, audio mixing with ducking, color LUT application, and final export. |

## 3.2 Production Bundle State Schema

The Production Bundle is a persistent Python dataclass / Pydantic model that holds all state across the pipeline. It is serialized to disk at each phase checkpoint, enabling pipeline resumption after failure.

| State Field | Contents |
| --- | --- |
| idea_document | Raw creative brief, all clarification Q&A pairs, and the confirmed creative summary from Phase 0. |
| master_script | The complete Master JSON Script object, including all characters, locations, props, acts, scenes, and shots. |
| asset_registry | Dictionary mapping asset IDs (e.g., char_maya, loc_forest) to their file paths, generation metadata, and quality scores. |
| shot_queue | Ordered list of all shots with their assembled generation prompts, reference lists, status (pending/generating/complete/failed), and retry count. |
| video_clips | Map of shot_id to rendered video clip file paths, durations, and quality check results. |
| audio_assets | Map of asset type (dialogue/music/sfx) and shot_id to synthesized audio file paths and timing metadata. |
| pipeline_status | Current phase, per-phase timestamps, error log, and retry history. |
| user_preferences | Aspect ratio, frame rate, primary language, subtitle language, target resolution, output format, color grading intensity, and transition style preferences from the user. |

# 4\. Phase 0 — Chat-Based Ideation

## 4.1 Overview

Phase 0 is the user-facing conversational layer. It is implemented as a stateful chat session where gemini 3.1 pro acts as a professional creative consultant — part story development executive, part production designer. The goal is to extract sufficient clarity from the user to generate a reliable Master JSON Script without ambiguity.

| Design PrincipleThe system should feel like a conversation with a talented, curious creative partner — not a form-filling exercise. Questions must be conversational, context-aware, and never repetitive. The system never asks more than two questions per turn. |
| --- |

## 4.2 Ideation Flow

1.  User submits an initial idea (can be as brief as one sentence or as detailed as a page of notes).
2. Gemini analyzes the idea and identifies ambiguity across seven creative dimensions: narrative/plot, characters and their arcs, world and setting, tone and visual style, intended audience and purpose, target duration, and technical specifications (aspect ratio, frame rate, language).
3.  Gemini generates its top two clarifying questions for the most critical ambiguities, framed as open-ended creative questions rather than checkboxes.
4.  User responds. Gemini updates the idea document and identifies remaining gaps.
5.  The system continues for two to four conversational rounds until confidence across all six dimensions reaches the threshold defined in the confidence scoring model.
6.  Gemini presents a Creative Brief — a structured summary of the confirmed production — and asks the user to approve, modify specific elements, or start over.
7.  On user approval, the idea document is locked and the pipeline advances to Phase 1.

## 4.3 Confidence Scoring Model

Each creative dimension is scored on a 0–100 scale based on information density in the idea document. The pipeline only advances when the total weighted confidence score exceeds 80 and no single dimension scores below 50.

| Dimension | Weight | Minimum Score Required |
| --- | --- | --- |
| Plot / Story Arc | 23% | 60 |
| Characters & Arcs | 23% | 60 |
| World & Setting | 18% | 50 |
| Tone & Visual Style | 14% | 50 |
| Audience & Purpose | 10% | 40 |
| Target Duration | 5% | 40 |
| Technical Specifications | 7% | 40 |

## 4.4 Creative Brief Structure

The Creative Brief presented to the user for approval is a human-readable summary generated from the idea document. It covers: the one-paragraph pitch, the main characters (name, role, brief description), the setting, the three-act structure summary, the intended visual tone, the target duration, and the technical specifications (aspect ratio, frame rate, language). The user can approve the full brief, request edits to individual sections, or restart the session.

## 4.5 Video Input Specifications

During Phase 0 ideation, the system collects technical specifications that determine the output format and language settings for the entire production. These specifications are captured through conversational questions and confirmed in the Creative Brief.

### 4.5.1 Aspect Ratio Options

| Aspect Ratio | Use Case | Output Resolution |
| --- | --- | --- |
| 16:9 | Standard landscape — YouTube, Vimeo, presentations, traditional video | 1920x1080 (1080p) or 3840x2160 (4K) |
| 9:16 | Vertical/portrait — TikTok, Instagram Reels, YouTube Shorts, mobile-first content | 1080x1920 or 2160x3840 |
| 1:1 | Square — Instagram feed posts, social media carousels, embedded previews | 1080x1080 or 2160x2160 |
| 4:3 | Classic/retro aesthetic — nostalgic content, artistic projects | 1440x1080 or 2880x2160 |

### 4.5.2 Frame Rate Options

| Frame Rate | Use Case | Notes |
| --- | --- | --- |
| 24 fps | Cinematic film look — narrative content, short films, dramatic pieces | Industry standard for cinema; motion blur feels natural and filmic |
| 30 fps | Standard broadcast/web — documentaries, interviews, corporate videos | Smooth motion without the "soap opera effect"; most common for web video |
| 60 fps | High-motion content — action sequences, sports, fast-paced editing | Ultra-smooth motion; ideal for content with rapid movement or gaming-related videos |

### 4.5.3 Language Options

The language specification determines the primary language for dialogue synthesis, on-screen text, and any generated subtitles or captions.

| Field | Description |
| --- | --- |
| `primary_language` | Main language for dialogue synthesis (e.g., English, Spanish, Mandarin, French, German, Japanese, etc.). Maps to ElevenLabs voice library selection and TTS pronunciation. |
| `subtitle_language` | Optional secondary language for auto-generated subtitles. If different from primary, the system generates translated subtitles in Phase 6. |
| `accent_preference` | Optional accent specification for character voices (e.g., British English, American South, Parisian French, etc.). Applied during voice profile creation. |

### 4.5.4 Default Values

If the user does not specify technical preferences during ideation, the following defaults are applied:

| Specification | Default Value |
| --- | --- |
| Aspect Ratio | 16:9 (landscape) |
| Frame Rate | 24 fps (cinematic) |
| Primary Language | English (US) |
| Subtitle Language | None (disabled by default) |

These defaults are selected to optimize for narrative content quality while maintaining broad platform compatibility.

# 5\. Phase 1 — Master JSON Script Generation

## 5.1 Overview

Phase 1 transforms the approved idea document into the Master JSON Script — the canonical production document that encodes every detail of the video. This document serves as the single source of truth for all downstream phases. It is generated by gemini 3.1 pro using structured output mode with Pydantic schema enforcement, ensuring the JSON is always valid and internally consistent.

| Critical Design DecisionScript generation uses a mandatory three-pass approach. Pass 1 generates the high-level structure (acts, scenes, characters, locations). Pass 2 expands each scene into individual shots. Pass 3 is a validation pass that checks all cross-references and continuity. This multi-pass approach reduces hallucination, improves JSON validity to over 95%, and catches cross-reference errors before they propagate through the pipeline. |
| --- |

## 5.2 Master JSON Script Schema

### 5.2.1 Project Metadata

Captures the global production parameters: title, logline, genre, sub-genre, overall tone, target total duration in seconds, target frames per second, output aspect ratio, primary language, subtitle language, color palette (primary and accent hex codes), overall emotional arc, and the intended audience demographic.

### 5.2.2 Style Guide

The Style Guide is the visual and auditory constitution of the entire production. Every generation prompt in every downstream phase references the Style Guide to maintain coherence. It includes:

*   Visual aesthetic description — a detailed paragraph describing the overall look and feel (e.g., 'warm cinematic Pixar-adjacent with deep shadows and high saturation on natural colors, inspired by Studio Ghibli's environmental richness').
*   Color grading specification — warm/cool temperature value (Kelvin), contrast level (0–100), saturation multiplier, shadow lift, and highlight rolloff.
*   Camera style — handheld vs. smooth, lens focal length aesthetic (wide/standard/telephoto), preferred depth of field (shallow vs. deep).
*   Lighting philosophy — golden hour, high-key, low-key, motivated practical lighting, time of day preferences.
*   Editing rhythm — average shot duration, preferred cut type (hard cut vs. dissolve), pacing adjective (frenetic/measured/languid).
*   Music genre, tempo range (BPM), key signature mood, and emotional arc across the three acts.

### 5.2.3 Character Schema

Each character in the production is defined with exhaustive physical and behavioral detail. The character definition becomes the canonical reference used in every image generation prompt.

| Field | Specification |
| --- | --- |
| character_id | Unique slug identifier, e.g., char_maya_chen. Used as the reference key in all downstream assets and shot prompts. |
| name & role | Full name, nickname (if any), and narrative role (protagonist, antagonist, mentor, comic relief, etc.). |
| demographics | Age (exact), gender, nationality, ethnicity, body type (height, build description). |
| facial_features | Exact skin tone (using descriptive language plus a reference hex approximation), eye color and shape, nose type, jawline, eyebrows, any distinguishing features (scars, freckles, moles). |
| hair | Color (natural and any dyed elements), texture (straight/wavy/curly/coily), length, style, and any accessories. |
| default_costume | Every item of clothing described with color, material, fit, and condition. Footwear, accessories, and jewelry included. |
| costume_variations | Array of alternate costume definitions keyed to scene contexts (e.g., costume_formal, costume_action, costume_casual). |
| voice_profile | Pitch (low/mid/high), warmth/coolness, accent and dialect, speaking pace, emotional register (default), and any distinctive speech patterns. |
| personality_traits | 3–5 adjectives, a behavioral tendency description, and a note on how they behave under stress. |
| arc_summary | One paragraph describing the character's internal and external journey across the full production. |

### 5.2.4 Location Schema

Each unique location in the production is defined once and referenced by ID in all shots. The location definition includes: location\_id, full descriptive name, category (interior/exterior/hybrid), architectural style or natural environment type, default time of day, default weather conditions, ambient mood description, key visual elements that must appear in every shot set in this location, lighting notes (primary light source direction, color temperature, shadow quality), and any location-specific sound ambience.

### 5.2.5 Props Schema

Significant recurring props are defined with: prop\_id, descriptive name, detailed visual description (material, color, size, condition, any distinctive markings), narrative significance, and a list of associated character\_ids. Ephemeral one-time props are described inline in the shot description and do not require a registry entry.

### 5.2.6 Shot Schema

The shot is the atomic unit of the production. Each shot contains all information needed to generate its start frame, video clip, and audio assets independently.

| Field | Specification |
| --- | --- |
| shot_id | Hierarchical unique identifier: act{n}_scene{n}_shot{n}. Used as the primary key across all pipeline systems. |
| shot_type | Taxonomy: establishing_wide, medium_shot, close_up, extreme_close_up, over_the_shoulder, pov, reaction, insert, aerial, cutaway. |
| duration_seconds | Target duration in seconds for video generation. Typically 3–8 seconds per shot. |
| camera_movement | Specified from a controlled taxonomy: static, pan_left, pan_right, tilt_up, tilt_down, dolly_in, dolly_out, track_left, track_right, handheld_subtle, crane_up, crane_down. |
| characters_present | Array of character_id values. Each entry also specifies costume_variant to use. |
| location_id | Reference to the location definition. Also specifies time_of_day and weather overrides if they differ from the location default. |
| props_present | Array of prop_id values visible in this shot. |
| action_description | Precise description of what physically happens during the shot. Written in present tense, cinematically specific. Minimum 50 words. |
| dialogue | Array of dialogue objects: {character_id, line, emotion, delivery_note}. Empty array if the shot is non-dialogue. |
| emotional_beat | The emotional experience intended for the audience. Used to calibrate music, color grading, and shot pacing. |
| generation_strategy | Specifies: type (image_to_video, text_to_video, static_with_ken_burns), start_frame_required (bool), end_frame_required (bool). |
| continuity_notes | Explicit notes on what must visually match the previous and next shots. Crucial for cross-shot continuity. |
| transition_out | Transition type to apply at the end of this shot: cut, dissolve, fade_to_black, match_cut, smash_cut. |
| sfx_cues | Array of sound effect descriptions with timing offsets in seconds from shot start. |

## 5.3 Validation Pass Rules

The third pass in script generation runs a deterministic validation check. The following rules must all pass before the script is accepted:

*   Every character\_id referenced in any shot must exist in the Characters array.
*   Every location\_id referenced in any shot must exist in the Locations array.
*   Every prop\_id referenced in any shot must exist in the Props array.
*   No two consecutive shots can have identical action\_description text (indicates copy error).
*   Total sum of shot duration\_seconds must be within 20% of the target total duration in Project Metadata.
*   Every shot with dialogue must have a valid character\_id for each dialogue speaker.
*   The generation\_strategy field must be populated for every shot with no null values.

Shots that fail validation are flagged and regenerated individually rather than regenerating the entire script.

# 6\. Phase 2 — Asset Generation & the Asset Registry

## 6.1 Overview

Phase 2 generates the canonical visual reference library before any video production begins. This is the architectural pillar that makes cross-shot consistency possible. Every character, environment, prop, and stylistic reference is rendered once and stored in the Asset Registry. All subsequent image and video generation calls pull reference images from this registry and inject them as conditioning inputs, anchoring the generation to the canonical visual identity established here.

| Why This WorksNano Banana Pro (gemini-3.1-flash-image) conditions its output using advanced reference image capabilities, maintaining character and visual consistency across generations. This means character faces and body features are preserved far more reliably than with text prompts alone — even across different poses, lighting conditions, and actions. The Asset Registry makes this conditioning systematic and automatic across all shots. |
| --- |

## 6.2 Asset Generation Sequence

Assets are generated in a specific order that respects dependencies. Style frames must exist before character references (so characters are lit and styled correctly), and character/location references must exist before any shot prompts are built.

1.  Style Frames first — generate 2 reference frames representing the overall visual aesthetic of the production. These are abstract cinematic images (no specific characters) that embody the color palette, lighting style, and visual mood defined in the Style Guide. These frames are attached to every subsequent generation call as a style conditioning reference.
2.  Character Reference Sheets — for each character, generate 4 reference images: (a) front-facing neutral expression, full body, in default costume; (b) 3/4 angle, upper body, neutral; (c) close-up of face, neutral; (d) front-facing in character's most frequently used costume variant. All 4 images are generated with the style frame as a conditioning reference.
3.  Location Reference Images — for each location, generate 2 background/establishing images: (a) the establishing wide shot of the location; (b) the location from a mid-shot perspective. No characters are present in these images.
4.  Prop Reference Images — for significant props, generate 1 isolated image on a neutral background showing the prop from the most commonly referenced angle.
5.  Character-in-Location Composites (optional, V2 feature) — generate test frames of each character in their primary location to validate that the reference injection correctly combines character and environment references.

## 6.3 Asset Registry Structure

The Asset Registry is a Python dictionary serialized as JSON and stored in the Production Bundle. It maps every asset ID to a metadata record:

| Field | Content |
| --- | --- |
| asset_id | Canonical ID string matching the character_id, location_id, or prop_id from the Master Script, plus a suffix for variant (e.g., char_maya_front, char_maya_face). |
| asset_type | Enum: style_frame, character_reference, location_background, prop_reference, composite_test. |
| file_path | Absolute path to the generated image file in the project directory. |
| generation_prompt | The full prompt used to generate this asset, stored for debugging and regeneration. |
| quality_score | Automated quality score (0–100) from the vision-based QC pass. |
| approved | Boolean — auto-approved if quality_score > threshold, or manually approved at the human-in-the-loop checkpoint. |
| retry_count | Number of regeneration attempts made before this version was accepted. |
| created_at | Timestamp of generation. |

## 6.4 Asset Quality Control

Each generated asset is passed through an automated quality control step before being admitted to the registry. QC is performed by a Gemini Vision call that evaluates the image against a structured checklist:

*   Does the image match the character's physical description from the Master Script?
*   Is the character's face clearly visible and undistorted?
*   Does the costume match the specification?
*   Is the image technically clean (no artifacts, no text watermarks, correct lighting)?
*   Does the image align with the style frame's visual aesthetic?

If the QC score falls below the threshold (default: 70/100), the asset is regenerated with a modified prompt that addresses the specific QC failures. The system makes up to 3 retry attempts before flagging for human review at the Phase 2 checkpoint.

## 6.5 Human-in-the-Loop Checkpoint

At the end of Phase 2, the system presents a gallery of all generated reference assets to the user before any video generation begins. The user can approve individual assets, request regeneration of specific assets with feedback, or edit the character/location descriptions in the Master Script and trigger targeted regeneration. This checkpoint is the most critical quality gate in the pipeline, as fixing reference issues here prevents cascading inconsistency across all video shots.

# 7\. Phase 3 & 4 — Shot Prompt Generation & Frame Generation

## 7.1 Shot Prompt Generation (Phase 3)

For each shot in the shot queue, the system assembles a structured Shot Prompt JSON — a machine-readable generation directive that contains the complete context for generating the shot's start frame. This is not a free-text prompt; it is a structured document that the image generation API interprets.

### 7.1.1 Shot Prompt Assembly Algorithm

1.  Pull the shot definition from the Master Script (action, characters\_present, location\_id, shot\_type, camera\_movement, emotional\_beat).
2.  Retrieve the previous shot's action description and end-state description for continuity grounding.
3.  Resolve all character\_ids to their Asset Registry entries and compile the list of reference image paths.
4.  Resolve location\_id to its Asset Registry entry.
5.  Resolve prop\_ids to their Asset Registry entries.
6.  Pull the Style Guide's style frame references.
7.  Pass all assembled context to Gemini with the instruction to write a detailed, cinematically precise text prompt for the start frame.
8.  Gemini returns the text prompt plus a structured metadata block specifying: reference images to attach (by asset\_id), conditioning parameters for character references, style reference conditioning parameters, and negative prompt tokens.

### 7.1.2 Shot Prompt JSON Schema

| Field | Content |
| --- | --- |
| shot_id | Reference to the shot this prompt targets. |
| positive_prompt | Gemini-generated descriptive prompt: subject, action, environment, lighting, camera angle, mood. Typically 80–150 words. |
| negative_prompt | Tokens to suppress: blurry, deformed, extra limbs, watermark, text, cartoon (if realism target), etc. |
| character_references | Array of {asset_id, file_path, conditioning_weight} for each character present. |
| style_references | Array of {asset_id, file_path, conditioning_weight} for style frames. |
| location_reference | {asset_id, file_path, conditioning_weight} for the location background. |
| generation_params | Width, height, steps, CFG scale, sampler — calibrated per shot type. |
| continuity_anchor | Optional: file_path to the last frame of the previous shot, used as an additional conditioning input for seamless visual continuity. |

## 7.2 Start Frame Generation (Phase 4)

Phase 4 executes the Shot Prompt against the image generation API to produce the start frame for each shot. The image generation endpoint is Nano Banana Pro (gemini-3.1-flash-image).

The generation call is made asynchronously. Shots that share no characters with currently generating shots can be generated in parallel (up to 4 concurrent generations, configurable). Shots sharing characters are serialized to avoid race conditions in reference handling.

After generation, each start frame goes through the same vision-based QC process used in Phase 2, checking for: character identity match, costume accuracy, location consistency, compositional accuracy relative to the shot\_type specification, and technical image quality.

Failed frames are retried up to 3 times with prompt adjustments guided by the QC failure analysis. Persistent failures are flagged in the production dashboard for human review without blocking the rest of the pipeline.

# 8\. Phase 5 — Video Clip Generation

## 8.1 Overview

Phase 5 uses Google's Veo 3 API (accessed via Vertex AI) to generate video clips for each shot. The image-to-video modality is used exclusively — the approved start frame from Phase 4 is provided as the visual seed, with a text description of the motion and action appended as the motion prompt. This approach is superior to text-to-video alone because it anchors the clip to the character references already embedded in the start frame.

## 8.2 Video Generation Call Structure

| Parameter | Value / Strategy |
| --- | --- |
| input_image | The approved start frame from Phase 4. Passed as a base64-encoded image or a signed URL. |
| motion_prompt | Gemini-written description of the physical motion and action in the shot. Specifically describes camera movement, character movement, and environmental dynamics (wind, water, fire, etc.). Avoids describing the static composition (already in the frame). |
| duration | Shot's target duration_seconds from the Master Script. Veo 3 accepts values between 2–8 seconds per clip. |
| aspect_ratio | Passed from Project Metadata (16:9, 9:16, 1:1, 4:3). |
| negative_prompt | Suppresses jump cuts, morphing faces, flickering, camera shake (unless handheld is specified in the shot). |
| seed | Stored in the Shot Prompt for reproducibility. Enables exact regeneration of the same clip if needed. |

## 8.3 Video Quality Control

After each clip is generated, an automated QC pass uses Gemini Vision to review a sampled set of frames (first, middle, and last frame of each clip) and check:

*   Does the character at the end of the clip match the character at the start? (Identity drift check.)
*   Does the camera movement match the specification?
*   Is the action described in the motion prompt reflected in the clip?
*   Are there any generation artifacts (morphing, flickering, deformed anatomy)?
*   Does the clip end in a composable state — i.e., does the last frame provide a reasonable visual handoff to the next shot?

Clips that fail QC are retried with adjusted motion prompts. For persistent character drift failures, the system regenerates the start frame with higher character reference conditioning weight before retrying the video generation.

## 8.4 Static Shot Strategy

Not every shot requires full video generation. Shots classified as static — establishing shots held for 2–3 seconds, reaction shots with minimal movement, or insert shots — are handled by the static\_with\_ken\_burns strategy: the start frame image is animated using FFmpeg's zoompan filter to produce a gentle 1–3% zoom or subtle pan. This dramatically reduces API cost and generation time for shots where motion is not narratively necessary.

## 8.5 End-Frame Continuity Technique

For shots that require precise visual handoff to the next shot (e.g., a character walking through a door in shot N, arriving in a new location in shot N+1), the system uses a two-anchor approach: the last frame of shot N is extracted after generation and used as the continuity\_anchor conditioning input for the start frame generation of shot N+1. This creates a visual bridge between clips that pure text-to-video cannot replicate.

# 9\. Phase 6 — Audio Production

## 9.1 Dialogue Synthesis

Dialogue audio is synthesized per character using a text-to-speech API (ElevenLabs is the recommended integration for V1). Each character in the Master Script has a voice\_profile that maps to an ElevenLabs voice design or cloned voice configuration. The voice is created once per character and reused for all their dialogue across the production.

| Voice Profile Parameter | How It's Used |
| --- | --- |
| pitch | Mapped to ElevenLabs voice design parameters: low/mid/high maps to specific frequency bands. |
| warmth | Mapped to voice timbre slider in ElevenLabs voice design. |
| accent | Selects an appropriate base voice with the matching accent from the ElevenLabs library. |
| pace | Mapped to the speaking rate parameter (0.7–1.3x of base speed). |
| emotion | Applied per dialogue line via the emotion tag in ElevenLabs' API — each line carries its delivery_note from the shot definition. |

## 9.2 Background Music Generation

Background music is generated using a music AI API (Suno or Udio are the recommended integrations). The AudioPlan in the Master Script divides the production into musical segments, each with a mood description, tempo, and emotional arc. One music track is generated per act (or per major emotional shift), then segmented, faded, and timed to the video assembly.

Music generation prompts are constructed from the Style Guide's music\_genre, tempo\_range, and emotional\_arc fields. The system generates 60–90 second tracks and loops or extends them as needed to cover each act's duration.

## 9.3 Sound Effect Generation

Sound effects are sourced from two channels: the Freesound API for common real-world sounds (footsteps, ambient environments, weather), and ElevenLabs' sound effects generation model for custom or narrative-specific sounds. Each SFX is tagged to a shot\_id and a time offset from the shot start, stored in the audio\_assets portion of the Production Bundle.

## 9.4 Audio Timing & Synchronization

All audio assets are aligned to the video timeline during Phase 7 assembly. The synchronization model stores:

*   Absolute start time of each shot in the final video timeline (cumulative sum of previous shot durations).
*   Dialogue start offset within each shot (derived from the dialogue delivery\_note and the shot's action description).
*   SFX offsets relative to shot start.
*   Music segment boundaries aligned to act/scene transitions.

Ducking logic automatically reduces music volume by 15–20 dB during dialogue sections and restores it over a 0.5-second fade after the dialogue ends.

# 10\. Phase 7 — Assembly & Post-Production

## 10.1 FFmpeg Orchestration

Final assembly is handled deterministically by a Python-FFmpeg wrapper that constructs a complex filtergraph. The assembly process is reproducible: given the same video clips, audio assets, and timing metadata from the Production Bundle, the same final video is always produced. All assembly parameters are stored in the Bundle for auditability.

## 10.2 Assembly Algorithm

1.  Load all video clips from the shot\_queue in shot\_id order. Build the ordered clip manifest.
2.  For each clip pair, insert the specified transition\_out effect. Hard cuts require no processing. Dissolves use FFmpeg's xfade filter with the specified duration. Fades to black use the fade filter.
3.  Concatenate all clips into a single video stream using FFmpeg's concat demuxer.
4.  Build the audio mix: layer the background music track as the base, then overlay each dialogue clip at its absolute timeline position, then overlay each SFX at its timeline position.
5.  Apply the ducking automations to the music track using FFmpeg's volume filter with keyframe expressions.
6.  Apply the color LUT (Look-Up Table) to the entire video stream. The LUT is generated once from the Style Guide's color grading parameters, converted to a .cube file, and applied uniformly using the lut3d filter. This is the key step that makes all generated clips feel visually unified.
7.  Apply a final pass of mild temporal smoothing to reduce any flickering artifacts at cut points.
8.  Export to the user's specified format (MP4/H.264 for web, ProRes for editing, WebM for streaming).

## 10.3 Color LUT Generation

The color LUT is created programmatically from the Style Guide's color\_grading\_specification. A Python script using the colour-science library generates a 33x33x33 HALD CLUT by applying the specified color transforms: white balance shift, shadow lift, highlight rolloff, saturation curve, and hue rotation for the primary colors. This approach ensures the color grade is mathematically derived from the production's creative intent rather than being an approximate manual adjustment.

## 10.4 Export Profiles

| Export Profile | Specification |
| --- | --- |
| Web / Social (default) | MP4, H.264, AAC audio, 2-pass encoding, target 8 Mbps for 1080p or 20 Mbps for 4K. |
| Platform Streaming | WebM, VP9, Opus audio, optimized for YouTube/Vimeo upload. |
| Editorial Master | ProRes 4444, PCM audio, full resolution. For users who want to do manual post-production. |
| Short-form Vertical | MP4, H.264, 9:16 letterboxed or reframed, 60fps, for Reels/Shorts/TikTok. |

# 11\. Technical Specifications & Integrations

## 11.1 Technology Stack

| Layer | Technology |
| --- | --- |
| Orchestration / Agentic Engine | Python 3.11+, LangGraph for state machine orchestration, Pydantic v2 for all schema definitions. |
| LLM (Creative Director) | Google gemini 3.1 pro via the Gemini API. Used for ideation, script generation, shot prompt writing, QC analysis, and error recovery. |
| Image Generation | Nano Banana Pro (gemini-3.1-flash-image). |
| Video Generation | Google Veo 3 via Vertex AI API. Image-to-video mode is primary; text-to-video is fallback for shots with no start frame. |
| Voice Synthesis | ElevenLabs API — Voice Design for creating character voices, TTS for dialogue synthesis with emotion tags. |
| Music Generation | Suno API (primary) or Udio API (fallback) for background music generation from descriptive prompts. |
| Sound Effects | ElevenLabs SFX API for custom sounds; Freesound API for library sounds. |
| Video Assembly | FFmpeg 6.0+ via Python's ffmpeg-python wrapper. All filtergraph operations are programmatic. |
| State Persistence | Redis for session state during active pipeline runs; PostgreSQL for long-term project storage. |
| File Storage | Google Cloud Storage (or AWS S3) for all generated assets, clips, and exports. |
| API Layer | FastAPI — exposes the pipeline as a REST API for the frontend. |
| Frontend (Chat UI) | React with a chat interface component. WebSocket connection to the FastAPI backend for real-time pipeline status streaming. |
| Queue / Async Processing | Celery with Redis as the message broker for background pipeline execution. |

## 11.2 API Integrations

### 11.2.1 Nano Banana Pro — Image Generation

The image generation endpoint uses Nano Banana Pro (gemini-3.1-flash-image). The model supports advanced reference image conditioning for character and style consistency. The endpoint accepts prompts with reference images and generation parameters to produce visually consistent assets across all shots.

### 11.2.2 Google Veo 3 — Video Generation

Accessed via the Vertex AI Generative AI API. Key capabilities used: image\_to\_video generation mode (start frame conditioning), configurable duration (2–8 seconds), aspect ratio selection, and seed specification for reproducibility. The API is polled asynchronously; the pipeline uses exponential backoff with a maximum wait of 10 minutes per clip before declaring a timeout failure.

### 11.2.3 gemini 3.1 pro — LLM Brain

Used in structured output mode (JSON response schema enforcement) for all script generation and prompt building tasks. Used in standard chat mode for the ideation phase. Used as a vision model (by passing image data in the message payload) for all QC evaluation tasks. Rate limiting and token management are handled by the orchestration layer with automatic retry and model fallback to Gemini 1.5 Pro for non-critical tasks.

## 11.3 Infrastructure & Cost Model

The platform's per-video cost is dominated by video generation API calls. The following is an estimated cost breakdown for a standard 3-minute video with 30 shots:

| Cost Component | Estimated Cost (USD) |
| --- | --- |
| gemini 3.1 pro — Script + Prompts (~200K tokens total) | $2.00 – $4.00 |
| Image Generation — 4 character refs + 2 location refs + 30 start frames | $1.50 – $3.00 |
| Veo 3 — 30 clips @ 4 seconds average (120 seconds total) | $8.00 – $15.00 |
| ElevenLabs — Dialogue synthesis + SFX | $0.50 – $2.00 |
| Suno — Music generation (2 tracks) | $0.10 – $0.50 |
| Cloud Storage + Compute (FFmpeg assembly) | $0.20 – $0.50 |
| TOTAL ESTIMATE (3-min video) | $12 – $25 per video |

# 12\. User Experience & Interface Requirements

## 12.1 Chat Interface

The primary user interface is a chat window modeled on familiar chat applications. The left panel shows the conversation history. The right panel shows a contextual sidebar that populates progressively as the pipeline advances: the Creative Brief appears after Phase 0, character thumbnails appear after Phase 2 asset generation, a shot progress grid appears during Phase 5, and a video player appears after Phase 7 export.

## 12.2 Human-in-the-Loop Checkpoints

The system enforces three mandatory user confirmation moments. These are not optional — the pipeline pauses and waits for user input at each gate.

| Checkpoint | What the User Sees & Does |
| --- | --- |
| Checkpoint 1: Creative Brief Approval (end of Phase 0) | The system presents the full Creative Brief as a readable summary card. The user clicks Approve to proceed, Edit to modify specific sections, or Start Over. Edits can be made via natural language in the chat (e.g., 'make Maya older, around 40, and change the setting to winter'). |
| Checkpoint 2: Asset Gallery Approval (end of Phase 2) | A gallery of all generated reference images is displayed: character reference sheets, location backgrounds, and prop images. The user can approve all, approve individually, or select specific assets to regenerate with optional feedback ('her hair should be darker, almost black'). The pipeline does not advance to video generation until all assets are approved. |
| Checkpoint 3: Script Review (optional, power users) | An expandable panel allows advanced users to review the Master JSON Script in a human-readable outline format (not raw JSON). They can request changes to specific scenes or shots, which triggers targeted script regeneration without rebuilding the whole script. |

## 12.3 Real-Time Pipeline Dashboard

During pipeline execution, a progress dashboard is shown in the chat sidebar. It displays: current phase name and progress percentage, individual shot generation progress (a grid of shot thumbnails, greyed out until generated), estimated time to completion, and a live cost meter showing API spend accumulated so far. Users can see the video being built in near-real-time, increasing confidence and reducing the anxiety of long wait times.

## 12.4 Export & Delivery

When the pipeline completes, the final video is presented in an in-browser player for preview. The user can then download the video in their chosen export profile, share a link to a hosted preview, or click Publish to push directly to connected platforms (YouTube, Vimeo, or social media — V2 feature). The Production Bundle is saved as a project that can be re-opened to make targeted edits (changing a character, regenerating specific shots, or replacing audio) without re-running the entire pipeline.

# 13\. Error Handling, Reliability & Retry Logic

#
## 12.5 Professional Pipeline Dashboard

After the Creative Brief is approved, users are automatically redirected to a dedicated, full-page Professional Pipeline Dashboard. This dashboard transforms the video generation experience into a professional platform where users can monitor, inspect, and edit every aspect of the generation pipeline in real-time.

### 12.5.1 Dashboard Overview

The Professional Pipeline Dashboard is accessible at `/project/:id/dashboard` and provides:

*   **Full visibility** into every generation prompt, instruction, and intermediate reference image
*   **Real-time progress tracking** with a visual phase timeline and shot grid
*   **Full editing capabilities** — users can modify any prompt and regenerate individual assets or shots
*   **Activity log** showing all pipeline events with timestamps and details
*   **Live metrics** including cost meter, time estimates, and quality scores

### 12.5.2 Dashboard Layout

The dashboard uses a two-panel layout:

| Panel | Width | Content |
| --- | --- | --- |
| **Left Panel** | 65% | Phase timeline, tabbed content area (Prompts, Assets, Shots, Audio, Activity Log) |
| **Right Panel** | 35% | Quick stats, reference preview thumbnails, action buttons |

### 12.5.3 Core Tabs

**Prompts Tab:** Displays all generation prompts with full visibility and editing capability:
*   Asset generation prompts (character refs, locations, props, style frames)
*   Shot prompts (positive/negative prompts, reference injections)
*   Motion prompts for video generation
*   Audio prompts (voice profiles, music generation, SFX descriptions)

Each prompt card shows the full text, referenced assets with conditioning weights, generation parameters, and QC scores. Users can edit prompts inline and trigger regeneration.

**Assets Tab:** Gallery of all intermediate reference images:
*   Style frames defining visual aesthetic
*   Character reference sheets (4 images per character)
*   Location reference images (2 per location)
*   Prop references
*   Generated start frames

Each asset displays its QC score, generation prompt, and actions (approve, regenerate, download, view details).

**Shots Tab:** Grid view of all shots with generation status:
*   Visual progress grid (pending, generating, complete, failed indicators)
*   Currently generating shot preview with real-time progress
*   Per-shot details including frame, video clip, dialogue, and SFX

**Audio Tab:** Audio generation status and controls:
*   Dialogue tracks per character with voice profile info
*   Music tracks with mood/tempo metadata
*   Sound effects library with timing information
*   Visual waveform timeline preview

**Activity Log Tab:** Chronological event stream:
*   Timestamped events (success, info, warning, error)
*   Categories: asset, shot, audio, pipeline, QC
*   Detailed error messages and recovery actions taken

### 12.5.4 Editing Capabilities

Users have full control to modify the generation process:

| Capability | Description |
| --- | --- |
| **Prompt Editing** | Inline editing of any prompt with syntax highlighting; reference weight sliders for conditioning adjustments; diff view before regeneration |
| **Asset Regeneration** | Edit generation prompt, provide natural language feedback, manual upload replacement, generate multiple variants |
| **Shot Modification** | Adjust duration, camera movement, action description; swap character/location references; regenerate specific shots |
| **Batch Operations** | Queue multiple edits before triggering regeneration |

### 12.5.5 Real-Time Updates

The dashboard receives live updates via WebSocket:

| Event Type | Dashboard Update |
| --- | --- |
| `pipeline:phase_changed` | Update phase timeline, progress bar |
| `asset:generated` | Add new asset to Assets tab |
| `asset:qc_result` | Update QC score badge |
| `shot:frame_complete` | Add thumbnail to Shots grid |
| `shot:video_complete` | Update shot status, show preview |
| `shot:failed` | Show error state with retry option |
| `cost:updated` | Update live cost meter |
| `time:estimate` | Update ETA display |

### 12.5.6 API Endpoints

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `GET /project/:id/dashboard` | GET | Fetch all dashboard state |
| `PATCH /project/:id/prompts/:promptId` | PATCH | Update a prompt |
| `POST /project/:id/assets/:assetId/regenerate` | POST | Regenerate asset |
| `POST /project/:id/shots/:shotId/regenerate` | POST | Regenerate shot |
| `POST /project/:id/assets/:assetId/upload` | POST | Manual asset upload |
| `WS /ws/project/:id` | WS | Real-time updates |

### 12.5.7 Design Rationale

The Professional Pipeline Dashboard addresses several key user needs:

1.  **Transparency:** Users can see exactly what prompts and references are being used, building trust in the system
2.  **Control:** Power users can fine-tune generation parameters for specific creative outcomes
3.  **Efficiency:** Quick access to regenerate specific elements without re-running the entire pipeline
4.  **Professional Experience:** The dashboard feels like a professional video production tool, not a consumer app

This dashboard is particularly valuable for:
*   Marketing teams requiring brand consistency checks
*   Game studios iterating on cinematic quality
*   Educators ensuring content accuracy
*   Power users pushing creative boundaries


# 13.1 Failure Taxonomy

| Failure Type | Recovery Strategy |
| --- | --- |
| JSON Schema Validation Failure | Targeted re-prompt of the failed section only, with the validation error appended to the prompt. Up to 3 retries before escalating to human review. |
| Image Generation API Timeout | Exponential backoff retry (2s, 4s, 8s). After 3 timeouts, fall back to an alternate image generation endpoint if configured. |
| QC Failure — Character Inconsistency | Adjust conditioning parameters and regenerate. If still failing after 3 attempts, flag for human review and queue the next independent shot. |
| QC Failure — Technical Artifacts | Regenerate with an updated negative prompt that explicitly targets the detected artifact type. |
| Veo 3 Generation Timeout | Mark the shot as failed, continue pipeline with remaining shots. Present failed shots to user for manual review after pipeline completes. |
| Audio Synthesis Failure | Retry with slightly modified delivery parameters. If character voice creation fails, fall back to closest matching library voice. |
| FFmpeg Assembly Failure | Log the exact filtergraph command and error. Attempt assembly without the failing filter (e.g., skip LUT application). Notify user of the degraded export. |
| Pipeline State Corruption | Restore from last checkpoint snapshot in Redis. Replay only the phases that had not completed at the time of corruption. |

#
