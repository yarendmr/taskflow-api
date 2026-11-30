
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.project_service import (
    count_user_projects,
    create_project,
    delete_user_project,
    get_user_project,
    list_user_projects,
    update_user_project,
)

router = APIRouter(
    prefix="/api/v1/projects",
    tags=["Projects"],
)


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_project(
    project_data: ProjectCreate,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):
    """Create a project for the authenticated user."""

    return create_project(
        db=db,
        project_data=project_data,
        owner_id=current_user.id,
    )



@router.get(
    "",
    response_model=list[ProjectResponse],
)
def get_my_projects(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
    response: Response,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    include_total: bool = Query(default=False),
):
    """List owned projects with optional total count."""

    projects = list_user_projects(
        db=db,
        owner_id=current_user.id,
        offset=offset,
        limit=limit,
    )

    if include_total:
        total_count = count_user_projects(
            db=db,
            owner_id=current_user.id,
        )

        response.headers["X-Total-Count"] = str(
            total_count
        )

    return projects


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
)
def get_project_details(
    project_id: int,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):
    """Return a project owned by the authenticated user."""

    project = get_user_project(
        db=db,
        project_id=project_id,
        owner_id=current_user.id,
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    return project


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):
    """Update a project owned by the current user."""

    project = update_user_project(
        db=db,
        project_id=project_id,
        owner_id=current_user.id,
        project_data=project_data,
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    return project


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project(
    project_id: int,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
):
    """Delete a project owned by the current user."""

    deleted = delete_user_project(
        db=db,
        project_id=project_id,
        owner_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

