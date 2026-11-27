# Stockage Pivot Apache Parquet & Ingestion Batch dans PostgreSQL
# ●	Lisez le fichier Parquet avec Pandas.
# ●	Découpez le DataFrame pour peupler successivement les tables de dimensions, en générant les clés techniques uniques.
# ●	Réalisez la jointure de réconciliation pour mapper les clés techniques dans la table de faits fct_demandes_credit.
# ●	Injectez les données en base avec df.to_sql(..., con=engine, if_exists='append', index=False).

"""
Ingestion batch : fichier Parquet -> schéma en étoile PostgreSQL.

Étapes :
1. Lecture du Parquet avec Pandas.
2. Découpage en dimensions + génération des clés techniques (surrogate keys).
3. Jointure de réconciliation pour mapper les clés dans la table de faits.
4. Injection avec df.to_sql(..., if_exists='append', index=False).

Hypothèse sur les colonnes du Parquet (à adapter dans COLONNES_* si besoin) :
id_dossier, date_demande, age, sexe, statut_marital, nationalite,
situation_logement, anciennete_emploi_mois, type_contrat, revenu_mensuel,
epargne_globale, nb_credits_actifs, incident_precedent,
montant_demande, duree_mois, taux_endettement, score_credit, decision_octroi
"""

import sys

import pandas as pd
from sqlalchemy import create_engine, text

from models import init_db  # le fichier contenant votre schéma (adaptez le nom du module)

PARQUET_PATH = "data/demandes_credit.parquet"
DB_URL = "postgresql:///ma_base_Brief06"

COL_DATE_SOURCE = "date_demande"

COLONNES_CLIENT = ["age", "sexe", "statut_marital", "nationalite"]
COLONNES_SITUATION = ["situation_logement", "anciennete_emploi_mois", "type_contrat", "revenu_mensuel"]
COLONNES_HISTORIQUE = ["epargne_globale", "nb_credits_actifs", "incident_precedent"]
COLONNES_MESURES = ["montant_demande", "duree_mois", "taux_endettement", "score_credit", "decision_octroi"]


def verifier_colonnes(df: pd.DataFrame) -> None:
    attendues = (
        ["id_dossier", COL_DATE_SOURCE]
        + COLONNES_CLIENT + COLONNES_SITUATION + COLONNES_HISTORIQUE + COLONNES_MESURES
    )
    manquantes = [c for c in attendues if c not in df.columns]
    if manquantes:
        sys.exit(f"[ERREUR] Colonnes absentes du Parquet : {manquantes}\nColonnes présentes : {list(df.columns)}")


def construire_dimension(df: pd.DataFrame, colonnes: list[str], cle: str) -> pd.DataFrame:
    """Valeurs distinctes + clé technique séquentielle (1..n)."""
    dim = df[colonnes].drop_duplicates().reset_index(drop=True)
    dim.insert(0, cle, dim.index + 1)
    return dim


def main() -> None:
    # ------------------------------------------------------------------ 1. LECTURE
    df = pd.read_parquet(PARQUET_PATH)
    print(f"[INFO] {len(df)} lignes lues depuis {PARQUET_PATH}")
    verifier_colonnes(df)

    df[COL_DATE_SOURCE] = pd.to_datetime(df[COL_DATE_SOURCE])
    df["revenu_mensuel"] = df["revenu_mensuel"].round(2)
    df["epargne_globale"] = df["epargne_globale"].round(2)
    df["incident_precedent"] = df["incident_precedent"].astype(bool)
    df["decision_octroi"] = df["decision_octroi"].astype(bool)

    # ------------------------------------------------------------------ 2. DIMENSIONS
    # dim_client : un candidat par dossier -> on garde id_dossier comme id_dossier_source
    dim_client = df[["id_dossier"] + COLONNES_CLIENT].drop_duplicates(subset="id_dossier").reset_index(drop=True)
    dim_client = dim_client.rename(columns={"id_dossier": "id_dossier_source"})
    dim_client.insert(0, "client_key", dim_client.index + 1)

    dim_situation = construire_dimension(df, COLONNES_SITUATION, "situation_key")
    dim_historique = construire_dimension(df, COLONNES_HISTORIQUE, "historique_key")

    # dim_date : clé "intelligente" AAAAMMJJ
    dates = df[COL_DATE_SOURCE].dt.normalize().drop_duplicates().sort_values()
    dim_date = pd.DataFrame({
        "date_key": dates.dt.strftime("%Y%m%d").astype(int),
        "date_complete": dates.dt.date,
        "annee": dates.dt.year,
        "mois": dates.dt.month,
        "jour": dates.dt.day,
    }).reset_index(drop=True)

    # ------------------------------------------------------------------ 3. RÉCONCILIATION
    fct = df.copy()
    fct["date_key"] = fct[COL_DATE_SOURCE].dt.strftime("%Y%m%d").astype(int)

    fct = fct.merge(
        dim_client[["client_key", "id_dossier_source"]],
        left_on="id_dossier", right_on="id_dossier_source", how="left",
    )
    fct = fct.merge(dim_situation, on=COLONNES_SITUATION, how="left")
    fct = fct.merge(dim_historique, on=COLONNES_HISTORIQUE, how="left")

    cles = ["date_key", "client_key", "situation_key", "historique_key"]
    if fct[cles].isna().any().any():
        sys.exit("[ERREUR] Réconciliation incomplète : des clés techniques sont nulles.")

    fct = fct[["id_dossier"] + cles + COLONNES_MESURES]

    # ------------------------------------------------------------------ 4. INJECTION
    engine = create_engine(DB_URL)
    init_db(engine)

    with engine.begin() as conn:  # transaction unique : tout ou rien
        # Ordre : dimensions d'abord, puis faits (contraintes FK)
        dim_date.to_sql("dim_date", con=conn, if_exists="append", index=False)
        dim_client.to_sql("dim_client", con=conn, if_exists="append", index=False)
        dim_situation.to_sql("dim_situation_pro", con=conn, if_exists="append", index=False)
        dim_historique.to_sql("dim_historique_financier", con=conn, if_exists="append", index=False)
        fct.to_sql("fct_demandes_credit", con=conn, if_exists="append", index=False)

        # Les clés ont été insérées explicitement : on resynchronise les séquences
        # SERIAL pour que les futurs INSERT ne provoquent pas de doublons.
        for table, cle in [
            ("dim_client", "client_key"),
            ("dim_situation_pro", "situation_key"),
            ("dim_historique_financier", "historique_key"),
        ]:
            conn.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{table}', '{cle}'), "
                f"(SELECT COALESCE(MAX({cle}), 1) FROM {table}))"
            ))

    print(
        f"[OK] dim_date={len(dim_date)}, dim_client={len(dim_client)}, "
        f"dim_situation_pro={len(dim_situation)}, dim_historique_financier={len(dim_historique)}, "
        f"fct_demandes_credit={len(fct)}"
    )


if __name__ == "__main__":
    main()