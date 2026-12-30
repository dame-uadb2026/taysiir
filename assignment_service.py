from database import db
from models import Assignment, juz_label
from services.cycle_service import log_action


def get_assignment_for_member(cycle_id, member_id):
    """Retourne la PREMIERE attribution d'un membre sur ce cycle (ordre par
    numero de جزء), ou None. Utile quand on a juste besoin d'un apercu
    rapide. Pour la liste complete (un membre peut avoir plusieurs جزء),
    voir get_assignments_for_member."""
    return (
        Assignment.query.filter_by(cycle_id=cycle_id, member_id=member_id)
        .order_by(Assignment.hizb_debut)
        .first()
    )


def get_assignments_for_member(cycle_id, member_id):
    """Retourne TOUTES les attributions d'un membre sur ce cycle, triees par
    numero de جزء. Un membre peut desormais avoir autant de جزء que le
    gerant le souhaite."""
    return (
        Assignment.query.filter_by(cycle_id=cycle_id, member_id=member_id)
        .order_by(Assignment.hizb_debut)
        .all()
    )


def _verifier_juz_disponible(cycle_id, juz_numero, exclure_assignment_id=None):
    """Leve une ValueError claire si ce جزء est deja attribue a quelqu'un
    d'autre dans ce cycle (regle qui reste vraie : un جزء donne ne peut
    jamais etre lu par deux membres differents en meme temps)."""
    query = Assignment.query.filter_by(
        cycle_id=cycle_id, hizb_debut=juz_numero, hizb_fin=juz_numero
    )
    if exclure_assignment_id:
        query = query.filter(Assignment.id != exclure_assignment_id)
    conflit = query.first()
    if conflit:
        raise ValueError(
            f"⚠️ Ce جزء est déjà attribué à un autre membre. "
            f"Il est actuellement attribué à {conflit.member.full_name}."
        )


def create_assignment(cycle_id, member_id, juz_numero, acteur_id, total_hizb=30):
    """Ajoute un جزء supplémentaire à un membre sur ce cycle. Un membre peut
    désormais recevoir autant de جزء que le gérant le souhaite — seule règle
    qui reste : un جزء donné ne peut être attribué qu'à un seul membre à la
    fois (voir _verifier_juz_disponible)."""
    if juz_numero < 1 or juz_numero > total_hizb:
        raise ValueError("Numéro de جزء invalide.")

    _verifier_juz_disponible(cycle_id, juz_numero)

    assignment = Assignment(
        cycle_id=cycle_id, member_id=member_id,
        hizb_debut=juz_numero, hizb_fin=juz_numero,
    )
    db.session.add(assignment)
    db.session.flush()
    log_action(
        acteur_id, "attribution_juz",
        f"{juz_label(juz_numero)} attribué à {assignment.member.full_name} (cycle #{cycle_id})."
    )
    db.session.commit()
    return assignment


def update_assignment(assignment: Assignment, juz_numero, acteur_id, total_hizb=30):
    """Remplace le جزء d'UNE attribution precise (parmi celles, eventuellement
    plusieurs, du membre) — ne cree jamais de ligne supplementaire et ne
    touche pas aux autres جزء de ce membre. L'ancien جزء redevient
    automatiquement disponible."""
    if juz_numero < 1 or juz_numero > total_hizb:
        raise ValueError("Numéro de جزء invalide.")

    _verifier_juz_disponible(assignment.cycle_id, juz_numero, exclure_assignment_id=assignment.id)

    ancien = assignment.hizb_label
    assignment.hizb_debut = juz_numero
    assignment.hizb_fin = juz_numero

    log_action(
        acteur_id,
        "modification_juz",
        f"جزء de {assignment.member.full_name} modifié : {ancien} → {assignment.hizb_label}",
    )
    db.session.commit()
    return assignment


def get_juz_options(cycle_id, exclure_assignment_id=None, total_hizb=30):
    """Retourne la liste des 30 options pour la liste deroulante, avec leur
    disponibilite (utilise pour griser/annoter les جزء deja pris)."""
    prises = {}
    query = Assignment.query.filter_by(cycle_id=cycle_id)
    if exclure_assignment_id:
        query = query.filter(Assignment.id != exclure_assignment_id)
    for a in query.all():
        if a.hizb_debut == a.hizb_fin:
            prises[a.hizb_debut] = a.member.full_name

    options = []
    for numero in range(1, total_hizb + 1):
        options.append({
            "numero": numero,
            "label": juz_label(numero),
            "disponible": numero not in prises,
            "attribue_a": prises.get(numero),
        })
    return options


def remove_assignment(assignment: Assignment, acteur_id):
    """Retire UN جزء precis d'un membre (parmi, eventuellement, plusieurs) :
    supprime l'attribution et sa confirmation/son signalement eventuels. Le
    جزء redevient disponible pour un autre membre."""
    from models import Confirmation, StatusSignal  # import local pour eviter un cycle d'import

    membre_nom = assignment.member.full_name
    juz = assignment.hizb_label
    cycle_id = assignment.cycle_id

    Confirmation.query.filter_by(assignment_id=assignment.id).delete()
    StatusSignal.query.filter_by(assignment_id=assignment.id).delete()
    db.session.delete(assignment)

    log_action(acteur_id, "retrait_juz",
               f"{juz} retiré à {membre_nom} (cycle #{cycle_id}), redevenu disponible.")
    db.session.commit()


def reassign_member(cycle_id, membre_source_id, membre_remplacant_id, acteur_id):
    """Réattribue TOUS les جزء d'un membre indisponible à un remplaçant."""
    assignments = get_assignments_for_member(cycle_id, membre_source_id)
    if not assignments:
        raise ValueError("Aucune attribution trouvée pour ce membre sur ce cycle.")

    for assignment in assignments:
        assignment.member_id = membre_remplacant_id
        log_action(
            acteur_id,
            "reattribution",
            f"{assignment.hizb_label} réattribué à un remplaçant (cycle #{cycle_id}).",
        )
    db.session.commit()
    return assignments
