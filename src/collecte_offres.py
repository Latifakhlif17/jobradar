import os
import time
import json
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("JOOBLE_API_KEY")
# Domaine FRANÇAIS : la clé est liée à ce domaine (jooble.org renvoie 403)
URL = f"https://fr.jooble.org/api/{API_KEY}"

# --- Budget : Jooble autorise 100 appels par jour ---
BUDGET_APPELS = 90        # on garde 10 appels de marge pour les tests
PAGES_MAX = 2             # pages par recherche
PAUSE = 0.5               # pause (en secondes) entre deux appels

MOTS_CLES_PAR_VILLE = ["data analyst", "data scientist", "data engineer"]

VILLES = ["Paris", "Lyon", "Toulouse", "Nantes", "Lille", "Bordeaux", "Marseille", "Rennes"]

MOTS_CLES_NATIONAUX = [
    "data analyst", "data scientist", "data engineer", "intelligence artificielle",
    "machine learning", "business intelligence", "data visualisation", "BI analyst",
    "analyste de données", "ingénieur data", "scientifique des données",
    "analyste business intelligence", "Python data", "SQL data", "Power BI",
    "Tableau software", "AWS data", "Azure data", "Spark data", "data analyst alternance",
]

appels_effectues = 0      # compteur global du nombre d'appels


class QuotaDepasse(Exception):
    """Jooble a répondu 429 (trop de requêtes)."""
    pass


class BudgetAtteint(Exception):
    """On a atteint notre propre limite d'appels pour aujourd'hui."""
    pass


def rechercher_offres(mots_cles, lieu="France", page=1):
    """Interroge l'API Jooble. N'affiche JAMAIS l'URL (elle contient la clé)."""
    global appels_effectues
    if appels_effectues >= BUDGET_APPELS:
        raise BudgetAtteint()
    appels_effectues += 1

    corps_requete = {"keywords": mots_cles, "location": lieu, "page": page}
    try:
        reponse = requests.post(URL, json=corps_requete, timeout=30)
    except requests.exceptions.RequestException as erreur:
        print(f"   ⚠️ Erreur réseau pour '{mots_cles}' à {lieu} (page {page}) : {type(erreur).__name__}")
        return {}

    if reponse.status_code == 429:
        raise QuotaDepasse()

    if not reponse.ok:
        print(f"   ⚠️ Erreur HTTP {reponse.status_code} pour '{mots_cles}' à {lieu} (page {page})")
        return {}

    return reponse.json()


def collecter(mots_cles, lieu, offres_uniques):
    """Parcourt les pages d'une recherche et ajoute les nouvelles offres.
    Renvoie le nombre de nouvelles offres."""
    nouvelles = 0
    for page in range(1, PAGES_MAX + 1):
        resultats = rechercher_offres(mots_cles, lieu, page)
        offres = resultats.get("jobs", [])

        if page == 1:
            print(f"'{mots_cles}' à {lieu} : {resultats.get('totalCount', '?')} offres annoncées")

        if not offres:
            break

        for offre in offres:
            id_offre = offre.get("id")
            if id_offre not in offres_uniques:
                offre["ville_recherche"] = lieu if lieu != "France" else None
                offres_uniques[id_offre] = offre
                nouvelles += 1

        time.sleep(PAUSE)

    print(f"   → {nouvelles} nouvelles offres")
    return nouvelles


if __name__ == "__main__":
    offres_uniques = {}

    try:
        print("=== Recherches par ville ===")
        for ville in VILLES:
            for mots_cles in MOTS_CLES_PAR_VILLE:
                collecter(mots_cles, ville, offres_uniques)

        print("\n=== Recherches nationales ===")
        for mots_cles in MOTS_CLES_NATIONAUX:
            collecter(mots_cles, "France", offres_uniques)

    except QuotaDepasse:
        print("\n⛔ Quota Jooble atteint (erreur 429) : arrêt des appels.")
    except BudgetAtteint:
        print(f"\n🛑 Budget de {BUDGET_APPELS} appels atteint : arrêt volontaire.")

    print(f"\nAppels effectués : {appels_effectues} / {BUDGET_APPELS}")
    print(f"Total après dédoublonnage : {len(offres_uniques)} offres uniques")

    with open("offres_brutes.json", "w", encoding="utf-8") as f:
        json.dump(list(offres_uniques.values()), f, ensure_ascii=False, indent=2)

    print("Fichier offres_brutes.json créé avec succès.")