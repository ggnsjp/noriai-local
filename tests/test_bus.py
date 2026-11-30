from noriai.bus import best_trip, stops, trips


def hm(h, m=0):
    return 60 * h + m


def test_timetable_loaded():
    assert len(stops()) == 24
    assert sorted(trips()) == ["11", "12", "13", "14", "15", "21", "22", "23", "24", "25"]
    assert trips()["12"][0] == ("道の駅前", hm(9, 25))
    assert "せいこドーム前" not in dict(trips()["11"])          # trip 11 skips it


def test_oiwake_to_town_office_thursday_morning():
    origin = stops()["追分駅前"]
    dest = stops()["役場総合庁舎前"]
    trip = best_trip(origin, dest, hm(9), hm(11, 30), weekday=3)
    assert (trip.trip, trip.board, trip.alight) == ("12", "追分駅前", "役場総合庁舎前")
    assert trip.board_time == hm(9, 29) and trip.alight_time == hm(10, 9)


def test_no_bus_on_weekends_or_far_from_stops():
    origin, dest = stops()["追分駅前"], stops()["役場総合庁舎前"]
    assert best_trip(origin, dest, hm(9), hm(11, 30), weekday=5) is None
    far = (origin[0] + 0.05, origin[1])                          # about 4 km away
    assert best_trip(far, dest, hm(9), hm(11, 30), weekday=3) is None
