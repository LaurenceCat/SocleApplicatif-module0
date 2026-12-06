"""
schema_definition.py
Data Mart "Récidive pénale" - schéma en étoile (méthodologie Kimball).

Table de faits : fct_recidive
Dimensions     : dim_prevenu, dim_historique_judiciaire, dim_infraction,
                 dim_niveau_risque, dim_date

Dimensions à rôles multiples (même table, plusieurs clés étrangères dans la table de faits) :
    - dim_date          : 6 rôles (screening, infraction, entrée/sortie de prison, récidive, récidive violente)
    - dim_infraction    : 3 rôles (infraction initiale, récidive, récidive violente)
    - dim_niveau_risque : 2 rôles (risque de récidive, risque de violence)

Ligne spéciale de clé 0 dans dim_date et dim_infraction : "Non applicable" / "Non requis"
(évite tout NULL dans les clés étrangères de la table de faits).
"""

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, declarative_base, mapped_column, relationship

Base = declarative_base()


# ---------------------------------------------------------------------------
# DIMENSIONS
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# dim_prevenu: Stocke le profil démographique du prévenu
# 
# autoincrement=True n'est pas écrit explicitement pour la clé primaire
# pour une clé primaire entière simple, SQLAlchemy active l'autoincrément par défaut (autoincrement="auto").
# ---------------------------------------------------------------------------
class DimPrevenu(Base):
    """Profil démographique du prévenu."""

    __tablename__ = "dim_prevenu"

    prevenu_key: Mapped[int] = mapped_column(primary_key=True)

    id_source: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)  # colonne "id" du fichier source
    nom: Mapped[str] = mapped_column(String(100), nullable=False)  # non unique : plusieurs prévenus homonymes
    sexe: Mapped[str] = mapped_column(String(10), nullable=False)
    date_naissance: Mapped[Date] = mapped_column(Date, nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relation vers la table de faits
    fact_recidives: Mapped[list["FactRecidive"]] = relationship(back_populates="prevenu")


# ---------------------------------------------------------------------------
# dim_historique_judiciaire: Stocke les antécédents judiciaires du prévenu
# Une ligne = une combinaison distincte des 4 compteurs (dimension de regroupement)
# ---------------------------------------------------------------------------
class DimHistoriqueJudiciaire(Base):
    """Antécédents judiciaires du prévenu (adultes et mineurs)."""

    __tablename__ = "dim_historique_judiciaire"

    historique_key: Mapped[int] = mapped_column(primary_key=True)

    nb_antecedents: Mapped[int] = mapped_column(Integer, nullable=False)  # priors_count
    nb_crimes_mineur: Mapped[int] = mapped_column(Integer, nullable=False)  # juv_fel_count
    nb_delits_mineur: Mapped[int] = mapped_column(Integer, nullable=False)  # juv_misd_count
    nb_autres_mineur: Mapped[int] = mapped_column(Integer, nullable=False)  # juv_other_count

    # Relation vers la table de faits
    fact_recidives: Mapped[list["FactRecidive"]] = relationship(back_populates="historique")
    

# ---------------------------------------------------------------------------
# dim_infraction: Stocke la nature et la gravité d'une infraction
# Dimension à rôles multiples. Clé 0 = "Non requis" (pas de récidive / pas de récidive violente)
# ---------------------------------------------------------------------------
class DimInfraction(Base):
    """Infraction (initiale, de récidive ou de récidive violente)."""

    __tablename__ = "dim_infraction"

    infraction_key: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)

    degre: Mapped[str] = mapped_column(String(15), nullable=False)  # "F" (felony), "M" (misdemeanor), "Non requis"
    gravite: Mapped[str] = mapped_column(String(15), nullable=False)  # "F1", "F2", "F3", "M1", "M2", "MO3"...
    description: Mapped[str] = mapped_column(String(255), nullable=False)

    # Relations vers la table de faits (une par rôle)
    fact_infraction_initiale: Mapped[list["FactRecidive"]] = relationship(back_populates="infraction_initiale", foreign_keys="FactRecidive.infraction_initiale_key")
    fact_infraction_recidive: Mapped[list["FactRecidive"]] = relationship(back_populates="infraction_recidive", foreign_keys="FactRecidive.infraction_recidive_key")
    fact_infraction_recidive_violente: Mapped[list["FactRecidive"]] = relationship(back_populates="infraction_recidive_violente", foreign_keys="FactRecidive.infraction_recidive_violente_key")


# ---------------------------------------------------------------------------
# dim_niveau_risque: Stocke la catégorie de risque COMPAS
# Dimension à rôles multiples (risque de récidive, risque de violence)
# ---------------------------------------------------------------------------
class DimNiveauRisque(Base):
    """Catégorie de risque issue du scoring COMPAS."""

    __tablename__ = "dim_niveau_risque"

    risque_key: Mapped[int] = mapped_column(primary_key=True)

    categorie: Mapped[str] = mapped_column(String(10), nullable=False)  # Low / Medium / High
    type_evaluation: Mapped[str] = mapped_column(String(30), nullable=False)  # Risk of Recidivism / Risk of Violence

    # Relations vers la table de faits (une par rôle)
    fact_risque_recidive: Mapped[list["FactRecidive"]] = relationship(back_populates="risque_recidive", foreign_keys="FactRecidive.risque_recidive_key")
    fact_risque_violence: Mapped[list["FactRecidive"]] = relationship(back_populates="risque_violence", foreign_keys="FactRecidive.risque_violence_key")


# ---------------------------------------------------------------------------
# dim_date: Stocke les informations temporelles pour les faits
# Dimension à rôles multiples. Clé 0 = "Non applicable" (date 1900-01-01)
# ---------------------------------------------------------------------------
class DimDate(Base):
    """Dimension temporelle (cible de toutes les FK de dates de la table de faits)."""

    __tablename__ = "dim_date"

    date_key: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    date_complete: Mapped[Date] = mapped_column(Date, nullable=False)
    annee: Mapped[int] = mapped_column(Integer, nullable=False)
    mois: Mapped[int] = mapped_column(Integer, nullable=False)
    jour: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relations vers la table de faits (une par rôle)
    fact_date_screening: Mapped[list["FactRecidive"]] = relationship(back_populates="date_screening", foreign_keys="FactRecidive.date_screening_key")
    fact_date_infraction: Mapped[list["FactRecidive"]] = relationship(back_populates="date_infraction", foreign_keys="FactRecidive.date_infraction_key")
    fact_date_entree_prison: Mapped[list["FactRecidive"]] = relationship(back_populates="date_entree_prison", foreign_keys="FactRecidive.date_entree_prison_key")
    fact_date_sortie_prison: Mapped[list["FactRecidive"]] = relationship(back_populates="date_sortie_prison", foreign_keys="FactRecidive.date_sortie_prison_key")
    fact_date_recidive: Mapped[list["FactRecidive"]] = relationship(back_populates="date_recidive", foreign_keys="FactRecidive.date_recidive_key")
    fact_date_recidive_violente: Mapped[list["FactRecidive"]] = relationship(back_populates="date_recidive_violente", foreign_keys="FactRecidive.date_recidive_violente_key")


# ---------------------------------------------------------------------------
# TABLE DE FAITS
# Stocke les mesures numériques et les clés étrangères
# ---------------------------------------------------------------------------
class FactRecidive(Base):
    """Une ligne = un prévenu évalué par COMPAS."""

    __tablename__ = "fct_recidive"

    id_dossier: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Clés étrangères vers les dimensions
    prevenu_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_prevenu.prevenu_key"), nullable=False)
    historique_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_historique_judiciaire.historique_key"), nullable=False)

    # dim_date (6 rôles)
    date_screening_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    date_infraction_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    date_entree_prison_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    date_sortie_prison_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    date_recidive_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)
    date_recidive_violente_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_date.date_key"), nullable=False)

    # dim_infraction (3 rôles)
    infraction_initiale_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_infraction.infraction_key"), nullable=False)
    infraction_recidive_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_infraction.infraction_key"), nullable=False)
    infraction_recidive_violente_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_infraction.infraction_key"), nullable=False)

    # dim_niveau_risque (2 rôles)
    risque_recidive_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_niveau_risque.risque_key"), nullable=False)
    risque_violence_key: Mapped[int] = mapped_column(Integer, ForeignKey("dim_niveau_risque.risque_key"), nullable=False)

    # Dimension dégénérée
    numero_dossier: Mapped[str] = mapped_column(String(30), nullable=False)  # c_case_number



    # Mesures : variables cibles
    is_recid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_violent_recid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    two_year_recid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    event: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # Mesures : scores COMPAS (1 à 10)
    decile_score: Mapped[int] = mapped_column(Integer, nullable=False)
    v_decile_score: Mapped[int] = mapped_column(Integer, nullable=False)

    # Mesures : délais et durées (en jours)
    jours_screening_arrestation: Mapped[int] = mapped_column(Integer, nullable=False)  # days_b_screening_arrest
    jours_infraction_screening: Mapped[int] = mapped_column(Integer, nullable=False)  # c_days_from_compas
    debut_suivi: Mapped[int] = mapped_column(Integer, nullable=False)  # start
    fin_suivi: Mapped[int] = mapped_column(Integer, nullable=False)  # end



    # Relations ORM
    prevenu: Mapped["DimPrevenu"] = relationship(back_populates="fact_recidive")
    historique: Mapped["DimHistoriqueJudiciaire"] = relationship(back_populates="fact_recidive")

    # Relations ORM vers les dimensions à rôles multiples (foreign_keys obligatoire : plusieurs FK vers la même table)
    date_screening: Mapped["DimDate"] = relationship(back_populates="fact_date_screening", foreign_keys=[date_screening_key])
    date_infraction: Mapped["DimDate"] = relationship(back_populates="fact_date_infraction", foreign_keys=[date_infraction_key])
    date_entree_prison: Mapped["DimDate"] = relationship(back_populates="fact_date_entree_prison", foreign_keys=[date_entree_prison_key])
    date_sortie_prison: Mapped["DimDate"] = relationship(back_populates="fact_date_sortie_prison", foreign_keys=[date_sortie_prison_key])
    date_recidive: Mapped["DimDate"] = relationship(back_populates="fact_date_recidive", foreign_keys=[date_recidive_key])
    date_recidive_violente: Mapped["DimDate"] = relationship(back_populates="fact_date_recidive_violente", foreign_keys=[date_recidive_violente_key])

    infraction_initiale: Mapped["DimInfraction"] = relationship(back_populates="fact_infraction_initiale", foreign_keys=[infraction_initiale_key])
    infraction_recidive: Mapped["DimInfraction"] = relationship(back_populates="fact_infraction_recidive", foreign_keys=[infraction_recidive_key])
    infraction_recidive_violente: Mapped["DimInfraction"] = relationship(back_populates="fact_infraction_recidive_violente", foreign_keys=[infraction_recidive_violente_key])

    risque_recidive: Mapped["DimNiveauRisque"] = relationship(back_populates="fact_risque_recidive", foreign_keys=[risque_recidive_key])
    risque_violence: Mapped["DimNiveauRisque"] = relationship(back_populates="fact_risque_violence", foreign_keys=[risque_violence_key])
    
    
# ---------------------------------------------------------------------------
# INITIALISATION
# Base.metadata.create_all(engine): matérialiser physiquement la structure dans votre base PostgreSQL.
# L'exécution automatique de la création des tables dans PostgreSQL via Base.metadata.create_all(engine).
# ---------------------------------------------------------------------------
def init_db(engine):
    """Crée physiquement toutes les tables dans la base (PostgreSQL)."""
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    from sqlalchemy import create_engine

    engine = create_engine("postgresql:///ma_base_Brief07")
    init_db(engine)
    print("[OK] Tables physiques créées avec succès")