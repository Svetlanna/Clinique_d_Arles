

def trouver_csv_depuis_id_nuit(id_nuit, dossier_raw=''):
    """
    Retrouve le chemin du CSV capteur à partir du seul id_nuit.

    Convention de nommage attendue :
        signal_psg_patient_<id_patient>_nuit_<id_nuit>.csv
    Exemple : signal_psg_patient_1_nuit_1.csv -> id_nuit=1

    On cherche dans le dossier raw/ le fichier qui se termine par
    "_nuit_<id_nuit>.csv", sans avoir besoin de connaître id_patient.

    Retourne
    --------
    (chemin_complet, id_patient)
    """
    suffixe_recherche = f"_nuit_{id_nuit}.csv"

    fichiers_trouves = [
        f for f in os.listdir(dossier_raw)
        if f.endswith(suffixe_recherche)
    ]

    if not fichiers_trouves:
        raise FileNotFoundError(
            f"Aucun fichier CSV trouvé pour id_nuit={id_nuit} "
            f"dans le dossier '{dossier_raw}/'. "
            f"Format attendu : signal_psg_patient_<id_patient>_nuit_{id_nuit}.csv"
        )

    if len(fichiers_trouves) > 1:
        raise ValueError(
            f"Plusieurs fichiers correspondent à id_nuit={id_nuit} : "
            f"{fichiers_trouves}. Vérifiez qu'il n'y a pas de doublon."
        )

    nom_fichier = fichiers_trouves[0]
    chemin_complet = os.path.join(dossier_raw, nom_fichier)

    # Extraction de id_patient depuis le nom : signal_psg_patient_<id>_nuit_<id>.csv
    nom_sans_extension = nom_fichier.replace(".csv", "")
    morceaux = nom_sans_extension.split("_")
    try:
        id_patient = int(morceaux[3])  # signal[0] psg[1] patient[2] <id>[3] nuit[4] <id>[5]
    except (IndexError, ValueError):
        raise ValueError(
            f"Impossible d'extraire id_patient depuis '{nom_fichier}'. "
            f"Format attendu : signal_psg_patient_<id_patient>_nuit_<id_nuit>.csv"
        )

    return chemin_complet, id_patient