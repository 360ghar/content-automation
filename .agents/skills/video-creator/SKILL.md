---
name: video-creator
description: "Creates complete AI video production packages through an interactive workflow. Guides users from raw idea through brainstorming, scripting, and prompt generation to a fully structured project with prompts for every shot, character, location, and audio cue. Supports 4 modes: prompts-only (no API key needed), +images (Nano Banana Pro / Imagen 3), +videos (Veo 3), +audio (Lyria 3). Use this skill whenever the user wants to create a video, make a short film, generate video content, produce animation, build a storyboard, create shot lists, write video prompts, plan video production, or mentions Veo, Imagen, Lyria, Nano Banana Pro, or video generation. Even if the user just has a vague video idea, this skill applies."
---

# Video Creator

Turn any idea into a complete, production-ready video package — structured prompts, scripts, and optionally generated images, video clips, and audio — all from the CLI.

This skill operates standalone. It does not require the Madnis Media backend server. It works entirely through Claude Code's tools and (optionally) Google AI APIs.

## How It Works

1. **Interview** — Ask 5-6 focused questions to understand the idea
2. **Brainstorm** — Develop the concept across story, visual, and technical dimensions
3. **Script** — Generate a structured master script with characters, locations, shots
4. **Prompts** — Build generation prompts for every asset using the 8-Component Framework
5. **Generate** — Optionally call Google AI APIs to produce actual media

---

## Step 1: Interview the User

Ask these questions **one at a time**. Wait for each answer before asking the next. Adapt follow-ups based on what the user provides — skip questions they've already answered.

### Question 1: The Idea

> What's your video idea? Describe it in as much or as little detail as you'd like.

Accept anything from a single sentence to multiple paragraphs. Don't judge the level of detail — the brainstorm phase will fill gaps.

### Question 2: Duration and Format

> How long should the video be, and what format?

Present these options:
- **15 seconds** — Social media short (TikTok, Reel, YouTube Short)
- **30 seconds** — Ad, promo, or teaser
- **60 seconds** — Short film or explainer
- **2-3 minutes** — Narrative or music video
- **5+ minutes** — Extended content

Aspect ratio:
- **16:9** — Landscape (YouTube, film)
- **9:16** — Vertical (mobile, TikTok, Reels)
- **1:1** — Square (Instagram)

Default to 60 seconds, 16:9 if the user doesn't have a preference.

### Question 3: Visual Style

> What visual style are you going for?

Options (offer these but accept custom descriptions):
- **Cinematic** — Film-quality, dramatic lighting, professional color grading
- **Documentary** — Naturalistic, handheld, authentic feel
- **Commercial** — Polished, high production value, clean
- **Animated 3D** — Pixar-like, bright, stylized CG
- **Animated 2D** — Hand-drawn or stylized flat animation
- **Noir** — High contrast, dramatic shadows, moody
- **Vibrant** — Saturated colors, energetic, bold
- **Vintage** — Film grain, period color, retro feel
- **Custom** — Let the user describe their own

### Question 4: Tone and Audience

> What's the emotional tone, and who's the audience?

Tone: Dramatic, Comedic, Inspirational, Suspenseful, Educational, Whimsical, or custom.
Audience: General, Children, Young adults, Professionals, Social media audiences, or custom.

### Question 5: Generation Scope

> How far should I take this? Pick a level:

Explain each option clearly:

1. **Prompts Only** — I'll create the full script, all generation prompts, and organized project files. No API key needed. You can take the prompts and paste them into Google AI Studio or any tool to generate the assets yourself.

2. **+ Images** — Everything above, plus I'll generate character references, location backgrounds, style frames, and shot keyframes using Nano Banana Pro (Google's image model). Requires a Google AI API key.

3. **+ Videos** — Everything above, plus I'll generate video clips for each shot using Veo 3. Requires a Google AI API key.

4. **+ Audio** — The full pipeline. Everything above, plus dialogue, background music, and sound effects using Lyria 3. Requires a Google AI API key.

### Question 6: API Key Setup (only if scope >= Images)

If the user selected anything beyond "Prompts Only":

> I'll need a Google AI API key for generation. Here's how to set it up:
>
> 1. Get a key from [Google AI Studio](https://aistudio.google.com/apikey)
> 2. Create a `.env` file in your project folder with: `GOOGLE_AI_API_KEY=your_key_here`
>
> Let me know when you're ready and I'll continue.

Also create a `.env.example` file in the project directory with `GOOGLE_AI_API_KEY=your_key_here`.

---

## Step 2: Brainstorm and Develop

After the interview, develop the idea before writing any files. Analyze it across these 7 dimensions:

| Dimension | What to assess |
|-----------|---------------|
| **Plot** | Story arc, conflict, resolution, pacing |
| **Characters** | Who they are, motivations, relationships, visual appearance |
| **World** | Setting, locations, time period, atmosphere |
| **Tone** | Emotional quality, mood shifts, genre feel |
| **Audience** | Who's watching, what resonates with them |
| **Duration** | How the story fits the time constraint, pacing |
| **Technical** | What's feasible for AI generation, complexity level |

Score each 0.0-1.0. For dimensions scoring below 0.5, fill in creative details yourself — don't ask more questions unless truly ambiguous. Be generous: implied details score 0.5-0.6, only truly absent elements score below 0.3.

Present the expanded concept to the user as a brief summary:
- Title (2-6 words)
- Logline (max 25 words)
- Characters (name, role, 1-sentence description each)
- Setting and visual tone
- Story arc in 3 sentences

Wait for user approval before proceeding. If they have changes, incorporate and re-present.

---

## Step 3: Create the Project

Once approved, create the project folder structure. Ask the user for a project name (or suggest one based on the title, as a lowercase-kebab-case directory name).

### 3a: Generate Creative Brief

Write `creative_brief.json` following the schema in `references/data-models.md`. This is the foundational document.

### 3b: Generate Master Script

Write `master_script.json` with the complete production blueprint. Read `references/data-models.md` for the exact schema. The master script must include:

- **metadata** — title, logline, genre, target_duration, aspect_ratio
- **style_guide** — visual_aesthetic, color_grading, camera_style, lighting_philosophy, editing_rhythm, music_spec
- **characters** — Full definitions for every character. Each needs: demographics, facial_features (skin_tone, eye_color, eye_shape, nose_type, jawline, distinguishing_features), hair (color, texture, length, style), default_costume, voice_profile. These details are critical for character consistency across prompts.
- **locations** — Full definitions with lighting_notes, key_visual_elements, sound_ambience
- **props** — Any significant objects with narrative_significance
- **shots** — Ordered list. Each shot needs: shot_id (shot_001, shot_002...), shot_type, duration_seconds, camera_movement, characters_present, location_id, action_description, dialogue, emotional_beat, sfx_cues, transition_out

**Validation rules:**
- Shot durations must sum to within 10% of target_duration
- All character_ids in shots must exist in the characters dict
- All location_ids in shots must exist in the locations dict
- All prop_ids in shots must exist in the props dict
- shot_type must be one of the 12 valid values (see `references/data-models.md`)

Write `style_guide.json` as a separate file (extracted from master_script.style_guide) for easy reference.

### 3c: Present Script Summary

Show the user:
- Number of shots, total duration
- Shot list table: shot_id | type | duration | location | characters | action summary
- Character list with key visual traits
- Location list

Wait for approval. If changes requested, update the master_script.json and re-present.

---

## Step 4: Generate All Prompts

Read `references/prompt-framework.md` for the complete 8-Component Framework, dictionaries, and templates.
Read `references/negative-prompts.md` for context-appropriate negative prompts.

### Character Consistency (Critical)

Before generating any prompts, build a **full character description** for each character and store it. Use this pattern from the prompt framework reference:

1. Identity: "{name}, {role}"
2. Appearance: "{age} {ethnicity} {gender}, {body_type} build"
3. Facial: "{skin_tone} skin, {eye_color} {eye_shape} eyes, {nose_type} nose, {jawline} jawline"
4. Hair: "{color} {texture} {length} {style}" + accessories
5. Costume: "{description}. {items}"
6. Distinctive: "distinctive features: {features}"

**Reuse this EXACT text in every prompt that features the character.** Do not paraphrase or abbreviate. Consistency depends on identical descriptions.

### Prompt File Format

Every prompt file is a `.md` file with this structure:

```markdown
# {Type}: {Name}

## Metadata
- Type: {style_frame | character_ref | location_bg | prop_ref | shot_keyframe | video_motion | dialogue | music | sfx}
- Entity ID: {character_id / location_id / shot_id / etc.}
- Shot ID: {shot_id, if applicable}
- Target Model: {Nano Banana Pro | Imagen 3 | Veo 3 | Lyria 3 | Gemini TTS}

## Generation Prompt

{The actual prompt text — use the 8-Component Framework for visual prompts}

## Negative Prompt

{Context-appropriate negative prompt from the library}

## Parameters
- Aspect Ratio: {from project config}
- Resolution: {1K | 2K | 4K for images, 1080p for video}
- Duration: {seconds, for video/audio only}
```

### 4a: Style Frames (prompts/01_style_frames/)

Generate 2-3 style frame prompts that establish the overall visual look. These are atmospheric, non-narrative images.

Use: STYLE_FRAME negative prompt. No characters or action — just mood, color, lighting, composition.

### 4b: Character References (prompts/02_characters/)

One prompt per character. Use the **reference image prompt pattern** from the prompt framework:
- Full character description as SUBJECT
- Front-facing portrait, neutral expression
- Three-point studio lighting
- Clean background
- CHARACTER negative prompt + consistency additions

### 4c: Location References (prompts/03_locations/)

One prompt per location. Include:
- All key_visual_elements from the location definition
- Correct time_of_day and weather
- lighting_notes (primary_source, color_temperature, shadow_quality)
- LOCATION negative prompt (no people/characters)

### 4d: Prop References (prompts/04_props/)

One prompt per significant prop. Include:
- Detailed visual description
- Isolated on neutral background
- PROP negative prompt

### 4e: Shot Keyframes (prompts/05_shot_frames/)

One prompt per shot. This is the most detailed prompt type — use the full 8-Component Framework:

- **SUBJECT**: Character descriptions (verbatim from consistency template) + action
- **CONTEXT/SCENE**: Location description + atmosphere
- **ACTION**: Specific movement, gesture, expression from action_description
- **STYLE**: Visual aesthetic from style_guide + style keywords
- **CAMERA**: Shot type description + camera movement description (from the dictionaries)
- **COMPOSITION**: Based on shot type (see default composition rules)
- **LIGHTING**: Lighting philosophy + time_of_day + location lighting notes
- **TECHNICAL**: Quality keywords

Use: SHOT_FRAME negative prompt. If the shot has established characters, add character consistency negatives.

### 4f: Video Motion Prompts (prompts/06_video/)

One prompt per shot. These are designed for Veo 3 and describe the **motion** that should happen:

- Full 8-Component Framework
- **AUDIO** component: Use colon dialogue syntax for any spoken lines:
  `{CharacterName} ({emotion}) says: "{line}"`
- Include ambient sounds and SFX cue descriptions
- Use: VEO3_VIDEO negative prompt
- Parameters include duration_seconds from shot definition

### 4g: Audio Prompts (prompts/07_audio/)

Three subdirectories:

**dialogue/** — One file per dialogue line. Include:
- The exact spoken text
- Character voice profile (pitch, warmth, accent, pace)
- Emotion and delivery note
- Target Model: Gemini TTS

**music/** — One file for the background score. Include:
- Genre, tempo, key from music_spec
- Emotional arc description
- Instruments if specified
- Duration matching total video duration
- Target Model: Lyria 3

**sfx/** — One file per unique SFX cue. Include:
- Description of the sound
- Duration and timing context
- Target Model: Lyria 3

### 4h: Per-Shot Bundles (shots/)

Create a directory for each shot (shots/shot_001/, shots/shot_002/, etc.) containing:
- `definition.json` — The shot's entry from master_script.shots
- `keyframe_prompt.md` — Copy of the corresponding file from prompts/05_shot_frames/
- `video_prompt.md` — Copy of the corresponding file from prompts/06_video/
- `audio_prompts/` — Copies of relevant dialogue/sfx prompts for this shot

This gives users a single directory per shot with everything they need to generate that shot.

---

## Step 5: Generate Media (if scope includes it)

### Copy Helper Scripts

Copy the scripts from this skill's `scripts/` directory into the project's `scripts/` directory:
- `generate_images.py`
- `generate_videos.py`
- `generate_audio.py`
- `requirements.txt`

Use the Read tool to read each script from this skill's bundle, then Write to the project directory.

### Install Dependencies

```bash
pip install -r {project}/scripts/requirements.txt
```

### Generate Images (scope >= Images)

```bash
python {project}/scripts/generate_images.py --dir {project}
```

Or call the Google AI API directly via Bash for each prompt if the script has issues. The key API patterns:

**Nano Banana Pro:**
```python
from google import genai
from google.genai import types
client = genai.Client(api_key="...")
response = client.models.generate_content(
    model="gemini-3-pro-image-preview",
    contents=prompt,
    config=types.GenerateContentConfig(
        image_config=types.ImageConfig(aspect_ratio="16:9", image_size="1K")
    ),
)
```

**Imagen 3 (fallback):**
```python
response = client.models.generate_images(
    model="imagen-3.0-generate-002",
    prompt=prompt,
    config=types.GenerateImagesConfig(number_of_images=1, aspect_ratio="16:9"),
)
```

### Generate Videos (scope >= Videos)

```bash
python {project}/scripts/generate_videos.py --dir {project}
```

Videos are async — each takes 1-5 minutes. The script handles polling.

### Generate Audio (scope >= Audio)

```bash
python {project}/scripts/generate_audio.py --dir {project}
```

---

## Step 6: Generate Project README

Write a `README.md` in the project root explaining:

1. **Project title and logline**
2. **What's in this folder** — brief description of each top-level directory
3. **Quick start** — how to use the prompts manually (copy to Google AI Studio)
4. **Running the scripts** — how to set up API key and run generation scripts
5. **Project structure** — tree view of the directory layout
6. **Shot list** — table with shot_id, duration, description
7. **Characters** — names and key visual descriptions
8. **Locations** — names and descriptions

---

## Project Folder Structure Reference

The generated project follows this structure:

```
{project-name}/
|-- README.md
|-- .env.example
|-- creative_brief.json
|-- master_script.json
|-- style_guide.json
|
|-- prompts/
|   |-- 01_style_frames/        (2-3 atmospheric mood prompts)
|   |-- 02_characters/          (1 reference portrait per character)
|   |-- 03_locations/           (1 background per location)
|   |-- 04_props/               (1 per significant prop)
|   |-- 05_shot_frames/         (1 keyframe per shot)
|   |-- 06_video/               (1 video motion prompt per shot)
|   |-- 07_audio/
|       |-- dialogue/           (1 per dialogue line)
|       |-- music/              (background score)
|       |-- sfx/                (1 per sound effect)
|
|-- assets/                     (generated images go here)
|   |-- style_frames/
|   |-- characters/
|   |-- locations/
|   |-- props/
|   |-- shot_frames/
|
|-- shots/                      (per-shot bundles for review)
|   |-- shot_001/
|       |-- definition.json
|       |-- keyframe_prompt.md
|       |-- video_prompt.md
|       |-- audio_prompts/
|
|-- video/                      (generated video clips)
|-- audio/
|   |-- dialogue/
|   |-- music/
|   |-- sfx/
|
|-- scripts/                    (generation helper scripts)
    |-- generate_images.py
    |-- generate_videos.py
    |-- generate_audio.py
    |-- requirements.txt
```

---

## Reference Files

These are bundled with this skill and should be read when generating content:

| File | When to Read | What It Contains |
|------|-------------|-----------------|
| `references/prompt-framework.md` | Before generating any prompts | 8-Component Framework, all keyword dictionaries, character template, dialogue syntax |
| `references/negative-prompts.md` | When writing the negative prompt section of any prompt file | Context-specific negative prompts for each generation type |
| `references/data-models.md` | When generating JSON files | Complete JSON schemas for all data structures |
| `references/google-ai-guide.md` | When calling Google AI APIs | SDK setup, model IDs, code examples for all 3 models |
