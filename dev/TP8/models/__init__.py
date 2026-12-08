"""Package des modèles de données du Module 3 (ORM SQLAlchemy + pgvector)."""

from models.db_models import (
    DATABASE_URL,
    EMBEDDING_DIM,
    EMBEDDING_MODEL_NAME,
    Base,
    OffrePoste,
    SOPChunk,
    SOPDocument,
)

__all__ = [
    "DATABASE_URL",
    "EMBEDDING_DIM",
    "EMBEDDING_MODEL_NAME",
    "Base",
    "OffrePoste",
    "SOPChunk",
    "SOPDocument",
]
