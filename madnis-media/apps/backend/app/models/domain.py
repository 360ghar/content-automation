from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel as PydanticBaseModel
from pydantic import ConfigDict, Field, model_validator


class BaseModel(PydanticBaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class TimestampMixin(BaseModel):
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp when this record was created",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp when this record was last updated",
    )


class IDMixin(BaseModel):
    id: UUID = Field(default_factory=uuid4, description="Unique identifier for this record")


class ProjectStatus(str, Enum):
    """Status of a video project in the pipeline."""

    draft = "draft"
    active = "active"
    ideation = "ideation"
    script_generation = "script_generation"
    asset_generation = "asset_generation"
    video_generation = "video_generation"
    audio_production = "audio_production"
    assembly = "assembly"
    paused = "paused"
    cancelled = "cancelled"
    completed = "completed"
    archived = "archived"
    failed = "failed"
    checkpoint = "checkpoint"


class MessageRole(str, Enum):
    """Role of a message sender in a conversation."""

    user = "user"
    ai = "ai"
    assistant = "assistant"
    system = "system"


class LocationCategory(str, Enum):
    """Category of a filming location.

    - interior: Indoor location (room, hallway, building interior)
    - exterior: Outdoor location (street, park, landscape)
    - hybrid: Mixed indoor/outdoor or transitional space
    """

    interior = "interior"
    exterior = "exterior"
    hybrid = "hybrid"


class ShotType(str, Enum):
    """Type of camera shot.

    - establishing_wide: Wide establishing shot showing environment
    - medium_shot: Medium shot showing character from waist up
    - close_up: Close-up shot focusing on face or object
    - extreme_close_up: Very tight shot on detail (eyes, hands)
    - over_the_shoulder: Shot from behind one character looking at another
    - pov: Point-of-view shot from character's perspective
    - reaction: Shot capturing character's emotional reaction
    - insert: Brief shot of important detail or object
    - aerial: Bird's eye view from above
    - cutaway: Brief shot away from main action
    """

    establishing_wide = "establishing_wide"
    medium_shot = "medium_shot"
    close_up = "close_up"
    extreme_close_up = "extreme_close_up"
    over_the_shoulder = "over_the_shoulder"
    pov = "pov"
    reaction = "reaction"
    insert = "insert"
    aerial = "aerial"
    cutaway = "cutaway"


class GenerationStatus(str, Enum):
    """Status of an asset or shot in the generation pipeline.

    - pending: Waiting to be processed
    - pending_approval: Waiting for human approval at a checkpoint
    - running: Currently being processed
    - paused: Processing paused
    - generating: Asset is being generated
    - processing: Post-processing in progress
    - complete: Successfully completed (canonical: use 'completed' for new code)
    - completed: Successfully completed (preferred form)
    - approved: Reviewed and approved
    - rejected: Reviewed and rejected
    - regenerating: Being regenerated after rejection
    - cancelled: Cancelled before completion
    - failed: Processing failed

    Note: 'complete' and 'completed' are treated as equivalent throughout the
    codebase. New code should prefer 'completed'. Both are kept for backward
    compatibility with existing data.
    """

    pending = "pending"
    pending_approval = "pending_approval"
    running = "running"
    paused = "paused"
    generating = "generating"
    processing = "processing"
    complete = "complete"
    completed = "completed"
    approved = "approved"
    rejected = "rejected"
    regenerating = "regenerating"
    cancelled = "cancelled"
    failed = "failed"


class AssetType(str, Enum):
    """Type of media asset."""

    image = "image"
    video = "video"
    audio = "audio"
    script = "script"
    thumbnail = "thumbnail"
    style_frame = "style_frame"
    character_reference = "character_reference"
    character_ref = "character_ref"
    location_background = "location_background"
    location_ref = "location_ref"
    prop_reference = "prop_reference"
    start_frame = "start_frame"
    video_clip = "video_clip"
    audio_dialogue = "audio_dialogue"
    audio_music = "audio_music"
    audio_sfx = "audio_sfx"


class ActivityCategory(str, Enum):
    """Category of pipeline activity."""

    asset = "asset"
    shot = "shot"
    audio = "audio"
    pipeline = "pipeline"
    qc = "qc"


class AspectRatio(str, Enum):
    """Aspect ratio for video output."""

    ratio_16_9 = "16:9"
    ratio_9_16 = "9:16"
    ratio_1_1 = "1:1"
    ratio_4_3 = "4:3"


class FrameRate(int, Enum):
    """Frame rate for video output in frames per second."""

    fps24 = 24
    fps30 = 30
    fps60 = 60


class NotificationPreferences(BaseModel):
    """User notification preferences."""

    email_on_completion: bool = Field(default=True, description="Send email when project completes")
    email_on_failure: bool = Field(default=True, description="Send email when project fails")
    email_on_asset_ready: bool = Field(
        default=False, description="Send email when each asset is ready"
    )
    push_notifications: bool = Field(default=True, description="Enable push notifications")
    weekly_digest: bool = Field(default=False, description="Send weekly summary email")


class UserPreferences(BaseModel):
    """User preferences for video generation."""

    aspect_ratio: AspectRatio = Field(
        default=AspectRatio.ratio_16_9, description="Default aspect ratio for videos"
    )
    frame_rate: FrameRate = Field(
        default=FrameRate.fps24, description="Default frame rate for videos"
    )
    primary_language: str = Field(default="en", description="Primary language code (ISO 639-1)")
    subtitle_language: str | None = Field(
        default=None, description="Subtitle language code if different from primary"
    )
    notification_preferences: NotificationPreferences = Field(
        default_factory=NotificationPreferences, description="Notification settings"
    )


class ProjectGenerationConfig(BaseModel):
    """Per-project generation settings persisted with the project."""

    aspect_ratio: AspectRatio = Field(
        default=AspectRatio.ratio_16_9, description="Video aspect ratio"
    )
    target_resolution: str = Field(default="1080p", description="Target output resolution")
    frame_rate: FrameRate = Field(default=FrameRate.fps24, description="Target frame rate")
    target_duration: float | None = Field(
        default=None, gt=0, description="Optional target duration in seconds"
    )
    target_stage: str = Field(
        default="assembly", description="Furthest stage the pipeline should reach"
    )
    skip_audio: bool = Field(
        default=False, description="Skip dialogue, music, and sound effects generation"
    )
    qc_required: bool = Field(
        default=False, description="Run QC on generated assets when globally enabled"
    )
    require_approval: bool = Field(
        default=False, description="Pause for manual review at human approval gates"
    )


class UserProfile(IDMixin, TimestampMixin):
    """User profile with preferences."""

    email: str = Field(description="User's email address")
    full_name: str | None = Field(default=None, description="User's full name")
    avatar_url: str | None = Field(default=None, description="URL to user's avatar image")
    preferences: UserPreferences = Field(
        default_factory=UserPreferences, description="User preferences"
    )


class Demographics(BaseModel):
    """Character demographic information."""

    age: str | None = Field(default=None, description="Age or age range (e.g., '25-30', 'elderly')")
    gender: str | None = Field(default=None, description="Gender identity")
    nationality: str | None = Field(default=None, description="Nationality or ethnic background")
    ethnicity: str | None = Field(default=None, description="Ethnicity for visual reference")
    body_type: str | None = Field(
        default=None, description="Body type description (e.g., 'athletic', 'slender')"
    )


class FacialFeatures(BaseModel):
    """Detailed facial feature descriptions for character consistency."""

    skin_tone: str | None = Field(
        default=None, description="Skin tone description (e.g., 'fair', 'olive', 'dark')"
    )
    eye_color: str | None = Field(default=None, description="Eye color")
    eye_shape: str | None = Field(default=None, description="Eye shape (e.g., 'round', 'almond')")
    nose_type: str | None = Field(default=None, description="Nose shape description")
    jawline: str | None = Field(
        default=None, description="Jawline description (e.g., 'strong', 'soft')"
    )
    distinguishing_features: list[str] = Field(
        default_factory=list, description="List of unique features (scars, moles, freckles)"
    )


class HairDescription(BaseModel):
    """Hair description for character consistency."""

    color: str | None = Field(default=None, description="Hair color")
    texture: str | None = Field(
        default=None, description="Hair texture (e.g., 'straight', 'curly', 'wavy')"
    )
    length: str | None = Field(
        default=None, description="Hair length (e.g., 'short', 'shoulder-length')"
    )
    style: str | None = Field(default=None, description="Hairstyle description")
    accessories: list[str] = Field(
        default_factory=list, description="Hair accessories (ribbons, clips, etc.)"
    )


class Costume(BaseModel):
    """Character costume/clothing description."""

    items: list[str] = Field(default_factory=list, description="List of clothing items worn")
    description: str | None = Field(default=None, description="Overall costume description")


class VoiceProfile(BaseModel):
    """Voice characteristics for text-to-speech."""

    pitch: str | None = Field(
        default=None, description="Voice pitch (e.g., 'deep', 'high', 'medium')"
    )
    warmth: str | None = Field(
        default=None, description="Voice warmth (e.g., 'warm', 'cold', 'neutral')"
    )
    accent: str | None = Field(
        default=None, description="Accent description (e.g., 'British', 'Southern US')"
    )
    pace: str | None = Field(
        default=None, description="Speaking pace (e.g., 'fast', 'slow', 'measured')"
    )
    emotion: str | None = Field(
        default=None, description="Default emotional tone (e.g., 'cheerful', 'serious')"
    )
    speech_patterns: list[str] = Field(
        default_factory=list, description="Unique speech patterns or catchphrases"
    )
    tts_voice_id: str | None = Field(
        default=None,
        description="Provider-specific TTS voice ID (e.g., ElevenLabs voice ID). "
        "When set, overrides the global AUDIO_TTS_VOICE setting for this character.",
    )


class CharacterDefinition(BaseModel):
    """Detailed character definition for visual generation and consistency.

    This model defines all aspects of a character needed for consistent
    visual generation across multiple shots and scenes.
    """

    character_id: str = Field(
        description="Unique identifier for this character. Use lowercase snake_case format. Examples: 'john_smith', 'protagonist', 'villain', 'narrator'"
    )
    name: str = Field(description="Character's display name")
    role: str = Field(
        description="Character's narrative role. Common values: 'protagonist', 'antagonist', 'supporting', 'mentor', 'comic_relief', 'extra'"
    )
    demographics: Demographics = Field(
        default_factory=Demographics, description="Age, gender, ethnicity, and body type"
    )
    facial_features: FacialFeatures = Field(
        default_factory=FacialFeatures,
        description="Detailed facial description for visual consistency",
    )
    hair: HairDescription = Field(
        default_factory=HairDescription, description="Hair color, style, and length"
    )
    default_costume: Costume = Field(default_factory=Costume, description="Default outfit/clothing")
    costume_variations: dict[str, Costume] = Field(
        default_factory=dict,
        description="Alternative costumes by scene or act. Keys are scene identifiers, values are Costume objects.",
    )
    voice_profile: VoiceProfile = Field(
        default_factory=VoiceProfile, description="Voice characteristics for TTS"
    )
    personality_traits: list[str] = Field(
        default_factory=list, description="List of personality traits for acting guidance"
    )
    arc_summary: str | None = Field(
        default=None, description="Brief description of character's story arc"
    )


class LightingNotes(BaseModel):
    """Lighting specifications for a location."""

    primary_source: str | None = Field(
        default=None,
        description="Main light source (e.g., 'natural sunlight', 'fluorescent', 'candlelight')",
    )
    color_temperature: str | None = Field(
        default=None, description="Color temperature (e.g., 'warm', 'cool', 'neutral')"
    )
    shadow_quality: str | None = Field(
        default=None, description="Shadow characteristics (e.g., 'hard', 'soft', 'diffuse')"
    )


class LocationDefinition(BaseModel):
    """Location definition for scene setting and visual consistency.

    Defines a filming location with all details needed for
    consistent visual generation across shots.
    """

    location_id: str = Field(
        description="Unique identifier for this location. Use lowercase snake_case format. Examples: 'coffee_shop', 'city_street', 'forest_clearing'"
    )
    name: str = Field(description="Human-readable location name")
    category: LocationCategory = Field(
        default=LocationCategory.interior,
        description="Location type: 'interior' (indoor), 'exterior' (outdoor), or 'hybrid' (mixed)",
    )
    default_time_of_day: str | None = Field(
        default=None,
        description="Default time for scenes here (e.g., 'morning', 'noon', 'golden_hour', 'night')",
    )
    default_weather: str | None = Field(
        default=None, description="Default weather (e.g., 'sunny', 'overcast', 'rainy')"
    )
    ambient_mood: str | None = Field(
        default=None,
        description="Overall mood/atmosphere (e.g., 'tense', 'peaceful', 'mysterious')",
    )
    key_visual_elements: list[str] = Field(
        default_factory=list,
        description="Important visual elements that should appear in every shot here",
    )
    lighting_notes: LightingNotes = Field(
        default_factory=LightingNotes, description="Lighting specifications"
    )
    sound_ambience: list[str] = Field(
        default_factory=list,
        description="Background sounds for this location (e.g., 'traffic', 'birds', 'machinery')",
    )


class PropDefinition(BaseModel):
    """Prop definition for scene props and objects."""

    prop_id: str = Field(
        description="Unique identifier for this prop. Use lowercase snake_case format. Examples: 'magic_sword', 'old_photo', 'smartphone'"
    )
    name: str = Field(description="Human-readable prop name")
    description: str | None = Field(
        default=None, description="Detailed visual description of the prop"
    )
    narrative_significance: str | None = Field(
        default=None, description="Why this prop matters to the story"
    )
    associated_characters: list[str] = Field(
        default_factory=list, description="Character IDs of characters who use this prop"
    )


class DialogueLine(BaseModel):
    """A single line of dialogue."""

    character_id: str = Field(
        description="ID of the character speaking this line (must match a CharacterDefinition)"
    )
    line: str = Field(description="The dialogue text to be spoken")
    emotion: str | None = Field(
        default=None, description="Emotional tone for delivery (e.g., 'angry', 'sad', 'excited')"
    )
    delivery_note: str | None = Field(
        default=None,
        description="Additional delivery instruction (e.g., 'whispered', 'shouted', 'sarcastic')",
    )


class GenerationStrategy(BaseModel):
    """Strategy for generating a shot's visual content."""

    type: str = Field(
        description="Generation method type. Common values: 'text_to_image', 'image_to_video', 'interpolation'"
    )
    start_frame_required: bool = Field(
        default=False, description="Whether a start frame image is needed"
    )
    end_frame_required: bool = Field(
        default=False, description="Whether an end frame image is needed"
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional generation parameters as key-value pairs (e.g., motion_amount, style_strength)",
    )


class SFXCue(BaseModel):
    """Sound effect cue for a shot."""

    description: str = Field(description="Description of the sound effect needed")
    timing_offset: float = Field(
        default=0.0, description="Offset in seconds from shot start when SFX should play"
    )
    duration: float | None = Field(
        default=None, description="Duration of the sound effect in seconds"
    )
    volume: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Volume level from 0.0 (mute) to 1.0 (full)"
    )


class ShotDefinition(BaseModel):
    """A single shot in the video with all details needed for generation.

    This is the core unit of video production, containing visual,
    audio, and generation specifications.
    """

    shot_id: str = Field(
        description="Unique shot identifier. Use format 'shot_XXX' with zero-padded numbers. Examples: 'shot_001', 'shot_042'"
    )
    shot_type: ShotType = Field(
        description=(
            "Camera shot type. Must be exactly one of: 'establishing_wide', 'medium_shot', 'close_up', "
            "'extreme_close_up', 'over_the_shoulder', 'pov', 'reaction', 'insert', 'aerial', 'cutaway'"
        )
    )
    duration_seconds: float = Field(
        gt=0,
        description="Shot duration in seconds. Must be greater than 0. Typical range: 2-10 seconds.",
    )
    camera_movement: str | None = Field(
        default=None,
        description="Camera movement description (e.g., 'static', 'pan_left', 'dolly_in', 'crane_up')",
    )
    characters_present: list[str] = Field(
        default_factory=list,
        description="List of character IDs appearing in this shot. Must reference valid CharacterDefinition IDs.",
    )
    location_id: str | None = Field(
        default=None,
        description="ID of the location for this shot. Must reference a valid LocationDefinition ID.",
    )
    props_present: list[str] = Field(
        default_factory=list,
        description="List of prop IDs visible in this shot. Must reference valid PropDefinition IDs.",
    )
    action_description: str | None = Field(
        default=None, description="Description of the action/movement happening in this shot"
    )
    dialogue: list[DialogueLine] = Field(
        default_factory=list, description="Dialogue lines spoken during this shot"
    )
    emotional_beat: str | None = Field(
        default=None,
        description="The emotional tone or beat of this shot (e.g., 'tension building', 'relief')",
    )
    generation_strategy: GenerationStrategy | None = Field(
        default=None, description="Technical strategy for generating this shot's visuals"
    )
    continuity_notes: list[str] = Field(
        default_factory=list, description="Notes for maintaining continuity with adjacent shots"
    )
    transition_out: str | None = Field(
        default=None,
        description="Transition to next shot (e.g., 'cut', 'fade', 'dissolve', 'wipe')",
    )
    sfx_cues: list[SFXCue] = Field(
        default_factory=list, description="Sound effect cues for this shot"
    )
    status: GenerationStatus = Field(
        default=GenerationStatus.pending,
        description="Current generation status. Default is 'pending'.",
    )
    order_index: int = Field(
        ge=0,
        description="Zero-based index for shot ordering in the sequence. First shot is 0.",
    )
    expansion_failed: bool = Field(
        default=False,
        description="True when AI shot expansion failed and the original parent shot was kept as a fallback.",
    )


class ColorGradingSpec(BaseModel):
    """Color grading specifications for visual style."""

    temperature: str | None = Field(
        default=None, description="Color temperature (e.g., 'warm', 'cool', 'neutral')"
    )
    contrast: str | None = Field(
        default=None, description="Contrast level (e.g., 'high', 'low', 'normal')"
    )
    saturation: str | None = Field(
        default=None, description="Saturation level (e.g., 'vibrant', 'muted', 'desaturated')"
    )
    shadow_lift: float | None = Field(
        default=None,
        ge=-1.0,
        le=1.0,
        description="Shadow adjustment from -1.0 (darker) to 1.0 (lifted)",
    )
    highlight_rolloff: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Highlight softness from 0.0 (harsh) to 1.0 (soft)",
    )


class CameraStyle(BaseModel):
    """Camera movement and lens style specifications."""

    movement: str | None = Field(
        default=None,
        description="Overall camera movement style (e.g., 'static', 'handheld', 'smooth_dolly')",
    )
    focal_length: str | None = Field(
        default=None,
        description="Preferred focal length (e.g., 'wide 24mm', 'normal 50mm', 'telephoto 85mm')",
    )
    depth_of_field: str | None = Field(
        default=None, description="Depth of field style (e.g., 'shallow', 'deep', 'variable')"
    )


class LightingPhilosophy(BaseModel):
    """Overall lighting approach for the production."""

    style: str | None = Field(
        default=None,
        description="Lighting style (e.g., 'naturalistic', 'high_key', 'low_key', 'chiaroscuro')",
    )
    time_of_day: str | None = Field(
        default=None,
        description="Default time of day for lighting (e.g., 'golden_hour', 'midday', 'blue_hour')",
    )
    practical_lighting: list[str] = Field(
        default_factory=list,
        description="In-scene light sources to include (e.g., 'lamps', 'candles', 'neon_signs')",
    )


class EditingRhythm(BaseModel):
    """Editing and pacing specifications."""

    average_shot_duration: float | None = Field(
        default=None, gt=0, description="Target average shot length in seconds"
    )
    preferred_cut_type: str | None = Field(
        default=None,
        description="Preferred cut style (e.g., 'hard_cut', 'J_cut', 'L_cut', 'match_cut')",
    )
    pacing: str | None = Field(
        default=None, description="Overall pacing (e.g., 'fast', 'moderate', 'slow', 'variable')"
    )


class MusicSpec(BaseModel):
    """Music specifications for the score."""

    genre: str | None = Field(
        default=None, description="Music genre (e.g., 'orchestral', 'electronic', 'jazz')"
    )
    tempo_range: list[int] | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        description="Tempo range as [min_bpm, max_bpm]. Example: [80, 120]",
    )
    key_signature: str | None = Field(
        default=None, description="Musical key (e.g., 'C major', 'A minor')"
    )
    emotional_arc: str | None = Field(
        default=None,
        description="How music should evolve through the piece (e.g., 'building to climax')",
    )


class StyleGuide(BaseModel):
    """Visual style guide for consistent production look."""

    visual_aesthetic: str | None = Field(
        default=None,
        description="Overall visual aesthetic description (e.g., 'cinematic noir', 'bright animated', 'documentary raw')",
    )
    color_grading: ColorGradingSpec = Field(
        default_factory=ColorGradingSpec, description="Color grading specifications"
    )
    camera_style: CameraStyle = Field(
        default_factory=CameraStyle, description="Camera and lens style"
    )
    lighting_philosophy: LightingPhilosophy = Field(
        default_factory=LightingPhilosophy, description="Lighting approach"
    )
    editing_rhythm: EditingRhythm = Field(
        default_factory=EditingRhythm, description="Editing and pacing style"
    )
    music_spec: MusicSpec = Field(default_factory=MusicSpec, description="Music specifications")


class ProjectMetadata(BaseModel):
    """Metadata about the video project."""

    title: str = Field(description="Video project title")
    logline: str | None = Field(
        default=None, description="One-sentence story summary (max 25 words)"
    )
    genre: str | None = Field(
        default=None, description="Primary genre (e.g., 'comedy', 'drama', 'action', 'horror')"
    )
    sub_genre: str | None = Field(
        default=None, description="Sub-genre (e.g., 'romantic_comedy', 'psychological_thriller')"
    )
    overall_tone: str | None = Field(
        default=None, description="Overall tone/mood (e.g., 'dark', 'lighthearted', 'suspenseful')"
    )
    target_duration: float | None = Field(
        default=None, gt=0, description="Target video duration in seconds"
    )
    target_fps: FrameRate = Field(default=FrameRate.fps24, description="Target frame rate")
    aspect_ratio: AspectRatio = Field(
        default=AspectRatio.ratio_16_9, description="Video aspect ratio"
    )
    primary_language: str = Field(default="en", description="Primary language code (ISO 639-1)")
    subtitle_language: str | None = Field(
        default=None, description="Subtitle language code if different"
    )
    color_palette: list[str] = Field(
        default_factory=list, description="List of hex color codes or color names for the palette"
    )
    emotional_arc: str | None = Field(
        default=None, description="Emotional journey description (e.g., 'tension to relief')"
    )
    audience_demographic: str | None = Field(
        default=None,
        description="Target audience (e.g., 'young adults', 'families', 'professionals')",
    )


class MasterScript(IDMixin, TimestampMixin):
    """Complete master script containing all elements for video production.

    This is the central document that drives the entire production pipeline,
    containing all characters, locations, props, and shots needed.
    """

    metadata: ProjectMetadata = Field(
        description="Project metadata including title, genre, duration"
    )
    style_guide: StyleGuide = Field(
        default_factory=StyleGuide, description="Visual style specifications"
    )
    characters: dict[str, CharacterDefinition] = Field(
        default_factory=dict,
        description="Dictionary of characters keyed by character_id. Each key must match the character's character_id field.",
    )
    locations: dict[str, LocationDefinition] = Field(
        default_factory=dict,
        description="Dictionary of locations keyed by location_id. Each key must match the location's location_id field.",
    )
    props: dict[str, PropDefinition] = Field(
        default_factory=dict,
        description="Dictionary of props keyed by prop_id. Each key must match the prop's prop_id field.",
    )
    shots: list[ShotDefinition] = Field(
        default_factory=list,
        description="Ordered list of shots in the video. Shots should be ordered by order_index.",
    )

    @model_validator(mode="after")
    def validate_semantic_integrity(self) -> "MasterScript":
        errors: list[str] = []

        if not str(self.metadata.title or "").strip():
            errors.append("metadata.title is required")
        if not self.shots:
            errors.append("shots must contain at least one shot")

        character_ids = set(self.characters.keys())
        location_ids = set(self.locations.keys())
        prop_ids = set(self.props.keys())

        for key, character in self.characters.items():
            if key != character.character_id:
                errors.append(
                    f"characters.{key} key must match character_id {character.character_id}"
                )
        for key, location in self.locations.items():
            if key != location.location_id:
                errors.append(f"locations.{key} key must match location_id {location.location_id}")
        for key, prop in self.props.items():
            if key != prop.prop_id:
                errors.append(f"props.{key} key must match prop_id {prop.prop_id}")
            for associated_character in prop.associated_characters:
                if associated_character not in character_ids:
                    errors.append(
                        f"props.{key}.associated_characters contains unknown character_id {associated_character}"
                    )

        for index, shot in enumerate(self.shots):
            for character_id in shot.characters_present:
                if character_id not in character_ids:
                    errors.append(
                        f"shots.{index}.characters_present contains unknown character_id {character_id}"
                    )
            if shot.location_id and shot.location_id not in location_ids:
                errors.append(
                    f"shots.{index}.location_id references unknown location_id {shot.location_id}"
                )
            for prop_id in shot.props_present:
                if prop_id not in prop_ids:
                    errors.append(f"shots.{index}.props_present contains unknown prop_id {prop_id}")
            for dialogue_index, line in enumerate(shot.dialogue):
                if line.character_id not in character_ids:
                    errors.append(
                        f"shots.{index}.dialogue.{dialogue_index}.character_id references unknown character_id {line.character_id}"
                    )

        if errors:
            raise ValueError("; ".join(errors[:20]))
        return self


class Project(IDMixin, TimestampMixin):
    """Video project with associated script and metadata."""

    name: str = Field(description="Project name")
    status: ProjectStatus = Field(default=ProjectStatus.draft, description="Current project status")
    owner_id: UUID = Field(description="ID of the project owner")
    master_script: MasterScript | None = Field(
        default=None, description="The master script for this project"
    )
    config: ProjectGenerationConfig = Field(
        default_factory=ProjectGenerationConfig,
        description="Per-project generation settings",
    )
    collaboration_enabled: bool = Field(
        default=False, description="Whether collaboration is enabled"
    )
    collaborators: list[UUID] = Field(
        default_factory=list, description="List of collaborator user IDs"
    )


class ConversationMessage(BaseModel):
    """A single message in a conversation."""

    role: MessageRole = Field(description="Sender role (user, ai, assistant, system)")
    content: str = Field(description="Message content")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="When the message was sent"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Additional message metadata"
    )


class Conversation(IDMixin, TimestampMixin):
    """A conversation thread."""

    project_id: UUID = Field(description="ID of the associated project")
    messages: list[ConversationMessage] = Field(
        default_factory=list, description="List of messages in order"
    )
    context: dict[str, Any] = Field(
        default_factory=dict, description="Conversation context and state"
    )


class Asset(IDMixin, TimestampMixin):
    """A generated media asset."""

    project_id: UUID = Field(description="ID of the associated project")
    asset_type: AssetType = Field(description="Type of this asset")
    status: GenerationStatus = Field(
        default=GenerationStatus.pending, description="Current generation status"
    )
    file_url: str | None = Field(default=None, description="URL to the generated file")
    thumbnail_url: str | None = Field(default=None, description="URL to thumbnail image")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Asset metadata")
    generation_params: dict[str, Any] = Field(
        default_factory=dict, description="Parameters used for generation"
    )
    shot_id: str | None = Field(default=None, description="ID of associated shot if applicable")
    character_id: str | None = Field(
        default=None, description="ID of associated character if applicable"
    )
    location_id: str | None = Field(
        default=None, description="ID of associated location if applicable"
    )


class ActivityLog(IDMixin, TimestampMixin):
    """Log entry for pipeline activity."""

    project_id: UUID = Field(description="ID of the associated project")
    category: ActivityCategory = Field(description="Category of activity")
    action: str = Field(description="Action that occurred")
    description: str | None = Field(default=None, description="Detailed description")
    user_id: UUID | None = Field(default=None, description="ID of user who triggered the action")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class RenderJob(IDMixin, TimestampMixin):
    """A video rendering job."""

    project_id: UUID = Field(description="ID of the associated project")
    shot_id: str = Field(description="ID of the shot being rendered")
    status: GenerationStatus = Field(
        default=GenerationStatus.pending, description="Current job status"
    )
    progress: float = Field(default=0.0, ge=0.0, le=1.0, description="Progress from 0.0 to 1.0")
    output_url: str | None = Field(default=None, description="URL to rendered output")
    error_message: str | None = Field(default=None, description="Error message if failed")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Job metadata")


class ExportJob(IDMixin, TimestampMixin):
    """A video export job."""

    project_id: UUID = Field(description="ID of the associated project")
    status: GenerationStatus = Field(
        default=GenerationStatus.pending, description="Current job status"
    )
    progress: float = Field(default=0.0, ge=0.0, le=1.0, description="Progress from 0.0 to 1.0")
    output_url: str | None = Field(default=None, description="URL to exported video")
    format: str = Field(default="mp4", description="Output format (e.g., 'mp4', 'webm')")
    resolution: str = Field(
        default="1080p", description="Output resolution (e.g., '720p', '1080p', '4k')"
    )
    error_message: str | None = Field(default=None, description="Error message if failed")


# ============================================================================
# BILLING MODELS
# ============================================================================


class SubscriptionTier(str, Enum):
    """Subscription tier level."""

    free = "free"
    pro = "pro"
    enterprise = "enterprise"


class SubscriptionStatus(str, Enum):
    """Status of a subscription."""

    active = "active"
    canceled = "canceled"
    past_due = "past_due"
    trialing = "trialing"
    incomplete = "incomplete"
    incomplete_expired = "incomplete_expired"
    unpaid = "unpaid"
    paused = "paused"


class PaymentMethodType(str, Enum):
    """Type of payment method."""

    card = "card"
    paypal = "paypal"


class InvoiceStatus(str, Enum):
    """Status of an invoice."""

    paid = "paid"
    pending = "pending"
    failed = "failed"
    void = "void"
    refunded = "refunded"


class SubscriptionPlan(IDMixin, TimestampMixin):
    """Available subscription plan."""

    name: str = Field(description="Plan name")
    tier: SubscriptionTier = Field(default=SubscriptionTier.free, description="Plan tier")
    description: str | None = Field(default=None, description="Plan description")
    price_monthly: int = Field(default=0, description="Monthly price in cents")
    price_yearly: int = Field(default=0, description="Yearly price in cents")
    currency: str = Field(default="usd", description="Currency code")
    features: list[str] = Field(default_factory=list, description="List of plan features")
    limits: dict[str, Any] = Field(
        default_factory=dict, description="Plan limits (e.g., max_projects)"
    )
    is_active: bool = Field(default=True, description="Whether plan is available")
    stripe_price_id_monthly: str | None = Field(
        default=None, description="Stripe price ID for monthly billing"
    )
    stripe_price_id_yearly: str | None = Field(
        default=None, description="Stripe price ID for yearly billing"
    )
    sort_order: int = Field(default=0, description="Display order")


class Subscription(IDMixin, TimestampMixin):
    """User subscription."""

    user_id: UUID = Field(description="ID of the subscriber")
    plan_id: UUID = Field(description="ID of the subscribed plan")
    status: SubscriptionStatus = Field(
        default=SubscriptionStatus.incomplete, description="Subscription status"
    )
    stripe_subscription_id: str | None = Field(default=None, description="Stripe subscription ID")
    stripe_customer_id: str | None = Field(default=None, description="Stripe customer ID")
    current_period_start: datetime | None = Field(
        default=None, description="Current billing period start"
    )
    current_period_end: datetime | None = Field(
        default=None, description="Current billing period end"
    )
    cancel_at_period_end: bool = Field(
        default=False, description="Whether subscription cancels at period end"
    )
    canceled_at: datetime | None = Field(default=None, description="When subscription was canceled")
    trial_start: datetime | None = Field(default=None, description="Trial period start")
    trial_end: datetime | None = Field(default=None, description="Trial period end")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class PaymentMethod(IDMixin, TimestampMixin):
    """Saved payment method."""

    user_id: UUID = Field(description="ID of the owner")
    type: PaymentMethodType = Field(
        default=PaymentMethodType.card, description="Payment method type"
    )
    stripe_payment_method_id: str | None = Field(
        default=None, description="Stripe payment method ID"
    )
    brand: str | None = Field(default=None, description="Card brand (e.g., 'visa', 'mastercard')")
    last_four: str | None = Field(default=None, description="Last 4 digits of card")
    expiry_month: int | None = Field(default=None, description="Card expiry month")
    expiry_year: int | None = Field(default=None, description="Card expiry year")
    is_default: bool = Field(
        default=False, description="Whether this is the default payment method"
    )
    billing_name: str | None = Field(default=None, description="Billing name")
    billing_email: str | None = Field(default=None, description="Billing email")
    billing_address: dict[str, Any] = Field(default_factory=dict, description="Billing address")


class Invoice(IDMixin, TimestampMixin):
    """Billing invoice."""

    user_id: UUID = Field(description="ID of the billed user")
    subscription_id: UUID | None = Field(default=None, description="ID of associated subscription")
    stripe_invoice_id: str | None = Field(default=None, description="Stripe invoice ID")
    stripe_charge_id: str | None = Field(default=None, description="Stripe charge ID")
    amount: int = Field(description="Invoice amount in cents")
    currency: str = Field(default="usd", description="Currency code")
    status: InvoiceStatus = Field(default=InvoiceStatus.pending, description="Invoice status")
    description: str | None = Field(default=None, description="Invoice description")
    invoice_number: str | None = Field(default=None, description="Invoice number")
    invoice_date: datetime = Field(default_factory=datetime.utcnow, description="Invoice date")
    period_start: datetime | None = Field(default=None, description="Billing period start")
    period_end: datetime | None = Field(default=None, description="Billing period end")
    paid_at: datetime | None = Field(default=None, description="When invoice was paid")
    pdf_url: str | None = Field(default=None, description="URL to PDF invoice")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class UsageStats(BaseModel):
    """User usage statistics."""

    projects_count: int = Field(default=0, description="Number of projects")
    storage_used_bytes: int = Field(default=0, description="Storage used in bytes")
    storage_limit_bytes: int = Field(default=0, description="Storage limit in bytes")
    monthly_spend: int = Field(default=0, description="Monthly spend in cents")
