import pandas as pd
import os

def lire_csv_capteur(chemin_fichier):
    if not os.path.exists(chemin_fichier):
        raise FileNotFoundError(f"Fichier introuvable : {chemin_fichier}")
    df = pd.read_csv(chemin_fichier)
    if df.empty:
        raise ValueError(f"Le fichier {chemin_fichier} est vide.")
    return df

