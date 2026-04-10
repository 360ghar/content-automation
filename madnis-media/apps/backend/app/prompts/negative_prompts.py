"""
Negative Prompts Library for Madnis Media.

Centralized negative prompts for different generation contexts.
These prompts help prevent common AI generation artifacts and issues.

Usage:
    from app.prompts.negative_prompts import NegativePrompts

    negative = NegativePrompts.for_context("character")
    negative = NegativePrompts.for_context("video", additional=["custom issue"])
"""

from __future__ import annotations

from typing import Optional


class NegativePrompts:
    """Centralized negative prompts for different generation contexts."""

    # Base general negative prompt - applies to all generations
    GENERAL = """blurry, low quality, low resolution, pixelated, compressed, jpeg artifacts,
noise, grainy beyond stylistic intent, distorted, deformed, ugly, bad anatomy,
extra limbs, missing limbs, floating limbs, disconnected limbs, mutation, mutated,
artificial, uncanny valley, plastic appearance, doll-like,
text, watermark, signature, logo, stamp, date, caption, subtitle, overlay, UI elements,
cropped, out of frame, worst quality, dark image, overexposed, underexposed,
compression artifacts, banding, posterization"""

    # Character-specific negative prompts
    CHARACTER = """wrong face, different person, inconsistent features, age inconsistency,
wrong hair color, wrong hair style, wrong hair length, wrong eye color,
wrong skin tone, wrong body type, height inconsistency,
distorted face, asymmetric features, crossed eyes, wrong expression,
costume errors, missing accessories, wrong clothing colors, wrong clothing style,
extra fingers, missing fingers, malformed hands, malformed face,
cartoon style (unless specified), anime style (unless specified),
3D render (unless specified), 2D illustration (unless specified),
painted appearance, sketch, drawing, illustration (unless specified)"""

    # Video-specific negative prompts
    VIDEO = """motion blur artifacts, jittery movement, unnatural motion,
frame skipping, stuttering, temporal inconsistency,
flickering, color shifting between frames, lighting changes,
morphing, distortion during movement,
watermark animation, text overlay, subtitles burned in,
unrealistic physics, impossible movement,
audio sync issues, lip sync problems"""

    # Style frame specific (no narrative elements)
    STYLE_FRAME = """people, characters, human figures, faces,
movement, action, narrative elements, story content,
incomplete, work in progress, sketch, draft, rough,
busy composition, cluttered, messy"""

    # Location/background specific (no dynamic elements)
    LOCATION = """people, human figures, characters, actors,
animals, pets, wildlife, birds,
vehicles, cars, moving objects,
temporary elements, clutter, mess, trash,
inconsistent lighting, wrong time of day,
modern elements in period settings, anachronistic details,
technology in historical scenes,
power lines (in period settings), modern buildings (in period settings)"""

    # Prop specific
    PROP = """hands holding the object, person using the prop,
background distraction, environmental context,
incomplete object, broken, damaged (unless specified),
blurry details, low resolution texture,
multiple copies, duplicates,
floating, ungrounded,
wrong scale, wrong size"""

    # Shot frame specific
    SHOT_FRAME = """character inconsistency, wrong costume, wrong appearance,
location inconsistency, wrong setting,
props missing, wrong props,
lighting inconsistency, color shift,
composition errors, framing issues,
depth of field errors, focus issues"""

    # Video generation for Veo3 specific
    VEO3_VIDEO = """static image, frozen frame, no motion,
jerky movement, stuttering, frame drops,
unnatural motion, robotic movement,
morphing faces, changing features,
flickering, strobing,
watermarks, overlays, text on screen,
subtitles (use audio generation instead),
compression artifacts, blocking"""

    @classmethod
    def for_context(
        cls,
        context: str,
        additional: Optional[list[str]] = None,
        include_general: bool = True,
    ) -> str:
        """
        Get negative prompt for a specific context.

        Args:
            context: One of "general", "character", "video", "style_frame",
                    "location", "prop", "shot_frame", "veo3_video"
            additional: Optional list of additional items to avoid
            include_general: Whether to include the general negative prompt as base

        Returns:
            Combined negative prompt string
        """
        context = context.upper()

        # Get context-specific prompt
        context_prompt = getattr(cls, context, cls.GENERAL)

        if include_general and context != "GENERAL":
            combined = f"{cls.GENERAL},\n{context_prompt}"
        else:
            combined = context_prompt

        # Add any additional items
        if additional:
            combined = f"{combined},\n{', '.join(additional)}"

        # Truncate to a reasonable max length (~300 chars / ~75 tokens)
        # to avoid exceeding CLIP token limits on image generation models.
        max_chars = 300
        if len(combined) > max_chars:
            combined = combined[:max_chars].rstrip(", \n")

        return combined

    @classmethod
    def format_for_prompt(cls, negative_prompt: str) -> str:
        """
        Format negative prompt for inclusion in generation prompt.

        Args:
            negative_prompt: The negative prompt content

        Returns:
            Formatted string with AVOID header
        """
        return f"\n\nAVOID: {negative_prompt}"

    @classmethod
    def get_character_consistency_negative(
        cls,
        character_description: Optional[str] = None,
    ) -> str:
        """
        Get negative prompt optimized for character consistency.

        Args:
            character_description: Optional character description to extract
                                  specific features to maintain

        Returns:
            Negative prompt emphasizing consistency
        """
        base = cls.for_context("character", include_general=True)

        consistency_additions = [
            "different person than reference",
            "altered facial structure",
            "changed appearance from reference",
            "inconsistent with character sheet",
        ]

        return f"{base},\n{', '.join(consistency_additions)}"

    @classmethod
    def get_video_motion_negative(
        cls,
        motion_type: Optional[str] = None,
    ) -> str:
        """
        Get negative prompt optimized for video motion quality.

        Args:
            motion_type: Optional type of motion expected (e.g., "subtle", "dynamic")

        Returns:
            Negative prompt emphasizing motion quality
        """
        base = cls.for_context("veo3_video", include_general=False)

        if motion_type == "subtle":
            motion_additions = [
                "excessive movement",
                "fast motion",
                "sudden movements",
            ]
        elif motion_type == "dynamic":
            motion_additions = [
                "static pose",
                "frozen",
                "no movement",
            ]
        else:
            motion_additions = []

        if motion_additions:
            return f"{base},\n{', '.join(motion_additions)}"
        return base


# Pre-built common combinations
COMMON_COMBINATIONS = {
    "character_reference": NegativePrompts.for_context("character"),
    "shot_with_character": NegativePrompts.for_context(
        "shot_frame",
        additional=["different character appearance"],
    ),
    "location_background": NegativePrompts.for_context("location"),
    "video_from_frame": NegativePrompts.for_context(
        "veo3_video",
        additional=["inconsistent with source frame"],
    ),
    "style_frame": NegativePrompts.for_context("style_frame"),
}


__all__ = [
    "NegativePrompts",
    "COMMON_COMBINATIONS",
]
