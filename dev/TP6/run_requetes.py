"""Execute les analyses et exporte SQL + resultats dans validation_queries.sql.

Le montant emprunte correspond aux demandes accordees.
L'endettement est stocke en ratio : 0.35 signifie 35 %.
"""

from datetime import datetime
from getpass import getpass
from pathlib import Path

import pandas as pd
from schema_star import (
    DimClient,
    DimHistoriqueFinancier,
    DimSituationPro,
    FactDemandeCredit,
)
from sqlalchemy import URL, case, create_engine, func, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

SQL_PATH = Path(__file__).with_name("validation_queries.sql")


def construire_requetes():
    tranche_age = case(
        (DimClient.age < 18, "Moins de 18 ans"),
        (DimClient.age < 25, "18-24 ans"),
        (DimClient.age < 35, "25-34 ans"),
        (DimClient.age < 45, "35-44 ans"),
        (DimClient.age < 55, "45-54 ans"),
        (DimClient.age < 65, "55-64 ans"),
        else_="65 ans et plus",
    )
    octroi = case((FactDemandeCredit.decision_octroi.is_(True), 1), else_=0)
    montant_accorde = case(
        (FactDemandeCredit.decision_octroi.is_(True), FactDemandeCredit.montant_demande),
        else_=0,
    )
    endettement = case(
        (FactDemandeCredit.taux_endettement > 0.35, "> 35 %"),
        else_="<= 35 %",
    )
    incident = case(
        (DimHistoriqueFinancier.incident_precedent.is_(True), 1),
        else_=0,
    )

    return [
        (
            "1. Octroi et montant emprunte par tranche d'age",
            select(
                tranche_age.label("tranche_age"),
                func.count().label("nb_demandes"),
                func.round(100 * func.avg(octroi), 2).label("taux_octroi_pct"),
                func.sum(montant_accorde).label("montant_total_emprunte"),
            )
            .select_from(FactDemandeCredit)
            .join(DimClient, FactDemandeCredit.client_key == DimClient.client_key)
            .group_by(tranche_age)
            .order_by(func.min(DimClient.age)),
        ),
        (
            "2. Score de credit moyen par logement et contrat",
            select(
                DimSituationPro.situation_logement,
                DimSituationPro.type_contrat,
                func.count().label("nb_demandes"),
                func.round(func.avg(FactDemandeCredit.score_credit), 2).label(
                    "score_credit_moyen"
                ),
            )
            .select_from(FactDemandeCredit)
            .join(
                DimSituationPro,
                FactDemandeCredit.situation_key == DimSituationPro.situation_key,
            )
            .group_by(DimSituationPro.situation_logement, DimSituationPro.type_contrat)
            .order_by(DimSituationPro.situation_logement, DimSituationPro.type_contrat),
        ),
        (
            "3. Incidents precedents selon le seuil d'endettement",
            select(
                endettement.label("endettement"),
                func.count().label("nb_demandes"),
                func.sum(incident).label("nb_incidents_precedents"),
                func.round(100 * func.avg(incident), 2).label("taux_incidents_pct"),
            )
            .select_from(FactDemandeCredit)
            .join(
                DimHistoriqueFinancier,
                FactDemandeCredit.historique_key
                == DimHistoriqueFinancier.historique_key,
            )
            .group_by(endettement)
            .order_by(endettement),
        ),
    ]


def executer_requetes(engine):
    blocs = [
        "-- Validation analytique du schema en etoile",
        f"-- Execution : {datetime.now().isoformat(timespec='seconds')}",
        "-- Montant emprunte : demandes accordees uniquement.",
        "-- Taux affiches en pourcentage ; endettement stocke en ratio : seuil > 0.35.",
        "-- Les effectifs comptent les demandes, pas les clients distincts.",
    ]
    with Session(engine) as session:
        if not session.scalar(select(func.count()).select_from(FactDemandeCredit)):
            raise RuntimeError("La table de faits est vide. Executez d'abord l'ingestion.")

        for titre, stmt in construire_requetes():
            resultat = session.execute(stmt)
            tableau = pd.DataFrame(resultat.all(), columns=list(resultat.keys()))
            affichage = tableau.to_string(index=False)
            print(f"\n=== {titre} ===\n{affichage}")
            sql = str(
                stmt.compile(
                    dialect=postgresql.dialect(paramstyle="named"),
                    compile_kwargs={"literal_binds": True},
                )
            )
            blocs.extend(
                [
                    f"\n-- {titre}",
                    sql + ";",
                    "-- Resultat :",
                    *("-- " + ligne for ligne in affichage.splitlines()),
                ]
            )
    SQL_PATH.write_text("\n".join(blocs) + "\n", encoding="utf-8")
    print(f"\n[OK] Requetes et resultats enregistres dans {SQL_PATH}")


if __name__ == "__main__":
    url = URL.create(
        "postgresql+psycopg2",
        username="postgres",
        password=getpass("Mot de passe PostgreSQL : "),
        host="localhost",
        port=5432,
        database="ma_base_Brief06",
    )
    engine = create_engine(url)
    try:
        executer_requetes(engine)
    finally:
        engine.dispose()
