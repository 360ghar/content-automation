"""
Image Generation Service for Madnis Media.

This service provides high-level image generation capabilities for the video production pipeline,
using the AIProviderService from FitCheck AI for actual image generation.

Features:
- Generate style frames establishing visual look
- Generate character reference images
- Generate location/background images
- Generate shot frames with consistency
- Upload generated images to Supabase Storage

All prompts follow the 8-Component Framework optimized for Veo 3.1:
1. SUBJECT: Detailed character/object description
2. CONTEXT/SCENE: Location, environment, atmosphere
3. ACTION: Specific movements, gestures, timing
4. STYLE: Visual aesthetic, color palette, film grade
5. CAMERA: Shot type, angle, movement
6. COMPOSITION: Framing, depth of field, positioning
7. LIGHTING: Light sources, quality, color temperature
8. AUDIO: Dialogue with colon syntax, ambient sounds (for video)
"""

import base64
import logging
import uuid
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.core.exceptions import AIServiceError
from app.db.supabase import get_supabase_client
from app.prompts import PromptTemplates
from app.prompts.negative_prompts import NegativePrompts
from app.services.ai_provider_service import (
    AIProviderService,
    get_default_provider,
    get_system_provider_config,
)

logger = logging.getLogger(__name__)


class GeneratedImage:
    """Result of an image generation operation."""

    def __init__(
        self,
        image_base64: str,
        prompt: str,
        model: str,
        provider: str,
    ):
        self.image_base64 = image_base64
        self.prompt = prompt
        self.model = model
        self.provider = provider
        self.image_url: Optional[str] = None
        self.storage_path: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_base64": (
                self.image_base64[:100] + "..."
                if len(self.image_base64) > 100
                else self.image_base64
            ),
            "image_url": self.image_url,
            "storage_path": self.storage_path,
            "prompt": self.prompt,
            "model": self.model,
            "provider": self.provider,
        }


class ImageGenerationService:
    """Service for generating images in the Madnis Media pipeline."""

    def __init__(self, ai_service: Optional[AIProviderService] = None):
        self._ai_service = ai_service

    async def _get_service(self) -> AIProviderService:
        """Get or create the AI service instance."""
        if self._ai_service is None:
            provider = get_default_provider()
            config = get_system_provider_config(provider)
            if not config:
                raise AIServiceError(f"AI provider '{provider.value}' not configured")
            self._ai_service = AIProviderService(config)
        return self._ai_service

    async def _fetch_image_as_base64(self, url: str) -> str:
        """
        Fetch an image from a URL and return as base64.

        Args:
            url: Image URL (http/https) or already base64 data URL

        Returns:
            Base64 encoded image data (without data URL prefix)
        """
        # Already base64 data URL - extract the data portion
        if url.startswith("data:"):
            # Format: data:image/png;base64,<data>
            if ";base64," in url:
                return url.split(";base64,", 1)[1]
            raise AIServiceError("Invalid data URL format")

        # Fetch from HTTP URL
        logger.info("Fetching reference image from URL: %s...", url[:50])
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            return base64.b64encode(response.content).decode("utf-8")

    async def generate_image(
        self,
        prompt: str,
        reference_image_base64: Optional[str] = None,
        negative_prompt: Optional[str] = None,
        context: str = "general",
    ) -> GeneratedImage:
        """
        Generate an image from a text prompt.

        Args:
            prompt: The generation prompt
            reference_image_base64: Optional base64 reference image for image-to-image
            negative_prompt: Things to avoid in the generation (if None, uses context-based default)
            context: Context for default negative prompt ("general", "character", "location", "prop", "shot_frame")

        Returns:
            GeneratedImage with the result
        """
        service = await self._get_service()

        # Use context-based negative prompt if none provided
        if negative_prompt is None:
            negative_prompt = NegativePrompts.for_context(context)

        # Build full prompt with negative prompt
        full_prompt = f"{prompt}{NegativePrompts.format_for_prompt(negative_prompt)}"

        logger.info("Generating image with prompt length=%d, context=%s", len(full_prompt), context)

        response = await service.generate_image(
            prompt=full_prompt,
            reference_image=reference_image_base64,
        )

        if not response.images:
            raise AIServiceError("AI generated no images")

        logger.info(
            "Image generated successfully - model=%s, provider=%s",
            response.model,
            response.provider,
        )

        return GeneratedImage(
            image_base64=response.images[0],
            prompt=prompt,
            model=response.model,
            provider=response.provider,
        )

    async def generate_style_frame(
        self,
        visual_aesthetic: str,
        aspect_ratio: str = "16:9",
        additional_style_notes: Optional[str] = None,
    ) -> GeneratedImage:
        """
        Generate a style frame establishing the visual look.

        Uses the 8-component framework for professional-quality style frames
        that establish the visual tone for the entire production.

        Args:
            visual_aesthetic: Description of the visual style
            aspect_ratio: Target aspect ratio (e.g., "16:9", "9:16", "1:1")
            additional_style_notes: Optional additional style guidance

        Returns:
            GeneratedImage with the style frame
        """
        # Build camera and composition based on aspect ratio
        if aspect_ratio == "9:16":
            camera_desc = "vertical orientation, portrait framing"
            composition = "vertical composition, optimized for mobile viewing"
        elif aspect_ratio == "1:1":
            camera_desc = "square format, centered composition"
            composition = "symmetrical square composition, balanced framing"
        else:  # 16:9 or default
            camera_desc = "widescreen format, cinematic framing"
            composition = "cinematic widescreen composition, rule of thirds"

        # Build additional style section
        style_additions = ""
        if additional_style_notes:
            style_additions = f"\nADDITIONAL STYLE: {additional_style_notes}"

        prompt = f"""Cinematic style frame establishing visual look for video production.

STYLE: {visual_aesthetic}{style_additions}

ASPECT RATIO: {aspect_ratio}
RESOLUTION: 4K cinematic quality

CAMERA: {camera_desc}
COMPOSITION: {composition}, professional film framing
LIGHTING: Three-point professional lighting setup with natural rim light, cinematic mood
COLOR: Professional color grading, film-appropriate color palette, consistent tone

TECHNICAL REQUIREMENTS:
- 4K cinematic film quality
- Professional lighting setup with appropriate shadows
- Film grain appropriate to aesthetic
- Color graded to match visual style
- Single frame only, no sequences
- No text, watermarks, UI elements, or overlays

Create a single, compelling cinematic image that establishes the visual style.
This should look like a professional film still with perfect composition and lighting."""

        return await self.generate_image(
            prompt=prompt,
            context="style_frame",
        )

    async def generate_character_reference(
        self,
        name: str,
        role: str,
        description: str,
        visual_aesthetic: str,
        style_reference_url: Optional[str] = None,
        additional_notes: Optional[str] = None,
    ) -> GeneratedImage:
        """
        Generate a character reference image optimized for consistency.

        Creates a detailed character portrait following Veo 3.1 best practices
        for character consistency across multiple shots.

        Args:
            name: Character name
            role: Character role (e.g., "protagonist", "antagonist", "supporting")
            description: Physical description of the character (detailed for consistency)
            visual_aesthetic: Overall visual style
            style_reference_url: Optional style frame URL for visual consistency
            additional_notes: Optional additional character notes

        Returns:
            GeneratedImage with the character reference
        """
        # Build additional notes section
        notes_section = ""
        if additional_notes:
            notes_section = f"\nADDITIONAL DETAILS: {additional_notes}"

        prompt = f"""Character reference portrait for video production.

SUBJECT: {name}, {role}
DESCRIPTION: {description}{notes_section}

POSE: Front-facing portrait, neutral expression, looking directly at camera
FRAMING: Waist-up or full body, professional portrait composition

STYLE: {visual_aesthetic}
LIGHTING: Professional three-point studio lighting, even illumination on face, soft shadows
CAMERA: Medium shot, eye-level, sharp focus on face
COMPOSITION: Centered subject, clean neutral background, soft bokeh at edges

CONSISTENCY REQUIREMENTS:
- Capture all distinguishing facial features clearly and sharply
- Show costume and accessory details in full detail
- Ensure sharp focus on face and any identifying marks
- Maintain exact appearance for cross-shot consistency
- This image will be used as reference for all shots featuring this character

TECHNICAL:
- Sharp focus throughout, especially on facial features
- Even, professional lighting without harsh shadows
- Neutral or simple background that doesn't distract
- Character looking at camera (front view for reference)
- High detail suitable for reference use
- No text, labels, or watermarks"""

        # Fetch style reference image if provided
        reference_base64 = None
        if style_reference_url:
            try:
                reference_base64 = await self._fetch_image_as_base64(style_reference_url)
                logger.info("Using style frame as reference for character generation: %s", name)
            except Exception as e:
                logger.warning(
                    "Failed to fetch style reference for character %s: %s. Proceeding without.",
                    name,
                    e,
                )

        return await self.generate_image(
            prompt=prompt,
            reference_image_base64=reference_base64,
            context="character",
        )

    async def generate_location_background(
        self,
        name: str,
        category: str,
        description: str,
        ambient_mood: str,
        style_reference_url: Optional[str] = None,
        time_of_day: Optional[str] = None,
        weather: Optional[str] = None,
    ) -> GeneratedImage:
        """
        Generate a location/background image optimized for video production.

        Creates a cinematic establishing shot following Veo 3.1 best practices,
        suitable for use as a background plate in video shots.

        Args:
            name: Location name
            category: Location category (e.g., "interior", "exterior", "hybrid")
            description: Description of the location
            ambient_mood: Mood/atmosphere of the location
            style_reference_url: Optional style frame URL for visual consistency
            time_of_day: Optional time of day for lighting (e.g., "golden_hour", "night")
            weather: Optional weather condition (e.g., "sunny", "overcast", "rainy")

        Returns:
            GeneratedImage with the location
        """
        # Build lighting description
        lighting_desc = PromptTemplates.get_lighting_description(
            style=None,
            time_of_day=time_of_day,
            additional_notes=f"matching {ambient_mood} atmosphere" if ambient_mood else None,
        )

        # Build weather/time context
        environment_context = []
        if time_of_day:
            environment_context.append(time_of_day.replace("_", " "))
        if weather:
            environment_context.append(weather)
        environment_str = (
            ", ".join(environment_context) if environment_context else "neutral conditions"
        )

        prompt = f"""Location establishing shot for video production.

CONTEXT/SCENE: {name}
CATEGORY: {category} ({"indoor" if category == "interior" else "outdoor" if category == "exterior" else "mixed indoor/outdoor"})
DESCRIPTION: {description}
ENVIRONMENT: {environment_str}
ATMOSPHERE: {ambient_mood}

CAMERA: Wide establishing shot, environmental context, cinematic framing
COMPOSITION: Rule of thirds, depth layers, professional film composition
LIGHTING: {lighting_desc}

TECHNICAL REQUIREMENTS:
- Cinematic wide shot composition
- Atmospheric lighting with depth and mood
- High detail throughout
- Suitable for use as background plate
- No people, animals, or moving objects
- Professional film quality

Create a cinematic wide shot of this location.
The image should be a professional-quality background plate ready for video production."""

        # Fetch style reference image if provided
        reference_base64 = None
        if style_reference_url:
            try:
                reference_base64 = await self._fetch_image_as_base64(style_reference_url)
                logger.info("Using style frame as reference for location generation: %s", name)
            except Exception as e:
                logger.warning(
                    "Failed to fetch style reference for location %s: %s. Proceeding without.",
                    name,
                    e,
                )

        return await self.generate_image(
            prompt=prompt,
            reference_image_base64=reference_base64,
            context="location",
        )

    async def generate_prop_reference(
        self,
        name: str,
        description: str,
        visual_aesthetic: str,
        style_reference_url: Optional[str] = None,
        additional_details: Optional[str] = None,
    ) -> GeneratedImage:
        """
        Generate a prop reference image optimized for video production.

        Creates a detailed prop image following Veo 3.1 best practices,
        suitable for use as reference in shots featuring this prop.

        Args:
            name: Prop name
            description: Description of the prop
            visual_aesthetic: Overall visual style
            style_reference_url: Optional style frame URL for visual consistency
            additional_details: Optional additional prop details

        Returns:
            GeneratedImage with the prop
        """
        # Build additional details section
        details_section = ""
        if additional_details:
            details_section = f"\nADDITIONAL DETAILS: {additional_details}"

        prompt = f"""Prop reference image for video production.

SUBJECT: {name}
DESCRIPTION: {description}{details_section}

STYLE: {visual_aesthetic}
LIGHTING: Clean, professional product photography lighting, even illumination
CAMERA: Hero shot angle, sharp focus throughout
COMPOSITION: Centered prop, clean neutral background, professional product shot

TECHNICAL REQUIREMENTS:
- Sharp focus on the prop details
- Clean, even professional lighting
- Neutral or simple background that doesn't distract
- Single hero shot or multiple angles if applicable
- High detail for reference use
- No text, labels, or watermarks
- Prop clearly visible and properly framed

Create a clear, professional-quality shot of this prop suitable for use as reference
in video production. The prop should be the clear focus with no distracting elements."""

        # Fetch style reference image if provided
        reference_base64 = None
        if style_reference_url:
            try:
                reference_base64 = await self._fetch_image_as_base64(style_reference_url)
                logger.info("Using style frame as reference for prop generation: %s", name)
            except Exception as e:
                logger.warning(
                    "Failed to fetch style reference for prop %s: %s. Proceeding without.", name, e
                )

        return await self.generate_image(
            prompt=prompt,
            reference_image_base64=reference_base64,
            context="prop",
        )

    async def generate_shot_frame(
        self,
        shot_description: str,
        style_guide: dict[str, Any],
        character_refs: Optional[list[dict]] = None,
        location_ref: Optional[str] = None,
        style_frame_url: Optional[str] = None,
    ) -> GeneratedImage:
        """
        Generate a specific shot frame with visual consistency.

        Args:
            shot_description: Description of the shot
            style_guide: Style guide from master script
            character_refs: Optional list of character reference dicts with 'url' and 'name'
            location_ref: Optional location reference image URL
            style_frame_url: Optional style frame URL for visual consistency

        Returns:
            GeneratedImage with the shot frame
        """
        # Fetch reference image for visual consistency
        # Priority: character refs (for character consistency) > style_frame > location
        # Character consistency is prioritized for shots with characters
        reference_base64 = None
        reference_source = None

        try:
            # Prefer character reference for character-heavy shots (character consistency is critical)
            if character_refs and len(character_refs) > 0:
                first_char_url = character_refs[0].get("url")
                if first_char_url:
                    reference_base64 = await self._fetch_image_as_base64(first_char_url)
                    reference_source = f"character '{character_refs[0].get('name', 'unknown')}'"
                    logger.info(
                        "Using character reference for shot generation (character consistency priority): %s",
                        reference_source,
                    )
            elif style_frame_url:
                # Use style frame for shots without characters (style consistency)
                reference_base64 = await self._fetch_image_as_base64(style_frame_url)
                reference_source = "style frame"
                logger.info("Using style frame as reference for shot generation")
            elif location_ref:
                # location_ref might be a URL string or a dict with url key
                loc_url = (
                    location_ref.get("url") if isinstance(location_ref, dict) else location_ref
                )
                if loc_url and loc_url.startswith("http"):
                    reference_base64 = await self._fetch_image_as_base64(loc_url)
                    reference_source = "location"
                    logger.info("Using location reference for shot generation")
        except Exception as e:
            logger.warning(
                "Failed to fetch reference image: %s. Proceeding without visual reference.", e
            )

        # Build character reference context for prompt
        character_context = ""
        if character_refs:
            character_names = [c.get("name", "Unknown") for c in character_refs]
            character_context = f"\nCharacters in shot: {', '.join(character_names)}"

        # Build location context for prompt
        location_context = ""
        if location_ref:
            loc_name = location_ref.get("name") if isinstance(location_ref, dict) else None
            if loc_name:
                location_context = f"\nLocation: {loc_name}"

        # When a character reference image is provided, reduce global style text
        # to avoid confusing the model with conflicting instructions -- the
        # character ref already encodes the visual style.
        style_context = ""
        if reference_base64 and reference_source and "character" in reference_source:
            # Minimal style hint -- just lighting and color palette to keep
            # the look consistent without overriding character appearance.
            style_context = (
                f"\nLighting Style: {style_guide.get('lighting_style', 'professional film lighting')}"
            )
        elif style_frame_url and character_refs:
            style_context = f"\nStyle Reference: {style_guide.get('visual_aesthetic', 'cinematic')}"

        # Build the full visual style block only when NOT using a character ref
        visual_style_block = ""
        if not (reference_base64 and reference_source and "character" in reference_source):
            visual_style_block = f"""
Visual Style: {style_guide.get("visual_aesthetic", "cinematic")}
Color Palette: {style_guide.get("color_palette", "natural")}
Lighting Style: {style_guide.get("lighting_style", "professional film lighting")}"""

        prompt = f"""Cinematic shot frame for video production.

Shot Description: {shot_description}{character_context}{location_context}{style_context}{visual_style_block}

Create a single cinematic frame matching this shot description.
Professional film quality, appropriate depth of field.
Maintain visual consistency with the reference image provided.
Match the character appearance and style exactly.

Technical requirements:
- Cinematic composition
- Professional lighting
- Film grain
- No text or watermarks
- Single frame (not a sequence)"""

        logger.info(
            "Generating shot frame with reference_source=%s, has_reference=%s",
            reference_source,
            reference_base64 is not None,
        )

        return await self.generate_image(
            prompt=prompt,
            reference_image_base64=reference_base64,
        )

    async def upload_to_storage(
        self,
        generated: GeneratedImage,
        project_id: str,
        asset_type: str,
    ) -> GeneratedImage:
        """
        Upload generated image to Supabase Storage.

        Args:
            generated: The GeneratedImage result
            project_id: Project ID for path organization
            asset_type: Type of asset ("style_frames", "character_references", "locations",
                "props", "start_frames")

        Returns:
            GeneratedImage with updated image_url and storage_path
        """
        supabase = get_supabase_client()

        # Decode base64
        image_data = base64.b64decode(generated.image_base64)

        # Detect actual image format from the binary header (magic bytes)
        detected_ext = self._detect_image_extension(image_data)
        content_type = f"image/{detected_ext}" if detected_ext != "jpg" else "image/jpeg"

        # Generate storage path with correct extension
        filename = f"{project_id}/{asset_type}/{uuid.uuid4().hex}.{detected_ext}"

        logger.info(
            "Uploading image to storage - path=%s, size=%d bytes, format=%s",
            filename,
            len(image_data),
            detected_ext,
        )

        storage_bucket = supabase.admin_storage(settings.SUPABASE_STORAGE_BUCKET)

        # Upload
        storage_bucket.upload(
            path=filename,
            file=image_data,
            file_options={"content-type": content_type},
        )

        signed_payload = storage_bucket.create_signed_url(
            filename,
            60 * 60 * 24 * 365,  # 1 year
        )
        signed_url = None
        if isinstance(signed_payload, dict):
            signed_url = signed_payload.get("signedURL") or signed_payload.get("signed_url")

        generated.image_url = (
            str(signed_url)
            if isinstance(signed_url, str) and signed_url
            else storage_bucket.get_public_url(filename)
        )
        generated.storage_path = filename

        logger.info("Image uploaded successfully - url=%s", generated.image_url)

        return generated

    @staticmethod
    def _detect_image_extension(data: bytes) -> str:
        """Detect image format from magic bytes at the start of binary data."""
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "png"
        if data[:2] == b"\xff\xd8":
            return "jpg"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "webp"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return "gif"
        # Default to png if detection fails
        return "png"

    async def close(self):
        """Close the AI service connection."""
        if self._ai_service:
            await self._ai_service.close()
            self._ai_service = None
