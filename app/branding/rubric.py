"""Human-confirmed assessment; no model rating or missing-as-zero."""

from .knowledge import CRITERIA, RUBRIC

# Evidence type checks are conservative prerequisites, never proof of quality.
MESSAGES = {"bio", "headline", "page_text", "site"}
VISUAL = {"description", "visual_description"}
COVERAGE_RULES = {
    "positioning": ({"briefing"}, MESSAGES),
    "value": ({"briefing", "catalog"}, MESSAGES | {"feedback"}),
    "visual": (VISUAL, VISUAL),
    "verbal": (MESSAGES, MESSAGES, {"briefing", "approved_guide"}),
    "presence": ({"site", "page_text", "bio"}, {"briefing", "journey"}),
    "differentiation": ({"briefing", "catalog"}, {"competitor"}),
    "journey": ({"journey", "page_text", "site"}, {"briefing"}),
    "governance": ({"approved_guide"}, MESSAGES | VISUAL, MESSAGES | VISUAL),
}


def relevant_evidence(criterion, evidence):
    """Match distinct supplied artifacts against minimum type groups."""
    groups = COVERAGE_RULES[criterion]

    def match(i, used):
        if i == len(groups):
            return True
        return any(
            match(i + 1, used | {e["id"]})
            for e in evidence
            if e["id"] not in used and e["kind"] in groups[i]
        )

    return match(0, set())


def rubric_score(evidence, assessments):
    by_id = {e["id"]: e for e in evidence}
    by_criterion = {a.criterion_id: a for a in assessments}
    result = []
    applicable, known, points, count = 0, 0, 0.0, 0
    for cid, criterion in CRITERIA.items():
        a = by_criterion.get(cid)
        readiness = relevant_evidence(cid, evidence)
        selected = []
        if a:
            if (
                len(set(a.evidence_ids)) != len(a.evidence_ids)
                or set(a.evidence_ids) - by_id.keys()
            ):
                raise ValueError("A avaliação contém evidências fora do recorte.")
            selected = [by_id[eid] for eid in a.evidence_ids]
        item = {
            "criterion_id": cid,
            "label": criterion["label"],
            "weight": criterion["weight"],
            "status": "awaiting_review" if readiness else "insufficient_evidence",
            "rating": None,
            "evidence_ids": [],
            "justification": "",
            "evidence_requirements": criterion["evidence_requirements"],
            "anchors": criterion["anchors"],
            "card_ids": criterion["card_ids"],
        }
        if a and a.not_applicable:
            item.update(status="not_applicable", justification=a.justification)
        else:
            applicable += criterion["weight"]
            if a and a.rating is not None:
                if not relevant_evidence(cid, selected):
                    raise ValueError(
                        "Evidências indicadas não atendem ao requisito mínimo do critério."
                    )
                # Descriptions do not prove visual compliance; the human records a limited,
                # exploratory rating and confirms the corresponding anchor.
                weight = criterion["weight"]
                known += weight
                points += weight * a.rating / 4
                count += 1
                item.update(
                    status="evaluated",
                    rating=a.rating,
                    evidence_ids=a.evidence_ids,
                    justification=a.justification,
                )
        result.append(item)
    coverage = known / applicable if applicable else 0
    score = (
        round(100 * points / known, 2)
        if known
        and coverage >= RUBRIC["minimum_coverage"]
        and count >= RUBRIC["minimum_evaluated_criteria"]
        else None
    )
    return {
        "version": RUBRIC["version"],
        "score": score,
        "coverage": round(coverage, 4),
        "evaluated_criteria": count,
        "criteria": result,
        "meaning": RUBRIC["rules"]["meaning"],
        "grading": "Notas exclusivamente declaradas e confirmadas pelo operador; avaliação exploratória.",
    }
