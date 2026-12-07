# Datasheet for Dataset — Modèle Standard (Gebru et al., 2021\)

> **Référence** : Gebru, T., Morgenstern, J., Vecchione, B., Vaughan, J. W., Wallach, H., Daumé III, H., & Crawford, K. (2021). *Datasheets for Datasets*. Communications of the ACM, 64(12), 86-92.  
> **Objectif** : Documenter la traçabilité, la représentativité, les biais potentiels, les droits d'usage et la gouvernance d'un jeu de données destiné à l'IA/ML (conformité AI Act & RGPD).

---

## 1\. Motivation (Motivation)

* **Pourquoi ce jeu de données a-t-il été créé ?**  
  *(Ex. : Entraîner un modèle pour automatiser la décision d'éligibilité à un aménagement de peine sous surveillance électronique (bracelet).)*  
* **Qui l'a créé ?**  
  *(Compas.)*  
* **Qui a financé la création du jeu de données ?**  
  *(?)*  
* **Autres remarques sur la motivation :**  
  *(?)*

---

## 2\. Composition (Composition)

* **Que représentent les instances du dataset ?**  
  *(Ex. : Chaque ligne représente une évaluation du risque de récidive pénale.)*  
* **Combien d'instances contient le dataset ?**  
  *(Nombre total d'enregistrements: 7214)*  
* **Le dataset est-il un échantillon d'un ensemble plus large ?**  
  *(Non?)*  
* **Quelles sont les caractéristiques (features) de chaque instance ?**  
  *(variable cible `y`: two_year_recid)*  
* **Y a-t-il des données manquantes ? Si oui, comment sont-elles représentées et réparties ?**  
  *Valeurs manquantes pour certains cas de récidive ou récidive violente (charge description, case number, date)*  
* **Les relations entre les instances sont-elles explicitées ?**  
  *Une ligne par dossier/prévenu*  
* **Y a-t-il des splits officiels (train / dev / test) ?**  
  *(Ratios, clé de partitionnement pour éviter les fuites de données, par exemple pas de même client dans train et test.) ?*  
* **Y a-t-il des erreurs, du bruit ou des redondances connus ?**  
  **  
* **Le dataset est-il autosuffisant ou dépend-il de ressources externes ?**  
  *autosuffisant*  
* **Le dataset contient-il des données confidentielles, sensibles ou protégées (RGPD art. 9 & 10\) ?**  
  *Sexe, âge, casier judiciaire*  
* **Le dataset contient-il des données identifiantes ou réidentifiables (PII) ?**  
  *Noms, prénoms*

---

## 3\. Processus de Collecte (Collection Process)

* **Comment les données ont-elles été collectées ou générées ?**  
  *(?.)*  
* **Quels mécanismes ont été utilisés pour collecter les données ?**  
  *(?.)*  
* **Qui a été impliqué dans la collecte et comment ont-ils été rémunérés/informés ?**  
  *(?.)*  
* **Sur quelle période temporelle les données ont-elles été collectées ?**  
  *(2013-2014)*  
* **Y a-t-il eu un échantillonnage ou un filtrage des données sources ?**  
  *(Non, présence de données même si demandes complètes)*  
* **Le consentement préalable des personnes a-t-il été recueilli ?**  
  *(?)*  
* **Un mécanisme de notification ou d'information a-t-il été mis en place ?**  
  *(?)*  
* **Une analyse d'impact sur la protection des données (AIPD / DPIA) a-t-elle été menée ?**  
  *(?)*

---

## 4\. Prétraitement, Nettoyage et Étiquetage (Preprocessing / Cleaning / Labeling)

* **Quels prétraitements ou transformations ont été appliqués ?**  
  *(Nettoyage de texte, normalisation, suppression de colonnes.)*  
* **La "vérité terrain" (label `y`) est-elle brute ou dérivée ?**  
  *(`two_year_recid` correspond à une nouvelle condamnation suivant les deux ans après la sortie de prison)*  
* **Qui a labellisé ou validé les étiquettes ?**  
  *(?)*  
* **Quelle est la qualité / cohérence de la labellisation ?**  
  *(?)*  
* **Les données sources brutes sont-elles conservées et accessibles ?**  
  *(?)*  
* **Le code de prétraitement est-il versionné et reproductible ?**  
  *(?)*

---

## 5\. Utilisations Prévues et Usages Non Recommandés (Uses)

* **Quels sont les cas d'usage prévus et validés pour ce dataset ?**  
  *(Entraînement de modèles de classification binaire pour la décision d'éligibilité à un aménagement de peine)*  
* **Le dataset a-t-il déjà été utilisé dans des travaux ou produits antérieurs ?**  
  *(?.)*  
* **Quels sont les usages explicitement NON recommandés ou dangereux (Out-of-scope) ?**  
  *(Prise de décision automatique sans recours humain)*  
* **Quelles sont les limites de représentativité et les biais connus ?**  
  *(Sous-représentation des femmes ou de personnes issues de certains quartiers)*

---

## 6\. Distribution et Accès (Distribution)

* **Le dataset est-il public, restreint ou confidentiel ?**  
  *(Niveau de classification sécurité de l'entreprise : Confidentiel?.)*  
* **Comment et par qui le dataset peut-il être obtenu ?**  
  *(?)*  
* **Sous quelle licence ou quelles conditions d'utilisation est-il distribué ?**  
  *(?)*  
* **Y a-t-il des restrictions d'exportation ou de localisation des données ?**  
  *(Données hébergées obligatoirement dans l'Union Européenne conformément au RGPD.)*  
* **Date de première mise à disposition et version actuelle :**  
  *(?)*

---

## 7\. Maintenance et Gouvernance (Maintenance)

* **Qui est responsable de la maintenance du dataset ?**  
  *(?)*  
* **Le dataset sera-t-il mis à jour ? Si oui, à quelle fréquence et comment ?**  
  *(?)*  
* **Comment les utilisateurs peuvent-ils signaler des erreurs ou des biais constatés ?**  
  *(?)*  
* **Quelle est la politique en cas de demande d'effacement ou de rectification (droit à l'oubli RGPD) ?**  
  *(?)*  
* **Politique d'obsolescence (Sunset / Deprecation policy) :**  
  *(?)*

---

## 8\. Synthèse des Contrôles d'Équité & Conformité (Fairness & Compliance Checklist)

| Contrôle | Statut (Oui / Non / Partiel) | Détails / Mesures d'atténuation |
| :---- | :---: | :---- |
| **Variables sensibles identifiées** |  | *(ex. `sexe`, `age`, `race` répertoriés)* |
| **Variables proxies auditées** |  | *(ex. corrélation avec `situation_logement`, `statut_marital`)* |
| **Audit des disparités de sous-groupes (DIR, ${\Delta }_{DP}$, ${\Delta }_{EO}$)** |  | *(ex. rapport d'audit Fairness annexé)* |
| **Représentativité par classe cible** |  | *(ex. équilibre accord / refus documenté)* |
| **Conformité RGPD & AI Act (Système à haut risque)** |  | *(ex. registre des traitements à jour, traçabilité garantie)* |

&nbsp;