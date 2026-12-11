# Étape 1 : produits à valider (dNBR Sentinel-2 à 10 m, perte 2022 de Global Forest Change à 30 m) et masque forêt, depuis Earth Engine

import os
import sys
from pathlib import Path

import ee
import numpy as np
import rasterio
import requests
from pyproj import Transformer
from rasterio.merge import merge

sys.path.insert(0, str(Path(__file__).parent))
import config as C


def bornes_utm():
    t = Transformer.from_crs("EPSG:4326", C.CRS, always_xy=True)
    o, s, e, n = C.EMPRISE
    xs, ys = t.transform([o, e, o, e], [s, s, n, n])
    return min(xs), min(ys), max(xs), max(ys)


def masque_nuages(img):
    return img.updateMask(img.select("cs").gte(C.CS_MIN))


def composite(debut, fin, zone):
    s2 = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterBounds(zone).filterDate(debut, fin)
    cs = ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED")
    s2 = s2.linkCollection(cs, ["cs"]).map(masque_nuages)
    print(f"  Sentinel-2 du {debut} au {fin} : {s2.size().getInfo()} images")
    return s2.median()


def nbr(debut, fin, zone):
    return composite(debut, fin, zone).normalizedDifference(["B8", "B12"])


def fausses_couleurs(img):
    # SWIR, PIR, rouge (B12, B8, B4) : les surfaces brûlées ressortent en brun rouge, la forêt en vert, pour la photo-interprétation
    return img.select(["B12", "B8", "B4"]).divide(4000).multiply(255).clamp(0, 255).toUint8()


def telecharger(img, nom, pas_m, bornes, taille=15000):
    # découpage en tuiles de 15 km, sous la limite de taille des téléchargements directs
    o, s, e, n = bornes
    morceaux = []
    for i, x in enumerate(np.arange(o, e, taille)):
        for j, y in enumerate(np.arange(s, n, taille)):
            f = C.INTER / "tuiles" / f"{nom}_{i}_{j}.tif"
            f.parent.mkdir(parents=True, exist_ok=True)
            morceaux.append(f)
            if f.exists():
                continue
            region = ee.Geometry.Rectangle([x, y, min(x + taille, e), min(y + taille, n)], C.CRS, False)
            url = img.getDownloadURL({"region": region, "crs": C.CRS, "crs_transform": [pas_m, 0, 0, 0, -pas_m, 0], "format": "GEO_TIFF"})
            r = requests.get(url, timeout=600)
            # en cas de refus, Earth Engine explique la raison dans le corps de la réponse
            if r.status_code != 200:
                raise RuntimeError(f"Earth Engine refuse la tuile {f.name} ({r.status_code}) : {r.text[:500]}")
            f.write_bytes(r.content)
    ouverts = [rasterio.open(f) for f in morceaux]
    mosaique, transform = merge(ouverts)
    profil = ouverts[0].profile | {"width": mosaique.shape[2], "height": mosaique.shape[1], "transform": transform, "compress": "deflate"}
    for o_ in ouverts:
        o_.close()
    sortie = C.INTER / f"{nom}.tif"
    with rasterio.open(sortie, "w", **profil) as d:
        d.write(mosaique)
    print(f"  {sortie.name} : {mosaique.shape[2]} x {mosaique.shape[1]} pixels de {pas_m} m")


def main():
    ee.Initialize(project=os.environ["EE_PROJECT"])
    C.INTER.mkdir(parents=True, exist_ok=True)
    bornes = bornes_utm()
    zone = ee.Geometry.Rectangle(C.EMPRISE)

    # produit 1 : dNBR Sentinel-2 (NBR avant moins NBR après), en millièmes pour tenir en entier 16 bits
    dnbr = nbr(*C.AVANT, zone).subtract(nbr(*C.APRES, zone))
    telecharger(dnbr.multiply(1000).round().toInt16().unmask(-32768), "dnbr_s2_10m", 10, bornes)

    # produit 2 : année de perte de Global Forest Change (0 sans perte), sur la forêt de 2000 ; l'année 2022 est retenue à l'étape 2
    gfc = ee.Image(C.GFC)
    annee = gfc.select("lossyear").updateMask(gfc.select("treecover2000").gte(C.COUVERT_MIN)).unmask(0)
    telecharger(annee.toUint8(), "annee_perte_gfc_30m", 30, bornes)

    # images à afficher dans QGIS pour remplir l'échantillon de l'étape 3
    telecharger(fausses_couleurs(composite(*C.AVANT, zone)), "s2_avant_fausses_couleurs_10m", 10, bornes)
    telecharger(fausses_couleurs(composite(*C.APRES, zone)), "s2_apres_fausses_couleurs_10m", 10, bornes)

    # domaine commun : arbres de WorldCover 2021, à 10 et 30 m
    arbres = ee.ImageCollection("ESA/WorldCover/v200").first().eq(C.WORLDCOVER_ARBRES).toUint8()
    telecharger(arbres, "foret_10m", 10, bornes)
    telecharger(arbres.reduceResolution(ee.Reducer.mode(), maxPixels=64).toUint8(), "foret_30m", 30, bornes)
    print("Étape 1 terminée")


if __name__ == "__main__":
    main()
