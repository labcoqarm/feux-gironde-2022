# Étape 6 : ce que voit le radar Sentinel-1 sur les feux de 2022 (série de rétrodiffusion et différence avant-après en VH)

import json
import os
import sys
from pathlib import Path

import ee
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, str(Path(__file__).parent))
import config as C
from e1_produits_gee import bornes_utm, telecharger
from e5_figures import GRIS, echelle, nord

# seuls les grands feux, où la série moyenne n'est pas dominée par les bords
SURFACE_MIN_HA = 1000
# forêt témoin non brûlée : couronne de 1 à 3 km autour des contours
COURONNE = (1000, 3000)


def zones():
    ref = gpd.read_file(C.INTER / "reference_effis.gpkg")
    grands = ref[ref.area / 1e4 >= SURFACE_MIN_HA]
    brule = grands.union_all()
    temoin = brule.buffer(COURONNE[1]).difference(ref.union_all().buffer(COURONNE[0]))
    g = gpd.GeoSeries([brule, temoin], crs=C.CRS).simplify(30).to_crs(4326)
    return [ee.Geometry(json.loads(gpd.GeoSeries([x]).to_json())["features"][0]["geometry"]) for x in g]


def collection(zone):
    s1 = ee.ImageCollection("COPERNICUS/S1_GRD").filterBounds(zone).filterDate("2022-01-01", "2023-01-01")
    s1 = s1.filter(ee.Filter.eq("instrumentMode", "IW")).filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
    # une seule orbite relative, la plus fréquente parmi celles dont la fauchée couvre tous les grands feux : même angle de visée d'une date à l'autre
    s1 = s1.filter(ee.Filter.contains(leftField=".geo", rightValue=zone))
    orbites = s1.aggregate_array("relativeOrbitNumber_start").getInfo()
    if not orbites:
        raise RuntimeError("aucune orbite Sentinel-1 ne couvre tous les grands feux : réduire SURFACE_MIN_HA ou traiter les feux séparément")
    orbite = max(set(orbites), key=orbites.count)
    s1 = s1.filter(ee.Filter.eq("relativeOrbitNumber_start", orbite))
    print(f"  Sentinel-1 2022 : {s1.size().getInfo()} images de l'orbite relative {orbite}")
    return s1, orbite


def serie(s1, brule, temoin, arbres):
    # une image après l'autre : calculer toute la collection d'un coup dépasse le nombre d'agrégations simultanées permis (erreur 429)
    zones2 = ee.FeatureCollection([ee.Feature(brule, {"zone": "brule"}), ee.Feature(temoin, {"zone": "temoin"})])
    lignes = []
    ids = s1.aggregate_array("system:index").getInfo()
    for i, k in enumerate(ids):
        img = s1.filter(ee.Filter.eq("system:index", k)).first()
        res = img.select(["VV", "VH"]).updateMask(arbres).reduceRegions(zones2, ee.Reducer.mean(), 20).getInfo()["features"]
        v = {f["properties"]["zone"]: f["properties"] for f in res}
        lignes.append({"date": k.split("_")[4][:8], "vh_brule": v["brule"]["VH"], "vv_brule": v["brule"]["VV"], "vh_temoin": v["temoin"]["VH"], "vv_temoin": v["temoin"]["VV"]})
        print(f"  image {i + 1} sur {len(ids)}", end="\r")
    df = pd.DataFrame(lignes)
    df["date"] = pd.to_datetime(df.date, format="%Y%m%d").dt.strftime("%Y-%m-%d")
    return df.sort_values("date")


def figure_serie(df, orbite):
    df["date"] = pd.to_datetime(df.date)
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ax.plot(df.date, df.vh_temoin, color="#9a9a9a", lw=1.1, marker="o", ms=2.5)
    ax.plot(df.date, df.vh_brule, color="#d95f02", lw=1.3, marker="o", ms=2.5)
    # étiquettes en bout de courbe, écartées si les deux dernières valeurs sont proches
    yb, yt = df.vh_brule.iloc[-1], df.vh_temoin.iloc[-1]
    if abs(yb - yt) < 0.5:
        yb, yt = (yb + 0.25, yt - 0.25) if yb >= yt else (yb - 0.25, yt + 0.25)
    ax.text(df.date.iloc[-1], yt, "  forêt non brûlée", color="#7a7a7a", va="center", fontsize=8)
    ax.text(df.date.iloc[-1], yb, "  intérieur des contours", color="#d95f02", va="center", fontsize=8)
    # premier feu annoncé à gauche de son trait, second à droite, pour ne pas les superposer
    for jour, nom, cote in (("2022-07-12", "Landiras I et La Teste ", "right"), ("2022-08-09", " Landiras II", "left")):
        ax.axvline(pd.Timestamp(jour), color=GRIS, lw=0.7, ls="--")
        ax.text(pd.Timestamp(jour), ax.get_ylim()[1], nom, color=GRIS, fontsize=7.5, va="top", ha=cote)
    mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    ax.set_xticks(pd.date_range("2022-01-01", "2022-12-01", freq="2MS"))
    ax.set_xticklabels([mois[m - 1] for m in range(1, 13, 2)])
    ax.set_ylabel("Rétrodiffusion VH (dB)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    # mêmes fenêtres que le dNBR : avant le 10 juillet, de septembre à mi-octobre (avant les pluies d'automne)
    avant = df[(df.date >= C.AVANT[0]) & (df.date <= C.AVANT[1])]
    apres = df[(df.date >= C.APRES[0]) & (df.date <= C.APRES[1])]
    ecart = (apres.vh_brule - apres.vh_temoin).mean() - (avant.vh_brule - avant.vh_temoin).mean()
    # titre tiré des chiffres : variation de l'écart entre forêt brûlée et témoin
    ax.set_title(f"En septembre et octobre, la forêt brûlée renvoie {str(round(abs(ecart), 1)).replace('.', ',')} dB {'de moins' if ecart < 0 else 'de plus'} en VH que la forêt voisine", loc="left", fontsize=10, fontweight="bold")
    fig.text(0.01, -0.04, f"Moyennes sur la forêt (ESA WorldCover 2021), orbite relative {orbite}. Source : Copernicus Sentinel-1 GRD.", fontsize=7.5, color=GRIS)
    fig.savefig(C.RESULTATS / "fig3_serie_sentinel1.png", dpi=200, bbox_inches="tight")


def figure_difference():
    with rasterio.open(C.INTER / "diff_vh_lisse_20m.tif") as r:
        d, b = r.read(1).astype(float), r.bounds
    d[d == -32768] = np.nan
    ref = gpd.read_file(C.INTER / "reference_effis.gpkg")
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(d / 100, cmap="RdBu", vmin=-4, vmax=4, extent=(b.left, b.right, b.bottom, b.top), interpolation="nearest")
    ref.boundary.plot(ax=ax, color="black", lw=0.5)
    ax.set_axis_off()
    nord(ax)
    echelle(ax)
    cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01)
    cb.set_label("VH après moins VH avant (dB)")
    cb.outline.set_visible(False)
    ax.set_title("Rétrodiffusion VH : septembre à mi-octobre moins mi-mai à début juillet 2022", loc="left", fontsize=10, fontweight="bold")
    ax.text(0, -0.03, "Médiane glissante sur un rayon de 40 m, toutes occupations du sol. Contours : EFFIS. Source : Copernicus Sentinel-1 GRD.", transform=ax.transAxes, va="top", fontsize=7.5, color=GRIS)
    fig.savefig(C.RESULTATS / "fig4_difference_vh.png", dpi=200, bbox_inches="tight")


def main():
    ee.Initialize(project=os.environ["EE_PROJECT"])
    C.RESULTATS.mkdir(exist_ok=True)
    brule, temoin = zones()
    s1, orbite = collection(brule)
    arbres = ee.ImageCollection("ESA/WorldCover/v200").first().eq(C.WORLDCOVER_ARBRES)

    df = serie(s1, brule, temoin, arbres)
    df.round(3).to_csv(C.RESULTATS / "serie_sentinel1.csv", index=False)
    print(f"  série : {len(df)} dates, de {df.date.iloc[0]} à {df.date.iloc[-1]}")
    figure_serie(df, orbite)

    # différence des médianes VH après et avant, mêmes fenêtres que le dNBR, en centièmes de dB
    vh = s1.select("VH")
    diff = vh.filterDate(*C.APRES).median().subtract(vh.filterDate(*C.AVANT).median())
    # médiane glissante de 40 m de rayon contre le chatoiement du radar
    diff = diff.focalMedian(40, "circle", "meters")
    telecharger(diff.multiply(100).round().toInt16().unmask(-32768), "diff_vh_lisse_20m", 20, bornes_utm())
    figure_difference()
    print(f"Étape 6 terminée : figures 3 et 4 dans {C.RESULTATS}")


if __name__ == "__main__":
    main()
