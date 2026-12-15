from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain.enums import Modality
from app.domain.models import SourceArtifact
from app.storage import get_image_artifacts_dir, get_text_artifacts_dir


def create_text_artifact(
    session: Session,
    text: str,
    filename: str = "note.txt",
) -> SourceArtifact:
    artifacts_dir = get_text_artifacts_dir()
    stored_name = f"{uuid4().hex}_{filename}"
    storage_path = artifacts_dir / stored_name
    storage_path.write_text(text, encoding="utf-8")

    artifact = SourceArtifact(
        modality=Modality.TEXT.value,
        filename=filename,
        mime_type="text/plain",
        storage_path=str(storage_path),
    )
    session.add(artifact)
    session.commit()
    session.refresh(artifact)
    return artifact


def create_image_artifact(
    session: Session,
    content: bytes,
    filename: str,
    mime_type: str = "image/png",
) -> SourceArtifact:
    artifacts_dir = get_image_artifacts_dir()
    stored_name = f"{uuid4().hex}_{Path(filename).name}"
    storage_path = artifacts_dir / stored_name
    storage_path.write_bytes(content)

    artifact = SourceArtifact(
        modality=Modality.IMAGE.value,
        filename=Path(filename).name,
        mime_type=mime_type,
        storage_path=str(storage_path),
    )
    session.add(artifact)
    session.commit()
    session.refresh(artifact)
    return artifact


def read_artifact_text(artifact: SourceArtifact) -> str:
    return Path(artifact.storage_path).read_text(encoding="utf-8")
