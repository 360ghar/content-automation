from app.modules.pipeline.services.project_details_service import (
    AssetDetails,
    DialogueLine,
    GenerationAttempt,
    LivePacket,
    PhaseDetails,
    ProjectArtifact,
    ProjectDetails,
    ProjectDetailsService,
    QCResult,
    ReferenceImage,
    ShotDetails,
)

_project_details_service: ProjectDetailsService | None = None


def get_project_details_service(
    project_repo=None,
    asset_repo=None,
    shot_repo=None,
) -> ProjectDetailsService:
    global _project_details_service

    if (
        _project_details_service is not None
        and project_repo is None
        and asset_repo is None
        and shot_repo is None
    ):
        return _project_details_service

    _project_details_service = ProjectDetailsService(
        project_repo=project_repo,
        asset_repo=asset_repo,
        shot_repo=shot_repo,
    )
    return _project_details_service


__all__ = [
    "AssetDetails",
    "DialogueLine",
    "GenerationAttempt",
    "LivePacket",
    "PhaseDetails",
    "ProjectArtifact",
    "ProjectDetails",
    "ProjectDetailsService",
    "QCResult",
    "ReferenceImage",
    "ShotDetails",
    "_project_details_service",
    "get_project_details_service",
]
