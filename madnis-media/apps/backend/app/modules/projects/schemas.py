from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.config import settings
from app.models import MasterScript, ProjectMetadata, ProjectStatus


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    metadata: ProjectMetadata | None = None
    aspect_ratio: str = Field(default="16:9", pattern=r"^(16:9|9:16|1:1|4:3)$")
    resolution: str = Field(default="1080p", pattern=r"^(720p|1080p|4k)$")
    frame_rate: int = Field(default=24, ge=24, le=60)
    target_duration: float | None = Field(default=None, gt=0, le=600)
    target_stage: str = Field(
        default="assembly",
        pattern=r"^(scripts|prompts|images|videos|audio|assembly)$",
    )
    skip_audio: bool = False
    qc_required: bool = Field(default_factory=lambda: settings.PROJECT_DEFAULT_QC_REQUIRED)
    require_approval: bool = Field(
        default_factory=lambda: settings.PROJECT_DEFAULT_REQUIRE_APPROVAL
    )


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: ProjectStatus | None = None
    metadata: ProjectMetadata | None = None
    aspect_ratio: str | None = Field(default=None, pattern=r"^(16:9|9:16|1:1|4:3)$")
    resolution: str | None = Field(default=None, pattern=r"^(720p|1080p|4k)$")
    frame_rate: int | None = Field(default=None, ge=24, le=60)
    target_duration: float | None = Field(default=None, gt=0, le=600)
    target_stage: str | None = Field(
        default=None,
        pattern=r"^(scripts|prompts|images|videos|audio|assembly)$",
    )
    skip_audio: bool | None = None
    qc_required: bool | None = None
    require_approval: bool | None = None


class ProjectConfigResponse(BaseModel):
    aspect_ratio: str
    target_resolution: str
    frame_rate: int
    target_duration: float | None = None
    target_stage: str
    skip_audio: bool
    qc_required: bool
    require_approval: bool


class ProjectConfigDefaultsResponse(BaseModel):
    config: ProjectConfigResponse


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    status: ProjectStatus
    owner_id: UUID
    config: ProjectConfigResponse
    created_at: datetime
    updated_at: datetime


class ProjectListItemResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    status: ProjectStatus
    owner_id: UUID
    created_at: datetime
    updated_at: datetime


class ProjectDetailResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    status: ProjectStatus
    owner_id: UUID
    master_script: MasterScript | None
    config: ProjectConfigResponse
    collaboration_enabled: bool = False
    collaborators: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProjectStatsResponse(BaseModel):
    total_shots: int
    completed_shots: int
    total_assets: int
    approved_assets: int
    duration_seconds: float
    progress_percentage: float


class ProjectListResponse(BaseModel):
    items: list[ProjectListItemResponse]
    total: int
    page: int
    page_size: int
    pages: int


class MessageResponse(BaseModel):
    message: str
