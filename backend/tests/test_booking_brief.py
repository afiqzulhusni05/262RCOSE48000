"""What a guide sees about a booking request: the tourist's preferences, not their emergency card.

Run from the backend folder:  pytest -v
"""

from app.schemas.booking import BookingRead, TouristBrief


def test_the_guide_sees_the_tourists_preferences_and_the_trips_wishes():
    brief = set(TouristBrief.model_fields)
    assert {"languages", "dietary", "dietary_notes", "religious_needs", "special_requests", "mobility_level"} <= brief
    assert {"attributes", "budget", "transport_preference"} <= set(BookingRead.model_fields)


def test_the_emergency_card_stays_private():
    brief = set(TouristBrief.model_fields)
    assert not brief & {"blood_type", "emergency_contact_name", "emergency_contact_phone", "medical_notes"}
