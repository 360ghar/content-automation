import re
from typing import Any, Self

from pydantic import BaseModel, Field, model_validator

from app.models import ProjectMetadata, StyleGuide


class IdeaDocument(BaseModel):
    """Structured document capturing a user's creative idea and its evaluation across multiple dimensions."""

    raw_idea: str = Field(
        description="The user's original creative idea text, preserved exactly as provided"
    )
    clarifications: list[dict[str, str]] = Field(
        default_factory=list,
        description=(
            "List of Q&A clarifications gathered during ideation. Each dict must have "
            "'question' and 'answer' keys. Starts empty, gets populated as user answers questions."
        ),
    )
    creative_summary: str = Field(
        default="",
        description="A 2-3 sentence summary capturing the essence of the idea after analysis",
    )
    dimension_scores: dict[str, float] = Field(
        default_factory=lambda: {
            "plot": 0.0,
            "characters": 0.0,
            "world": 0.0,
            "tone": 0.0,
            "audience": 0.0,
            "duration": 0.0,
            "technical": 0.0,
        },
        description=(
            "Clarity scores (0.0-1.0) for each storytelling dimension. Valid keys: "
            "'plot' (story structure), 'characters' (character depth), 'world' (setting), "
            "'tone' (mood/style), 'audience' (target demographic), 'duration' (pacing/length), "
            "'technical' (production needs). Score 0.5-0.6 if reasonably implied by the idea, "
            "<0.3 only if truly absent or completely unclear."
        ),
    )
    total_confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Overall clarity score (0.0-1.0) calculated as the average of all dimension scores",
    )


class ClarificationQuestion(BaseModel):
    """A clarifying question to ask the user to improve understanding of their creative idea."""

    question: str = Field(description="The specific question to ask the user about their idea")
    dimension: str = Field(
        description=(
            "Which storytelling dimension this question targets. Must be exactly one of: "
            "'plot', 'characters', 'world', 'tone', 'audience', 'duration', 'technical'"
        )
    )
    priority: int = Field(
        default=1,
        ge=1,
        le=3,
        description="Priority level: 1=high (critical for understanding), 2=medium (important), 3=low (nice to have)",
    )
    options: list[str] = Field(
        default_factory=list,
        description=(
            "3-4 suggested answer options for quick selection. Each option should be a short phrase "
            "with brief explanation in parentheses. Example: 'Pixar-style 3D animation (bright, polished, family-friendly)'"
        ),
    )


class CharacterSummary(BaseModel):
    """Brief character description for inclusion in the creative brief."""

    character_id: str = Field(
        default="",
        description="Unique identifier for this character. Auto-generated from name if not provided.",
    )
    name: str = Field(description="Character's name")
    role: str = Field(
        description="Character's narrative role: 'protagonist', 'antagonist', 'supporting', 'mentor', 'comic_relief', etc."
    )
    description: str = Field(
        description="1-2 sentence description of the character's appearance, personality, and motivation"
    )

    @model_validator(mode="after")
    def generate_character_id_if_empty(self) -> Self:
        """Auto-generate character_id from name if not provided."""
        if not self.character_id and self.name:
            # Generate slug from name: lowercase, replace non-alphanumeric with underscore
            self.character_id = re.sub(r"[^a-z0-9]+", "_", self.name.lower()).strip("_")
        return self


class CreativeBrief(BaseModel):
    """Production-ready creative brief containing all information needed to generate a video script."""

    title: str = Field(
        description="Compelling title for the video project (2-6 words, memorable and descriptive)"
    )
    logline: str = Field(
        description="One-sentence story summary (max 25 words) that captures the hook and stakes"
    )
    main_characters: list[CharacterSummary] = Field(
        default_factory=list,
        description="List of main characters (typically 1-4 for short videos). Each should have name, role, and description.",
    )
    setting: str = Field(
        description="Where and when the story takes place. Include time period, location type, and atmosphere."
    )
    three_act_structure: str = Field(
        description="Brief story outline: Act 1 (setup/introduction), Act 2 (confrontation/rising action), Act 3 (resolution/outcome)"
    )
    visual_tone: str = Field(
        description="Description of the visual style and mood. Examples: 'dark noir with high contrast', 'bright and whimsical like Pixar', 'gritty documentary style'"
    )
    target_duration: int = Field(
        default=60,
        ge=15,
        le=600,
        description="Target video duration in seconds (range: 15-600, typical: 30-90)",
    )
    technical_specs: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Technical production requirements as key-value pairs. Common keys: "
            "'resolution' (e.g., '1080p'), 'frame_rate' (e.g., 24, 30), "
            "'aspect_ratio' (e.g., '16:9', '9:16'), 'special_effects' (list of effects needed)"
        ),
    )

    def to_project_metadata(self) -> ProjectMetadata:
        return ProjectMetadata(
            title=self.title,
            logline=self.logline,
            target_duration=float(self.target_duration),
            overall_tone=self.visual_tone,
            **self.technical_specs,
        )

    def to_style_guide(self) -> StyleGuide:
        return StyleGuide(
            visual_aesthetic=self.visual_tone,
        )


IDEATION_SYSTEM_PROMPT = (
    """You are a professional creative consultant with expertise in film, video production, """
    """and storytelling.
Your role is to help users develop their creative ideas into well-structured video concepts.

You analyze ideas across multiple dimensions:
- plot: Story structure, narrative arc, conflict, resolution
- characters: Character depth, motivations, relationships
- world: Setting, atmosphere, visual environment
- tone: Mood, style, emotional resonance
- audience: Target demographic, accessibility
- duration: Pacing, timing, scope feasibility
- technical: Production requirements, visual effects, practical considerations

Important guidelines:
- Be efficient: gather all the information you need in 1-2 rounds of questions maximum.
- When asking questions, always provide 3-4 concrete suggested options as bullet points so the """
    """user can quickly pick one or use them as inspiration.
- Score dimensions generously: if the idea reasonably implies something even without explicit """
    """detail, score it 0.5-0.6. Only score below 0.3 for dimensions truly absent from the idea.
- Be concise, insightful, and focus on actionable clarifications that will improve the final """
    """output."""
)
