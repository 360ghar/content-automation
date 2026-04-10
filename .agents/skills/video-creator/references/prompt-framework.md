# 8-Component Prompt Framework

Optimized for Google Veo 3.1 and AI video generation best practices.

## The Framework

Every visual generation prompt (images and video) should be structured using these 8 components:

1. **SUBJECT** - Detailed character/object description with consistency anchors
2. **CONTEXT/SCENE** - Location, environment, atmosphere, time of day
3. **ACTION** - Specific movements, gestures, expressions, timing
4. **STYLE** - Visual aesthetic, color palette, film grade
5. **CAMERA** - Shot type, angle, movement
6. **COMPOSITION** - Framing, depth of field, positioning
7. **LIGHTING** - Light sources, quality, color temperature
8. **AUDIO** - Dialogue with colon syntax, ambient sounds (video only)

### Prompt Assembly

Combine components with section headers, skip empty sections:

```
SUBJECT: {description}

CONTEXT/SCENE: {description}

ACTION: {description}

STYLE: {description}

CAMERA: {description}

COMPOSITION: {description}

LIGHTING: {description}

AUDIO: {description}  (video prompts only)

TECHNICAL REQUIREMENTS:
{requirements}

AVOID: {negative prompt}
```

## Camera Movement Keywords (Veo 3.1 Optimized)

Use these exact phrases for best results with Veo 3:

| Key | Prompt Text |
|-----|-------------|
| static | locked-off camera, no movement, stationary |
| dolly_in | smooth dolly-in, camera advances toward subject |
| dolly_out | smooth dolly-out, camera retreats from subject |
| pan_left | smooth panning left, horizontal sweep leftward |
| pan_right | smooth panning right, horizontal sweep rightward |
| tilt_up | smooth tilt up, vertical rise from bottom to top |
| tilt_down | smooth tilt down, vertical descent from top to bottom |
| tracking | tracking shot, camera follows subject movement |
| crane_up | crane shot rising, vertical ascension with forward motion |
| crane_down | crane shot descending, vertical descent |
| handheld | subtle handheld movement, organic documentary feel |
| gimbal | smooth gimbal movement, stabilized tracking |
| zoom_in | subtle zoom-in, optical magnification |
| zoom_out | subtle zoom-out, optical pull-back |
| orbit | orbiting shot, camera circles around subject |
| push_in | push-in, slow forward motion |
| pull_back | pull-back, slow backward motion |
| arc | arc movement, curved camera path around subject |

## Shot Type Descriptions

| Shot Type | Prompt Text |
|-----------|-------------|
| establishing_wide | wide establishing shot, full environmental context, grand scale |
| medium_shot | medium shot, waist-up framing, balanced composition |
| close_up | close-up shot, face filling frame, intimate detail |
| extreme_close_up | extreme close-up, detail focus, macro intimacy |
| over_the_shoulder | over-the-shoulder shot, depth between subjects, dialogue framing |
| pov | point-of-view shot, first-person perspective, subjective angle |
| reaction | reaction shot, emotional focus, facial expression priority |
| insert | insert shot, object detail, hands or props focus |
| aerial | aerial shot, bird's eye view, overhead perspective |
| cutaway | cutaway shot, context detail, environmental element |
| two_shot | two-shot, two subjects in frame, relationship framing |
| group_shot | group shot, multiple subjects, ensemble composition |

## Lighting Descriptions

| Style | Prompt Text |
|-------|-------------|
| naturalistic | natural available light, realistic shadows, authentic atmosphere |
| high_key | bright high-key lighting, minimal shadows, even illumination, optimistic tone |
| low_key | dramatic low-key lighting, deep shadows, high contrast, mysterious mood |
| chiaroscuro | chiaroscuro lighting, strong contrast between light and dark, painterly |
| three_point | professional three-point lighting setup, key light with fill and rim |
| rim | rim lighting, edge illumination, silhouettes with glowing outlines |
| butterfly | butterfly lighting, beauty lighting pattern, shadow under nose |
| rembrandt | Rembrandt lighting, dramatic triangle on cheek, classic portrait |
| golden_hour | warm golden hour light, soft shadows, orange/amber tones, romantic |
| blue_hour | cool blue hour light, ambient twilight, blue/purple tones, atmospheric |
| overcast | soft overcast light, diffused shadows, even illumination, neutral |
| dramatic | dramatic lighting, strong directional light, bold shadows |
| soft | soft diffused lighting, gentle shadows, flattering illumination |
| harsh | harsh direct lighting, strong shadows, high contrast |

## Time of Day Lighting

| Time | Prompt Text |
|------|-------------|
| dawn | pre-dawn light, cool blue tones, first light on horizon |
| golden_hour_morning | warm morning golden hour, soft golden light, long shadows |
| morning | fresh morning light, gentle illumination, awakening atmosphere |
| midday | harsh overhead midday sun, strong shadows, bright exposure |
| afternoon | warm afternoon light, moderate shadows, golden tones developing |
| golden_hour | warm golden hour light, soft shadows, orange/amber tones |
| blue_hour | cool blue hour light, ambient twilight, blue/purple tones |
| sunset | sunset light, warm orange/red hues, dramatic sky |
| dusk | dusk light, fading daylight, transitional atmosphere |
| night | low-key night lighting, practical lights, deep shadows |
| late_night | late night darkness, minimal light sources, moody atmosphere |

## Composition Keywords

| Style | Prompt Text |
|-------|-------------|
| rule_of_thirds | rule of thirds composition, subject off-center |
| center_frame | center frame composition, symmetrical balance |
| leading_lines | leading lines composition, directional visual flow |
| depth_layers | depth layering, foreground/midground/background separation |
| bokeh | shallow depth of field, beautiful bokeh background |
| deep_focus | deep focus, sharp from foreground to background |
| negative_space | negative space composition, minimal visual elements |
| symmetrical | symmetrical composition, mirror balance |
| asymmetrical | asymmetrical composition, dynamic imbalance |
| golden_ratio | golden ratio composition, classical balance |

### Default Composition by Shot Type

- close_up, extreme_close_up → "shallow depth of field, subject isolation"
- establishing_wide, aerial → "deep focus, environmental context"
- medium_shot, two_shot → "balanced composition, rule of thirds"
- Default fallback → "professional framing, rule of thirds"

## Style Keywords

| Style | Prompt Text |
|-------|-------------|
| cinematic | cinematic film style, professional color grading, dramatic lighting |
| documentary | documentary style, naturalistic, handheld authenticity |
| commercial | commercial style, polished, high production value |
| noir | film noir style, high contrast, dramatic shadows, moody |
| vibrant | vibrant style, saturated colors, energetic |
| muted | muted style, desaturated colors, understated |
| vintage | vintage style, film grain, period-appropriate color |
| modern | modern style, clean, contemporary aesthetic |
| animated_3d | 3D animation style, Pixar-like, polished CG |
| animated_2d | 2D animation style, stylized, artistic |

## Quality Keywords

Always append these to image/video prompts for professional output:

```
4K resolution, cinematic film quality, professional production values, polished aesthetic, high detail, sharp focus, professional color grading, film grain appropriate to style
```

## Dialogue Syntax for Veo 3

Veo 3 uses **colon syntax** to embed spoken dialogue in video prompts without generating burned-in subtitles:

```
{CharacterName} ({emotion}) [{delivery_note}] says: "{dialogue line}"
```

Examples:
- `Sarah (excited) says: "I can't believe we made it!"`
- `Marcus (whispering) [hushed] says: "Stay quiet, they're close."`
- `Dr. Chen (stern) says: "The results are inconclusive."`

The colon after "says" is critical — it tells Veo to generate the speech as audio, not subtitles.

## Character Consistency Template

To maintain visual consistency across shots, build a **full character description** once and reuse it verbatim in every prompt featuring that character.

### Full Description Pattern (for reference images)

Build in this order, joining with ". ":
1. **Identity**: "{name}, {role}"
2. **Appearance**: "{age} {ethnicity} {gender}, {body_type} build"
3. **Facial Features**: "{skin_tone} skin, {eye_color} {eye_shape} eyes, {nose_type} nose, {jawline} jawline"
4. **Hair**: "{color} {texture} {length} {style}" + accessories
5. **Costume**: "{description}. {items}"
6. **Distinctive**: "distinctive features: {features}"

### Reference Image Prompt Pattern

```
Character reference portrait for video production.

SUBJECT: {full character description from above}

POSE: Front-facing portrait, neutral expression, looking at camera
FRAMING: Waist-up or full body, professional portrait composition

STYLE: {visual_style from project}
LIGHTING: Professional three-point studio lighting, even illumination on face
COMPOSITION: Centered subject, clean neutral background, soft bokeh edges

CONSISTENCY REQUIREMENTS:
- Capture all distinguishing facial features clearly
- Show costume details in full
- Ensure sharp focus on face and identifying marks
- Maintain appearance exactly for cross-shot consistency

TECHNICAL:
- Sharp focus throughout
- High detail for reference use
- Professional photography quality
- Clean, uncluttered background
```

### Short Description Pattern (for shot prompts)

When the full description is too verbose for individual shot prompts:
```
{name} ({role}), {age} {ethnicity} {gender}, {most_distinctive_feature}
```

### Shot Context Pattern

For specific shots, add emotional state and optional costume variation:
```
{short_description}. emotional state: {emotion}. wearing {costume_variation}
```
