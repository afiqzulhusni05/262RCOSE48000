"""A shop inside a mall that Kakao can't verify is pinned at the mall (Kakao calls faked; no network).

Run from the backend folder:  pytest -v
"""

import pytest

from app.services import ai_itinerary, kakao_place
from app.services.ai_itinerary import GeneratedStop, GeneratedStops, attach_verified_coordinates, verify_stop
from app.services.kakao_place import building_names_in, find_building, is_building


def place(id, name, category, x, y, address="서울 마포구 양화로 188", code=""):
    return {"id": id, "place_name": name, "category_name": category, "category_group_code": code,
            "x": str(x), "y": str(y), "road_address_name": address, "place_url": f"https://place.map.kakao.com/{id}"}


AK = place("1", "AK&홍대", "쇼핑,유통 > 쇼핑몰 > 복합쇼핑몰", 126.9245, 37.5571)
STATION = place("2", "홍대입구역 2호선", "교통,수송 > 지하철,전철 > 수도권2호선", 126.9237, 37.5572, code="SW8")
CAFE = place("3", "어니언 안국", "음식점 > 카페", 126.9849, 37.5763, address="서울 종로구 계동길 5", code="CE7")
AK_BUSAN = place("4", "AK플라자 부산", "쇼핑,유통 > 백화점", 129.0, 35.1, address="부산 해운대구 1")


@pytest.fixture
def kakao(monkeypatch):
    """Answers Kakao searches from a dict: query -> results."""
    answers = {}
    monkeypatch.setattr(kakao_place.settings, "kakao_rest_api_key", "test-key", raising=False)
    monkeypatch.setattr(kakao_place, "search_place_candidates", lambda query, region, **_: answers.get(query, []))
    return answers


def test_malls_markets_and_stations_count_as_buildings_but_a_cafe_does_not():
    assert is_building(AK) and is_building(STATION) and not is_building(CAFE)
    assert is_building(place("5", "광장시장", "쇼핑,유통 > 시장 > 전통시장", 0, 0))


def test_a_building_name_can_hide_in_a_longer_place_name():
    assert building_names_in("Withmuu AK Plaza Hongdae") == ["AK Plaza Hongdae"]
    assert building_names_in("위드뮤 AK플라자 홍대점") == ["AK플라자 홍대점"]
    assert building_names_in("Hongdae Street") == [] and building_names_in(None) == []


def test_the_first_building_in_the_region_is_pinned_even_when_its_name_is_written_differently(kakao):
    kakao["AK플라자 홍대"] = [CAFE, AK, STATION]
    found = find_building(["AK플라자 홍대"], "SEOUL")
    assert (found["kakao_place_name"], found["building"], found["latitude"]) == ("AK&홍대", True, 37.5571)


def test_no_pin_when_only_non_buildings_or_buildings_elsewhere_are_found(kakao):
    kakao["어니언"] = [CAFE]
    kakao["AK플라자"] = [AK_BUSAN]
    assert find_building(["어니언", "AK플라자"], "SEOUL") is None


def test_no_pin_when_the_buildings_found_are_far_apart(kakao):
    far = place("6", "AK플라자 원주", "쇼핑,유통 > 백화점", 126.98, 37.50, address="서울 중구 1")  # ~6 km from AK&홍대
    kakao["AK플라자"] = [AK, far]
    assert find_building(["AK플라자"], "SEOUL") is None


def test_an_unverified_shop_in_a_mall_gets_the_malls_pin_and_says_so(kakao, monkeypatch):
    monkeypatch.setattr(ai_itinerary, "find_verified_place", lambda **_: None)  # the shop itself isn't found
    kakao["AK&홍대"] = [AK]
    stop = GeneratedStop(date="2026-12-17", start_time="10:00", end_time="11:30", place_name="Withmuu AK Plaza Hongdae",
                         place_name_ko="위드뮤 AK&홍대점", inside_ko="AK&홍대", activity="Browse K-pop albums.")
    assert verify_stop(stop, "SEOUL")["kakao_place_name"] == "AK&홍대"
    [out] = attach_verified_coordinates(GeneratedStops([stop]), "SEOUL")
    assert (out.latitude, out.longitude) == (37.5571, 126.9245)
    assert out.activity == "Browse K-pop albums. (The map pin shows AK&홍대, the building it is in.)"


def test_a_verified_place_keeps_its_own_pin(kakao, monkeypatch):
    own = {"kakao_place_id": "9", "kakao_place_name": "위드뮤", "latitude": 1.0, "longitude": 2.0}
    monkeypatch.setattr(ai_itinerary, "find_verified_place", lambda **_: own)
    stop = GeneratedStop(date="2026-12-17", start_time="10:00", end_time="11:00", place_name="Withmuu", inside_ko="AK&홍대", activity="x")
    assert verify_stop(stop, "SEOUL") is own
