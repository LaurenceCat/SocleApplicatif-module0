"""
schema_star.py
Data Mart "Demandes de crédit" - schéma en étoile (méthodologie Kimball).

Table de faits : fct_demandes_credit
Dimensions     : dim_client, dim_situation_pro, dim_historique_financier, dim_date
"""

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, declarative_base, mapped_column, relationship

#Base = declarative_base()
# Déclarer la classe de base pour l'ORM
class Base(DeclarativeBase):
    pass

# ---------------------------------------------------------------------------
# DIMENSIONS
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# dim_client: Stocke le profil démographique du candidat
# 
# autoincrement=True n'est pasécrit explicitement pour la clé priamire
# pour une clé primaire entière simple, SQLAlchemy active l'autoincrément par défaut (autoincrement="auto").
# ---------------------------------------------------------------------------
class DimClient(Base):
    """Profil démographique du candidat."""

    __tablename__ = "dim_client"

    client_key: Mapped[int] = mapped_column(primary_key=True)
    id_dossier_source: Mapped[str] = mapped_column(String(50), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    sexe: Mapped[str] = mapped_column(String(10), nullable=False)
    statut_marital: Mapped[str] = mapped_column(String(30), nullable=False)
    nationalite: Mapped[str] = mapped_column(String(50), nullable=False)

    # Relation vers la table de faits
    demandes_credit: Mapped[list["FactDemandeCredit"]] = relationship(back_populates="client")


# ---------------------------------------------------------------------------
# dim_situation_pro: Stocke le statut professionnel et résidentiel du candidat
# ---------------------------------------------------------------------------
class DimSituationPro(Base):
    """Statut professionnel et résidentiel."""

    __tablename__ = "dim_situation_pro"

    situation_key: Mapped[int] = mapped_column(primary_key=True)
    situation_logement: Mapped[str] = mapped_column(String(30), nullable=True)
    anciennete_emploi_mois: Mapped[int] = mapped_column(Integer, nullable=True)
    type_contrat: Mapped[str] = mapped_column(String(30), nullable=True)
    revenu_mensuel: Mapped[Numeric] = mapped_column(Numeric(12, 2), nullable=True)

    # Relation vers la table de faits
    demandes_credit: Mapped[list["FactDemandeCredit"]] = relationship(back_populates="situation")

# ---------------------------------------------------------------------------
# dim_historique_financier: Stocke les antécédents bancaires du candidat
# ---------------------------------------------------------------------------
class DimHistoriqueFinancier(Base):
    """Antécédents bancaires du candidat."""

    __tablename__ = "dim_historique_financier"

    historique_key: Mapped[int] = mapped_column(primary_key=True)
    epargne_globale: Mapped[Numeric] = mapped_column(Numeric(14, 2), nullable=True)
    nb_credits_actifs: Mapped[int] = mapped_column(Integer, nullable=False)
    incident_precedent: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # Relation vers la table de faits
    demandes_credit: Mapped[list["FactDemandeCredit"]] = relationship(back_populates="historique")

# ---------------------------------------------------------------------------
# dim_date: Stocke les informations temporelles pour les faits
# ---------------------------------------------------------------------------
class DimDate(Base):
    """Dimension temporelle (cible de la FK date_key de la table de faits)."""

    __tablename__ = "dim_date"

    date_key: Mapped[int] = mapped_column(primary_key=True)
    date_complete: Mapped[Date] = mapped_column(Date, nullable=False)
    annee: Mapped[int] = mapped_column(Integer, nullable=False)
    mois: Mapped[int] = mapped_column(Integer, nullable=False)
    jour: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relation vers la table de faits
    demandes_credit: Mapped[list["FactDemandeCredit"]] = relationship(back_populates="date_rel")
    
# ---------------------------------------------------------------------------
# TABLE DE FAITS
# Stocke les mesures numériques et les clés étrangères
# ---------------------------------------------------------------------------
class FactDemandeCredit(Base):
    """Une ligne = une demande de crédit."""

    __tablename__ = "fct_demandes_credit"

    id_dossier: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Clés étrangères vers les dimensions
    date_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    client_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_client.client_key"), nullable=False)
    situation_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_situation_pro.situation_key"), nullable=False)
    historique_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_historique_financier.historique_key"), nullable=False)

    # Mesures
    montant_demande: Mapped[Numeric] = mapped_column(Numeric(12, 2), nullable=False)
    duree_mois: Mapped[int] = mapped_column(Integer, nullable=False)
    taux_endettement: Mapped[Numeric] = mapped_column(Numeric(5, 2), nullable=False)
    score_credit: Mapped[int] = mapped_column(Integer, nullable=False)
    decision_octroi: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # Relations ORM
    client: Mapped["DimClient"] = relationship(back_populates="demandes_credit")
    situation: Mapped["DimSituationPro"] = relationship(back_populates="demandes_credit")
    historique: Mapped["DimHistoriqueFinancier"] = relationship(back_populates="demandes_credit")
    date_rel: Mapped["DimDate"] = relationship(back_populates="demandes_credit")

# ---------------------------------------------------------------------------
# INITIALISATION
# Base.metadata.create_all(engine): matérialiser physiquement la structure dans votre base PostgreSQL.
# ---------------------------------------------------------------------------
def init_db(engine):
    """Crée physiquement toutes les tables dans la base (PostgreSQL)."""
    Base.metadata.create_all(engine)

    
if __name__ == "__main__":
    from sqlalchemy import URL, create_engine

    url = URL.create(
        "postgresql+psycopg2",
        username="postgres",
        password="1234",
        host="localhost",
        port=5432,
        database="ma_base_Brief06",
    )

    engine = create_engine(url)
    init_db(engine)
    print("[OK] Tables physiques créées avec succès")