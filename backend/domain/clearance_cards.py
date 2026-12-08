"""Record spot cards beneath each rack position and build the archive verdict.

Write path
----------
``check`` stores one witness card per ``card_ref``. The card reference is
globally unique, so a retried submission with the same card returns the
already recorded card instead of generating a second conclusion. Every
write first takes the batch row lock through :func:`domain.bench_batches.edit`,
which (a) serialises two operators submitting the same rack position at
the same time and (b) rejects any write to a batch whose handoff is signed.

Read path
---------
``latest`` returns one dossier row per rack position. Its ``result`` is
the triplicate median consensus of *all* the position's cards (see
:mod:`domain.rack_consensus`), never the newest card alone. Each row also
carries the individual card evidence so the consensus is auditable.
"""

from statistics import median

from core.errors import DomainError
from domain.bench_batches import edit
from domain.rack_consensus import CONSENSUS_RULE, adjudicate, release_line


def _member(conn, batch, speckle):
    member = conn.execute(
        """
        SELECT m.speckle, m.rack_position, s.density AS original_density
        FROM rinse_members m
        JOIN ink_speckles s ON s.code = m.speckle
        WHERE m.speckle = %s AND m.batch = %s
        """,
        (speckle, batch),
    ).fetchone()
    if not member:
        raise DomainError(409, "Specimen must match a rack member of this rinse batch")
    return member


def check(conn, batch, speckle, proof, actor):
    # Locks rinse_batches FOR UPDATE and raises 409 for signed/sealed batches.
    edit(conn, batch)
    member = _member(conn, batch, speckle)
    threshold = release_line(member["original_density"])
    card_outcome = adjudicate([proof.residual_density], threshold)

    # Idempotent ingestion: a retried card_ref is the same physical card.
    row = conn.execute(
        """
        INSERT INTO rinse_specimens(speckle, card_ref, density, result, checked_by)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (card_ref) DO NOTHING
        RETURNING id, speckle, card_ref, density, result, checked_by
        """,
        (speckle, proof.card_ref, proof.residual_density, card_outcome.value, actor),
    ).fetchone()
    if row is None:
        stored = conn.execute(
            """
            SELECT id, speckle, card_ref, density, result, checked_by
            FROM rinse_specimens WHERE card_ref = %s
            """,
            (proof.card_ref,),
        ).fetchone()
        if stored is None:  # defensive: conflict target vanished
            raise DomainError(409, "Card could not be recorded")
        if float(stored["density"]) != float(proof.residual_density):
            raise DomainError(409, "Card reference was already recorded with a different reading")
        # Exact replay: return the original card record, no new conclusion.
        return dict(stored)
    return dict(row)


def latest(conn, batch):
    """One archive dossier row per rack position with its consensus verdict."""
    flat = conn.execute(
        """
        SELECT m.batch, m.speckle, m.rack_position,
               s0.density AS original_density,
               c.id AS card_id, c.card_ref AS card_ref,
               c.density AS card_density, c.result AS card_result,
               c.checked_by AS card_checked_by
        FROM rinse_members m
        JOIN ink_speckles s0 ON s0.code = m.speckle
        LEFT JOIN rinse_specimens c ON c.speckle = m.speckle
        WHERE m.batch = %s
        ORDER BY m.rack_position, c.id
        """,
        (batch,),
    ).fetchall()

    positions = {}
    order = []
    for line in flat:
        key = line["speckle"]
        if key not in positions:
            positions[key] = {
                "batch": line["batch"],
                "speckle": line["speckle"],
                "rack_position": line["rack_position"],
                "original_density": float(line["original_density"]),
                "release_line": release_line(line["original_density"]),
                "cards": [],
            }
            order.append(key)
        if line["card_id"] is not None:
            positions[key]["cards"].append({
                "id": line["card_id"],
                "card_ref": line["card_ref"],
                "density": float(line["card_density"]),
                "result": line["card_result"],
                "checked_by": line["card_checked_by"],
            })

    dossier = []
    for key in order:
        position = positions[key]
        cards = position["cards"]
        readings = [card["density"] for card in cards]
        verdict = adjudicate(readings, position["release_line"])
        median_density = round(float(median(readings)), 4) if readings else None
        newest = cards[-1] if cards else None
        dossier.append({
            "batch": position["batch"],
            "speckle": position["speckle"],
            "rack_position": position["rack_position"],
            "original_density": position["original_density"],
            "release_line": position["release_line"],
            "rule": CONSENSUS_RULE,
            "card_count": len(cards),
            "median_density": median_density,
            # The archive conclusion: stable consensus, never the latest card alone.
            "result": verdict.value if verdict is not None else None,
            "cards": cards,
            # Compatibility fields for callers that used the newest-card witness.
            "card_ref": newest["card_ref"] if newest else None,
            "density": newest["density"] if newest else None,
            "latest_result": newest["result"] if newest else None,
            "checked_by": newest["checked_by"] if newest else None,
        })
    return dossier
