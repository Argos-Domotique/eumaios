"""Régénère les livrables du modèle depuis parametres.py.

    freecadcmd modele/generer.py

Écrit dans docs-site/static/distributeur/ les vues 3D (distributeur.glb et
bloc-de-dosage.glb), les chiffres du site (fiche.json), les plans A3 (plan-*.pdf et
.svg), la notice de montage (notice.json, notice-*.svg et .pdf) et les fichiers à
envoyer aux fabricants (fabrication/). Ces fichiers sont commités ; la CI relance ce script et échoue s’ils ne correspondent plus au modèle.

freecadcmd importe ce fichier comme un module (pas en __main__) et rend 0 même
sur une exception : on sort donc explicitement avec un code d’erreur.
"""

import os
import sys
import traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
SORTIE = ICI.parent / "docs-site" / "static" / "distributeur"

sys.path.insert(0, str(ICI))

try:
    from distributeur.livrables import ecrire_livrables
    from parametres import CHIEN, PARAMETRES

    for chemin in ecrire_livrables(SORTIE, PARAMETRES, CHIEN):
        sys.stderr.write(f"écrit {chemin.relative_to(ICI.parent)}\n")
    code = 0
except Exception:
    traceback.print_exc()
    code = 1
sys.stderr.flush()
sys.stdout.flush()
os._exit(code)
