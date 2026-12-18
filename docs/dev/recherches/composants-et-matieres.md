# Composants, prix et matières

Recherche du 15 décembre 2026 pour `choix-doseur`.

**[L]** : page ou fiche technique ouverte. **[X]** : lu seulement dans un extrait de recherche, **à revérifier**. **[D]** : notre déduction. Prix TTC, hors livraison, sauf mention.

## Moteur du doseur

| Modèle | Prix | À vide | Couple (kg·cm) | Courant |
| --- | --- | --- | --- | --- |
| [Pololu 4756](https://www.gotronic.fr/art-motoreducteur-encodeur-4756-28114.htm), encodeur | 74,00 € [L] | 76 tr/min | 10 conseillé au plus, 45 bloqué | 5,5 A bloqué |
| [37Y3530-131](https://www.gotronic.fr/art-motoreducteur-encodeur-37y3530-131-20604.htm), encodeur | 26,30 € [L] | 83 tr/min | 3 nominal, 45 bloqué | 7 A bloqué |
| [42STH38-27](https://www.gotronic.fr/art-moteur-42sth38-27-18838.htm), pas à pas réduit | 64,90 € [L] | environ 40 tr/min | 30 en maintien | 1,6 A par phase |

Aucun chiffre de bruit ni de maintien hors tension trouvé. L’effort demandé par les croquettes est inconnu : à mesurer. Limiter le courant sur la carte [D].

## Bec et basculement de la pesée

- [DSS-M15S 270° avec retour de position](https://www.gotronic.fr/art-servomoteur-270-dss-m15s-fb-31454.htm), 18,50 € [L] : 11,5 kg·cm et 1,8 A à 6 V, bloqué. Six positions en arc devant le module, dos au mur : 36° d’écart au plus, pour tenir dans 180° [D].
- [SER0030](https://www.gotronic.fr/art-servomoteur-20kg-180-47639.htm), 17,20 € [L] ; couple absent de la page.
- [Microrupteur MS12R](https://www.gotronic.fr/art-microrupteur-ms12r-71.htm), 2,80 € [L].
- Tour complet : [17HM15-0904S](https://www.gotronic.fr/art-moteur-17hm15-0904s-23049.htm), 25,70 € [L], et [capteur à effet Hall](https://www.gotronic.fr/art-capteur-a-effet-hall-a3141-ky003hms-29150.htm), 3,30 € [L].

## Capteur de poids

| Capteur | Prix | Linéarité, hystérésis, répétabilité | Fluage, 30 min | Dérive du zéro, 10 °C |
| --- | --- | --- | --- | --- |
| [1 kg avec HX711](https://www.gotronic.fr/art-capteur-de-force-1-kg-ampli-hx711-01-34888.htm) | 7,50 € [L] | « ± 0,02 % » = 0,2 g | non publié | non publiée |
| [CZL635 5 kg](https://www.gotronic.fr/art-capteur-de-force-5-kg-czl635-5-17599.htm) | 9,50 € [L] | 2,5 g chacune | 5 g | 2,5 g |
| [TAL220F 3 kg](https://cdn.shopify.com/s/files/1/0761/6561/1847/files/TAL220F.pdf) | aucun prix en euros | 1,5 g | 3 g | 6 g |

- Le 1 kg ne convient que si le bac, les croquettes et le choc de leur chute restent sous 1 kg [D].
- Remettre à zéro avant chaque pesée enlève l’essentiel de la dérive et du fluage [D]. Les erreurs du 5 kg se combinent à environ 4 g au pire [D].
- Le « PRES02 » 2 kg de GoTronic ne convient pas : sa page dit qu’il détecte une présence.

| Convertisseur | JLCPCB | Stock | Prix unitaire (sans doute en dollars) |
| --- | --- | --- | --- |
| HX711 | C6705483 | 185 755 | 0,50 |
| ADS1232 | C27919 | 3 850 | 2,63 |
| NAU7802 | C2614351 | 2 012 | 1,93 |

Tous sont des pièces « Extended » [L]. Le capteur limite la précision, pas le convertisseur [D].

## Niveaux

- Réservoir : [VL53L4CD](https://www.gotronic.fr/art-capteur-de-distance-vl53l4cd-ada5396-35216.htm), 20,90 € [L]. Risque : la poussière sur sa fenêtre [D].
- Eau : [SEN0204](https://www.gotronic.fr/art-capteur-de-niveau-gravity-sen0204-25154.htm), 15,20 € [L], à travers 0 à 13 mm de paroi non métallique, 5 mA. Remplaçant : [capteur capacitif compact](https://www.gotronic.fr/art-capteur-niv--capa-compact-49745.htm), 10,50 € [L], à travers 15 mm de paroi au plus ([DFRobot](https://wiki.dfrobot.com/sen0715/) [L]).

## Batterie et charge

| Batterie | Prix | Durée de vie | Remarques |
| --- | --- | --- | --- |
| [Power-Sonic PS-1270, plomb 12 V 7 Ah](https://www.gotronic.fr/art-batterie-ps1270gb-5655.htm) | 24,90 € [L] | 5 ans en maintien [X] | maintien à 13,5 à 13,8 V [X] ; 2,17 kg |
| [PowerBrick+ LiFePO4 12,8 V 7,5 Ah](https://www.wattuneed.com/fr/batteries-lithium/6752-batterie-lithium-powerbrick-pb1275-75-ah-128-v-lifepo4-0712971137790.html) | 94,12 € [L] | plus de 3 000 cycles (vendeur) | la page mélange des données de 7,5 et 75 Ah : à confirmer |

**Circuits de charge pour la carte** : BQ24650 (C53712, 5 700 en stock), prévu pour le plomb et la LiFePO4 ; BQ24610 (C19384, 5 739 en stock), pour le Li-ion et le plomb, avec gestion de la source.

Écarté : le chargeur [Mean Well DRC-40A](https://fr.rs-online.com/web/p/onduleurs/2835751), 34,06 € [X], car le 230 V entrerait dans le module.

**Bloc secteur**, hors du module. Prix TTC chez BerryBase, livraison vers l’UE 9,90 € [L].

| Modèle | Prix | Sortie | Remarques |
| --- | --- | --- | --- |
| [Mean Well GST60A18-P1J](https://www.berrybase.de/en/meanwell-gst60a18-p1j-switching-power-supply-18v-dc-3.33a-with-hollow-plug-5.5x2.1mm), retenu | 19,90 € [L] | 18 V ± 3 %, 3,33 A, 60 W ([fiche](https://www.meanwell.com/Upload/PDF/GST60A/GST60A-SPEC.PDF) [L]) | fiche 5,5 × 2,1 mm ; cordon C13 vendu à part |
| [Mean Well GST90A19-P1M](https://www.berrybase.de/en/meanwell-gst90a19-p1m-switching-power-supply-19v-dc-4.74a-with-hollow-plug-5.5x2.5mm), repli | 29,90 € [L] | 19 V, 4,74 A, 90 W ([fiche](https://www.meanwell.com/Upload/PDF/GST90A/GST90A-SPEC.PDF) [L]) | fiche 5,5 × 2,5 mm |

15 V est trop juste : 14,55 V au plus bas, pour une charge au plomb jusqu’à 14,7 V, limitée à 2,1 A ([PS-1270](https://dgs.dc.gov/sites/default/files/dc/sites/dgs/event_content/attachments/J.6I%20Power%20Sonic%201270.pdf) [L]). Le BQ24650 accepte 5 à 28 V en entrée [L]. Pire cas estimé à 46,5 W, calcul sur la page du site [D].

**Caractéristiques pour la carte et les plans** : dans `composants/composants.json`, avec une fiche par valeur [L]. Les fiches se contredisent sur trois points :

- DSS-M15S bloqué à 6 V : 1,8 A selon GoTronic, 1,4 A selon DFRobot. Retenu : 1,8 A.
- Capteur de 1 kg : section de 15 × 14,2 mm dans le texte, de 12,7 × 12,7 mm sur le plan. À mesurer.
- Pololu 4756 : 10 kg·cm en instantané selon GoTronic, mais 10 en continu et 25 en instantané selon [Pololu](https://www.pololu.com/file/0J1736/pololu-37d-metal-gearmotors-rev-1-2.pdf), qui conseille 25 % du courant bloqué au plus.

**Énergie, estimation [D].** Wi-Fi connecté : 38 à 40 mA en moyenne ([Espressif](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-guides/low-power-mode/low-power-mode-wifi.html)). Toute la carte comptée à 1 W, soit 24 Wh par jour ; un repas de 6 portions, 2 Wh.

| Batterie | 2 repas par jour (28 Wh) | 6 repas par jour (36 Wh) |
| --- | --- | --- |
| Plomb, 50 % utilisables (42 Wh) | 1,5 jour | 1,2 jour |
| LiFePO4, 80 % utilisables (77 Wh) | 2,7 jours | 2,1 jours |

## Contact alimentaire

| Matière | Ce que dit le fabricant ou le service |
| --- | --- |
| PA12 MJF de HP | **Exclu** : [aucune matière 3D HP](https://www.sculpteo.com/wp-content/uploads/2026/07/02.HP203D20HR20PA1220Summary20of20Regulatory20Compliance20and20Environmental20Attributes_February20202320A4-5.pdf) n’est prévue pour le contact alimentaire [L] |
| PA12 W de Weerg | 1935/2004 et 10/2011 : « NO » [L] |
| [PA12 Blue SLS de Sculpteo](https://info.sculpteo.com/hubfs/Material%20documentation/SLS/Food%20grade%20PA12%20(blue)/TDS%20PA12%20Blue%20Food%20grade_V2.pdf) | Cite 1935/2004, 10/2011 et 2023/2006 ; poli, paroi de 1,5 mm au moins, 310 × 310 × 590 mm au plus ; déclaration annuelle sur demande ; essai OM3 : contact chaud et court, sans stockage long ensuite (fiche de janvier 2024) [L] |
| [PA12 Food Grade Blue d’Oceanz](https://www.oceanz.eu/en/3d-printing/materials/Oceanz-PA12-food-grade-blue/) | 1935/2004, 10/2011 et 2023/2006 ; essai OM3, tous types d’aliments ; déclaration avec chaque commande ; 300 × 300 × 600 mm au plus ([fiche de juillet 2026](https://www.oceanz.eu/wp-content/uploads/2025/05/Oceanz_Datasheet_Food-grade_PA12-BLUE.pdf)) [L] |
| [ePETG de FormFutura](https://www.formfutura.com/web/content/281457?download=true) | Les limites s’appliquent à la pièce finie : à vérifier par l’utilisateur [L] |
| [Résines Formlabs](https://formlabs.com/eu/support/Are-Formlabs-resins-food-safe-or-biocompatible/) | Non approuvées pour l’alimentaire [L] |
| PP, TPU et inox imprimés | Aucune déclaration exploitable trouvée |

La déclaration d’un filament ne couvre pas la pièce imprimée.

**Silicone.** Plaque RS 205-537, déclarée FDA et 1935/2004 : 463,67 € [X]. [RS 878-8578](https://fr.rs-online.com/web/p/plaques-en-caoutchouc/8788578), 600 × 600 × 3 mm : 120,84 € [X], mais FDA et WRAS seulement.

| Plaque de 2 mm | Prix | Ce que dit le vendeur |
| --- | --- | --- |
| [Persicaner EPSI02T40](https://www.persicaner.at/produkt/silikonplatte-2mm-transparent/), 40 Shore A, retenue | 106,21 € TTC le m² [L] ; 0,3 m² : 31,86 € [D] | 1935/2004, 2023/2006, FDA 177.2600, BfR XV, sans BPA [L] ; [fiche](https://www.persicaner.at/wp-content/uploads/2024/11/epsi_40_2024.pdf) : 625 % d’allongement [L] |
| [THS Straub](https://www.ths-straub.de/Technische-Gummiwaren/Silikon-Platten-und-Profile/Silikonplatten/Silikonplatte-2-mm-transparent-40-GRAD-ShA::22896.html), 40 Shore A | 127,18 € hors taxes le m² [L] | « lebensmittelecht », aucun règlement cité [L] |
| Merefsa PPLSST60300020N, 60 Shore A, 300 × 300 mm, repli | 6,69 € hors taxes [X] | « alimentaire » [X] ; la page refuse la lecture automatique |

Persicaner livre à 14,40 € en Allemagne et sur demande en France [L]. La quantité minimale n’est pas indiquée.

**Réservoir.** [Fût PEHD de 60 L](https://www.hellopro.fr/fut-a-ouverture-totale-de-60-litres-2006858-8621696-produit.html) vendu comme alimentaire, 24,50 € [L]. [Bac à croquettes de 40 L](https://www.zoomalia.com/animalerie/conteneur-a-croquettes-pour-chien-optimus-40l-soit-14kg-p-120070.html), 19,99 € ou 39,99 € selon l’extrait [X], sans déclaration trouvée. [Bac incliné Plast Team de 40 L](https://www.boites-de-rangement.com/bac-de-rangement/4103-bac-de-rangement-couvercle-incline-40-l-plast-team.html), polypropylène, 21,48 € TTC, « convient à un usage alimentaire, pour aliments secs, croquettes pour animaux », sans règlement cité [L]. [Bac à ingrédients de 40 L](https://www.ops.fr/p-191-bac-a-ingredients-40l.html) en PEHD, 48,00 € TTC sans couvercle [L]. Autres bacs de 40 L : 55 à 57 € [X].

Cuves comparées le 16 décembre 2026 pour `plans-distributeur` : `reservoirs` de `composants/composants.json` [L]. La [déclaration de Sterk Plast](https://www.plasteelaste.de/media/pdf/a0/2c/56/KE-STERK-Konformitatserklarung-2023K66zpA1zLVxqi.pdf) (20 juillet 2023) cite 1935/2004 et 10/2011, des aliments solides (« vegetables, fruits, sugar, rice, pasta »), un an et 40 °C au plus, et un usage conforme à la destination [L]. Aucune cuve en plastique à entonnoir avec une déclaration européenne n’a été trouvée. L’inox relève en France de l’arrêté du 13 janvier 1976 : déclaration écrite et bulletin d’analyse, selon la DGCCRF [X].

Le règlement 1935/2004 vise les denrées alimentaires, dont l’aliment pour animaux ne fait pas partie : il sert ici d’exigence choisie [D].

## Prix des pièces imprimées

Aucun prix au cm³ de Sculpteo trouvé : ses pages refusent la lecture automatique.

| Source | Prix | Par cm³ |
| --- | --- | --- |
| [Imprimakers](https://imprimakers.com/fr/commander-impression-3d-en-ligne/), PA12 ordinaire | environ 47 € TTC pour 100 cm³ [L] | 0,47 € |
| [Gsun3D](https://www.gsun3d-france.com/post/combien-co%C3%BBte-quel-est-le-prix-d-une-impression-3d-en-ligne-d%C3%A9cryptage-complet-pour-particuliers), frittage (SLS) | fourchette générale [L] | 0,50 à 1,50 € |
| [3dprintpick](https://3dprintpick.com/sls-3d-printing-service), « food-safe PA12 » par Craftcloud, novembre 2026 | 36,41 $ pour 22,5 cm³, et 23 $ de livraison [L] | 1,62 $ |
| [Edufacturing](https://edufacturing.com/en/showroom/guide/sls-pa12), PA12 ordinaire | 0,10 à 0,30 €, plus 15 à 30 € par pièce [L] | non retenu : frais fixes à part |

Retenu : 0,47 à 1,50 € par cm³ [D]. Livraison dans l’Union européenne : 10 à 30 € selon Edufacturing [L]. Les volumes sont dans `composants/composants.json`.

Livraison [GoTronic](https://www.gotronic.fr/page/livraison) : offerte dès 180 € [L]. Le panier retenu fait 182,30 € : un article en moins, et elle coûte jusqu’à 7,90 €.

## Achats en plus de la carte

Prix, liens et remplaçants : `achatsCarte`, dans `composants/composants.json`. Ce qui a décidé :

- **DevKitC-1** : les rangées J1 et J3 du [guide d’Espressif](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) sont celles de la carte [L]. Sur les modules « R16V », GPIO47 et GPIO48 travaillent en 1,8 V ([fiche du module](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) [L]) : écartés, la carte se sert de GPIO47. En rupture chez GoTronic et BerryBase, en stock chez Reichelt [L].
- **Sonde** : coefficient B de 3435 sur la page de GoTronic [L], comme la sonde 103AT-2 des calculs [D].
- **Câble de batterie** : le seul trouvé avec des cosses de 4,8 mm et un porte-fusible. Les embouts de l’autre côté sont vus sur la photo, pas écrits [L].
- **Voyant** : aucun modèle tricolore à anode commune déjà câblé n’a été trouvé, d’où une LED et des cordons.
- **Pilote pas à pas** : GoTronic et BerryBase vendent le leur avec les broches à souder [L].

## Reste à chercher

1. Les déclarations de conformité de Fillamentum (ou de Nanovia) et de Persicaner, et la durée de contact qu’elles couvrent.
2. ~~Un devis de Sculpteo, une fois les pièces dessinées.~~ Lu le 18 décembre 2026 (#27) : 1 524,05 € TTC pour les douze pièces, le PA12 alimentaire lissé, livraison offerte [L]. Trop cher : les pièces s’impriment à la maison, en PETG, sur une Sovol SV08 (423 à 599 €) [L].
3. Le port de Persicaner vers la France et sa quantité minimale.
4. Le prix du bac à croquettes et des articles marqués [X].

5. Le courant que supporte l’adaptateur Delock 64281, et la livraison en France d’Amumot et de StepStick.pl.
6. Les caractéristiques marquées « non trouvée » sur la page : à mesurer sur les pièces.

Les prix GoTronic et Wattuneed des composants retenus et de leurs remplaçants ont été relus le 15 décembre 2026 : aucun n’a changé.
