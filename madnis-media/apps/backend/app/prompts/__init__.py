"""
Prompt Templates Module for Madnis Media.

This module provides centralized prompt templates and utilities for AI generation,
following Google Veo 3.1 and AI video generation best practices.

The 8-Component Prompt Framework:
1. SUBJECT: Detailed character/object description
2. CONTEXT/SCENE: Location, environment, atmosphere
3. ACTION: Specific movements, gestures, timing
4. STYLE: Visual aesthetic, color palette, film grade
5. CAMERA: Shot type, angle, movement
6. COMPOSITION: Framing, depth of field, positioning
7. LIGHTING: Light sources, quality, color temperature
8. AUDIO: Dialogue with colon syntax, ambient sounds
"""

from __future__ import annotations

from enum import Enum


class ShotType(str, Enum):
    """Shot types with corresponding camera descriptions."""

    ESTABLISHING_WIDE = "establishing_wide"
    MEDIUM_SHOT = "medium_shot"
    CLOSE_UP = "close_up"
    EXTREME_CLOSE_UP = "extreme_close_up"
    OVER_THE_SHOULDER = "over_the_shoulder"
    POV = "pov"
    REACTION = "reaction"
    INSERT = "insert"
    AERIAL = "aerial"
    CUTAWAY = "cutaway"
    TWO_SHOT = "two_shot"
    GROUP_SHOT = "group_shot"


class CameraMovement(str, Enum):
    """Camera movement types with Veo-optimized keywords."""

    STATIC = "static"
    DOLLY_IN = "dolly_in"
    DOLLY_OUT = "dolly_out"
    PAN_LEFT = "pan_left"
    PAN_RIGHT = "pan_right"
    TILT_UP = "tilt_up"
    TILT_DOWN = "tilt_down"
    TRACKING = "tracking"
    CRANE_UP = "crane_up"
    CRANE_DOWN = "crane_down"
    HANDHELD = "handheld"
    GIMBAL = "gimbal"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    ORBIT = "orbit"


class LightingStyle(str, Enum):
    """Lighting styles with detailed descriptions."""

    NATURALISTIC = "naturalistic"
    HIGH_KEY = "high_key"
    LOW_KEY = "low_key"
    CHIAROSCURO = "chiaroscuro"
    THREE_POINT = "three_point"
    RIM = "rim"
    BUTTERFLY = "butterfly"
    REMBRANDT = "rembrandt"
    GOLDEN_HOUR = "golden_hour"
    BLUE_HOUR = "blue_hour"
    OVERCAST = "overcast"
    DRAMATIC = "dramatic"
    SOFT = "soft"
    HARSH = "harsh"


class TimeOfDay(str, Enum):
    """Time of day with corresponding lighting descriptions."""

    DAWN = "dawn"
    GOLDEN_HOUR_MORNING = "golden_hour_morning"
    MORNING = "morning"
    MIDDAY = "midday"
    AFTERNOON = "afternoon"
    GOLDEN_HOUR = "golden_hour"
    BLUE_HOUR = "blue_hour"
    SUNSET = "sunset"
    DUSK = "dusk"
    NIGHT = "night"
    LATE_NIGHT = "late_night"


# Camera Movement Keywords - Veo 3.1 optimized
CAMERA_MOVEMENT_KEYWORDS: dict[str, str] = {
    "static": "locked-off camera, no movement, stationary",
    "dolly_in": "smooth dolly-in, camera advances toward subject",
    "dolly_out": "smooth dolly-out, camera retreats from subject",
    "pan_left": "smooth panning left, horizontal sweep leftward",
    "pan_right": "smooth panning right, horizontal sweep rightward",
    "tilt_up": "smooth tilt up, vertical rise from bottom to top",
    "tilt_down": "smooth tilt down, vertical descent from top to bottom",
    "tracking": "tracking shot, camera follows subject movement",
    "crane_up": "crane shot rising, vertical ascension with forward motion",
    "crane_down": "crane shot descending, vertical descent",
    "handheld": "subtle handheld movement, organic documentary feel",
    "gimbal": "smooth gimbal movement, stabilized tracking",
    "zoom_in": "subtle zoom-in, optical magnification",
    "zoom_out": "subtle zoom-out, optical pull-back",
    "orbit": "orbiting shot, camera circles around subject",
    "push_in": "push-in, slow forward motion",
    "pull_back": "pull-back, slow backward motion",
    "arc": "arc movement, curved camera path around subject",
}

# Shot Type to Camera Description Mapping
SHOT_TYPE_CAMERA_DESCRIPTIONS: dict[str, str] = {
    "establishing_wide": "wide establishing shot, full environmental context, grand scale",
    "medium_shot": "medium shot, waist-up framing, balanced composition",
    "close_up": "close-up shot, face filling frame, intimate detail",
    "extreme_close_up": "extreme close-up, detail focus, macro intimacy",
    "over_the_shoulder": "over-the-shoulder shot, depth between subjects, dialogue framing",
    "pov": "point-of-view shot, first-person perspective, subjective angle",
    "reaction": "reaction shot, emotional focus, facial expression priority",
    "insert": "insert shot, object detail, hands or props focus",
    "aerial": "aerial shot, bird's eye view, overhead perspective",
    "cutaway": "cutaway shot, context detail, environmental element",
    "two_shot": "two-shot, two subjects in frame, relationship framing",
    "group_shot": "group shot, multiple subjects, ensemble composition",
}

# Lighting Style Descriptions - Detailed for AI generation
LIGHTING_DESCRIPTIONS: dict[str, str] = {
    "naturalistic": "natural available light, realistic shadows, authentic atmosphere",
    "high_key": "bright high-key lighting, minimal shadows, even illumination, optimistic tone",
    "low_key": "dramatic low-key lighting, deep shadows, high contrast, mysterious mood",
    "chiaroscuro": "chiaroscuro lighting, strong contrast between light and dark, painterly",
    "three_point": "professional three-point lighting setup, key light with fill and rim",
    "rim": "rim lighting, edge illumination, silhouettes with glowing outlines",
    "butterfly": "butterfly lighting, beauty lighting pattern, shadow under nose",
    "rembrandt": "Rembrandt lighting, dramatic triangle on cheek, classic portrait",
    "golden_hour": "warm golden hour light, soft shadows, orange/amber tones, romantic",
    "blue_hour": "cool blue hour light, ambient twilight, blue/purple tones, atmospheric",
    "overcast": "soft overcast light, diffused shadows, even illumination, neutral",
    "dramatic": "dramatic lighting, strong directional light, bold shadows",
    "soft": "soft diffused lighting, gentle shadows, flattering illumination",
    "harsh": "harsh direct lighting, strong shadows, high contrast",
}

# Time of Day Lighting
TIME_OF_DAY_LIGHTING: dict[str, str] = {
    "dawn": "pre-dawn light, cool blue tones, first light on horizon",
    "golden_hour_morning": "warm morning golden hour, soft golden light, long shadows",
    "morning": "fresh morning light, gentle illumination, awakening atmosphere",
    "midday": "harsh overhead midday sun, strong shadows, bright exposure",
    "afternoon": "warm afternoon light, moderate shadows, golden tones developing",
    "golden_hour": "warm golden hour light, soft shadows, orange/amber tones",
    "blue_hour": "cool blue hour light, ambient twilight, blue/purple tones",
    "sunset": "sunset light, warm orange/red hues, dramatic sky",
    "dusk": "dusk light, fading daylight, transitional atmosphere",
    "night": "low-key night lighting, practical lights, deep shadows",
    "late_night": "late night darkness, minimal light sources, moody atmosphere",
}

# Composition Keywords
COMPOSITION_KEYWORDS: dict[str, str] = {
    "rule_of_thirds": "rule of thirds composition, subject off-center",
    "center_frame": "center frame composition, symmetrical balance",
    "leading_lines": "leading lines composition, directional visual flow",
    "depth_layers": "depth layering, foreground/midground/background separation",
    "bokeh": "shallow depth of field, beautiful bokeh background",
    "deep_focus": "deep focus, sharp from foreground to background",
    "negative_space": "negative space composition, minimal visual elements",
    "symmetrical": "symmetrical composition, mirror balance",
    "asymmetrical": "asymmetrical composition, dynamic imbalance",
    "golden_ratio": "golden ratio composition, classical balance",
}

# Quality Keywords for Professional Output
QUALITY_KEYWORDS = [
    "4K resolution",
    "cinematic film quality",
    "professional production values",
    "polished aesthetic",
    "high detail",
    "sharp focus",
    "professional color grading",
    "film grain appropriate to style",
]

# Style Keywords
STYLE_KEYWORDS: dict[str, str] = {
    "cinematic": "cinematic film style, professional color grading, dramatic lighting",
    "documentary": "documentary style, naturalistic, handheld authenticity",
    "commercial": "commercial style, polished, high production value",
    "noir": "film noir style, high contrast, dramatic shadows, moody",
    "vibrant": "vibrant style, saturated colors, energetic",
    "muted": "muted style, desaturated colors, understated",
    "vintage": "vintage style, film grain, period-appropriate color",
    "modern": "modern style, clean, contemporary aesthetic",
    "animated_3d": "3D animation style, Pixar-like, polished CG",
    "animated_2d": "2D animation style, stylized, artistic",
}


class PromptTemplates:
    """Centralized prompt templates following Veo 3.1 best practices."""

    # 8-Component Framework Section Headers
    SUBJECT_HEADER = "SUBJECT:"
    CONTEXT_HEADER = "CONTEXT/SCENE:"
    ACTION_HEADER = "ACTION:"
    STYLE_HEADER = "STYLE:"
    CAMERA_HEADER = "CAMERA:"
    COMPOSITION_HEADER = "COMPOSITION:"
    LIGHTING_HEADER = "LIGHTING:"
    AUDIO_HEADER = "AUDIO:"
    AVOID_HEADER = "AVOID:"

    # Technical Requirements Section
    TECHNICAL_HEADER = "TECHNICAL REQUIREMENTS:"

    @classmethod
    def get_camera_description(
        cls,
        shot_type: str | ShotType | None,
        movement: str | CameraMovement | None = None,
    ) -> str:
        """Get camera description for a shot type and optional movement."""
        shot_key = (
            shot_type.value if isinstance(shot_type, ShotType) else str(shot_type or "medium_shot")
        )
        movement_key = (
            movement.value
            if isinstance(movement, CameraMovement)
            else str(movement).lower()
            if movement
            else None
        )

        parts = [SHOT_TYPE_CAMERA_DESCRIPTIONS.get(shot_key, shot_key.replace("_", " "))]

        if movement_key and movement_key in CAMERA_MOVEMENT_KEYWORDS:
            parts.append(CAMERA_MOVEMENT_KEYWORDS[movement_key])

        return ", ".join(parts)

    @classmethod
    def get_lighting_description(
        cls,
        style: str | LightingStyle | None = None,
        time_of_day: str | TimeOfDay | None = None,
        additional_notes: str | None = None,
    ) -> str:
        """Get lighting description combining style, time of day, and notes."""
        parts = []

        style_key = (
            style.value
            if isinstance(style, LightingStyle)
            else str(style).lower()
            if style
            else None
        )
        time_key = (
            time_of_day.value
            if isinstance(time_of_day, TimeOfDay)
            else str(time_of_day).lower()
            if time_of_day
            else None
        )

        if style_key and style_key in LIGHTING_DESCRIPTIONS:
            parts.append(LIGHTING_DESCRIPTIONS[style_key])

        if time_key and time_key in TIME_OF_DAY_LIGHTING:
            parts.append(TIME_OF_DAY_LIGHTING[time_key])

        if additional_notes:
            parts.append(additional_notes)

        if not parts:
            parts.append("professional film lighting")

        return ", ".join(parts)

    @classmethod
    def get_composition_description(
        cls,
        shot_type: str | ShotType | None = None,
        composition_style: str | None = None,
    ) -> str:
        """Get composition description based on shot type and style."""
        parts = []

        # Default composition based on shot type
        shot_key = (
            shot_type.value
            if isinstance(shot_type, ShotType)
            else str(shot_type or "medium_shot").lower()
        )

        if shot_key in ["close_up", "extreme_close_up"]:
            parts.append("shallow depth of field, subject isolation")
        elif shot_key in ["establishing_wide", "aerial"]:
            parts.append("deep focus, environmental context")
        elif shot_key in ["medium_shot", "two_shot"]:
            parts.append("balanced composition, rule of thirds")

        if composition_style and composition_style in COMPOSITION_KEYWORDS:
            parts.append(COMPOSITION_KEYWORDS[composition_style])

        return ", ".join(parts) if parts else "professional framing, rule of thirds"

    @classmethod
    def build_dialogue_with_colon_syntax(
        cls,
        character_name: str,
        line: str,
        emotion: str | None = None,
        delivery_note: str | None = None,
    ) -> str:
        """
        Build dialogue with colon syntax to prevent subtitle generation.

        Format: Character (emotion) [delivery] says: "Line"
        """
        parts = []

        # Clean character name
        clean_name = character_name.replace("_", " ").title()
        parts.append(clean_name)

        # Add emotion in parentheses
        if emotion:
            parts.append(f"({emotion})")

        # Add delivery note in brackets
        if delivery_note:
            parts.append(f"[{delivery_note}]")

        # Add colon syntax (critical for Veo)
        parts.append("says:")

        # Add quoted line
        parts.append(f'"{line}"')

        return " ".join(parts)

    @classmethod
    def assemble_prompt(
        cls,
        subject: str = "",
        context: str = "",
        action: str = "",
        style: str = "",
        camera: str = "",
        composition: str = "",
        lighting: str = "",
        audio: str = "",
        technical: str = "",
    ) -> str:
        """
        Assemble a complete prompt from 8-component framework.

        Each component is optional and will be included if provided.
        """
        sections = []

        if subject:
            sections.append(f"{cls.SUBJECT_HEADER} {subject}")

        if context:
            sections.append(f"{cls.CONTEXT_HEADER} {context}")

        if action:
            sections.append(f"{cls.ACTION_HEADER} {action}")

        if style:
            sections.append(f"{cls.STYLE_HEADER} {style}")

        if camera:
            sections.append(f"{cls.CAMERA_HEADER} {camera}")

        if composition:
            sections.append(f"{cls.COMPOSITION_HEADER} {composition}")

        if lighting:
            sections.append(f"{cls.LIGHTING_HEADER} {lighting}")

        if audio:
            sections.append(f"{cls.AUDIO_HEADER} {audio}")

        if technical:
            sections.append(f"\n{cls.TECHNICAL_HEADER}\n{technical}")

        return "\n\n".join(sections)

    @classmethod
    def get_quality_keywords(cls) -> str:
        """Get standard quality keywords for professional output."""
        return ", ".join(QUALITY_KEYWORDS)


# Convenience exports
__all__ = [
    "PromptTemplates",
    "ShotType",
    "CameraMovement",
    "LightingStyle",
    "TimeOfDay",
    "CAMERA_MOVEMENT_KEYWORDS",
    "SHOT_TYPE_CAMERA_DESCRIPTIONS",
    "LIGHTING_DESCRIPTIONS",
    "TIME_OF_DAY_LIGHTING",
    "COMPOSITION_KEYWORDS",
    "QUALITY_KEYWORDS",
    "STYLE_KEYWORDS",
]
