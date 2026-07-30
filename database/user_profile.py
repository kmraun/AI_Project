# developer: Arunkumar.G
# datetime: 2026-07-30 17:02:39
"""
Helpers for reading/writing the user_profiles table — Stage 2 memory &
personalization (spec Section 6.D / Stage 2 "New Capabilities").
"""

import json

from database.db import get_session
from database.models import UserProfile

DEFAULT_USER_ID = "demo_user"


def get_or_create_profile(user_id: str = DEFAULT_USER_ID) -> dict:
    session = get_session()
    try:
        profile = session.query(UserProfile).filter_by(user_id=user_id).first()
        if profile is None:
            profile = UserProfile(user_id=user_id)
            session.add(profile)
            session.commit()
        return _to_dict(profile)
    finally:
        session.close()


def update_profile(user_id: str = DEFAULT_USER_ID, **updates) -> dict:
    """Merge updates into the stored profile. `cards_owned` and
    `preferred_partners` are stored as comma-separated strings;
    `monthly_spend_pattern` is stored as a JSON string."""
    session = get_session()
    try:
        profile = session.query(UserProfile).filter_by(user_id=user_id).first()
        if profile is None:
            profile = UserProfile(user_id=user_id)
            session.add(profile)

        if "cards_owned" in updates and updates["cards_owned"] is not None:
            profile.cards_owned = ",".join(updates["cards_owned"])
        if "preferred_reward_type" in updates and updates["preferred_reward_type"] is not None:
            profile.preferred_reward_type = updates["preferred_reward_type"]
        if "point_valuation" in updates and updates["point_valuation"] is not None:
            profile.point_valuation = updates["point_valuation"]
        if "monthly_spend_pattern" in updates and updates["monthly_spend_pattern"] is not None:
            profile.monthly_spend_pattern = json.dumps(updates["monthly_spend_pattern"])
        if "preferred_partners" in updates and updates["preferred_partners"] is not None:
            profile.preferred_partners = ",".join(updates["preferred_partners"])
        if "conversation_summary" in updates and updates["conversation_summary"] is not None:
            profile.conversation_summary = updates["conversation_summary"]

        session.commit()
        return _to_dict(profile)
    finally:
        session.close()


def _to_dict(profile: UserProfile) -> dict:
    return {
        "user_id": profile.user_id,
        "cards_owned": profile.cards_owned.split(",") if profile.cards_owned else [],
        "preferred_reward_type": profile.preferred_reward_type,
        "point_valuation": profile.point_valuation,
        "monthly_spend_pattern": json.loads(profile.monthly_spend_pattern) if profile.monthly_spend_pattern else None,
        "preferred_partners": profile.preferred_partners.split(",") if profile.preferred_partners else [],
        "conversation_summary": profile.conversation_summary,
    }
