# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Transfer calculator tool: deterministically converts a points balance into
partner miles/points using the retrieved transfer_ratio, and flags whether
the transfer falls within the partner's min/max limits. Per spec guardrails,
it does not invent a rupee valuation for destination airline/hotel points
since no such assumption is provided in the source documents.
"""

from dataclasses import dataclass

from database.models import TransferPartner


@dataclass
class TransferCalcResult:
    partner_name: str
    partner_type: str
    transfer_ratio: str
    points_in: float
    partner_points_out: float | None
    within_limits: bool
    limit_note: str | None


def calculate_transfer(points: float, partner: TransferPartner) -> TransferCalcResult:
    try:
        ratio_from_str, ratio_to_str = partner.transfer_ratio.split(":")
        ratio_from, ratio_to = float(ratio_from_str), float(ratio_to_str)
    except (ValueError, AttributeError):
        return TransferCalcResult(
            partner_name=partner.partner_name,
            partner_type=partner.partner_type,
            transfer_ratio=partner.transfer_ratio,
            points_in=points,
            partner_points_out=None,
            within_limits=False,
            limit_note="Could not parse transfer ratio from retrieved data.",
        )

    within_limits = True
    notes = []
    if partner.minimum_transfer_points and points < partner.minimum_transfer_points:
        within_limits = False
        notes.append(f"below minimum transfer of {partner.minimum_transfer_points:g} points")
    if partner.maximum_transfer_points and points > partner.maximum_transfer_points:
        within_limits = False
        notes.append(f"exceeds maximum transfer of {partner.maximum_transfer_points:g} points per month")

    transferable_points = points
    if partner.maximum_transfer_points and points > partner.maximum_transfer_points:
        transferable_points = partner.maximum_transfer_points

    partner_points_out = (transferable_points / ratio_from) * ratio_to

    return TransferCalcResult(
        partner_name=partner.partner_name,
        partner_type=partner.partner_type,
        transfer_ratio=partner.transfer_ratio,
        points_in=points,
        partner_points_out=round(partner_points_out, 2),
        within_limits=within_limits,
        limit_note="; ".join(notes) if notes else None,
    )
