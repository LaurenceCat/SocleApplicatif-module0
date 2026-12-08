"""
Modèles ORM SQLAlchemy 2.0 partagés pour le Module 3 (PostgreSQL + pgvector).
=============================================================================
Source unique de vérité (principe DRY) utilisée par :
  - Demo_3_pgvector_sop.ipynb (Ingestion & Requêtes Hybrides)
  - Demo_4_rag_hybride_pgvector.ipynb (Pipeline RAG Hybride)
  - Le futur backend FastAPI du projet final

Note d'architecture :
  - Ici : modèles ORM SQLAlchemy (tables PostgreSQL + pgvector).
  - Les contrats d'API (Request/Response HTTP) iront dans des schémas Pydantic séparés (`schemas.py`).
"""

from __future__ import annotations

import os

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# ---------------------------------------------------------------------------
# Configuration partagée (Base PostgreSQL + Modèle d'embedding)
# ---------------------------------------------------------------------------
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://iatos_admin:iatos_secure_pwd_2026@localhost:5433/iatos_rh_rag",
)
EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM = 384


# ---------------------------------------------------------------------------
# Modèles ORM SQLAlchemy 2.0 (Relationnel + pgvector + Index HNSW)
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    pass


class OffrePoste(Base):
    """Table relationnelle classique issue du fichier JSON multi-sources."""

    __tablename__ = "dim_offres"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code_offre: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    intitule: Mapped[str] = mapped_column(String(150), nullable=False)
    departement: Mapped[str] = mapped_column(String(100), nullable=False)
    convention: Mapped[str] = mapped_column(String(100), nullable=False)
    convention_famille: Mapped[str] = mapped_column(String(50), nullable=False)
    fourchette_min: Mapped[int] = mapped_column(Integer, nullable=False)
    fourchette_max: Mapped[int] = mapped_column(Integer, nullable=False)
    statut: Mapped[str] = mapped_column(String(30), nullable=False)


class SOPDocument(Base):
    """Métadonnées des documents SOP (table parente relationnelle)."""

    __tablename__ = "sop_documents"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code_sop: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    titre: Mapped[str] = mapped_column(String(200), nullable=False)
    categorie: Mapped[str] = mapped_column(String(50), nullable=False)
    convention_cible: Mapped[str] = mapped_column(String(50), default="TOUTES")
    statut: Mapped[str] = mapped_column(String(20), default="VALIDE")
    version: Mapped[str] = mapped_column(String(20), default="2026.1")

    # Intégrité transactionnelle : supprimer une SOP supprime automatiquement ses vecteurs
    chunks: Mapped[list["SOPChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class SOPChunk(Base):
    """Chunks textuels enrichis de leur vecteur pgvector + Index HNSW."""

    __tablename__ = "sop_chunks"
    __table_args__ = (
        Index(
            "idx_sop_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sop_id: Mapped[int] = mapped_column(
        ForeignKey("sop_documents.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    article_titre: Mapped[str] = mapped_column(String(200), nullable=False)
    contenu: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM), nullable=False)

    document: Mapped["SOPDocument"] = relationship(back_populates="chunks")
