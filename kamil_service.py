from datetime import date, timedelta

from database import db


def _vendredi_suivant(d: date) -> date:
    """Retourne le prochain vendredi strictement après la date d."""
    jours = (4 - d.weekday()) % 7  # weekday(): lundi=0 ... vendredi=4 ... dimanche=6
    if jours == 0:
        jours = 7
    return d + timedelta(days=jours)


def _dernier_vendredi_ou_egal(d: date) -> date:
    """Retourne le vendredi le plus récent, d lui-même si d est déjà un vendredi."""
    jours = (d.weekday() - 4) % 7
    return d - timedelta(days=jours)


def check_kamil_increment(organization):
    """
    Incrémente kamil_count d'une amicale pour chaque vendredi écoulé depuis
    kamil_last_increment, en rattrapant TOUS les vendredis manqués si
    l'application est restée fermée plusieurs semaines (comparaison sur de
    vraies dates, jamais sur un numéro de semaine). Un même vendredi n'est
    donc jamais compté deux fois : kamil_last_increment avance d'un
    incrément à la fois et chaque passage est validé immédiatement.

    À la toute première activation (kamil_last_increment encore vide),
    aucun rattrapage rétroactif n'est effectué : on initialise simplement
    au vendredi le plus récent, le compteur démarre tel quel (0, ou la
    valeur déjà saisie manuellement par le gérant).

    Pensé pour être appelé à chaque chargement des dashboards (membre et
    gérant) de cette amicale — chaque amicale a son propre rythme, puisque
    chaque amicale a son propre compteur.
    """
    aujourdhui = date.today()

    if organization.kamil_last_increment is None:
        organization.kamil_last_increment = _dernier_vendredi_ou_egal(aujourdhui)
        db.session.commit()
        return

    curseur = organization.kamil_last_increment
    modifie = False
    while True:
        prochain = _vendredi_suivant(curseur)
        if prochain > aujourdhui:
            break
        organization.kamil_count += 1
        organization.kamil_last_increment = prochain
        curseur = prochain
        modifie = True

    if modifie:
        db.session.commit()
