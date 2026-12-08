"""Package des modèles ORM SQLAlchemy 2.0 pour les exercices Copropriété."""

from .copro_models import (
    CoproBase,
    DATABASE_URL,
    EMBEDDING_DIM,
    EMBEDDING_MODEL_NAME,
    LotCopro,
    ReglementChunk,
    ReglementDocument,
)

__all__ = [
    "CoproBase",
    "DATABASE_URL",
    "EMBEDDING_DIM",
    "EMBEDDING_MODEL_NAME",
    "LotCopro",
    "ReglementChunk",
    "ReglementDocument",
]
