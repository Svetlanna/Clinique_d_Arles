import pandas as pd

def calculer_indicateurs_signal(df, duree_nuit_min):
    """
    Calcule les indicateurs cliniques depuis le DataFrame du signal,
    puis extrapole les grandeurs cumulatives sur la nuit complète.

    Ne calcule PAS l'IAH ni les comptages d'événements (apnées,
    hypopnées, RERA) : c'est la responsabilité de la procédure
    stockée sp_creer_resultat_nuit, qui requête evenement_respiratoire.
    On ne fait jamais d'INSERT direct dans resultat_nuit ici.

    Optimisation : chaque colonne n'est parcourue qu'une seule fois.
    Au lieu d'enchaîner .min(), .mean(), .median() (3 passages
    séparés sur la même colonne), on utilise .agg() qui calcule
    les trois en un seul passage vectorisé. Important si le CSV
    grossit (ex: passage de 1h à plusieurs heures de signal).

    Paramètres
    ----------
    df : DataFrame : sortie de lire_csv_capteur()
    duree_nuit_min : int : durée réelle de la nuit (ex: 420 pour 7h)

    Retourne
    --------
    dict avec les indicateurs prêts à être passés à la procédure.
    """
    # Pas d'échantillonnage entre deux lignes (ex: 10 secondes)
    pas_sec = df["timestamp_sec"].iloc[1] - df["timestamp_sec"].iloc[0]

    # Durée couverte par le CSV (ex: 3600 sec = 1h)
    duree_fenetre_sec = df["timestamp_sec"].iloc[-1] - df["timestamp_sec"].iloc[0] + pas_sec
    duree_fenetre_min = duree_fenetre_sec / 60

    # Facteur d'extrapolation : nuit complète / fenêtre CSV (ex: 7h/1h = 7)
    facteur = duree_nuit_min / duree_fenetre_min

    # --- Statistiques SpO2 : un seul passage sur la colonne via .agg() ---
    # plutôt que df["spo2"].min() puis .mean() puis .median()
    # (3 parcours distincts de la même colonne)
    stats_spo2 = df["spo2"].agg(["min", "mean", "median"])
    spo2_min = round(stats_spo2["min"], 1)
    spo2_moy = round(stats_spo2["mean"], 1)
    spo2_mediane = round(stats_spo2["median"], 1)

    # --- Statistiques ronflements : même principe, un seul passage ---
    stats_decibels = df["ronflements_db"].agg(["max", "mean"])
    decibels_max = round(stats_decibels["max"], 1)
    decibels_moy = round(stats_decibels["mean"], 1)

    # --- Position dominante = valeur la plus fréquente (mode) ---
    position_dominante = df["position"].mode()[0]

    # --- Hypoxie + ronflements forts : un seul passage par colonne ---
    # (df["spo2"] < 90) crée un masque booléen en un seul parcours,
    # .sum() compte directement sur ce masque (pas de second parcours
    # de la colonne spo2 elle-même)
    nb_lignes_hypoxie = (df["spo2"] < 90).sum()
    nb_ronflements_forts_csv = (df["ronflements_db"] > 70).sum()

    duree_hypoxie_min_csv = (nb_lignes_hypoxie * pas_sec) / 60
    duree_hypoxie_min = round(duree_hypoxie_min_csv * facteur, 1)
    nb_ronflements_forts = round(nb_ronflements_forts_csv * facteur)

    return {
        "spo2_min": spo2_min,
        "spo2_moy": spo2_moy,
        "spo2_mediane": spo2_mediane,
        "decibels_max": decibels_max,
        "decibels_moy": decibels_moy,
        "position_dominante": position_dominante,
        "duree_hypoxie_min": duree_hypoxie_min,
        "nb_ronflements_forts": nb_ronflements_forts,
    }


def diagnostic_depuis_iah(iah):
    """Retourne le libellé de sévérité clinique selon l'IAH."""
    if iah < 5:
        return "Normal (pas de SAHOS)"
    elif iah < 15:
        return "SAHOS léger"
    elif iah < 30:
        return "SAHOS modéré"
    else:
        return "SAHOS sévère"

