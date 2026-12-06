"""
ingestion_datamart.py

  1. Lecture du Parquet (Pandas)
  2. Construction des dimensions + génération des clés techniques
  3. Jointure de réconciliation pour récupérer les clés dans la table de faits
  4. Injection en base via df.to_sql(..., if_exists='append', index=False)
"""

from getpass import getpass
from pathlib import Path

import pandas as pd
from schema_definition import init_db
from sqlalchemy import URL, create_engine, text

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------
PQ_PATH = Path("../../data/recidive_penale_clean.parquet")
DB_URL = URL.create(
    "postgresql+psycopg2",
    username="postgres",
    host="localhost",
    port=5432,
    database="ma_base_Brief07",
)

# Valeurs "non applicable" posées pendant le nettoyage
DATE_INCONNUE = pd.Timestamp("1900-01-01")  # -> date_key = 0 dans dim_date
NON_REQUIS = "Non requis"  # -> infraction_key = 0 dans dim_infraction

# Colonnes de chaque dimension (clé naturelle = toutes les colonnes de la dimension)
COLS_PREVENU = ["id", "name", "sex", "dob", "age"]
COLS_HISTORIQUE = ["priors_count", "juv_fel_count", "juv_misd_count", "juv_other_count"]

# Rôles de dim_date : clé étrangère de la table de faits -> colonne source
ROLES_DATES = {
    "date_screening_key": "compas_screening_date",
    "date_infraction_key": "c_event_date",
    "date_entree_prison_key": "c_jail_in",
    "date_sortie_prison_key": "c_jail_out",
    "date_recidive_key": "r_offense_date",
    "date_recidive_violente_key": "vr_offense_date",
}

# Rôles de dim_infraction : clé étrangère -> (colonne degré, colonne description)
ROLES_INFRACTIONS = {
    "infraction_initiale_key": ("c_charge_degree", "c_charge_desc"),
    "infraction_recidive_key": ("r_charge_degree", "r_charge_desc"),
    "infraction_recidive_violente_key": ("vr_charge_degree", "vr_charge_desc"),
}

# Rôles de dim_niveau_risque : clé étrangère -> (colonne catégorie, colonne type d'évaluation)
ROLES_RISQUES = {
    "risque_recidive_key": ("score_text", "type_of_assessment"),
    "risque_violence_key": ("v_score_text", "v_type_of_assessment"),
}

COLS_CLES = (
    ["prevenu_key", "historique_key"]
    + list(ROLES_DATES)
    + list(ROLES_INFRACTIONS)
    + list(ROLES_RISQUES)
)

# id_dossier (PK de la table de faits) : on reprend la colonne "id" du fichier (unique).
# Le même "id" est conservé dans dim_prevenu.id_source.

# degre : lettres avant le chiffre ("(F3)" -> "F", "(MO3)" -> "MO") ; F = felony, M = misdemeanor,
#         CO / MO = infractions à un règlement (county / municipal ordinance).
# gravite : "(F3)" -> "F3". L'infraction initiale n'a que F / M : gravite = "Non précisé".


# ---------------------------------------------------------------------------
# OUTILS
# ---------------------------------------------------------------------------
def build_dimension(df: pd.DataFrame, colonnes: list[str], cle: str) -> pd.DataFrame:
    """Dédoublonne les colonnes de la dimension et génère la clé technique (1..n)."""
    dim = df[colonnes].drop_duplicates().reset_index(drop=True)
    dim.insert(0, cle, range(1, len(dim) + 1))
    return dim


def cle_date(serie: pd.Series) -> pd.Series:
    """Date -> clé AAAAMMJJ (ex : 20130814). La date 1900-01-01 (non applicable) devient 0."""
    jour = pd.to_datetime(serie).dt.normalize()
    cle = jour.dt.strftime("%Y%m%d").astype(int)
    return cle.where(jour != DATE_INCONNUE, 0)


def extraire_infraction(degre: pd.Series, description: pd.Series) -> pd.DataFrame:
    """Normalise degré / gravité / description (formats "F" ou "(F3)" ou "Non requis")."""
    brut = degre.astype(str).str.strip().str.strip("()")
    infraction = pd.DataFrame(
        {
            "degre": brut.str.extract(r"^([A-Za-z]+)", expand=False),
            "gravite": brut.where(brut.str.contains(r"\d"), "Non précisé"),
            "description": description.astype(str).str.strip(),
        }
    )
    non_requis = brut == NON_REQUIS
    infraction.loc[non_requis, ["degre", "gravite"]] = NON_REQUIS
    return infraction


# ---------------------------------------------------------------------------
# 1. LECTURE + PRÉPARATION
# Il lit le Parquet et convertit les types :
# is_recid, is_violent_recid, two_year_recid, event en booléens,
# days_b_screening_arrest et c_days_from_compas en entiers.
# ---------------------------------------------------------------------------
def charger_et_preparer(chemin: Path = PQ_PATH) -> pd.DataFrame:
    df = pd.read_parquet(chemin).reset_index(drop=True)
    print(f"[INFO] {len(df)} lignes lues depuis {chemin}")

    assert df["id"].is_unique, "La colonne id doit être unique (1 ligne = 1 prévenu)"
    assert not df.isna().any().any(), "Le fichier propre ne doit contenir aucun NaN"

    # Types cohérents avec le schéma
    for col in ["is_recid", "is_violent_recid", "two_year_recid", "event"]:
        df[col] = df[col].astype(bool)
    for col in ["days_b_screening_arrest", "c_days_from_compas"]:
        df[col] = df[col].astype(int)
    return df


# ---------------------------------------------------------------------------
# 2. DIMENSIONS
# construit les 5 dimensions avec drop_duplicates() et des clés techniques de 1 à n.
# dim_date et dim_infraction reçoivent en plus la ligne de clé 0 (non applicable).
# ---------------------------------------------------------------------------
def construire_dimensions(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    # dim_prevenu
    dim_prevenu = build_dimension(df, COLS_PREVENU, "prevenu_key").rename(
        columns={"id": "id_source", "name": "nom", "sex": "sexe", "dob": "date_naissance"}
    )
    dim_prevenu["date_naissance"] = pd.to_datetime(dim_prevenu["date_naissance"]).dt.date

    # dim_historique_judiciaire
    dim_historique = build_dimension(df, COLS_HISTORIQUE, "historique_key").rename(
        columns={
            "priors_count": "nb_antecedents",
            "juv_fel_count": "nb_crimes_mineur",
            "juv_misd_count": "nb_delits_mineur",
            "juv_other_count": "nb_autres_mineur",
        }
    )

    # dim_infraction : union des 3 rôles, dédoublonnée, avec la ligne 0 "Non requis"
    infractions = pd.concat(
        [extraire_infraction(df[deg], df[desc]) for deg, desc in ROLES_INFRACTIONS.values()]
    ).drop_duplicates()
    infractions = infractions[infractions["degre"] != NON_REQUIS].reset_index(drop=True)
    infractions.insert(0, "infraction_key", range(1, len(infractions) + 1))
    ligne_zero = pd.DataFrame(
        [{"infraction_key": 0, "degre": NON_REQUIS, "gravite": NON_REQUIS, "description": NON_REQUIS}]
    )
    dim_infraction = pd.concat([ligne_zero, infractions], ignore_index=True)

    # dim_niveau_risque : union des 2 rôles
    risques = pd.concat(
        [
            df[[cat, typ]].set_axis(["categorie", "type_evaluation"], axis=1)
            for cat, typ in ROLES_RISQUES.values()
        ]
    )
    dim_risque = build_dimension(risques, ["categorie", "type_evaluation"], "risque_key")

    # dim_date : tous les jours utilisés par les 6 rôles + la date 1900-01-01 (clé 0)
    jours = pd.concat(
        [pd.to_datetime(df[col]).dt.normalize() for col in ROLES_DATES.values()]
        + [pd.Series([DATE_INCONNUE])]
    )
    jours = jours.drop_duplicates().sort_values().reset_index(drop=True)
    dim_date = pd.DataFrame(
        {
            "date_key": cle_date(jours),
            "date_complete": jours.dt.date,
            "annee": jours.dt.year,
            "mois": jours.dt.month,
            "jour": jours.dt.day,
        }
    )

    return {
        "dim_prevenu": dim_prevenu,
        "dim_historique_judiciaire": dim_historique,
        "dim_infraction": dim_infraction,
        "dim_niveau_risque": dim_risque,
        "dim_date": dim_date,
    }


# ---------------------------------------------------------------------------
# 3. TABLE DE FAITS (jointure de réconciliation)
# Il fait la jointure de réconciliation avec merge(..., validate="many_to_one"),
# puis des contrôles (pas de lignes dupliquées, pas de clé manquante).
# ---------------------------------------------------------------------------
def construire_faits(df: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    n = len(df)
    fact = pd.DataFrame({"id_dossier": df["id"]})

    # prévenu : jointure sur l'identifiant source
    fact["prevenu_key"] = df[["id"]].merge(
        dims["dim_prevenu"][["prevenu_key", "id_source"]],
        left_on="id", right_on="id_source", how="left", validate="many_to_one",
    )["prevenu_key"]

    # historique : jointure sur toutes les colonnes de la dimension
    fact["historique_key"] = df[COLS_HISTORIQUE].merge(
        dims["dim_historique_judiciaire"].rename(
            columns={
                "nb_antecedents": "priors_count",
                "nb_crimes_mineur": "juv_fel_count",
                "nb_delits_mineur": "juv_misd_count",
                "nb_autres_mineur": "juv_other_count",
            }
        ),
        on=COLS_HISTORIQUE, how="left", validate="many_to_one",
    )["historique_key"]

    # dates : la clé est calculée directement (AAAAMMJJ, 0 si non applicable)
    for cle, colonne in ROLES_DATES.items():
        fact[cle] = cle_date(df[colonne])

    # infractions : un merge par rôle sur (degre, gravite, description)
    for cle, (deg, desc) in ROLES_INFRACTIONS.items():
        fact[cle] = extraire_infraction(df[deg], df[desc]).merge(
            dims["dim_infraction"], on=["degre", "gravite", "description"],
            how="left", validate="many_to_one",
        )["infraction_key"]

    # niveaux de risque : un merge par rôle sur (categorie, type_evaluation)
    for cle, (cat, typ) in ROLES_RISQUES.items():
        fact[cle] = df[[cat, typ]].set_axis(["categorie", "type_evaluation"], axis=1).merge(
            dims["dim_niveau_risque"], on=["categorie", "type_evaluation"],
            how="left", validate="many_to_one",
        )["risque_key"]

    # dimension dégénérée + mesures
    fact["numero_dossier"] = df["c_case_number"]
    fact["is_recid"] = df["is_recid"]
    fact["is_violent_recid"] = df["is_violent_recid"]
    fact["two_year_recid"] = df["two_year_recid"]
    fact["event"] = df["event"]
    fact["decile_score"] = df["decile_score"]
    fact["v_decile_score"] = df["v_decile_score"]
    fact["jours_screening_arrestation"] = df["days_b_screening_arrest"]
    fact["jours_infraction_screening"] = df["c_days_from_compas"]
    fact["debut_suivi"] = df["start"]
    fact["fin_suivi"] = df["end"]

    # Contrôles de réconciliation
    assert len(fact) == n, f"Duplication de lignes pendant les jointures ({n} -> {len(fact)})"
    assert not fact[COLS_CLES].isna().any().any(), "Clés manquantes après jointure"
    assert fact["id_dossier"].is_unique, "id_dossier doit être unique"
    fact[COLS_CLES] = fact[COLS_CLES].astype(int)

    # Intégrité référentielle : aucune clé orpheline
    for cle in ROLES_DATES:
        assert fact[cle].isin(dims["dim_date"]["date_key"]).all(), f"Clé orpheline : {cle}"
    return fact


# ---------------------------------------------------------------------------
# 4. INJECTION
# ---------------------------------------------------------------------------
def injecter(engine, dims: dict[str, pd.DataFrame], fact: pd.DataFrame) -> None:
    with engine.begin() as con:  # une seule transaction : tout ou rien
        # Garde-fou anti-doublon : on refuse de recharger sur une base déjà remplie
        deja = con.execute(text("SELECT COUNT(*) FROM fct_recidive")).scalar()
        if deja:
            raise RuntimeError(
                f"fct_recidive contient déjà {deja} lignes. "
                "Videz les tables (TRUNCATE ... CASCADE) avant de relancer."
            )

        # Dimensions d'abord (les FK de la table de faits en dépendent)
        for nom, dim in dims.items():
            dim.to_sql(nom, con=con, if_exists="append", index=False)
            print(f"[OK] {nom:<26} {len(dim):>5} lignes")

        # Table de faits ensuite (dépend des dimensions)
        fact.to_sql("fct_recidive", con=con, if_exists="append", index=False)
        print(f"[OK] {'fct_recidive':<26} {len(fact):>5} lignes")


def main():
    engine = create_engine(DB_URL.set(password=getpass("Mot de passe PostgreSQL : ")))

    # Importe init_db depuis schema_definition.py
    init_db(engine)  # crée les tables si elles n'existent pas

    # 1. Lisez le fichier Parquet avec Pandas.
    df = charger_et_preparer()

    # 2. Découpez le DataFrame pour peupler les dimensions, en générant les clés techniques uniques.
    dims = construire_dimensions(df)

    # 3. Réalisez la jointure de réconciliation pour mapper les clés techniques dans fct_recidive.
    fact = construire_faits(df, dims)

    # 4. Injectez les données en base (dimensions puis faits).
    injecter(engine, dims, fact)

    print("[OK] Ingestion terminée")


if __name__ == "__main__":
    main()
