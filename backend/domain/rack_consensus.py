"""Triplicate light-spot card consensus for one rack position.

During a rack retest the 浅斑笔 (light-spot densitometer) submits three
witness cards for each rack position. Readings close to the release line
scatter on both sides of it, so judging the archive from the newest card
makes the recorded conclusion change with every card. The rack archive
conclusion is therefore the robust consensus over *all* cards of the
position: the median reading compared with that position's release line.
For exactly three cards this is mathematically the same as a 2-of-3
majority verdict, and a single card that jumps across the line can no
longer flip the archive by itself.

The release line keeps the established review rule from the project
contract: ``min(0.08, original_density * 0.25)`` — the stricter of the
absolute optical cap and a quarter of the original blot density.
"""

from statistics import median

from domain.contracts import WashResult

RELEASE_DENSITY_CAP = 0.08
ORIGINAL_DENSITY_FACTOR = 0.25
CONSENSUS_RULE = "triplicate_median_v1"


def release_line(original_density) -> float:
    """Strictest applicable release density for a speckle."""
    return min(RELEASE_DENSITY_CAP, float(original_density) * ORIGINAL_DENSITY_FACTOR)


def adjudicate(readings, threshold) -> WashResult | None:
    """Return the archive verdict for the card readings of one position.

    ``None`` means the position has no witness cards yet. Equality with
    the release line is treated as clear, matching the per-card rule.
    """
    values = [float(value) for value in readings]
    if not values:
        return None
    center = median(values)
    return WashResult.CLEAR if center <= float(threshold) else WashResult.REDO
