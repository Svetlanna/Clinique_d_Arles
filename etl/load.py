import os
import mysql.connector
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from config import MYSQL_CONFIG, DATALAKE_PATH
from etl.transform import diagnostic_depuis_iah


def ecrire_resultat_nuit(id_nuit, indicateurs):
    """
    Appelle la procédure stockée creer_resultat_nuit pour insérer
    (ou mettre à jour) le résultat de la nuit. La procédure se
    charge elle-même de requêter evenement_respiratoire pour
    calculer les comptages, l'IAH et les micro-éveils.

    On ne fait jamais d'INSERT direct dans resultat_nuit depuis Python.
    """
    connexion = mysql.connector.connect(**MYSQL_CONFIG)
    curseur = connexion.cursor(dictionary=True)

    curseur.callproc("sp_creer_resultat_nuit", [
        id_nuit,
        indicateurs["spo2_min"],
        indicateurs["spo2_moy"],
        indicateurs["spo2_mediane"],
        indicateurs["duree_hypoxie_min"],
        indicateurs["position_dominante"],
        indicateurs["decibels_max"],
        indicateurs["decibels_moy"],
        indicateurs["nb_ronflements_forts"],
    ])

    # Récupération du SELECT de vérification renvoyé par la procédure
    confirmation = None
    for jeu_resultat in curseur.stored_results():
        confirmation = jeu_resultat.fetchone()

    connexion.commit()
    curseur.close()
    connexion.close()

    return confirmation


# ============================================================
# 4) LOAD : lecture du résultat pour le rapport
# ============================================================
def lire_resultat_nuit(id_nuit):
    """
    Appelle la procédure sp_lire_resultat_nuit pour récupérer
    toutes les infos nécessaires au rapport médical (identité
    patient, contexte nuit, résultat complet) en un seul appel.

    On ne fait jamais de SELECT brut sur les tables depuis Python :
    la lecture passe toujours par cette procédure, comme l'écriture
    passe toujours par creer_resultat_nuit.
    """
    connexion = mysql.connector.connect(**MYSQL_CONFIG)
    curseur = connexion.cursor(dictionary=True)

    curseur.callproc("sp_lire_resultat_nuit", [id_nuit])

    resultat = None
    for jeu_resultat in curseur.stored_results():
        resultat = jeu_resultat.fetchone()

    curseur.close()
    connexion.close()

    if resultat is None:
        raise ValueError(
            f"Aucun résultat trouvé pour id_nuit={id_nuit}. "
        )

    return resultat


# ============================================================
# 5) LOAD : courbes PNG
# ============================================================
def generer_courbes(df, id_nuit, dossier_sortie):
    """Génère 3 courbes PNG : SpO2, débit nasal, ronflements."""
    os.makedirs(dossier_sortie, exist_ok=True)

    temps_min = df["timestamp_sec"] / 60

    def surligner_evenements(ax):
        """Surligne en rouge clair les zones flag_evenement=1."""
        en_evenement = False
        debut = None
        for i, flag in enumerate(df["flag_evenement"]):
            if flag == 1 and not en_evenement:
                en_evenement = True
                debut = temps_min.iloc[i]
            elif flag == 0 and en_evenement:
                en_evenement = False
                ax.axvspan(debut, temps_min.iloc[i], color="red", alpha=0.15)
        if en_evenement:
            ax.axvspan(debut, temps_min.iloc[-1], color="red", alpha=0.15)

    # SpO2
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(temps_min, df["spo2"], color="steelblue", linewidth=1)
    ax.axhline(90, color="orange", linestyle="--", linewidth=1, label="Seuil hypoxie 90%")
    surligner_evenements(ax)
    ax.set_xlabel("Temps (minutes)")
    ax.set_ylabel("SpO2 (%)")
    ax.set_title(f"Saturation en oxygène : Nuit {id_nuit}")
    ax.legend(loc="lower right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(dossier_sortie, "spo2.png"), dpi=120)
    plt.close(fig)

    # Débit nasal
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(temps_min, df["debit_nasal_pct"], color="seagreen", linewidth=1)
    surligner_evenements(ax)
    ax.set_xlabel("Temps (minutes)")
    ax.set_ylabel("Débit nasal (% du normal)")
    ax.set_title(f"Débit nasal : Nuit {id_nuit}")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(dossier_sortie, "debit_nasal.png"), dpi=120)
    plt.close(fig)

    # Ronflements
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(temps_min, df["ronflements_db"], color="indianred", linewidth=1)
    ax.axhline(70, color="orange", linestyle="--", linewidth=1, label="Seuil ronflement fort 70dB")
    surligner_evenements(ax)
    ax.set_xlabel("Temps (minutes)")
    ax.set_ylabel("Intensité (dB)")
    ax.set_title(f"Ronflements : Nuit {id_nuit}")
    ax.legend(loc="lower right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(dossier_sortie, "ronflements.png"), dpi=120)
    plt.close(fig)

    print(f"  Courbes générées dans {dossier_sortie}/")


# ============================================================
# 6) LOAD : rapport médical texte
# ============================================================
def generer_rapport_texte(resultat, dossier_sortie):
    """
    Génère le rapport médical texte à partir du résultat complet
    renvoyé par lire_resultat_nuit() (procédure sp_lire_resultat_nuit).
    """
    os.makedirs(dossier_sortie, exist_ok=True)
    chemin_rapport = os.path.join(dossier_sortie, "rapport.txt")

    iah = float(resultat["iah"])
    diagnostic = diagnostic_depuis_iah(iah)

    contenu = f"""
============================================================
  RAPPORT D'ANALYSE POLYSOMNOGRAPHIQUE
  Clinique du Sommeil d'Arles
============================================================

Patient          : {resultat['prenom']} {resultat['nom']}
Nuit d'étude      : #{resultat['id_nuit']}
Date              : {resultat['date_nuit']}
Type d'examen     : {resultat['type_etude']}
Médecin validateur: Dr {resultat['prenom_medecin']} {resultat['nom_medecin']}

------------------------------------------------------------
  RÉSUMÉ DE LA NUIT
------------------------------------------------------------

Index Apnée-Hypopnée (IAH)      : {iah} événements/heure
Sévérité (calculée par la base)  : {resultat['severite_iah']}

SpO2 minimale                    : {resultat['spo2_min']} %
SpO2 moyenne                     : {resultat['spo2_moy']} %
SpO2 médiane                     : {resultat['spo2_mediane']} %
Durée totale d'hypoxie           : {resultat['duree_hypoxie_min']} minutes

Nombre d'apnées                  : {resultat['nb_apnees']}
Nombre d'hypopnées               : {resultat['nb_hypopnees']}
Nombre de RERA                   : {resultat['nb_rera']}
Nombre de micro-éveils estimé    : {resultat['nb_microeveils']}

Durée apnée moyenne              : {resultat['duree_apnee_moy_sec']} secondes
Durée apnée maximale             : {resultat['duree_apnee_max_sec']} secondes

Position dominante                : {resultat['position_dominante']}
Intensité ronflements (max)       : {resultat['decibels_max']} dB
Intensité ronflements (moy)       : {resultat['decibels_moy']} dB
Ronflements forts (>70dB)         : {resultat['nb_ronflements_forts']}

------------------------------------------------------------
  DIAGNOSTIC
------------------------------------------------------------

{diagnostic}

Commentaire médical :
{resultat['commentaire_medical'] or "(aucun commentaire renseigné)"}

------------------------------------------------------------
  COURBES JOINTES
------------------------------------------------------------

  - spo2.png           : Saturation en oxygène au cours de la nuit
  - debit_nasal.png    : Débit nasal au cours de la nuit
  - ronflements.png    : Intensité des ronflements au cours de la nuit

============================================================
  Rapport généré automatiquement par le pipeline ETL.
  Validé le {resultat['date_validation']} par Dr {resultat['nom_medecin']}.
============================================================
"""

    with open(chemin_rapport, "w", encoding="utf-8") as f:
        f.write(contenu)

    print(f"  Rapport généré : {chemin_rapport}")
    return chemin_rapport


# ============================================================
# 7) LOAD : datalake SQLite
# ============================================================
def initialiser_datalake(chemin_db=DATALAKE_PATH):
    """Crée les tables raw_capteur et curated_nuit si elles n'existent pas."""
    connexion = sqlite3.connect(chemin_db)
    connexion.execute("""
        CREATE TABLE IF NOT EXISTS raw_capteur (
            id_raw                INTEGER PRIMARY KEY AUTOINCREMENT,
            id_nuit               INTEGER NOT NULL,
            timestamp_sec         INTEGER NOT NULL,
            spo2                  REAL,
            debit_nasal_pct       REAL,
            effort_thoracique_pct REAL,
            position              TEXT,
            ronflements_db        REAL,
            flag_evenement        INTEGER CHECK (flag_evenement IN (0,1))
        )
    """)
    connexion.execute("""
        CREATE TABLE IF NOT EXISTS curated_nuit (
            id_curated            INTEGER PRIMARY KEY AUTOINCREMENT,
            id_nuit               INTEGER NOT NULL,
            spo2_min              REAL,
            spo2_moy              REAL,
            spo2_mediane          REAL,
            nb_apnees             INTEGER,
            nb_hypopnees          INTEGER,
            nb_rera               INTEGER,
            nb_microeveils        INTEGER,
            duree_hypoxie_min     REAL,
            position_dominante    TEXT,
            decibels_max          REAL,
            decibels_moy          REAL,
            nb_ronflements_forts  INTEGER
        )
    """)
    connexion.commit()
    connexion.close()


def alimenter_raw_capteur(df, id_nuit, chemin_db=DATALAKE_PATH):
    """
    Insère le DataFrame brut dans raw_capteur (datalake).
    pandas sait écrire directement dans SQLite via to_sql().
    """
    connexion = sqlite3.connect(chemin_db)

    df_a_inserer = df.copy()
    df_a_inserer.insert(0, "id_nuit", id_nuit)

    df_a_inserer.to_sql("raw_capteur", connexion, if_exists="append", index=False)

    connexion.close()
    print(f"  {len(df)} lignes insérées dans raw_capteur (datalake)")


def alimenter_curated_nuit(id_nuit, resultat, chemin_db=DATALAKE_PATH):
    """Insère la ligne agrégée dans curated_nuit, depuis le résultat lu en base."""
    connexion = sqlite3.connect(chemin_db)

    df_curated = pd.DataFrame([{
        "id_nuit": id_nuit,
        "spo2_min": float(resultat["spo2_min"]),
        "spo2_moy": float(resultat["spo2_moy"]),
        "spo2_mediane": float(resultat["spo2_mediane"]),
        "nb_apnees": resultat["nb_apnees"],
        "nb_hypopnees": resultat["nb_hypopnees"],
        "nb_rera": resultat["nb_rera"],
        "nb_microeveils": resultat["nb_microeveils"],
        "duree_hypoxie_min": float(resultat["duree_hypoxie_min"]),
        "position_dominante": resultat["position_dominante"],
        "decibels_max": float(resultat["decibels_max"]),
        "decibels_moy": float(resultat["decibels_moy"]),
        "nb_ronflements_forts": resultat["nb_ronflements_forts"],
    }])

    df_curated.to_sql("curated_nuit", connexion, if_exists="append", index=False)

    connexion.close()
    print(f"  Ligne curated_nuit insérée pour id_nuit={id_nuit}")


def deplacer_csv_traite(chemin_csv_source, dossier_traite="raw/traite"):
    """Copie le CSV brut traité vers raw/traite/ (archivage)."""
    os.makedirs(dossier_traite, exist_ok=True)
    destination = os.path.join(dossier_traite, os.path.basename(chemin_csv_source))
    shutil.copy2(chemin_csv_source, destination)
    print(f"  CSV archivé : {destination}")

