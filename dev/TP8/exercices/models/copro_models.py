"""
Modèles ORM SQLAlchemy 2.0 pour les exercices Copropriété (PostgreSQL + pgvector).
==================================================================================
Même architecture à 3 tables que la démo RH (`models/db_models.py`), mais avec
des noms de tables dédiés (`copro_*`) afin de cohabiter dans la même base
PostgreSQL (`localhost:5433/iatos_rh_rag`) sans écraser les tables de cours :

  - `copro_lots`       : 1 table métier simple (caractéristiques du lot + bâtiment)
  - `copro_reglements` : Métadonnées des règlements de copropriété (table parente)
  - `copro_chunks`     : Chunks textuels + vecteur pgvector (384 dim) + index HNSW
"""

from __future__ import annotations

import os

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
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
class CoproBase(DeclarativeBase):
    pass


class LotCopro(CoproBase):
    """Table métier simple issue de `exercices/data/lots_copro.json`."""

    __tablename__ = "copro_lots"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code_lot: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    batiment: Mapped[str] = mapped_column(String(20), nullable=False)
    nom_batiment: Mapped[str] = mapped_column(String(120), nullable=False)
    etage: Mapped[int] = mapped_column(Integer, nullable=False)
    surface_m2: Mapped[int] = mapped_column(Integer, nullable=False)
    tantiemes: Mapped[int] = mapped_column(Integer, nullable=False)
    usage_autorise: Mapped[str] = mapped_column(String(50), nullable=False)
    facade_classee_abf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    type_chauffage: Mapped[str] = mapped_column(String(40), nullable=False)
    pre_equipement_irve: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    type_exterieur: Mapped[str] = mapped_column(String(40), nullable=False)
    statut_occupation: Mapped[str] = mapped_column(String(40), nullable=False)


class ReglementDocument(CoproBase):
    """Métadonnées des règlements de copropriété (table parente relationnelle)."""

    __tablename__ = "copro_reglements"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code_reglement: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    titre: Mapped[str] = mapped_column(String(200), nullable=False)
    categorie: Mapped[str] = mapped_column(String(50), nullable=False)
    batiment_cible: Mapped[str] = mapped_column(String(20), default="TOUS")
    statut: Mapped[str] = mapped_column(String(20), default="VALIDE")
    version: Mapped[str] = mapped_column(String(20), default="2026.1")

    # Intégrité transactionnelle : supprimer un règlement supprime automatiquement ses vecteurs
    chunks: Mapped[list["ReglementChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ReglementChunk(CoproBase):
    """Chunks textuels du règlement enrichis de leur vecteur pgvector + Index HNSW."""

    __tablename__ = "copro_chunks"
    __table_args__ = (
        Index(
            "idx_copro_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reglement_id: Mapped[int] = mapped_column(
        ForeignKey("copro_reglements.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    article_titre: Mapped[str] = mapped_column(String(200), nullable=False)
    batiment_cible: Mapped[str] = mapped_column(String(30), nullable=False, default="TOUS")
    contenu: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM), nullable=False)

    document: Mapped["ReglementDocument"] = relationship(back_populates="chunks")
