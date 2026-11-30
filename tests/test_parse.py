from noriai.parse import parse


def hm(t):
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def test_demo_messages():
    p = parse("木曜の朝、早来の渡邉医院に行きたいです。9時半の予約です")
    assert (p.destination, p.weekday, hm(p.earliest), hm(p.latest)) == ("clinic", 3, "8:30", "9:20")
    p = parse("木曜は追分の菊池病院。10時の予約なので乗せてもらえると助かります")
    assert (p.destination, hm(p.earliest), hm(p.latest)) == ("oiwake_clinic", "9:00", "9:50")
    p = parse("木曜の午前中に役場で手続きがあります")
    assert (p.destination, hm(p.earliest), hm(p.latest), p.appointment) == ("townhall", "9:00", "11:30", None)
    p = parse("追分の菊池病院、木曜10時半です")
    assert (p.destination, hm(p.latest)) == ("oiwake_clinic", "10:20")


def test_variants_and_english():
    assert parse("木曜 十時 渡辺医院").appointment == 600
    assert parse("１０時３０分に役場").latest == 625          # full-width digits, non-medical
    p = parse("Thursday at 10 to Watanabe Clinic, with my wife")
    assert (p.destination, p.weekday, p.party, hm(p.latest)) == ("clinic", 3, 2, "9:50")
    assert parse("Oiwake clinic thursday afternoon").earliest == 13 * 60
    assert parse("追分クリニック 木曜10時").destination == "oiwake_clinic"
    assert parse("明日ちょっと出かけたい") is None


def test_return_trips_wheelchair_and_more_places():
    p = parse("渡邉医院から帰りもお願いします。11時ごろ終わります")
    assert (p.kind, p.destination, hm(p.earliest), hm(p.latest)) == ("return", "clinic", "11:00", "12:00")
    p = parse("Could someone take me home from Oiwake Clinic? I'll be done around 11:30.")
    assert (p.kind, p.destination, hm(p.earliest)) == ("return", "oiwake_clinic", "11:30")
    p = parse("車いすです。金曜10時に早来の歯医者の予約があります")
    assert (p.wheelchair, p.destination, p.weekday, hm(p.latest)) == (True, "dentist", 4, "9:50")
    p = parse("夫婦で土曜の午前中にきしだへ買い物に行きたいです")
    assert (p.party, p.destination, p.weekday, p.priority) == (2, "super", 5, 0.6)
    assert parse("木曜9時半に苫小牧市立病院").destination == "tomakomai_hosp"
    assert parse("千歳の市民病院、10時").destination == "chitose_hosp"
    assert parse("王子病院 9時").destination == "oji_hosp"
