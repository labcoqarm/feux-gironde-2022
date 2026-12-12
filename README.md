# Validation de deux produits satellitaires sur les feux de Gironde de 2022

Les feux de La Teste-de-Buch et de Landiras ont démarré le 12 juillet 2022 ; Landiras a repris en août. Ce dépôt compare deux cartes de surfaces forestières perdues à une référence, et mesure où et pourquoi elles se trompent.

Produits évalués :

- dNBR Sentinel-2 à 10 m, calculé ici : NBR médian avant le 10 juillet moins NBR médian de septembre à mi-octobre 2022, nuages retirés avec Cloud Score+, pixel brûlé au-dessus de 0,27 (limite basse de la sévérité « modérée-faible » chez Key et Benson, 2006) ; la limite de 0,1 de la sévérité faible détecte trois fois trop de surface en 2022, la sécheresse de l'été faisant baisser le NBR de toute la forêt (sensibilité au seuil dans `resultats/sensibilite_seuil_dnbr.csv`) ;
- perte forestière 2022 de Global Forest Change v1.13 (Hansen et al., 2013), à 30 m, forêt définie par un couvert arboré 2000 d'au moins 30 % ; l'année de perte attribuée aux pixels brûlés selon EFFIS est aussi relevée, une perte datée de 2023 pouvant venir des coupes de bois brûlé après les feux.

Références :

- contours des surfaces brûlées d'EFFIS (comparaison exhaustive, pixel à pixel) ;
- échantillon aléatoire stratifié de 300 points par produit, photo-interprétés sur Sentinel-2 avant et après (estimateurs d'Olofsson et al., 2014 : précisions et surface brûlée avec intervalle de confiance).

La comparaison se limite à la forêt d'ESA WorldCover 2021, cartographiée avant les feux.

Le radar Sentinel-1 n'est pas validé comme troisième produit : l'étape 6 montre seulement ce qu'il voit. Série de rétrodiffusion VH et VV sur 2022, une seule orbite relative pour garder le même angle de visée, moyenne dans les contours EFFIS de plus de 1 000 ha contre une couronne de forêt non brûlée de 1 à 3 km autour.

## Résultats contre EFFIS

Sur la forêt comparée, le dNBR détecte 22 643 ha pour 20 384 ha brûlés selon EFFIS. Il en ajoute 25 % hors des contours (commission) et en oublie 17 % (omission), soit un F1 de 0,79. Son désaccord avec EFFIS est de 17 % à moins de 30 m d'un bord de contour et de 3 % au-delà de 1 km : la plus grande part de l'écart se joue en lisière.

La perte GFC 2022 ne retrouve que 19 % de la surface brûlée (omission de 81 %). Dans les contours EFFIS, GFC date plus de pixels perdus en 2023 (25 %) qu'en 2022 (19 %), et 27 % n'ont aucune perte. En comptant 2022 et 2023, l'omission tombe à 57 %.

Le radar voit les feux : de septembre à mi-octobre, la forêt brûlée renvoie 0,6 dB de moins en VH que la forêt voisine, alors que l'écart était stable avant juillet.

## Résultats sur l'échantillon photo-interprété

Sur les 300 points de chaque produit, le dNBR a une précision globale de 95 %. Parmi les points qu'il classe brûlés, 64 % le sont à l'image (précision utilisateur), et il retrouve 86 % des points brûlés (précision producteur). Sa commission est donc plus forte qu'avec EFFIS (36 % contre 25 %) : une partie de la forêt assombrie par la sécheresse dépasse le seuil de 0,27 sans avoir brûlé.

La perte GFC 2022 a une précision globale de 88 %, mais ne retrouve que 15 % des points brûlés, ce qui confirme l'omission mesurée contre EFFIS (81 %).

La surface brûlée de forêt estimée avec l'échantillon est de 16 800 ha ± 3 700 ha (IC à 95 %) avec les strates du dNBR, et de 25 700 ha ± 9 800 ha avec celles de GFC. Les deux intervalles contiennent les 20 400 ha d'EFFIS. L'intervalle de GFC est large parce que sa strate « non brûlé » contient beaucoup de surface brûlée.

Les 600 points ont été interprétés sur les composites Sentinel-2 en fausses couleurs (B12, B8, B4) avant et après les feux, sans voir les cartes évaluées. Un champ récolté ou labouré compte comme non brûlé.

![Accord de chaque produit avec EFFIS](resultats/fig1_cartes_accord.png)

![Désaccord selon la distance au bord](resultats/fig2_desaccord_bord.png)

## Chaîne

| Étape | Script | Sortie |
|---|---|---|
| 1 | `chaine/e1_produits_gee.py` | dNBR, perte GFC et masques forêt, téléchargés depuis Earth Engine |
| 2 | `chaine/e2_reference.py` | contours EFFIS rasterisés, cartes binaires sur le domaine forêt |
| 3 | `chaine/e3_echantillon.py` | points à photo-interpréter dans QGIS |
| 4 | `chaine/e4_validation.py` | indicateurs contre EFFIS, désaccord selon la distance au bord, estimations sur échantillon |
| 5 | `chaine/e5_figures.py` | cartes d'accord et graphique des lisières |
| 6 | `chaine/e6_sentinel1.py` | série de rétrodiffusion Sentinel-1 2022 (brûlé contre forêt voisine) et différence VH avant-après |

Paramètres (emprise, dates, seuils, taille de l'échantillon) : `chaine/config.py`.

## Lancer

```
conda activate bouquetin
set EE_PROJECT=nom-du-projet-earth-engine
python chaine\e1_produits_gee.py
python chaine\e2_reference.py
python chaine\e3_echantillon.py
python chaine\e4_validation.py
python chaine\e5_figures.py
python chaine\e6_sentinel1.py
```

Avant l'étape 2, déposer dans `donnees/reference/` un seul fichier de contours EFFIS (base des surfaces brûlées, page « Data and services » du site EFFIS), limité à 2022 si possible. Le script garde les contours qui touchent l'emprise.

Après l'étape 3, ouvrir `donnees/reference/echantillon_a_interpreter.gpkg` dans QGIS avec les images Sentinel-2 avant et après, et remplir le champ `brule` (1 brûlé, 0 non brûlé ; un champ récolté ou labouré compte 0). La strate de chaque point n'est pas dans le fichier, pour ne pas orienter l'interprétation. Relancer ensuite l'étape 4.

## Indicateurs

- commission : part de la surface détectée hors des contours de référence ;
- omission : part de la surface brûlée de référence non détectée ;
- F1 et IoU : accord global sur la classe brûlée ;
- désaccord par classe de distance au bord des contours (0-30 m, 30-100 m, 100-300 m, 300-1000 m, au-delà) pour isoler l'effet de lisière et de résolution.

## Limites connues

- Les contours EFFIS viennent eux-mêmes de satellites (MODIS, VIIRS, Sentinel-2) et englobent des îlots non brûlés : c'est une référence, pas une vérité terrain.
- La perte GFC 2022 compte aussi les coupes rases de la forêt des Landes, qui apparaissent comme fausses détections.
- Le dNBR ne voit pas un feu de sous-bois sous une canopée restée verte.
- L'interprétation des points repose sur les mêmes images Sentinel-2 que le dNBR, à 10 m : un feu de sous-bois léger y reste difficile à voir, pour l'interprète comme pour le dNBR.

## Sources et licences

- Copernicus Sentinel-1 GRD (mode IW, rétrodiffusion calibrée en dB par Earth Engine) et Copernicus Sentinel-2 niveau 2A, données Copernicus modifiées (2022), libres d'usage avec mention de la source.
- Cloud Score+ S2_HARMONIZED (Google, Pasquarella et al., 2023), via Earth Engine, licence CC BY 4.0.
- Hansen, M. C. et al. (2013). High-resolution global maps of 21st-century forest cover change. Science 342, 850-853. Global Forest Change v1.13, licence CC BY 4.0.
- ESA WorldCover 2021 v200, licence CC BY 4.0.
- Contours des surfaces brûlées EFFIS, Copernicus Emergency Management Service, Centre commun de recherche de la Commission européenne et réseau EFFIS, licence CC BY 4.0. Le fichier n'est pas redistribué ici : il se télécharge sur le site EFFIS.
- Key, C. H. et Benson, N. C. (2006). Landscape Assessment (LA). FIREMON, USDA Forest Service, RMRS-GTR-164-CD.
- Olofsson, P. et al. (2014). Good practices for estimating area and assessing accuracy of land change. Remote Sensing of Environment 148, 42-57.
