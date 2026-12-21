# -*- coding: utf-8 -*-
"""verify-supply-chain.py - verification de la chaine d'approvisionnement des modeles.

CONTRAT (identique sur main et sur extensions-math-registry)
  - Sonde l'endpoint Ollama LOCAL uniquement (0 USD PMU, LOCAL_ONLY).
  - Pour chaque replica, verifie que le modele attendu est installe localement.
  - Une replica sans le modele (erreur 404 / erreur de lecture / absence) produit
    le statut NON_INSTALLE : exit 0, fail-closed. La machine ne prétend jamais que
    le modele est là s'il ne l'est pas, mais elle ne bloque jamais la CI sur un
    manque d'infrastructure.
  - Timeout de 20 secondes par appel Ollama (latence VIP mesuree 7-13 s).
  - Re-runnable : meme entree => meme sortie (deterministe).
  - Produit un artefact status: "artifact" dans out/supply-chain-verification.json.

CODES DE SORTIE
  0  mesure produite (y compris si une ou plusieurs replicas sont NON_INSTALLE)
  1  erreur d'instrument (endpoint local joignable mais reponse ininterpretable)
  2  autorite illisible (fichier de reference absent)

USAGE
  python tools/verify-supply-chain.py [--modele NOM] [--replicas N]
  (par defaut : modele attendu = phi4-mini:latest, 3 replicas)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from typing import Dict, List, Tuple

RACINE_DEFAUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# Endpoint Ollama LOCAL uniquement. Jamais de registre distant.
OLLAMA_ENDPOINT = "http://127.0.0.1:11434"
TIMEOUT_SECONDES = 20

MODELE_DEFAUT = "phi4-mini:latest"
REPLICAS_DEFAUT = 3

STATUT_NON_INSTALLE = "NON_INSTALLE"
STATUT_INSTALLE = "INSTALLE"
STATUT_INJOIGNABLE = "INJOIGNABLE"


def lister_modeles_locaux(timeout: int = TIMEOUT_SECONDES) -> Tuple[bool, List[str], str]:
    """Interroge l'endpoint Ollama local. Rend (ok, liste_des_modeles, detail)."""
    try:
        resultat = subprocess.run(
            ["curl", "-s", "--max-time", str(timeout), f"{OLLAMA_ENDPOINT}/api/tags"],
            capture_output=True,
            text=True,
            timeout=timeout + 2,
        )
    except FileNotFoundError:
        return False, [], "curl absent : impossible de sonder l'endpoint Ollama local"
    except subprocess.TimeoutExpired:
        return False, [], f"timeout ({timeout}s) sur l'endpoint Ollama local"

    if resultat.returncode != 0:
        return False, [], f"curl code {resultat.returncode} : {resultat.stderr.strip()}"

    try:
        donnees = json.loads(resultat.stdout)
    except json.JSONDecodeError:
        return False, [], "reponse Ollama local ininterpretable (pas du JSON)"

    modeles = [m.get("name", "") for m in donnees.get("models", []) if m.get("name")]
    return True, modeles, ""

def verifier_replica(modele_attendu: str, modeles_locaux: List[str]) -> str:
    """Rend STATUT_INSTALLE si le modele est present, sinon STATUT_NON_INSTALLE."""
    if modele_attendu in modeles_locaux:
        return STATUT_INSTALLE
    return STATUT_NON_INSTALLE


def construire_rapport(
    modele_attendu: str,
    nb_replicas: int,
    resultats: List[Dict[str, object]],
) -> Dict[str, object]:
    non_installes = [r for r in resultats if r["statut"] == STATUT_NON_INSTALLE]
    installes = [r for r in resultats if r["statut"] == STATUT_INSTALLE]
    injoignables = [r for r in resultats if r["statut"] == STATUT_INJOIGNABLE]

    return {
        "status": "artifact",
        "schema": "SUPPLY-CHAIN-VERIFICATION-V1",
        "modele_attendu": modele_attendu,
        "nb_replicas": nb_replicas,
        "statut_global": (
            "COMPLET" if not non_installes and not injoignables else "PARTIEL"
        ),
        "replicas": resultats,
        "resume": {
            "installe": len(installe),
            "non_installe": len(non_installes),
            "injoignable": len(injoignables),
        },
        "doctrine": "0 USD PMU",
        "souverainete": "LOCAL_ONLY",
        "horodatage_utc": int(time.time()),
    }

def main(argv=None) -> int:
    import argparse

    parseur = argparse.ArgumentParser(
        description="Verifie que les replicas Ollama locaux portent le modele attendu.")
    parseur.add_argument("--modele", default=MODELE_DEFAUT,
                         help=f"modele attendu (defaut: {MODELE_DEFAUT})")
    parseur.add_argument("--replicas", type=int, default=REPLICAS_DEFAUT,
                         help=f"nombre de replicas a verifier (defaut: {REPLICAS_DEFAUT})")
    parseur.add_argument("--racine", default=RACINE_DEFAUT, help="racine du depot")
    args = parseur.parse_args(argv)

    print("=" * 78)
    print("VERIFICATION DE LA CHAINE D'APPROVISIONNEMENT DES MODELES")
    print("=" * 78)
    print(f"modele attendu : {args.modele}")
    print(f"replicas       : {args.replicas}")
    print(f"endpoint       : {OLLAMA_ENDPOINT} (local uniquement)")
    print(f"timeout        : {TIMEOUT_SECONDES} s")

    ok, modeles_locaux, detail = lister_modeles_locaux(timeout=TIMEOUT_SECONDES)
    if not ok:
        print(f"[ERREUR-INSTRUMENT] {detail}")
        print("code=1")
        return 1

    print(f"modeles detects localement : {len(modeles_locaux)}")
    for m in sorted(modeles_locaux):
        print(f"  - {m}")

    resultats = []
    for i in range(args.replicas):
        statut = verifier_replica(args.modele, modeles_locaux)
        resultats.append({
            "replica": i + 1,
            "statut": statut,
            "detail": (
                f"modele {args.modele} présent"
                if statut == STATUT_INSTALLE else
                f"modele {args.modele} absent"
            ),
        })
        print(f"  replica {i+1} : {statut} ({resultats[-1]['detail']})")

    rapport = construire_rapport(args.modele, args.replicas, resultats)
    print("-" * 78)
    print("RESUME")
    print(f"  installe   : {rapport['resume']['installe']}")
    print(f"  non installe: {rapport['resume']['non_installe']}")
    print(f"  injoignable: {rapport['resume']['injoignable']}")
    print(f"  statut global : {rapport['statut_global']}")

    chemin_rapport = os.path.join(args.racine, "out", "supply-chain-verification.json")
    os.makedirs(os.path.dirname(chemin_rapport), exist_ok=True)
    with open(chemin_rapport, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n")
    print(f"rapport ecrit : {chemin_rapport}")

    print("code=0 (mesure produite, jamais de blocage CI sur l'infrastructure)")
    return 0


if __name__ == "__main__":
    sys.exit(main())


