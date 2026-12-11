# DATASHEET FOR DATASET — Pipeline Médical Médaillon & RAG Hybride (Brief 8)

> 📌 **Document vivant (à compléter du Jour 1 jusqu'au rendu final)**  
> Conformément aux attendus **C2 (Niveau 2)** et **C3 (Niveau 3 — niveau jury)** ainsi qu'au **Règlement Européen sur l'IA (EU AI Act)**, ce document trace l'ensemble du cycle de vie de vos données : de l'audit initial Bronze jusqu'à la couche Gold PostgreSQL + `pgvector`.

---

## 1. Identification & Contexte Métier (Jour 1 — Cadrage C1)
- **Auteur(s)** : *(À compléter)*
- **Date de création / Dernière mise à jour** : *(À compléter)*
- **Finalité métier** : Préparation multi-sources (3 laboratoires européens + 3 protocoles médicaux SOP) pour un futur modèle ML de pré-triage (`alerte_clinique`) et un assistant RAG Hybride d'aide au pré-diagnostic.
- **Classification réglementaire** :
  - **RGPD** : Données de santé = données sensibles (**Article 9 RGPD**).
  - **EU AI Act** : Système d'aide au pré-diagnostic médical = **IA à Haut Risque** (supervision humaine obligatoire, non-substitution au médecin).

---

## 2. Inventaire & Audit de la Couche BRONZE (Jour 1)
> *À remplir dès l'ouverture des 3 CSV bruts et du fichier texte des protocoles.*

| Source Bronze | Format | Nb lignes / taille | Problèmes identifiés (unités, NULL, outliers, doublons, PII) |
| :--- | :--- | :--- | :--- |
| `data/bronze/files/analyses_france.csv` | CSV | *(À compléter)* | *(À compléter)* |
| `data/bronze/files/analyses_allemagne.csv` | CSV | *(À compléter)* | *(À compléter)* |
| `data/bronze/files/analyses_royaume_uni.csv` | CSV | *(À compléter)* | *(À compléter)* |
| `data/bronze/protocoles_medicaux_bruts.txt` | TXT → 3 MD | *(À compléter)* | *(À compléter)* |

- **Distribution initiale de la variable cible `alerte_clinique`** : *(À compléter : nb de `0`, nb de `1`, % classe minoritaire -> justifier le besoin futur de SMOTE)*.
- **Prompt utilisé pour convertir le `.txt` en 3 SOPs Markdown Bronze** : *(À consigner brièvement)*.

---

## 3. Journal des Transformations SILVER (Nettoyage, Imputation, RGPD & Fairness)
> *À remplir au fil du notebook `01_bronze_to_silver.ipynb`.*

### 3.1 Règles Qualité appliquées (d'après `SOP-MED-03`)
- **Doublons exacts supprimés** : *(À compléter)*
- **Conversions d'unités effectuées** :
  - Taille (`mm` / `m` → `cm`) : *(nb valeurs converties)*
  - Poids (`g` → `kg`) : *(nb valeurs converties)*
  - Tension (`cmHg` → `mmHg`) : *(nb valeurs converties)*
  - Glycémie (`mg/dL` éventuels → `g/L`) : *(nb valeurs converties / invalidées)*
- **Valeurs physiologiquement impossibles invalidées en `NaN`** : *(âge, taille, poids, glycémie, tension, hémoglobine)*
- **Détection multivariée (`IsolationForest`)** : *(nb d'anomalies multivariées flaguées dans `anomalie_multivariee` — expliquer pourquoi on flaggue plutôt que de supprimer aveuglément des cas cliniques extrêmes !)*
- **Stratégie d'imputation (`KNNImputer` / `IterativeImputer` + `genre`)** : *(justifier le choix par rapport à une simple moyenne, et préciser comment `genre` manquant a été récupéré par historique patient puis encodé `INCONNU`)*.

### 3.2 Conformité RGPD, Éthique & Audit de Biais (`C2 Niv 2`)
- **Pseudonymisation** : Comment `nom` et `prenom` ont été remplacés par `patient_hash` (SHA-256 salé) puis supprimés de Silver et Gold.
  - En l'absence d'identifiant patient fiable, le notebook prévoit temporairement un `visite_id` aléatoire par ligne et la suppression de `nom` et `prenom`. Il change à chaque réexécution et ne permet pas de relier les visites. Cette solution ne satisfait pas l'exigence `patient_hash` de SOP-MED-02 ; un identifiant patient fiable reste nécessaire.
- **Traitement éthique de `nationalite`** : Pourquoi elle est **exclue** des features ML et de la Vue IA, et cantonnée à `dim_laboratoires` (audit qualité technique).
- **Résultats de l'audit Fairness (`Fairlearn`)** :
  - Taux d'alerte clinique par `genre` (`F` vs `H`), **Disparate Impact Ratio (DIR)**, et analyse des écarts observés.
  - Impact de **SMOTE** sur le Recall de la classe minoritaire (`alerte_clinique = 1`) — pourquoi un Faux Négatif est critique en médecine.

### 3.3 Découpage des SOPs en Silver
- Nombre total de chunks générés dans `data/silver/sops_chunks.json` (par SOP), paramètres `chunk_size` / `chunk_overlap`, et métadonnées conservées (`sop_id`, `article`, `categorie`, `version`).

---

## 4. Architecture & Justification de la Couche GOLD (Rendu Final — `C3 Niv 3`)
> *À remplir au fil du notebook `02_silver_to_gold_bdd.ipynb`.*

- **Justification du choix de stockage (`PostgreSQL + pgvector` + index HNSW)** : *(Pourquoi une base unifiée ACID + vecteurs plutôt que des fichiers plats ou une base vectorielle séparée ?)*
- **Schéma en Étoile retenu** :
  - `dim_patients` : *(nb lignes)*
  - `dim_laboratoires` : *(nb lignes)*
  - `fact_analyses` : *(nb lignes)*
  - `med_sop_documents` & `med_sop_chunks` : *(nb documents / nb vecteurs 384 dim)*
- **Rôle de la Vue SQL `vw_ia_bilan_patient`** : *(Expliquer comment la vue masque les jointures du Schéma en Étoile et garantit par construction l'absence de `nom`, `prenom` et `nationalite` côté IA/RAG).*
- **Limites connues & Recommandations avant mise en production** : *(Données synthétiques, supervision médicale obligatoire, suivi futur du drift en Module 6, chiffrement du sel de hachage).*
