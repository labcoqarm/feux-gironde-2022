# Étape 2 : contours de référence EFFIS rasterisés sur les grilles des deux produits, cartes binaires brûlé ou perdu

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).parent))
import config as C


def lire_reference():
    # contours des surfaces brûlées téléchargés à la main depuis EFFIS (voir le README), un seul fichier dans donnees/reference
    fichiers = [f for f in C.REFERENCE.iterdir() if f.suffix.lower() in (".gpkg", ".shp", ".geojson", ".json") and not f.name.startswith("echantillon")]
    if len(fichiers) != 1:
        raise RuntimeError(f"il faut un seul fichier de contours EFFIS dans {C.REFERENCE}, trouvé : {[f.name for f in fichiers]}")
    ref = gpd.read_file(fichiers[0])
    zone = gpd.GeoSeries([box(*C.EMPRISE)], crs=4326).to_crs(ref.crs).iloc[0]
    ref = ref[ref.intersects(zone)].to_crs(C.CRS)
    if len(ref) == 0:
        raise RuntimeError(f"aucun contour de {fichiers[0].name} dans l'emprise {C.EMPRISE}")
    print(f"  référence : {len(ref)} contours, {ref.area.sum() / 1e4:.0f} ha dans l'emprise ({fichiers[0].name})")
    ref.to_file(C.INTER / "reference_effis.gpkg", driver="GPKG")
    return ref


def ecrire(nom, data, profil):
    with rasterio.open(C.INTER / f"{nom}.tif", "w", **(profil | {"dtype": "uint8", "nodata": 255, "count": 1, "compress": "deflate"})) as d:
        d.write(data, 1)


def main():
    ref = lire_reference()
    for pas, produit in ((10, "dnbr_s2_10m"), (30, "annee_perte_gfc_30m")):
        with rasterio.open(C.INTER / f"{produit}.tif") as r:
            valeurs, profil = r.read(1), r.profile
        with rasterio.open(C.INTER / f"foret_{pas}m.tif") as r:
            foret = r.read(1) == 1
        brule_ref = rasterize(((g, 1) for g in ref.geometry), out_shape=valeurs.shape, transform=profil["transform"], fill=0, dtype="uint8")
        if pas == 10:
            # pixels sans image claire ni avant ni après : hors comparaison
            valide = foret & (valeurs != -32768)
            carte = valeurs >= C.DNBR_BRULE * 1000
        else:
            valide = foret
            carte = valeurs == C.ANNEE_PERTE
        ecrire(f"carte_{pas}m", np.where(valide, carte, 255).astype("uint8"), profil)
        ecrire(f"reference_{pas}m", np.where(valide, brule_ref, 255).astype("uint8"), profil)
        surf = (pas * pas) / 1e4
        print(f"  {pas} m : {valide.sum() * surf:.0f} ha de forêt comparée, {(carte & valide).sum() * surf:.0f} ha détectés, {(brule_ref.astype(bool) & valide).sum() * surf:.0f} ha brûlés selon EFFIS")
    print("Étape 2 terminée")


if __name__ == "__main__":
    main()
