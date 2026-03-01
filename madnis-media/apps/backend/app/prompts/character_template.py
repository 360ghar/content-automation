"""
Character Consistency Template Builder for Madnis Media.

This module provides utilities for building detailed, consistent character descriptions
that can be reused across multiple shot generations to ensure visual consistency.

The templates follow Veo 3.1 best practices for character description:
- Physical attributes (age, build, ethnicity, features)
- Distinguishing marks and unique identifiers
- Costume and accessories
- Hair, eyes, skin details

Usage:
    from app.prompts.character_template import CharacterConsistencyTemplate

    description = CharacterConsistencyTemplate.build_full_description(character)
    short_desc = CharacterConsistencyTemplate.build_short_description(character)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from app.models.domain import CharacterDefinition, Costume, Demographics, FacialFeatures, HairDescription


class CharacterConsistencyTemplate:
    """
    Build consistent character descriptions for AI generation.

    This class provides methods to generate detailed character descriptions
    that should be used verbatim across all shots featuring a character
    to ensure visual consistency.
    """

    @classmethod
    def build_full_description(
        cls,
        character: "CharacterDefinition",
        include_voice: bool = False,
        include_personality: bool = False,
    ) -> str:
        """
        Build a complete character description for prompts.

        This creates a comprehensive description suitable for initial character
        reference generation or detailed shot prompts.

        Args:
            character: The CharacterDefinition to describe
            include_voice: Whether to include voice characteristics
            include_personality: Whether to include personality traits

        Returns:
            Full character description string
        """
        parts = []

        # Basic identity
        parts.append(cls._build_identity_section(character))

        # Physical appearance
        appearance = cls._build_appearance_section(character)
        if appearance:
            parts.append(appearance)

        # Facial features (critical for consistency)
        facial = cls._build_facial_section(character)
        if facial:
            parts.append(facial)

        # Hair description
        hair = cls._build_hair_section(character)
        if hair:
            parts.append(hair)

        # Costume/clothing
        costume = cls._build_costume_section(character)
        if costume:
            parts.append(costume)

        # Distinguishing features
        distinctive = cls._build_distinctive_features(character)
        if distinctive:
            parts.append(distinctive)

        # Voice profile (optional, for TTS context)
        if include_voice:
            voice = cls._build_voice_section(character)
            if voice:
                parts.append(voice)

        # Personality traits (optional, for acting guidance)
        if include_personality:
            personality = cls._build_personality_section(character)
            if personality:
                parts.append(personality)

        return ". ".join(filter(None, parts))

    @classmethod
    def build_short_description(
        cls,
        character: "CharacterDefinition",
    ) -> str:
        """
        Build a concise character description for shot prompts.

        This creates a shorter description suitable for individual shot
        prompts where the full description would be too verbose.

        Args:
            character: The CharacterDefinition to describe

        Returns:
            Short character description string
        """
        parts = []

        # Name and role
        parts.append(f"{character.name} ({character.role})")

        # Key physical traits
        demo_parts = []
        if character.demographics:
            if character.demographics.age:
                demo_parts.append(character.demographics.age)
            if character.demographics.ethnicity:
                demo_parts.append(character.demographics.ethnicity)
            if character.demographics.gender:
                demo_parts.append(character.demographics.gender)
        if demo_parts:
            parts.append(", ".join(demo_parts))

        # Most distinctive feature
        distinctive = cls._get_most_distinctive_feature(character)
        if distinctive:
            parts.append(distinctive)

        return ", ".join(parts)

    @classmethod
    def build_reference_prompt(
        cls,
        character: "CharacterDefinition",
        visual_style: str = "cinematic",
    ) -> str:
        """
        Build a prompt specifically for generating character reference images.

        This prompt is optimized for creating the initial character reference
        that will be used for consistency across all subsequent generations.

        Args:
            character: The CharacterDefinition to describe
            visual_style: The visual style to apply

        Returns:
            Character reference generation prompt
        """
        description = cls.build_full_description(character)

        prompt = f"""Character reference portrait for video production.

SUBJECT: {description}

POSE: Front-facing portrait, neutral expression, looking at camera
FRAMING: Waist-up or full body, professional portrait composition

STYLE: {visual_style}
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
- Clean, uncluttered background"""

        return prompt

    @classmethod
    def build_shot_context(
        cls,
        character: "CharacterDefinition",
        emotional_state: Optional[str] = None,
        costume_variation: Optional[str] = None,
    ) -> str:
        """
        Build character context for a specific shot.

        This provides the character description with optional emotional state
        and costume variation for individual shot prompts.

        Args:
            character: The CharacterDefinition to describe
            emotional_state: Optional emotional state for the shot
            costume_variation: Optional costume variation key

        Returns:
            Shot-specific character context
        """
        parts = [cls.build_short_description(character)]

        # Add emotional state
        if emotional_state:
            parts.append(f"emotional state: {emotional_state}")
        elif character.personality_traits:
            # Default to first personality trait
            parts.append(f"demeanor: {character.personality_traits[0]}")

        # Add costume variation if specified
        if costume_variation and character.costume_variations:
            costume = character.costume_variations.get(costume_variation)
            if costume:
                costume_desc = cls._format_costume(costume)
                if costume_desc:
                    parts.append(f"wearing {costume_desc}")

        return ". ".join(parts)

    @classmethod
    def get_consistency_hash(cls, character: "CharacterDefinition") -> str:
        """
        Generate a hash of key character features for consistency tracking.

        This can be used to detect when a character's appearance has changed
        and assets need to be regenerated.

        Args:
            character: The CharacterDefinition to hash

        Returns:
            Hash string of key features
        """
        import hashlib

        key_features = [
            str(character.demographics.age or ""),
            str(character.demographics.ethnicity or ""),
            str(character.demographics.gender or ""),
            str(character.demographics.body_type or ""),
            str(character.facial_features.skin_tone or ""),
            str(character.facial_features.eye_color or ""),
            str(character.hair.color or ""),
            str(character.hair.style or ""),
            str(character.hair.length or ""),
        ]

        feature_string = "|".join(key_features)
        return hashlib.md5(feature_string.encode()).hexdigest()[:8]

    # Private helper methods

    @classmethod
    def _build_identity_section(cls, character: "CharacterDefinition") -> str:
        """Build the basic identity section."""
        return f"{character.name}, {character.role}"

    @classmethod
    def _build_appearance_section(cls, character: "CharacterDefinition") -> str:
        """Build the physical appearance section."""
        demo = character.demographics
        if not demo:
            return ""

        parts = []

        # Age and basic demographics
        demo_parts = []
        if demo.age:
            demo_parts.append(demo.age)
        if demo.ethnicity:
            demo_parts.append(demo.ethnicity)
        if demo.gender:
            demo_parts.append(demo.gender)
        if demo_parts:
            parts.append(" ".join(demo_parts))

        # Body type
        if demo.body_type:
            parts.append(f"{demo.body_type} build")

        return ", ".join(parts) if parts else ""

    @classmethod
    def _build_facial_section(cls, character: "CharacterDefinition") -> str:
        """Build the facial features section (critical for consistency)."""
        ff = character.facial_features
        if not ff:
            return ""

        parts = []

        # Skin tone
        if ff.skin_tone:
            parts.append(f"{ff.skin_tone} skin")

        # Eyes
        eye_parts = []
        if ff.eye_color:
            eye_parts.append(ff.eye_color)
        if ff.eye_shape:
            eye_parts.append(ff.eye_shape)
        if eye_parts:
            parts.append(f"{', '.join(eye_parts)} eyes")

        # Nose
        if ff.nose_type:
            parts.append(f"{ff.nose_type} nose")

        # Jawline
        if ff.jawline:
            parts.append(f"{ff.jawline} jawline")

        return ", ".join(parts) if parts else ""

    @classmethod
    def _build_hair_section(cls, character: "CharacterDefinition") -> str:
        """Build the hair description section."""
        hair = character.hair
        if not hair:
            return ""

        parts = []

        # Color
        if hair.color:
            parts.append(hair.color)

        # Texture
        if hair.texture:
            parts.append(hair.texture)

        # Length
        if hair.length:
            parts.append(hair.length)

        # Style
        if hair.style:
            parts.append(hair.style)

        # Accessories
        if hair.accessories:
            parts.append(f"with {', '.join(hair.accessories)}")

        return " ".join(parts) if parts else ""

    @classmethod
    def _build_costume_section(cls, character: "CharacterDefinition") -> str:
        """Build the costume/clothing section."""
        return cls._format_costume(character.default_costume)

    @classmethod
    def _format_costume(cls, costume: Optional["Costume"]) -> str:
        """Format a costume object into a description string."""
        if not costume:
            return ""

        parts = []

        if costume.description:
            parts.append(costume.description)

        if costume.items:
            parts.append(", ".join(costume.items))

        return ". ".join(parts) if parts else ""

    @classmethod
    def _build_distinctive_features(cls, character: "CharacterDefinition") -> str:
        """Build the distinctive features section."""
        features = []

        # Facial distinguishing features
        if character.facial_features and character.facial_features.distinguishing_features:
            features.extend(character.facial_features.distinguishing_features)

        if features:
            return f"distinctive features: {', '.join(features)}"

        return ""

    @classmethod
    def _get_most_distinctive_feature(cls, character: "CharacterDefinition") -> str:
        """Get the single most distinctive feature for short descriptions."""
        # Priority: distinguishing features > eye color > hair color
        if character.facial_features and character.facial_features.distinguishing_features:
            return character.facial_features.distinguishing_features[0]

        if character.facial_features and character.facial_features.eye_color:
            eye_shape = character.facial_features.eye_shape or ""
            return f"{character.facial_features.eye_color} {eye_shape} eyes".strip()

        if character.hair and character.hair.color:
            hair_style = character.hair.style or ""
            return f"{character.hair.color} {hair_style} hair".strip()

        return ""

    @classmethod
    def _build_voice_section(cls, character: "CharacterDefinition") -> str:
        """Build the voice profile section (for TTS context)."""
        voice = character.voice_profile
        if not voice:
            return ""

        parts = []

        if voice.pitch:
            parts.append(f"{voice.pitch} voice")
        if voice.warmth:
            parts.append(f"{voice.warmth} tone")
        if voice.accent:
            parts.append(f"{voice.accent} accent")
        if voice.pace:
            parts.append(f"{voice.pace} pace")

        return ", ".join(parts) if parts else ""

    @classmethod
    def _build_personality_section(cls, character: "CharacterDefinition") -> str:
        """Build the personality traits section."""
        if not character.personality_traits:
            return ""

        return f"personality: {', '.join(character.personality_traits[:3])}"


def build_character_description(
    character: "CharacterDefinition",
    style: str = "full",
) -> str:
    """
    Convenience function to build character descriptions.

    Args:
        character: The CharacterDefinition to describe
        style: One of "full", "short", or "reference"

    Returns:
        Character description string
    """
    if style == "short":
        return CharacterConsistencyTemplate.build_short_description(character)
    elif style == "reference":
        return CharacterConsistencyTemplate.build_reference_prompt(character)
    else:
        return CharacterConsistencyTemplate.build_full_description(character)


__all__ = [
    "CharacterConsistencyTemplate",
    "build_character_description",
]
