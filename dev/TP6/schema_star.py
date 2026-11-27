"""
schema_star.py
Data Mart "Demandes de crédit" - schéma en étoile (méthodologie Kimball).

Table de faits : fct_demandes_credit
Dimensions     : dim_client, dim_situation_pro, dim_historique_financier, dim_date
"""

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


# ---------------------------------------------------------------------------
# DIMENSIONS
# ---------------------------------------------------------------------------
class DimClient(Base):
    """Profil démographique du candidat."""

    __tablename__ = "dim_client"

    client_key = Column(Integer, primary_key=True, autoincrement=True)
    id_dossier_source = Column(String(50), nullable=False)
    age = Column(Integer, nullable=False)
    sexe = Column(String(10), nullable=False)
    statut_marital = Column(String(30), nullable=False)
    nationalite = Column(String(50), nullable=False)


class DimSituationPro(Base):
    """Statut professionnel et résidentiel."""

    __tablename__ = "dim_situation_pro"

    situation_key = Column(Integer, primary_key=True, autoincrement=True)
    situation_logement = Column(String(30), nullable=False)
    anciennete_emploi_mois = Column(Integer, nullable=False)
    type_contrat = Column(String(30), nullable=False)
    revenu_mensuel = Column(Numeric(12, 2), nullable=False)


class DimHistoriqueFinancier(Base):
    """Antécédents bancaires du candidat."""

    __tablename__ = "dim_historique_financier"

    historique_key = Column(Integer, primary_key=True, autoincrement=True)
    epargne_globale = Column(Numeric(14, 2), nullable=False)
    nb_credits_actifs = Column(Integer, nullable=False)
    incident_precedent = Column(Boolean, nullable=False)


class DimDate(Base):
    """Dimension temporelle (cible de la FK date_key de la table de faits)."""

    __tablename__ = "dim_date"

    date_key = Column(Integer, primary_key=True)
    date_complete = Column(Date, nullable=False)
    annee = Column(Integer, nullable=False)
    mois = Column(Integer, nullable=False)
    jour = Column(Integer, nullable=False)


# ---------------------------------------------------------------------------
# TABLE DE FAITS
# ---------------------------------------------------------------------------
class FctDemandesCredit(Base):
    """Une ligne = une demande de crédit."""

    __tablename__ = "fct_demandes_credit"

    id_dossier = Column(String(50), primary_key=True)

    # Clés étrangères vers les dimensions
    date_key = Column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    client_key = Column(Integer, ForeignKey("dim_client.client_key"), nullable=False)
    situation_key = Column(Integer, ForeignKey("dim_situation_pro.situation_key"), nullable=False)
    historique_key = Column(Integer, ForeignKey("dim_historique_financier.historique_key"), nullable=False)

    # Mesures
    montant_demande = Column(Numeric(12, 2), nullable=False)
    duree_mois = Column(Integer, nullable=False)
    taux_endettement = Column(Numeric(5, 2), nullable=False)
    score_credit = Column(Integer, nullable=False)
    decision_octroi = Column(Boolean, nullable=False)


# ---------------------------------------------------------------------------
# INITIALISATION
# ---------------------------------------------------------------------------
def init_db(engine):
    """Crée physiquement toutes les tables dans la base (PostgreSQL)."""
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    from sqlalchemy import create_engine

    engine = create_engine("postgresql:///ma_base_Brief06")
    init_db(engine)
    print("[OK] Tables physiques créées avec succès")