# Étape 4 : indicateurs de performance des deux produits, contre les contours EFFIS puis contre l'échantillon photo-interprété

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, str(Path(__file__).parent))
import config as C

NOMS = {10: "dNBR Sentinel-2 (10 m)", 30: "Perte GFC 2022 (30 m)"}
# classes de distance au bord des contours EFFIS (m), pour mesurer l'effet de lisière
BORDS = [0, 30, 100, 300, 1000, np.inf]


def lire(nom):
    with rasterio.open(C.INTER / f"{nom}.tif") as r:
        return r.read(1), r.transform


def indicateurs(carte, ref):
    vp = int((carte & ref).sum())
    fp = int((carte & ~ref).sum())
    fn = int((~carte & ref).sum())
    vn = int((~carte & ~ref).sum())
    return {"vrais_positifs": vp, "faux_positifs": fp, "faux_negatifs": fn, "vrais_negatifs": vn, "precision_globale": (vp + vn) / (vp + fp + fn + vn), "commission": fp / max(vp + fp, 1), "omission": fn / max(vp + fn, 1), "f1": 2 * vp / max(2 * vp + fp + fn, 1), "iou": vp / max(vp + fp + fn, 1)}


def contre_effis():
    lignes, bords = [], []
    for pas in (10, 30):
        carte, _ = lire(f"carte_{pas}m")
        ref, _ = lire(f"reference_{pas}m")
        valide = carte != 255
        c, r = carte[valide] == 1, ref[valide] == 1
        ha = pas * pas / 1e4
        lignes.append({"produit": NOMS[pas], "surface_detectee_ha": c.sum() * ha, "surface_effis_ha": r.sum() * ha} | indicateurs(c, r))
        # distance de chaque pixel au bord le plus proche d'un contour (dedans comme dehors)
        dist = np.where(ref == 1, distance_transform_edt(ref == 1), distance_transform_edt(ref != 1)) * pas
        for a, b in zip(BORDS[:-1], BORDS[1:]):
            m = valide & (dist > a) & (dist <= b)
            if m.sum() == 0:
                continue
            bords.append({"produit": NOMS[pas], "distance_bord_m": f"{a:.0f}-{b:.0f}" if np.isfinite(b) else f"{a:.0f} et plus", "pixels": int(m.sum()), "desaccord": float(((carte == 1) != (ref == 1))[m].mean())})
    # variante GFC : pertes 2022 ou 2023, pour compter les coupes de bois brûlé faites l'année suivante
    annee, _ = lire("annee_perte_gfc_30m")
    ref, _ = lire("reference_30m")
    valide = ref != 255
    c, r = np.isin(annee[valide], [C.ANNEE_PERTE, C.ANNEE_PERTE + 1]), ref[valide] == 1
    lignes.append({"produit": "Perte GFC 2022 ou 2023 (30 m)", "surface_detectee_ha": c.sum() * 0.09, "surface_effis_ha": r.sum() * 0.09} | indicateurs(c, r))
    return pd.DataFrame(lignes), pd.DataFrame(bords)


def sensibilite():
    # dNBR : indicateurs contre EFFIS pour plusieurs seuils publiés, pour montrer le poids de ce choix
    d, _ = lire("dnbr_s2_10m")
    ref, _ = lire("reference_10m")
    valide = ref != 255
    r = ref[valide] == 1
    lignes = [{"seuil_dnbr": s} | indicateurs(d[valide] >= s * 1000, r) for s in C.DNBR_SEUILS]
    # GFC : année de perte attribuée aux pixels brûlés selon EFFIS (pertes plus tardives = coupes sanitaires ?)
    annee, _ = lire("annee_perte_gfc_30m")
    ref30, _ = lire("reference_30m")
    a = annee[ref30 == 1]
    annees = pd.Series(a).value_counts().sort_index().rename_axis("annee_perte").reset_index(name="pixels")
    annees["annee_perte"] = annees.annee_perte.map(lambda x: "aucune" if x == 0 else str(2000 + x))
    annees["part"] = annees.pixels / annees.pixels.sum()
    return pd.DataFrame(lignes), annees


def olofsson(n, w, surface):
    # estimateurs de bonne pratique (Olofsson et al., 2014) : matrice en proportions de surface, précisions et surface brûlée avec IC à 95 %
    ni = n.sum(axis=1)
    p = w[:, None] * n / ni[:, None]
    pj = p.sum(axis=0)
    ua = np.diag(p) / p.sum(axis=1)
    pa = np.diag(p) / pj
    se = np.sqrt(((w[:, None] ** 2) * (n / ni[:, None]) * (1 - n / ni[:, None]) / (ni[:, None] - 1)).sum(axis=0))
    return {"precision_globale": np.trace(p), "precision_utilisateur_brule": ua[1], "precision_producteur_brule": pa[1], "surface_brulee_estimee_ha": pj[1] * surface, "ic95_ha": 1.96 * se[1] * surface}


def contre_echantillon():
    f = C.REFERENCE / "echantillon_a_interpreter.gpkg"
    if not f.exists():
        print("  pas d'échantillon : lancer e3_echantillon.py puis le photo-interpréter")
        return None
    pts = gpd.read_file(f)
    lignes = []
    for pas in (10, 30):
        p = pts[pts.produit == f"{pas}m"]
        if p.brule.isna().any():
            print(f"  échantillon {pas} m : {p.brule.isna().sum()} points sur {len(p)} pas encore interprétés, estimation reportée")
            continue
        carte, transform = lire(f"carte_{pas}m")
        lig, col = rasterio.transform.rowcol(transform, p.geometry.x, p.geometry.y)
        strate = carte[lig, col].astype(int)
        valide = carte != 255
        # poids des strates : part de la surface comparée classée 0 ou 1 par la carte
        w = np.array([(carte[valide] == k).mean() for k in (0, 1)])
        n = np.array([[((strate == i) & (p.brule.astype(int).to_numpy() == j)).sum() for j in (0, 1)] for i in (0, 1)])
        lignes.append({"produit": NOMS[pas], "points": len(p)} | olofsson(n, w, valide.sum() * pas * pas / 1e4))
    return pd.DataFrame(lignes) if lignes else None


def main():
    C.RESULTATS.mkdir(exist_ok=True)
    tab, bords = contre_effis()
    tab.round(3).to_csv(C.RESULTATS / "indicateurs_effis.csv", index=False)
    bords.round(3).to_csv(C.RESULTATS / "desaccord_selon_bord.csv", index=False)
    print(tab[["produit", "surface_detectee_ha", "surface_effis_ha", "commission", "omission", "f1"]].round(3).to_string(index=False))
    print(bords.round(3).to_string(index=False))
    sens, annees = sensibilite()
    sens.round(3).to_csv(C.RESULTATS / "sensibilite_seuil_dnbr.csv", index=False)
    annees.round(3).to_csv(C.RESULTATS / "annee_perte_gfc_dans_effis.csv", index=False)
    print(sens[["seuil_dnbr", "commission", "omission", "f1"]].round(3).to_string(index=False))
    print(annees.round(3).to_string(index=False))
    ech = contre_echantillon()
    if ech is not None:
        ech.round(3).to_csv(C.RESULTATS / "indicateurs_echantillon.csv", index=False)
        print(ech.round(3).to_string(index=False))
    print("Étape 4 terminée")


if __name__ == "__main__":
    main()
