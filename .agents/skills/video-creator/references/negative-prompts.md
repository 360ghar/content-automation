# Negative Prompts Library

Context-specific negative prompts to prevent common AI generation artifacts. Each generation type should use the GENERAL base plus its context-specific additions.

## GENERAL (base for all generations)

```
blurry, low quality, low resolution, pixelated, compressed, jpeg artifacts,
noise, grainy beyond stylistic intent, distorted, deformed, ugly, bad anatomy,
extra limbs, missing limbs, floating limbs, disconnected limbs, mutation, mutated,
artificial, uncanny valley, plastic appearance, doll-like,
text, watermark, signature, logo, stamp, date, caption, subtitle, overlay, UI elements,
cropped, out of frame, worst quality, dark image, overexposed, underexposed,
compression artifacts, banding, posterization
```

## CHARACTER (for character reference images)

Use: GENERAL + CHARACTER

```
wrong face, different person, inconsistent features, age inconsistency,
wrong hair color, wrong hair style, wrong hair length, wrong eye color,
wrong skin tone, wrong body type, height inconsistency,
distorted face, asymmetric features, crossed eyes, wrong expression,
costume errors, missing accessories, wrong clothing colors, wrong clothing style,
extra fingers, missing fingers, malformed hands, malformed face,
cartoon style (unless specified), anime style (unless specified),
3D render (unless specified), 2D illustration (unless specified),
painted appearance, sketch, drawing, illustration (unless specified)
```

### Character Consistency Additions

When generating shots with established characters, also add:
```
different person than reference, altered facial structure,
changed appearance from reference, inconsistent with character sheet
```

## VIDEO (general video artifacts)

Use: GENERAL + VIDEO

```
motion blur artifacts, jittery movement, unnatural motion,
frame skipping, stuttering, temporal inconsistency,
flickering, color shifting between frames, lighting changes,
morphing, distortion during movement,
watermark animation, text overlay, subtitles burned in,
unrealistic physics, impossible movement,
audio sync issues, lip sync problems
```

## VEO3_VIDEO (Veo 3 specific)

Use: VEO3_VIDEO only (no GENERAL base needed)

```
static image, frozen frame, no motion,
jerky movement, stuttering, frame drops,
unnatural motion, robotic movement,
morphing faces, changing features,
flickering, strobing,
watermarks, overlays, text on screen,
subtitles (use audio generation instead),
compression artifacts, blocking
```

### Motion-Specific Additions

For **subtle motion** shots: add `excessive movement, fast motion, sudden movements`
For **dynamic motion** shots: add `static pose, frozen, no movement`

## STYLE_FRAME (style reference images - no narrative elements)

Use: GENERAL + STYLE_FRAME

```
people, characters, human figures, faces,
movement, action, narrative elements, story content,
incomplete, work in progress, sketch, draft, rough,
busy composition, cluttered, messy
```

## LOCATION (background/environment images)

Use: GENERAL + LOCATION

```
people, human figures, characters, actors,
animals, pets, wildlife, birds,
vehicles, cars, moving objects,
temporary elements, clutter, mess, trash,
inconsistent lighting, wrong time of day,
modern elements in period settings, anachronistic details,
technology in historical scenes,
power lines (in period settings), modern buildings (in period settings)
```

## PROP (isolated prop/object images)

Use: GENERAL + PROP

```
hands holding the object, person using the prop,
background distraction, environmental context,
incomplete object, broken, damaged (unless specified),
blurry details, low resolution texture,
multiple copies, duplicates,
floating, ungrounded,
wrong scale, wrong size
```

## SHOT_FRAME (keyframe images with characters in scene)

Use: GENERAL + SHOT_FRAME

```
character inconsistency, wrong costume, wrong appearance,
location inconsistency, wrong setting,
props missing, wrong props,
lighting inconsistency, color shift,
composition errors, framing issues,
depth of field errors, focus issues
```

## Context Selection Guide

| Generation Type | Negative Prompt Context |
|----------------|------------------------|
| Style frame | GENERAL + STYLE_FRAME |
| Character reference portrait | GENERAL + CHARACTER |
| Character in shot (consistency) | GENERAL + CHARACTER + consistency additions |
| Location background | GENERAL + LOCATION |
| Prop reference | GENERAL + PROP |
| Shot keyframe | GENERAL + SHOT_FRAME |
| Video clip (Veo 3) | VEO3_VIDEO (standalone) |
| Video from existing frame | VEO3_VIDEO + "inconsistent with source frame" |
