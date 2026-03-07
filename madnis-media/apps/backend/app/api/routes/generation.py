"""
Generation API Routes for Madnis Media.

This module provides API endpoints for generating images (style frames, character references,
locations, props, and shot frames) using the image generation service.
"""

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import CurrentUserId
from app.api.routes.access import ensure_project_access
from app.core.exceptions import AIServiceError
from app.db import ProjectRepository, get_project_repository
from app.services.image_generation_service import ImageGenerationService

router = APIRouter(prefix="/generation", tags=["generation"])
logger = logging.getLogger(__name__)


@router.post("/style-frame/{project_id}")
async def generate_style_frame(
    project_id: UUID,
    visual_aesthetic: str,
    user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> dict[str, Any]:
    """
    Generate a style frame for a project.

    Args:
        project_id: The project ID
        visual_aesthetic: Description of the visual aesthetic
        user_id: Current user ID (from auth)

    Returns:
        Dict with image_url, storage_path, and prompt
    """
    logger.info(
        "Generating style frame",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)

    service = ImageGenerationService()
    try:
        generated = await service.generate_style_frame(visual_aesthetic)
        generated = await service.upload_to_storage(generated, str(project_id), "style_frames")
        logger.info(
            "Style frame generated",
            extra={"project_id": str(project_id), "provider": generated.provider},
        )
        return {
            "success": True,
            "image_url": generated.image_url,
            "storage_path": generated.storage_path,
            "prompt": generated.prompt,
            "model": generated.model,
            "provider": generated.provider,
        }
    except AIServiceError as e:
        logger.error(
            "Style frame generation failed with AI service error",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception("Style frame generation failed", extra={"project_id": str(project_id)})
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")
    finally:
        await service.close()
        logger.debug("Style frame generation service closed", extra={"project_id": str(project_id)})


@router.post("/character-reference/{project_id}")
async def generate_character_reference(
    project_id: UUID,
    name: str,
    role: str,
    description: str,
    visual_aesthetic: str,
    user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> dict[str, Any]:
    """
    Generate a character reference image.

    Args:
        project_id: The project ID
        name: Character name
        role: Character role
        description: Physical description
        visual_aesthetic: Visual style
        user_id: Current user ID

    Returns:
        Dict with image_url, storage_path, and metadata
    """
    logger.info(
        "Generating character reference",
        extra={"project_id": str(project_id), "user_id": str(user_id), "character_name": name},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)

    service = ImageGenerationService()
    try:
        generated = await service.generate_character_reference(
            name=name,
            role=role,
            description=description,
            visual_aesthetic=visual_aesthetic,
        )
        generated = await service.upload_to_storage(
            generated, str(project_id), "character_references"
        )
        logger.info(
            "Character reference generated",
            extra={
                "project_id": str(project_id),
                "character_name": name,
                "provider": generated.provider,
            },
        )
        return {
            "success": True,
            "image_url": generated.image_url,
            "storage_path": generated.storage_path,
            "prompt": generated.prompt,
            "model": generated.model,
            "provider": generated.provider,
            "metadata": {
                "name": name,
                "role": role,
            },
        }
    except AIServiceError as e:
        logger.error(
            "Character reference generation failed with AI service error",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(
            "Character reference generation failed",
            extra={"project_id": str(project_id), "character_name": name},
        )
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")
    finally:
        await service.close()
        logger.debug("Character generation service closed", extra={"project_id": str(project_id)})


@router.post("/location-background/{project_id}")
async def generate_location_background(
    project_id: UUID,
    name: str,
    category: str,
    description: str,
    ambient_mood: str,
    user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> dict[str, Any]:
    """
    Generate a location/background image.

    Args:
        project_id: The project ID
        name: Location name
        category: Location category
        description: Location description
        ambient_mood: Mood/atmosphere
        user_id: Current user ID

    Returns:
        Dict with image_url, storage_path, and metadata
    """
    logger.info(
        "Generating location background",
        extra={"project_id": str(project_id), "user_id": str(user_id), "location_name": name},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)

    service = ImageGenerationService()
    try:
        generated = await service.generate_location_background(
            name=name,
            category=category,
            description=description,
            ambient_mood=ambient_mood,
        )
        generated = await service.upload_to_storage(generated, str(project_id), "locations")
        logger.info(
            "Location background generated",
            extra={
                "project_id": str(project_id),
                "location_name": name,
                "provider": generated.provider,
            },
        )
        return {
            "success": True,
            "image_url": generated.image_url,
            "storage_path": generated.storage_path,
            "prompt": generated.prompt,
            "model": generated.model,
            "provider": generated.provider,
            "metadata": {
                "name": name,
                "category": category,
            },
        }
    except AIServiceError as e:
        logger.error(
            "Location generation failed with AI service error",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(
            "Location generation failed",
            extra={"project_id": str(project_id), "location_name": name},
        )
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")
    finally:
        await service.close()
        logger.debug("Location generation service closed", extra={"project_id": str(project_id)})


@router.post("/shot-frame/{project_id}")
async def generate_shot_frame(
    project_id: UUID,
    shot_description: str,
    style_guide: dict[str, Any],
    user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
    character_refs: list[dict] | None = None,
    location_ref: str | None = None,
) -> dict[str, Any]:
    """
    Generate a specific shot frame.

    Args:
        project_id: The project ID
        shot_description: Description of the shot
        style_guide: Style guide dict
        user_id: Current user ID
        character_refs: Optional character reference data
        location_ref: Optional location reference URL

    Returns:
        Dict with image_url, storage_path, and metadata
    """
    logger.info(
        "Generating shot frame",
        extra={"project_id": str(project_id), "user_id": str(user_id)},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)

    service = ImageGenerationService()
    try:
        generated = await service.generate_shot_frame(
            shot_description=shot_description,
            style_guide=style_guide,
            character_refs=character_refs,
            location_ref=location_ref,
        )
        generated = await service.upload_to_storage(generated, str(project_id), "start_frames")
        logger.info(
            "Shot frame generated",
            extra={"project_id": str(project_id), "provider": generated.provider},
        )
        return {
            "success": True,
            "image_url": generated.image_url,
            "storage_path": generated.storage_path,
            "prompt": generated.prompt,
            "model": generated.model,
            "provider": generated.provider,
        }
    except AIServiceError as e:
        logger.error(
            "Shot frame generation failed with AI service error",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception("Shot frame generation failed", extra={"project_id": str(project_id)})
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")
    finally:
        await service.close()
        logger.debug("Shot frame generation service closed", extra={"project_id": str(project_id)})


@router.post("/regenerate-asset/{project_id}")
async def regenerate_asset(
    project_id: UUID,
    asset_type: str,
    asset_params: dict[str, Any],
    user_id: CurrentUserId,
    project_repo: ProjectRepository = Depends(get_project_repository),
) -> dict[str, Any]:
    """
    Regenerate a specific asset.

    Args:
        project_id: The project ID
        asset_type: Type of asset (style_frame, character, location, prop, shot_frame)
        asset_params: Parameters for regeneration
        user_id: Current user ID

    Returns:
        Dict with new image_url, storage_path, and metadata
    """
    logger.info(
        "Regenerating generation asset",
        extra={"project_id": str(project_id), "user_id": str(user_id), "asset_type": asset_type},
    )
    await ensure_project_access(project_id, user_id, project_repo=project_repo)

    service = ImageGenerationService()
    try:
        if asset_type not in {"style_frame", "character", "location", "prop", "shot_frame"}:
            logger.warning("Invalid regenerate asset_type", extra={"asset_type": asset_type})
            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid asset_type. Must be one of: "
                    "['style_frame', 'character', 'location', 'prop', 'shot_frame']"
                ),
            )

        # Generate based on asset type
        if asset_type == "style_frame":
            storage_folder = "style_frames"
            generated = await service.generate_style_frame(
                visual_aesthetic=asset_params.get("visual_aesthetic", "cinematic")
            )
        elif asset_type == "character":
            storage_folder = "character_references"
            generated = await service.generate_character_reference(
                name=asset_params.get("name", "Character"),
                role=asset_params.get("role", "Unknown"),
                description=asset_params.get("description", ""),
                visual_aesthetic=asset_params.get("visual_aesthetic", "cinematic"),
            )
        elif asset_type == "location":
            storage_folder = "locations"
            generated = await service.generate_location_background(
                name=asset_params.get("name", "Location"),
                category=asset_params.get("category", "interior"),
                description=asset_params.get("description", ""),
                ambient_mood=asset_params.get("ambient_mood", "neutral"),
            )
        elif asset_type == "prop":
            storage_folder = "props"
            generated = await service.generate_prop_reference(
                name=asset_params.get("name", "Prop"),
                description=asset_params.get("description", ""),
                visual_aesthetic=asset_params.get("visual_aesthetic", "cinematic"),
            )
        else:  # shot_frame
            storage_folder = "start_frames"
            generated = await service.generate_shot_frame(
                shot_description=asset_params.get("shot_description", ""),
                style_guide=asset_params.get("style_guide", {}),
                character_refs=asset_params.get("character_refs"),
                location_ref=asset_params.get("location_ref"),
            )

        generated = await service.upload_to_storage(generated, str(project_id), storage_folder)

        logger.info(
            "Asset regeneration completed",
            extra={
                "project_id": str(project_id),
                "asset_type": asset_type,
                "provider": generated.provider,
            },
        )
        return {
            "success": True,
            "image_url": generated.image_url,
            "storage_path": generated.storage_path,
            "prompt": generated.prompt,
            "model": generated.model,
            "provider": generated.provider,
        }
    except AIServiceError as e:
        logger.error(
            "Asset regeneration failed with AI service error",
            extra={"project_id": str(project_id), "error": str(e)},
        )
        raise HTTPException(status_code=503, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(
            "Asset regeneration failed",
            extra={"project_id": str(project_id), "asset_type": asset_type},
        )
        raise HTTPException(status_code=500, detail=f"Regeneration failed: {str(e)}")
    finally:
        await service.close()
        logger.debug("Asset regeneration service closed", extra={"project_id": str(project_id)})
