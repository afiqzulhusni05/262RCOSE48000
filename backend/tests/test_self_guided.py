"""Self-guided itineraries: one city of a trip planned without a guide (no database needed).

Run from the backend folder:  pytest -v
"""

import datetime as dt
from types import SimpleNamespace as NS

from app.ai_draft_worker import draft_request
from app.enums import MobilityLevel, Region, ServiceType, TransportPreference
from app.schemas.itineraries import ItineraryRead, ItinerarySummary

segment = NS(
    region=Region.SEOUL, start_date=dt.date(2026, 12, 20), end_date=dt.date(2026, 12, 22), service_type=ServiceType.FULL_DAY,
    start_time=None, end_time=None, group_size=2, transport_preference=TransportPreference.PUBLIC, attributes=["FOOD"], budget=None,
)
tourist = NS(
    preferred_language=NS(value="en"), mobility_level=MobilityLevel.WHEELCHAIR, dietary=["HALAL"], dietary_notes=None,
    special_requests=None, religious_needs=None, languages=["en", "ms"],
)


def test_a_self_guided_draft_uses_the_citys_dates_and_no_guide_languages():
    request = draft_request(segment, None, tourist, None)
    assert (request["start_date"], request["end_date"]) == ("2026-12-20", "2026-12-22")
    assert request["service_type"] == "FULL_DAY" and request["guide_languages"] == []
    assert request["preferred_language"] == "en"  # the plan is still written in the tourist's language
    assert request["mobility_level"] == "WHEELCHAIR"


def test_with_a_booking_the_draft_still_uses_the_bookings_days_and_the_guides_languages():
    booking = NS(start_date=dt.date(2026, 12, 21), end_date=dt.date(2026, 12, 22), service_type=ServiceType.FULL_DAY,
                 start_time=None, end_time=None)
    request = draft_request(segment, booking, tourist, NS(languages=["ko", "en"]))
    assert (request["start_date"], request["guide_languages"]) == ("2026-12-21", ["ko", "en"])


def test_an_itinerary_can_have_no_booking_and_no_guide():
    assert ItineraryRead.model_fields["guide"].is_required()  # still sent, as null when self-guided
    assert ItineraryRead.model_fields["booking_id"].annotation == (int | None)
    assert ItinerarySummary.model_fields["self_guided"].default is False
