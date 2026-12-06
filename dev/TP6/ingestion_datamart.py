"""
ingestion_datamart.py

  1. Lecture du Parquet (Pandas)
  2. Construction des dimensions + génération des clés techniques
  3. Jointure de réconciliation pour récupérer les clés dans la table de faits
  4. Injection en base via df.to_sql(..., if_exists='append', index=False)
"""

from datetime import date
from getpass import getpass
from pathlib import Path

import pandas as pd
from schema_star import init_db
from sqlalchemy import URL, create_engine, text

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------
PQ_PATH = Path("../../data/credit_risk_clean.parquet")
DB_URL = URL.create(
    "postgresql+psycopg2",
    username="postgres",
    host="localhost",
    port=5432,
    database="ma_base_Brief06",
)

# Le Parquet ne contient AUCUNE date de demande : on utilise une date unique
# (date de chargement par défaut). À remplacer si vous avez la vraie date.
DATE_DEMANDE = date.today()

# Colonnes de chaque dimension (clé naturelle = toutes les colonnes de la dimension)
COLS_CLIENT = ["id_dossier", "age", "sexe", "statut_marital", "nationalite"]
COLS_SITUATION = ["situation_logement", "anciennete_emploi_mois", "type_contrat", "revenu_mensuel"]
COLS_HISTORIQUE = ["epargne_globale", "nb_credits_actifs", "incident_precedent"]
COLS_MESURES = ["montant_demande", "duree_mois", "taux_endettement", "score_credit", "decision_octroi"]


#id_dossier : dans le schéma c'est un entier, alors que dans le Parquet c'est du texte. Le script numérote donc la table de faits de 1 à n, 
#et l'identifiant d'origine est conservé dans dim_client.id_dossier_source.

#Booléens : to_bool reconnaît oui/non, yes/no, true/false et 1/0. Vérifie avec df["incident_precedent"].unique() que tes valeurs en font partie.

# ---------------------------------------------------------------------------
# OUTILS
# ---------------------------------------------------------------------------
def to_bool(serie: pd.Series) -> pd.Series:
    """Convertit oui/non, yes/no, true/false, 1/0 en booléen."""
    vrai = {"oui", "yes", "y", "true", "vrai", "1", "o", "t"}
    return serie.astype(str).str.strip().str.lower().isin(vrai)


def build_dimension(df: pd.DataFrame, colonnes: list[str], cle: str) -> pd.DataFrame:
    """Dédoublonne les colonnes de la dimension et génère la clé technique (1..n)."""
    dim = df[colonnes].drop_duplicates().reset_index(drop=True)
    dim.insert(0, cle, range(1, len(dim) + 1))
    return dim


# ---------------------------------------------------------------------------
# 1. LECTURE + PRÉPARATION
# Il lit le Parquet et convertit les types : 
# incident_precedent en booléen, 
# decision_octroi en booléen, 
# score_credit et anciennete_emploi_mois arrondis en entiers.
# ---------------------------------------------------------------------------
def charger_et_preparer() -> pd.DataFrame:
    df = pd.read_parquet(PQ_PATH)
    print(f"[INFO] {len(df)} lignes lues depuis {PQ_PATH}")

    # Types cohérents avec le schéma
    df["incident_precedent"] = to_bool(df["incident_precedent"])
    df["decision_octroi"] = df["decision_octroi"].astype(bool)
    df["score_credit"] = df["score_credit"].round().astype("Int64")
    df["anciennete_emploi_mois"] = df["anciennete_emploi_mois"].round().astype("Int64")
    return df


# ---------------------------------------------------------------------------
# 2. DIMENSIONS
# construit les 4 dimensions avec drop_duplicates() et des clés techniques de 1 à n.
# ---------------------------------------------------------------------------
def construire_dimensions(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    dim_client = build_dimension(df, COLS_CLIENT, "client_key").rename(
        columns={"id_dossier": "id_dossier_source"}
    )
    dim_situation = build_dimension(df, COLS_SITUATION, "situation_key")
    dim_historique = build_dimension(df, COLS_HISTORIQUE, "historique_key")

    dates = pd.to_datetime([DATE_DEMANDE])
    dim_date = pd.DataFrame(
        {
            "date_key": [int(d.strftime("%Y%m%d")) for d in dates],  # ex: 20261201
            "date_complete": dates.date,
            "annee": dates.year,
            "mois": dates.month,
            "jour": dates.day,
        }
    )

    return {
        "dim_client": dim_client,
        "dim_situation_pro": dim_situation,
        "dim_historique_financier": dim_historique,
        "dim_date": dim_date,
    }


# ---------------------------------------------------------------------------
# 3. TABLE DE FAITS (jointure de réconciliation)
# Il fait la jointure de réconciliation avec merge(..., validate="many_to_one"), 
# puis des contrôles (pas de lignes dupliquées, pas de clé manquante).
# ---------------------------------------------------------------------------
def construire_faits(df: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    n = len(df)
    fact = df.copy()

    # Clé date : une seule date pour tout le lot
    fact["date_key"] = int(dims["dim_date"]["date_key"].iloc[0])

    # client : jointure sur l'identifiant source
    fact = fact.merge(
        dims["dim_client"][["client_key", "id_dossier_source"]],
        left_on="id_dossier",
        right_on="id_dossier_source",
        how="left",
        validate="many_to_one",
    )

    # situation / historique : jointure sur toutes les colonnes de la dimension
    # (pandas fait correspondre NaN avec NaN dans un merge, donc les valeurs manquantes sont OK)
    fact = fact.merge(
        dims["dim_situation_pro"], on=COLS_SITUATION, how="left", validate="many_to_one"
    )
    fact = fact.merge(
        dims["dim_historique_financier"], on=COLS_HISTORIQUE, how="left", validate="many_to_one"
    )

    # Contrôles de réconciliation
    cles = ["date_key", "client_key", "situation_key", "historique_key"]
    assert len(fact) == n, f"Duplication de lignes pendant les jointures ({n} -> {len(fact)})"
    assert not fact[cles].isna().any().any(), "Clés manquantes après jointure"

    # id_dossier (PK entière de la table de faits) : numéro séquentiel.
    # L'identifiant texte d'origine est conservé dans dim_client.id_dossier_source.
    fact = fact[cles + COLS_MESURES].copy()
    fact.insert(0, "id_dossier", range(1, len(fact) + 1))
    return fact


# ---------------------------------------------------------------------------
# 4. INJECTION
# ---------------------------------------------------------------------------
def main():
    
    engine = create_engine(
        DB_URL.set(password=getpass("Mot de passe PostgreSQL : "))
    )
    
    # Importe init_db depuis schema_star.py
    init_db(engine)  # crée les tables si elles n'existent pas

    # 1. Lisez le fichier Parquet avec Pandas.
    df = charger_et_preparer()
        
    # 2. Découpez le DataFrame pour peupler successivement les tables de dimensions, en générant les clés techniques uniques.
    dims = construire_dimensions(df)
    
    # 3. Réalisez la jointure de réconciliation pour mapper les clés techniques dans la table de faits fct_demandes_credit.
    fact = construire_faits(df, dims)


    # 4. Injectez les données en base avec df.to_sql(..., con=engine, if_exists='append', index=False).
    with engine.begin() as con:  # une seule transaction : tout ou rien
        # Garde-fou anti-doublon : on refuse de recharger sur une base déjà remplie
        deja = con.execute(text("SELECT COUNT(*) FROM fct_demandes_credit")).scalar()
        if deja:
            raise RuntimeError(
                f"fct_demandes_credit contient déjà {deja} lignes. "
                "Videz les tables (TRUNCATE ... CASCADE) avant de relancer."
            )

        # Dimensions d'abord (les FK de la table de faits en dépendent)
        for nom, dim in dims.items():
            dim.to_sql(nom, con=con, if_exists="append", index=False)
            print(f"[OK] {nom:<26} {len(dim):>5} lignes")

        # Table de faits ensuite (dépend des dimensions)
        fact.to_sql("fct_demandes_credit", con=con, if_exists="append", index=False)
        print(f"[OK] {'fct_demandes_credit':<26} {len(fact):>5} lignes")

    print("[OK] Ingestion terminée")


if __name__ == "__main__":
    main()