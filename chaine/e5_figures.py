# Étape 5 : cartes d'accord entre chaque produit et EFFIS, désaccord selon la distance au bord des contours

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).parent))
import config as C
from e4_validation import NOMS

matplotlib.rcParams["font.family"] = "Arial"
matplotlib.rcParams["font.size"] = 9
GRIS = "#6b6b6b"
# 0 accord sur le non brûlé, 1 accord sur le brûlé, 2 fausse détection, 3 oubli
COULEURS = ListedColormap(["#ededea", "#3a3a3a", "#d95f02", "#1b9e77"])


def nord(ax):
    ax.annotate("", xy=(0.95, 0.96), xytext=(0.95, 0.88), xycoords="axes fraction", arrowprops=dict(arrowstyle="-|>", color=GRIS, lw=0.8))
    ax.text(0.95, 0.97, "N", transform=ax.transAxes, ha="center", va="bottom", color=GRIS, fontsize=8)


def echelle(ax):
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    # longueur ronde proche du cinquième de la largeur de la carte
    longueur_m = max([l for l in (500, 1000, 2000, 5000, 10000, 20000) if l <= (x1 - x0) / 5] or [500])
    x, y = x0 + 0.05 * (x1 - x0), y0 + 0.05 * (y1 - y0)
    ax.plot([x, x + longueur_m], [y, y], color=GRIS, lw=1.2)
    ax.text(x + longueur_m / 2, y + 0.015 * (y1 - y0), f"{longueur_m / 1000:g} km".replace(".", ","), ha="center", va="bottom", color=GRIS, fontsize=8)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)


def carte_accord(pas, ref_poly, ax):
    with rasterio.open(C.INTER / f"carte_{pas}m.tif") as r:
        carte, b = r.read(1), r.bounds
    with rasterio.open(C.INTER / f"reference_{pas}m.tif") as r:
        ref = r.read(1)
    code = np.where(carte == 255, np.nan, np.select([(carte == 1) & (ref == 1), (carte == 1) & (ref == 0), (carte == 0) & (ref == 1)], [1, 2, 3], 0))
    ax.imshow(code, cmap=COULEURS, vmin=-0.5, vmax=3.5, extent=(b.left, b.right, b.bottom, b.top), interpolation="nearest")
    ref_poly.boundary.plot(ax=ax, color="black", lw=0.5)
    ax.set_title(NOMS[pas], loc="left", fontsize=10)
    ax.set_axis_off()
    nord(ax)
    echelle(ax)


def main():
    ref_poly = gpd.read_file(C.INTER / "reference_effis.gpkg")
    tab = pd.read_csv(C.RESULTATS / "indicateurs_effis.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), constrained_layout=True)
    for ax, pas in zip(axes, (10, 30)):
        carte_accord(pas, ref_poly, ax)
    # titre tiré des chiffres : le produit qui rate le plus de surface brûlée
    pire = tab.loc[tab.omission.idxmax()]
    fig.suptitle(f"{pire.produit} oublie {pire.omission * 100:.0f} % de la surface brûlée selon EFFIS", x=0.01, ha="left", fontsize=12, fontweight="bold")
    legende = [Patch(color=COULEURS(1), label="brûlé selon les deux"), Patch(color=COULEURS(2), label="détecté, hors contour EFFIS"), Patch(color=COULEURS(3), label="dans le contour, non détecté"), Patch(facecolor="none", edgecolor="black", label="contour EFFIS")]
    fig.legend(handles=legende, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.text(0.01, -0.1, "Forêt seule (ESA WorldCover 2021). Sources : Copernicus Sentinel-2, Hansen et al. (2013) GFC v1.13, EFFIS.", fontsize=7.5, color=GRIS)
    fig.savefig(C.RESULTATS / "fig1_cartes_accord.png", dpi=200, bbox_inches="tight")

    bords = pd.read_csv(C.RESULTATS / "desaccord_selon_bord.csv")
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for (produit, g), couleur in zip(bords.groupby("produit", sort=False), ("#3a3a3a", "#d95f02")):
        ax.plot(g.distance_bord_m, g.desaccord * 100, marker="o", color=couleur, lw=1.2)
        # étiquette au premier point, là où les deux courbes sont le plus écartées
        ax.text(0.1, g.desaccord.iloc[0] * 100 + 2, produit, color=couleur, va="bottom", fontsize=8)
    ax.set_xlabel("Distance au bord du contour EFFIS (m)")
    ax.set_ylabel("Pixels en désaccord (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    # titre tiré des chiffres du dNBR seul : pour GFC, le désaccord près des bords vient surtout des oublis à l'intérieur des feux
    d = bords[bords.produit == NOMS[10]].set_index("distance_bord_m").desaccord * 100
    ax.set_title(f"dNBR : {d['0-30']:.0f} % de désaccord à moins de 30 m d'un bord, {d['1000 et plus']:.0f} % au-delà de 1 km", loc="left", fontsize=10, fontweight="bold")
    fig.text(0.01, -0.06, "Forêt seule (ESA WorldCover 2021). Sources : Copernicus Sentinel-2, Hansen et al. (2013) GFC v1.13, EFFIS.", fontsize=7.5, color=GRIS)
    fig.savefig(C.RESULTATS / "fig2_desaccord_bord.png", dpi=200, bbox_inches="tight")
    print(f"Étape 5 terminée : figures dans {C.RESULTATS}")


if __name__ == "__main__":
    main()
