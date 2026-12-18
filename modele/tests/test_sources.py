import pytest

from distributeur import sources


def test_une_cote_est_relue_dans_la_liste_des_composants():
    assert sources.cotes("moteur-doseur", "Ø # × # mm") == (36.8, 72.6)
    assert sources.cotes("moteur-bec") == (53.6, 19.6, 44.9)
    assert sources.forme("bec", "Tube de # mm de diamètre intérieur et # mm de long") == (70, 250)


def test_une_phrase_qui_ne_dit_plus_la_cote_est_refusee():
    with pytest.raises(sources.SourceIllisible, match="introuvable"):
        sources.lire("Ø # mm", "diamètre à mesurer")


def test_la_masse_est_la_plus_haute_annoncee_ou_inconnue():
    assert sources.masse_g("moteur-doseur") == 210
    assert sources.masse_g("batterie") == 2170
    assert sources.masse_g("fin-bascule") is None
