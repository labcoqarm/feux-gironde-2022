# Étape 3 : échantillon aléatoire stratifié (strates = classes de chaque carte) à photo-interpréter dans QGIS

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import xy

sys.path.insert(0, str(Path(__file__).parent))
import config as C


def tirer(pas, rng):
    with rasterio.open(C.INTER / f"carte_{pas}m.tif") as r:
        carte, transform = r.read(1), r.transform
    lignes = []
    for classe in (1, 0):
        lig, col = np.nonzero(carte == classe)
        k = rng.choice(len(lig), size=min(C.N_PAR_STRATE, len(lig)), replace=False)
        x, y = xy(transform, lig[k], col[k])
        lignes += [{"produit": f"{pas}m", "strate": classe, "x": a, "y": b} for a, b in zip(x, y)]
    return lignes


def main():
    sortie = C.REFERENCE / "echantillon_a_interpreter.gpkg"
    # un échantillon déjà commencé n'est jamais écrasé
    if sortie.exists():
        raise RuntimeError(f"{sortie.name} existe déjà : le renommer ou le supprimer pour tirer un nouvel échantillon")
    rng = np.random.default_rng(C.GRAINE)
    pts = tirer(10, rng) + tirer(30, rng)
    g = gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy([p["x"] for p in pts], [p["y"] for p in pts]), crs=C.CRS)
    # ordre mélangé et strate retirée : l'interprète ne sait pas ce que dit la carte (relue à l'étape 4)
    g = g.sample(frac=1, random_state=C.GRAINE).reset_index(drop=True)
    g["id"] = np.arange(1, len(g) + 1)
    g["brule"] = None
    g["commentaire"] = ""
    g[["id", "produit", "brule", "commentaire", "geometry"]].to_file(sortie, driver="GPKG")
    print(f"  {len(g)} points dans {sortie.name} : remplir « brule » (1 ou 0) dans QGIS en comparant Sentinel-2 avant et après")
    print("Étape 3 terminée")


if __name__ == "__main__":
    main()
