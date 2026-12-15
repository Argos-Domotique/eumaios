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

- [DSS-M15S 270° avec retour de position](https://www.gotronic.fr/art-servomoteur-270-dss-m15s-fb-31454.htm), 18,50 € [L] : 11,5 kg·cm et 1,8 A à 6 V, bloqué. Six positions en arc, espacées de 54° [D].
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
- Eau : [SEN0204](https://www.gotronic.fr/art-capteur-de-niveau-gravity-sen0204-25154.htm), 15,20 € [L], à travers 0 à 13 mm de paroi non métallique, 5 mA. Remplaçant : [capteur capacitif compact](https://www.gotronic.fr/art-capteur-niv--capa-compact-49745.htm), 10,50 € [L], épaisseur non indiquée.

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
| [PA12 Blue SLS de Sculpteo](https://info.sculpteo.com/hubfs/Material%20documentation/SLS/Food%20grade%20PA12%20(blue)/TDS%20PA12%20Blue%20Food%20grade_V2.pdf) | Cite 1935/2004, 10/2011 et 2023/2006 ; poli, paroi de 1,5 mm au moins, 310 × 310 × 590 mm au plus ; déclaration annuelle sur demande [L] |
| [PA12 Food Grade d’Oceanz](https://3dprintingindustry.com/news/oceanz-gains-european-food-grade-certification-175355/) | Certifié 1935/2004 selon la presse de 2020 ; état actuel non vérifié [L] |
| [ePETG de FormFutura](https://www.formfutura.com/web/content/281457?download=true) | Les limites s’appliquent à la pièce finie : à vérifier par l’utilisateur [L] |
| [Résines Formlabs](https://formlabs.com/eu/support/Are-Formlabs-resins-food-safe-or-biocompatible/) | Non approuvées pour l’alimentaire [L] |
| PP, TPU et inox imprimés | Aucune déclaration exploitable trouvée |

La déclaration d’un filament ne couvre pas la pièce imprimée.

**Silicone.** Plaque RS 205-537, déclarée FDA et 1935/2004 : 463,67 € [X]. [RS 878-8578](https://fr.rs-online.com/web/p/plaques-en-caoutchouc/8788578), 600 × 600 × 3 mm : 120,84 € [X], mais FDA et WRAS seulement. Aucune option abordable trouvée.

**Réservoir.** [Fût PEHD de 60 L](https://www.hellopro.fr/fut-a-ouverture-totale-de-60-litres-2006858-8621696-produit.html) vendu comme alimentaire, 24,50 € [L]. [Bac à croquettes de 40 L](https://www.zoomalia.com/animalerie/conteneur-a-croquettes-pour-chien-optimus-40l-soit-14kg-p-120070.html), 19,99 € ou 39,99 € selon l’extrait [X], sans déclaration trouvée.

## Reste à chercher

1. Une source de silicone alimentaire abordable.
2. Une fourchette de prix des pièces imprimées et la déclaration de Sculpteo.
3. Les prix marqués [X] : silicone et bac à croquettes. Le chargeur DRC-40A est écarté, son prix ne sert pas.

Les prix GoTronic et Wattuneed des composants retenus et de leurs remplaçants ont été relus le 15 décembre 2026 : aucun n’a changé.
