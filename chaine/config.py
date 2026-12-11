# Paramètres communs : zone d'étude, dates, seuils, dossiers

from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
REFERENCE = RACINE / "donnees" / "reference"
INTER = RACINE / "donnees" / "intermediaire"
RESULTATS = RACINE / "resultats"

# emprise des feux de La Teste-de-Buch et de Landiras (I et II), en degrés : ouest, sud, est, nord
EMPRISE = [-1.30, 44.30, -0.35, 44.70]
# UTM 30 N, grille de travail
CRS = "EPSG:32630"

# fenêtres Sentinel-2 : avant le 12 juillet 2022, après Landiras II (août 2022)
AVANT = ("2022-05-15", "2022-07-10")
APRES = ("2022-09-01", "2022-10-15")
# pixel retenu si le score Cloud Score+ dépasse ce seuil (valeur conseillée par Google)
CS_MIN = 0.6
# seuil de dNBR du pixel brûlé : bas de la sévérité « modérée-faible » (Key et Benson, 2006), 0,1 détectant toute la forêt sèche en 2022
DNBR_BRULE = 0.27
# seuils testés pour l'analyse de sensibilité
DNBR_SEUILS = [0.1, 0.2, 0.27, 0.3, 0.44, 0.66]

# Global Forest Change : perte de l'année 2022, forêt = couvert arboré 2000 d'au moins 30 %
GFC = "UMD/hansen/global_forest_change_2025_v1_13"
ANNEE_PERTE = 22
COUVERT_MIN = 30

# domaine de comparaison : classe « arbres » d'ESA WorldCover 2021, avant les feux
WORLDCOVER_ARBRES = 10

# échantillon de contrôle par photo-interprétation : points par strate et graine du tirage
N_PAR_STRATE = 150
GRAINE = 2022
