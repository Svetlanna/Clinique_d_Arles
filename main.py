import sys
from etl.extract import lire_csv_capteur
from etl.transform import calculer_indicateurs_signal, diagnostic_depuis_iah
from etl.load import (
    ecrire_resultat_nuit, lire_resultat_nuit, generer_courbes,
    generer_rapport_texte, initialiser_datalake, alimenter_raw_capteur,
    alimenter_curated_nuit, deplacer_csv_traite
)
from utils import trouver_csv_depuis_id_nuit
from config import DUREE_NUIT_MIN


def executer_pipeline(id_nuit):
    """
    Orchestre le pipeline complet pour une nuit donnée.
    Le CSV correspondant est retrouvé automatiquement dans raw/
    grâce à la convention de nommage signal_psg_patient_<id>_nuit_<id_nuit>.csv
    """
    chemin_csv, id_patient = trouver_csv_depuis_id_nuit(id_nuit)

    print(f"\n{'='*60}")
    print(f"  TRAITEMENT : Patient #{id_patient} / Nuit #{id_nuit}")
    print(f"  Fichier trouvé : {chemin_csv}")
    print(f"{'='*60}")

    # --- EXTRACT ---
    print("\n[1/6] Extraction du CSV capteur (pandas)...")
    df = lire_csv_capteur(chemin_csv)
    print(f"  {len(df)} lignes lues")

    # --- TRANSFORM ---
    print("\n[2/6] Calcul des indicateurs depuis le signal (pandas)...")
    indicateurs = calculer_indicateurs_signal(df, DUREE_NUIT_MIN)
    print(f"  SpO2 min: {indicateurs['spo2_min']} | "
          f"Position dominante: {indicateurs['position_dominante']}")

    # --- LOAD : écriture via procédure ---
    print("\n[3/6] Écriture du résultat via creer_resultat_nuit...")
    confirmation = ecrire_resultat_nuit(id_nuit, indicateurs)
    print(f"  IAH calculé par la procédure : {confirmation['iah']}")
    print(f"  Diagnostic : {diagnostic_depuis_iah(float(confirmation['iah']))}")

    # --- LOAD : lecture via procédure pour le rapport ---
    print("\n[4/6] Lecture du résultat complet via sp_lire_resultat_nuit...")
    resultat = lire_resultat_nuit(id_nuit)

    # --- LOAD : courbes + rapport ---
    print("\n[5/6] Génération des courbes et du rapport médical...")
    dossier_sortie = f"nuits/{id_nuit}"
    generer_courbes(df, id_nuit, dossier_sortie)
    generer_rapport_texte(resultat, dossier_sortie)

    # --- LOAD : datalake ---
    print("\n[6/6] Alimentation du datalake SQLite...")
    initialiser_datalake()
    alimenter_raw_capteur(df, id_nuit)
    alimenter_curated_nuit(id_nuit, resultat)
    deplacer_csv_traite(chemin_csv)

    print(f"\n✓ Pipeline terminé : Patient #{id_patient} / Nuit #{id_nuit}\n")
    return resultat


# ============================================================
# POINT D'ENTRÉE
# ============================================================
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage : python pipeline_etl_pandas.py <id_nuit>")
        print("Exemple : python pipeline_etl_pandas.py 1")
        sys.exit(1)

    id_nuit_arg = int(sys.argv[1])
    executer_pipeline(id_nuit_arg)
