import os
import time
import json
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("JOOBLE_API_KEY")
URL = f"https://jooble.org/api/{API_KEY}"

# --- Paramètres de la collecte ---
MOTS_CLES_NATIONAUX = [
    "data analyst", "data scientist", "data engineer", "intelligence artificielle",
    "machine learning", "business intelligence", "data visualisation", "BI analyst",
    "analyste de données", "ingénieur data", "scientifique des données",
    "analyste business intelligence", "Python data", "SQL data", "Power BI",
    "Tableau software", "AWS data", "Azure data", "Spark data", "data analyst alternance",
]

# Pour les villes, on garde les mots-clés les plus importants (sinon trop d'appels)
MOTS_CLES_PAR_VILLE = [
    "data analyst", "data scientist", "data engineer",
    "intelligence artificielle", "machine learning",
]

VILLES = [
    "Paris", "Lyon", "Toulouse", "Nantes", "Lille",
    "Bordeaux", "Marseille", "Rennes", "Grenoble", "Strasbourg",
]

PAGES_MAX = 5      # nombre maximum de pages par recherche
PAUSE = 0.5        # pause (en secondes) entre deux appels


class QuotaDepasse(Exception):
    """Erreur levée quand Jooble répond 429 (trop de requêtes)."""
    pass


def rechercher_offres(mots_cles, lieu="France", page=1):
    """Interroge l'API Jooble. N'affiche JAMAIS l'URL (elle contient la clé)."""
    corps_requete = {"keywords": mots_cles, "location": lieu, "page": page}
    try:
        reponse = requests.post(URL, json=corps_requete, timeout=30)
    except requests.exceptions.RequestException as erreur:
        # type(erreur).__name__ donne juste le nom de l'erreur, sans l'URL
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
    Renvoie (nombre de nouvelles offres, nombre d'appels effectués)."""
    nouvelles = 0
    appels = 0
    for page in range(1, PAGES_MAX + 1):
        resultats = rechercher_offres(mots_cles, lieu, page)
        appels += 1
        offres = resultats.get("jobs", [])

        if page == 1:
            total_annonce = resultats.get("totalCount", "?")
            print(f"'{mots_cles}' à {lieu} : {total_annonce} offres annoncées")

        if not offres:
            break

        for offre in offres:
            id_offre = offre.get("id")
            if id_offre not in offres_uniques:
                # On note la ville seulement si la recherche était faite sur une ville
                offre["ville_recherche"] = lieu if lieu != "France" else None
                offres_uniques[id_offre] = offre
                nouvelles += 1

        time.sleep(PAUSE)

    print(f"   → {nouvelles} nouvelles offres")
    return nouvelles, appels


if __name__ == "__main__":
    offres_uniques = {}
    total_appels = 0

    try:
        # 1) D'abord par ville, pour conserver l'information de localisation
        print("=== Recherches par ville ===")
        for ville in VILLES:
            for mots_cles in MOTS_CLES_PAR_VILLE:
                nouvelles, appels = collecter(mots_cles, ville, offres_uniques)
                total_appels += appels

        # 2) Puis au niveau national, pour compléter
        print("\n=== Recherches nationales ===")
        for mots_cles in MOTS_CLES_NATIONAUX:
            nouvelles, appels = collecter(mots_cles, "France", offres_uniques)
            total_appels += appels

    except QuotaDepasse:
        print("\n⛔ Quota Jooble atteint (erreur 429) : arrêt des appels.")
        print("   Les offres déjà collectées sont quand même sauvegardées.")

    avec_ville = sum(1 for o in offres_uniques.values() if o.get("ville_recherche"))
    print(f"\nAppels effectués : {total_appels}")
    print(f"Total après dédoublonnage : {len(offres_uniques)} offres uniques")
    print(f"Dont {avec_ville} avec une ville connue")

    with open("offres_brutes.json", "w", encoding="utf-8") as f:
        json.dump(list(offres_uniques.values()), f, ensure_ascii=False, indent=2)

    print("Fichier offres_brutes.json créé avec succès.")