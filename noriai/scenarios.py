"""Ten demo scenarios on the real Abira map, from five messages to a whole weekday.

Every place is a real facility (OpenStreetMap); every resident and driver is fictional, their homes
drawn from census meshes in proportion to elderly one-person households. Messages are read by the
same reader the chat uses (noriai.parse), so what the optimizer receives is what Noriai shows.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from noriai import bus
from noriai.matching import Driver, Request
from noriai.parse import parse
from noriai.names import en
from noriai.scenario import World, at, hhmm, thursday_demo, with_bus

DEST_OSM = {  # place key -> (OSM name, facility kind or None for any)
    "clinic": ("渡邉医院", "clinic"), "oiwake_clinic": ("追分菊池病院", "hospital"),
    "dentist": ("早来ファミリー歯科クリニック", None), "townhall": ("安平町役場", "townhall"),
    "super": ("フーズショップきしだ", "supermarket"), "pharmacy": ("ふじい薬局 早来大町店", "pharmacy"),
    "post": ("早来雪だるま郵便局", "post"), "rapia": ("安平町まち・あいステーション ラピア", "community"),
    "ibuki": ("追分ふれあいセンター い・ぶ・き", "community"), "onsen": ("鶴の湯温泉", None),
    "tomakomai_hosp": ("苫小牧市立病院", "hospital"), "oji_hosp": ("王子総合病院", "hospital"),
    "chitose_hosp": ("市立千歳市民病院", "hospital"),
    "care_home": ("特別養護老人ホーム 追分陽光苑", "care"), "school": ("早来学園", None),
    "work_tomakomai": ("苫小牧", "station"), "work_chitose": ("千歳", "station"),
}
PLACE_JA = {"clinic": "渡邉医院", "oiwake_clinic": "追分クリニック", "dentist": "早来ファミリー歯科",
            "townhall": "役場", "super": "きしだ", "pharmacy": "ふじい薬局", "post": "郵便局", "rapia": "ラピア",
            "ibuki": "い・ぶ・き", "onsen": "鶴の湯温泉", "tomakomai_hosp": "苫小牧市立病院",
            "oji_hosp": "王子総合病院", "chitose_hosp": "千歳市民病院"}
PLACE_EN = {"clinic": "Watanabe Clinic", "oiwake_clinic": "Oiwake Clinic", "dentist": "the dentist in Hayakita",
            "townhall": "the town office", "super": "Kishida supermarket", "pharmacy": "the pharmacy",
            "post": "the post office", "rapia": "Rapia", "ibuki": "Ibuki", "onsen": "Tsurunoyu Onsen",
            "tomakomai_hosp": "Tomakomai City Hospital", "oji_hosp": "Oji General Hospital",
            "chitose_hosp": "Chitose City Hospital"}
WORK = {"townhall": ("役場", "the town office"), "care_home": ("追分陽光苑", "Oiwake Yokoen"),
        "school": ("早来学園", "Hayakita Gakuen"), "work_tomakomai": ("苫小牧", "Tomakomai"),
        "work_chitose": ("千歳", "Chitose")}
STATION = {"oiwake": "追分", "abira": "安平", "hayakita": "早来", "toasa": "遠浅"}
DAY_JA = "月火水木金土日"
DAY_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
SURNAMES = [("佐藤", "Sato"), ("鈴木", "Suzuki"), ("高橋", "Takahashi"), ("田中", "Tanaka"), ("伊藤", "Ito"),
            ("小林", "Kobayashi"), ("加藤", "Kato"), ("吉田", "Yoshida"), ("山田", "Yamada"), ("佐々木", "Sasaki"),
            ("山口", "Yamaguchi"), ("松本", "Matsumoto"), ("井上", "Inoue"), ("木村", "Kimura"), ("林", "Hayashi"),
            ("斎藤", "Saito"), ("清水", "Shimizu"), ("山崎", "Yamazaki"), ("森", "Mori"), ("池田", "Ikeda"),
            ("橋本", "Hashimoto"), ("阿部", "Abe"), ("石川", "Ishikawa"), ("山下", "Yamashita"),
            ("中島", "Nakajima"), ("石井", "Ishii"), ("小川", "Ogawa"), ("前田", "Maeda"), ("岡田", "Okada"),
            ("藤田", "Fujita"), ("後藤", "Goto"), ("近藤", "Kondo"), ("青木", "Aoki"), ("坂本", "Sakamoto"),
            ("遠藤", "Endo"), ("福田", "Fukuda"), ("三浦", "Miura"), ("藤井", "Fujii"), ("西田", "Nishida"),
            ("岡本", "Okamoto"), ("松田", "Matsuda"), ("中川", "Nakagawa"), ("中野", "Nakano"), ("原田", "Harada"),
            ("小野", "Ono"), ("田村", "Tamura"), ("竹内", "Takeuchi"), ("金子", "Kaneko"), ("和田", "Wada"),
            ("中山", "Nakayama"), ("石田", "Ishida"), ("上田", "Ueda"), ("森田", "Morita"), ("原口", "Haraguchi"),
            ("柴田", "Shibata"), ("酒井", "Sakai"), ("工藤", "Kudo"), ("横山", "Yokoyama"), ("宮崎", "Miyazaki"),
            ("宮本", "Miyamoto"), ("内田", "Uchida"), ("高木", "Takagi"), ("安藤", "Ando"), ("谷口", "Taniguchi")]


def jt(t: float) -> str:
    h, m = divmod(int(t), 60)
    return f"{h}時" if m == 0 else (f"{h}時半" if m == 30 else f"{h}時{m}分")


@dataclass
class Scenario:
    key: str
    title: tuple[str, str]
    story: tuple[str, str]
    look_for: tuple[str, str]
    weekday: int
    world: World
    messages: list            # (who, who_en, text, text_en)
    requests: list            # Request, in message order
    drivers: list             # Driver (one per shift)
    T: np.ndarray
    cancellable: str | None = None     # a person the "can't drive today" toggle removes
    cancel_default: bool = False


class Builder:
    def __init__(self, seed: int, weekday: int, area: str = "abira"):
        self.w = World(seed, area)
        self.weekday = weekday
        self.st = ({d: self.w.poi(f"st_{d}", "station", name) for d, name in STATION.items()}
                   if area == "abira" else {})
        self.places: dict[str, tuple[list[str], bool]] = {}     # the area's own facilities for the reader
        self.messages, self.requests, self.drivers = [], [], []

    def place(self, key: str) -> int:
        if key in self.w.index:
            return self.w.index[key]
        name, kind = DEST_OSM[key]
        return self.w.find(key, name, kind)

    def facility(self, row, kind: str, medical: bool) -> str:
        """Register a real facility (an OSM row) so messages can name it."""
        key = f"poi{row['id']}"
        if key not in self.w.index:
            self.w._add(key, row["name"], en(row["name"]), kind, row.geometry.x, row.geometry.y)
            self.places[key] = ([row["name"]], medical)
        return key

    def home(self, who: str, who_en: str, district: str | None, near_stop: str | None = None) -> int:
        key = f"h_{who_en}"
        if key not in self.w.index:
            close = bus.stops()[near_stop] if near_stop else None
            self.w.home(key, who, who_en, self.st.get(district) if district else None, close_to=close)
        return self.w.index[key]

    def say(self, surname: tuple[str, str], district: str, text: str, text_en: str, near_stop=None):
        who, who_en = f"{surname[0]}さん", f"{surname[1]}-san"
        home = self.home(who, who_en, district, near_stop)
        p = parse(text, self.places)
        if p is None:
            raise ValueError(f"reader could not read: {text}")
        self.messages.append((who, who_en, text, text_en))
        rid = f"r{len(self.requests) + 1}"
        dest = self.place(p.destination)
        if p.kind == "return":
            out = next((r.id for r in reversed(self.requests)
                        if r.kind == "outbound" and r.pickup == home and r.dropoff == dest), None)
            self.requests.append(Request(rid, f"{who}（帰り）", dest, home, p.earliest, p.latest + 120, p.party,
                                         after=out,
                                         rider_en=f"{who_en} (home)", priority=p.priority,
                                         pickup_earliest=p.earliest, pickup_latest=p.latest,
                                         penalize_early=False, wheelchair=p.wheelchair, kind="return"))
        else:
            self.requests.append(Request(rid, who, home, dest, p.earliest, p.latest, p.party, rider_en=who_en,
                                         priority=p.priority, appointment=p.appointment,
                                         wheelchair=p.wheelchair))

    # message templates (Japanese is what residents write; English is shown for the audience)
    def appt(self, surname, district, place, t, couple=False, wheelchair=False, near_stop=None):
        d = self.weekday
        ja = (("夫婦で" if couple else "") + ("車いすです。" if wheelchair else "")
              + f"{DAY_JA[d]}曜の{jt(t)}に{PLACE_JA[place]}の予約があります")
        en = (("I use a wheelchair. " if wheelchair else "")
              + f"I have an appointment at {PLACE_EN[place]} at {hhmm(t)} on {DAY_EN[d]}"
              + (", with my wife." if couple else "."))
        self.say(surname, district, ja, en, near_stop)

    def back(self, surname, district, place, t, near_stop=None):
        ja = f"{PLACE_JA[place]}から帰りもお願いします。{jt(t)}ごろ終わります"
        en = f"Could someone take me home from {PLACE_EN[place]}? I'll be done around {hhmm(t)}."
        self.say(surname, district, ja, en, near_stop)

    def errand(self, surname, district, place, afternoon=False, couple=False, near_stop=None):
        d = self.weekday
        part_ja, part_en = ("午後", "afternoon") if afternoon else ("午前中", "morning")
        ja = ("夫婦で" if couple else "") + f"{DAY_JA[d]}曜の{part_ja}に{PLACE_JA[place]}へ行きたいです"
        en = f"I'd like to go to {PLACE_EN[place]} on {DAY_EN[d]} {part_en}" + (", with my wife." if couple else ".")
        self.say(surname, district, ja, en, near_stop)

    def commuter(self, person, surname, district, work, leave, arrive_by, detour=20.0, seats=3):
        name, name_en = f"{surname[0]}さん", f"{surname[1]}-san"
        start = self.home(name, name_en, district)
        end = self.place(work)
        wj, we = WORK[work]
        self.drivers.append(Driver(person, f"{name}（{wj}へ通勤）", start, end, leave, arrive_by, seats, detour,
                                   name_en=f"{name_en} (commutes to {we})", person=person))

    def volunteer(self, person, surname, district, shifts, seats=3, wheelchair_ok=False):
        name, name_en = f"{surname[0]}さん", f"{surname[1]}-san"
        start = self.home(name, name_en, district)
        van_ja, van_en = ("・福祉車両", ", wheelchair van") if wheelchair_ok else ("", "")
        for i, (a, b) in enumerate(shifts):
            pj, pe = ("午前", "morning") if a < at(12) else ("午後", "afternoon")
            if len(shifts) > 2:
                pj, pe = f"{pj}{hhmm(a)}", f"{pe} {hhmm(a)}"
            self.drivers.append(Driver(f"{person}{'abcd'[i]}", f"{name}（ボランティア・{pj}{van_ja}）", start,
                                       start, a, b, seats, detour=b - a,
                                       name_en=f"{name_en} (volunteer, {pe}{van_en})",
                                       wheelchair_ok=wheelchair_ok, person=person))

    def build(self, key, title, story, look_for, travel_factor=1.0, cancellable=None, cancel_default=False):
        T = self.w.matrix() * travel_factor
        requests = with_bus(self.requests, self.w, weekday=self.weekday)
        return Scenario(key, title, story, look_for, self.weekday, self.w, self.messages, requests,
                        self.drivers, T, cancellable, cancel_default)


S = dict(SURNAMES)   # 佐藤 -> Sato
N = {ja: (ja, en) for ja, en in SURNAMES + [("渡辺", "Watanabe"), ("中村", "Nakamura"), ("山本", "Yamamoto"),
                                            ("西村", "Nishimura"), ("村上", "Murakami"), ("太田", "Ota"),
                                            ("原", "Hara")]}


# ---------------------------------------------------------------------------- the ten scenarios

def s_basic(cancel_default=False):
    w, messages, requests, drivers = thursday_demo()
    key = "cancel" if cancel_default else "basic"
    if cancel_default:
        title = ("2. 運転手の急なキャンセル", "2. A driver cancels")
        story = ("基本と同じ5件。中村さんが朝になって運転できなくなった。",
                 "The same five requests. In the morning Nakamura-san finds he cannot drive.")
        look = ("その場で解き直し、ボランティアの山本さんが3人を回る計画に切り替わる。切り替えで戻すこともできる。",
                "Solving again in a second: volunteer Yamamoto-san now takes three people. Flip the switch to compare.")
    else:
        title = ("1. 基本：木曜の朝（5件）", "1. Basic: Thursday morning (5 requests)")
        story = ("遠浅・安平・早来・追分の5人が通院や役場の用事を書き込む。通勤の2人とボランティア1人がいる。",
                 "Five residents across the four districts ask for rides; two commuters and one volunteer can drive.")
        look = ("相乗り2便とバス1件。先着順の手配と比べて車が1台、運転が42分減る。",
                "Two shared rides and one bus trip: one car and 42 driving minutes fewer than first come, first served.")
    return Scenario(key, title, story, look, 3, w, messages, requests, drivers, w.matrix(),
                    cancellable="d2", cancel_default=cancel_default)


def s_returns():
    b = Builder(seed=11, weekday=3)
    b.appt(N["佐藤"], "toasa", "clinic", at(9))
    b.back(N["佐藤"], "toasa", "clinic", at(10))
    b.appt(N["伊藤"], "toasa", "clinic", at(9, 30))
    b.back(N["伊藤"], "toasa", "clinic", at(10, 30))
    b.appt(N["鈴木"], "abira", "oiwake_clinic", at(10))
    b.back(N["鈴木"], "abira", "oiwake_clinic", at(11))
    b.appt(N["田中"], "hayakita", "oiwake_clinic", at(10, 30))
    b.back(N["田中"], "hayakita", "oiwake_clinic", at(11, 30))
    b.errand(N["高橋"], "oiwake", "townhall", near_stop="追分駅前")
    b.back(N["高橋"], "oiwake", "townhall", at(12), near_stop="追分駅前")
    b.commuter("c1", N["渡辺"], "toasa", "townhall", at(7, 45), at(8, 45))
    b.commuter("c2", N["中村"], "hayakita", "care_home", at(8, 45), at(10, 30), detour=25)
    b.volunteer("v1", N["山本"], "abira", [(at(9, 30), at(12, 30))])
    b.volunteer("v2", N["西村"], "toasa", [(at(9, 30), at(12, 0))])
    return b.build("returns", ("3. 帰り便つき（診察後の迎え）", "3. With trips home after the clinic"),
                   ("行きの5件に、診察後の帰り5件が加わる。帰りは「終わる時刻から1時間以内に迎え」が条件。",
                    "Five trips out plus five trips home; a ride home must come within an hour of finishing."),
                   ("帰りは乗車時間帯（ハード）と待ちの許容15分（ソフト）で組まれる。高橋さんは帰りもバス。",
                    "Trips home use a pickup window (hard) and 15 free minutes of waiting (soft). "
                    "Takahashi-san takes the bus home too."))


def s_full_day():
    b = Builder(seed=2026, weekday=1)
    rng = np.random.default_rng(2026)
    medical = {"oiwake": ["oiwake_clinic", "oiwake_clinic", "clinic"], "abira": ["clinic", "oiwake_clinic"],
               "hayakita": ["clinic", "clinic", "dentist", "oiwake_clinic"], "toasa": ["clinic", "clinic", "oiwake_clinic"]}
    errands = {"oiwake": ["ibuki", "townhall", "super"], "abira": ["super", "townhall", "post"],
               "hayakita": ["super", "pharmacy", "post", "rapia", "onsen"], "toasa": ["super", "townhall", "onsen"]}
    districts = ["hayakita"] * 6 + ["oiwake"] * 5 + ["toasa"] * 3 + ["abira"] * 2
    times = [at(9), at(9, 30), at(10), at(10, 30), at(11), at(13, 30), at(14), at(14, 30)]
    names = [N[ja] for ja, _ in SURNAMES[:16]]
    for i, (name, d) in enumerate(zip(names, districts)):
        if rng.random() < 0.65:
            place = medical[d][rng.integers(len(medical[d]))]
            t = times[rng.integers(len(times))]
            b.appt(name, d, place, t, couple=(i == 7), wheelchair=(i == 3))
            if rng.random() < 0.6:
                b.back(name, d, place, t + 60)
        else:
            place = errands[d][rng.integers(len(errands[d]))]
            b.errand(name, d, place, afternoon=bool(rng.random() < 0.4))
    b.commuter("c1", N["渡辺"], "toasa", "townhall", at(7, 45), at(8, 45))
    b.commuter("c2", N["中村"], "hayakita", "care_home", at(8, 45), at(10, 30), detour=25)
    b.commuter("c3", N["村上"], "oiwake", "school", at(7, 30), at(8, 20))
    b.volunteer("v1", N["山本"], "abira", [(at(9), at(12)), (at(13), at(16, 30))], wheelchair_ok=True)
    b.volunteer("v2", N["西村"], "oiwake", [(at(9), at(12)), (at(13), at(16))])
    b.volunteer("v3", N["太田"], "hayakita", [(at(9, 30), at(12, 30)), (at(13, 30), at(16, 30))])
    return b.build("full_day", ("4. 平日1日・町全体（約25件）", "4. A full weekday, whole town (about 25)"),
                   ("火曜日。16人から通院・帰り・買い物・役場など約25件。通勤者3人とボランティア3人（午前と午後）。",
                    "A Tuesday: about 25 requests from 16 residents (clinic visits, trips home, shopping, the town "
                    "office). Three commuters and three volunteers with morning and afternoon shifts."),
                   ("規模が増えても数秒で解ける。福祉車両は車いすの人だけに当たり、合うものはバスに回る。",
                    "Still solved in seconds. Only the wheelchair van takes the wheelchair user; "
                    "trips the bus can do go to the bus."))


def s_rush():
    b = Builder(seed=5, weekday=1)
    b.appt(N["小林"], "toasa", "clinic", at(9))
    b.appt(N["加藤"], "toasa", "clinic", at(9, 30))
    b.appt(N["吉田"], "abira", "oiwake_clinic", at(9, 30))
    b.appt(N["山田"], "hayakita", "oiwake_clinic", at(10))
    b.appt(N["佐々木"], "oiwake", "clinic", at(10))
    b.errand(N["山口"], "toasa", "super")
    b.errand(N["松本"], "oiwake", "townhall")
    b.errand(N["井上"], "abira", "post")
    b.appt(N["木村"], "hayakita", "dentist", at(9, 30))
    b.errand(N["林"], "hayakita", "onsen")
    b.commuter("c1", N["渡辺"], "toasa", "townhall", at(7, 45), at(8, 45))
    b.volunteer("v1", N["山本"], "abira", [(at(8, 30), at(11, 0))])
    return b.build("rush", ("5. 通院ラッシュで運転手不足", "5. Morning rush, too few drivers"),
                   ("火曜の朝に10件が集中。運転できるのは通勤の渡辺さんとボランティアの山本さんだけ。",
                    "Ten requests on Tuesday morning, but only commuter Watanabe-san and volunteer Yamamoto-san can drive."),
                   ("全員は乗せられない。見送りの罰則は通院1000点・用事600点なので、通院が優先され、"
                    "見送りの人は調整役に知らされる。",
                    "Not everyone fits. Leaving out a clinic visit costs 1000 points and an errand 600, so clinic "
                    "visits win; whoever is left out is flagged to the coordinator."))


def s_saturday():
    b = Builder(seed=6, weekday=5)
    b.errand(N["斎藤"], "hayakita", "super", couple=True)
    b.errand(N["清水"], "toasa", "onsen", afternoon=True)
    b.errand(N["山崎"], "oiwake", "onsen", afternoon=True)
    b.appt(N["森"], "abira", "clinic", at(10))
    b.errand(N["池田"], "oiwake", "super")
    b.errand(N["橋本"], "toasa", "pharmacy")
    b.volunteer("v1", N["山本"], "abira", [(at(9), at(12)), (at(13), at(16))])
    b.volunteer("v2", N["西村"], "oiwake", [(at(9, 30), at(12, 30))])
    return b.build("saturday", ("6. 土曜日（バスもデマンドもなし）", "6. Saturday: no buses at all"),
                   ("循環バスもデマンドバスも平日だけ。土曜の買い物や温泉、診療所はボランティアの車だけが頼り。",
                    "The circular bus and the demand bus run on weekdays only. On Saturday, volunteers' cars are all there is."),
                   ("バスの選択肢が消える。2人連れは座席を2つ使う。町の公共交通の空白を近所の車で埋める場面。",
                    "No bus options at all; a couple takes two seats. This is the gap in public transport that "
                    "neighbours' cars can fill."))


def s_snow():
    b = Builder(seed=7, weekday=3)
    b.appt(N["佐藤"], "toasa", "clinic", at(9))
    b.appt(N["伊藤"], "toasa", "clinic", at(9))
    b.appt(N["鈴木"], "abira", "oiwake_clinic", at(10))
    b.appt(N["田中"], "hayakita", "oiwake_clinic", at(10, 30))
    b.errand(N["高橋"], "oiwake", "townhall", near_stop="追分駅前")
    b.appt(N["阿部"], "hayakita", "dentist", at(10))
    b.errand(N["石川"], "toasa", "super")
    b.commuter("c2", N["中村"], "hayakita", "care_home", at(8, 45), at(10, 30), detour=25)
    b.volunteer("v1", N["山本"], "abira", [(at(8, 30), at(12))])
    b.volunteer("v2", N["西村"], "toasa", [(at(9), at(12))])
    return b.build("snow", ("7. 大雪の日（所要時間1.5倍）", "7. Heavy snow (travel takes 1.5 times longer)"),
                   ("大雪で道路の所要時間が平常の1.5倍（冬の通常は1.3倍）。渡辺さんは除雪当番で運転できない。",
                    "Heavy snow: travel takes 1.5 times the dry-road time (1.3 on an ordinary winter day). "
                    "Watanabe-san is on snow-clearing duty and cannot drive."),
                   ("所要時間が延びて相乗りの組が減り、朝一番の通院2件は乗せられる車がない。見送りは調整役に知らせ、"
                    "ハイヤーの手配など人の判断に回す。",
                    "Longer travel times leave fewer groups that fit; the two earliest clinic visits have no car at "
                    "all. Noriai tells the coordinator, who can arrange a taxi."),
                   travel_factor=1.5 / 1.3)


def s_wheelchair():
    b = Builder(seed=8, weekday=2)
    b.appt(N["佐々木"], "hayakita", "dentist", at(10), wheelchair=True)
    b.errand(N["松本"], "toasa", "super", couple=True)
    b.appt(N["井上"], "abira", "clinic", at(9, 30))
    b.appt(N["木村"], "oiwake", "oiwake_clinic", at(10))
    b.errand(N["林"], "hayakita", "townhall")
    b.appt(N["岡田"], "toasa", "clinic", at(10))
    b.commuter("c2", N["中村"], "hayakita", "care_home", at(8, 45), at(10, 30), detour=25)
    b.volunteer("v1", N["山本"], "abira", [(at(9), at(12))], wheelchair_ok=True)
    b.volunteer("v2", N["西村"], "toasa", [(at(9), at(12))])
    return b.build("wheelchair", ("8. 車いすの人と2人連れ", "8. A wheelchair user and a couple"),
                   ("佐々木さんは車いす、松本さん夫婦は2人で買い物。福祉車両を持つのは山本さんだけ。",
                    "Sasaki-san uses a wheelchair; the Matsumotos travel as two. Only Yamamoto-san has a wheelchair van."),
                   ("車いすの依頼は福祉車両の候補経路にしか現れない（ハード制約が候補の絞り込みになる）。"
                    "夫婦は座席を2つ使う。",
                    "The wheelchair request only appears in the van's candidate routes: a hard rule simply removes "
                    "candidates. The couple takes two seats."))


def s_outside():
    b = Builder(seed=9, weekday=3)
    b.appt(N["斎藤"], "hayakita", "tomakomai_hosp", at(9, 30))
    b.back(N["斎藤"], "hayakita", "tomakomai_hosp", at(12))
    b.appt(N["清水"], "toasa", "oji_hosp", at(9, 30))
    b.appt(N["山崎"], "oiwake", "chitose_hosp", at(9, 30))
    b.back(N["山崎"], "oiwake", "chitose_hosp", at(12))
    b.appt(N["森"], "abira", "chitose_hosp", at(10))
    b.appt(N["池田"], "hayakita", "tomakomai_hosp", at(10))
    b.commuter("c1", N["渡辺"], "hayakita", "work_tomakomai", at(7, 30), at(9, 0), detour=20)
    b.commuter("c4", N["原"], "oiwake", "work_chitose", at(7, 45), at(9, 30), detour=20)
    b.volunteer("v1", N["山本"], "abira", [(at(8, 30), at(14, 30))])
    b.volunteer("v3", N["太田"], "hayakita", [(at(11), at(15))])
    return b.build("outside", ("9. 町外の病院（苫小牧・千歳）", "9. Hospitals outside town (Tomakomai, Chitose)"),
                   ("大きな病院は町外にある。苫小牧と千歳へ通勤する人の車に乗せてもらい、帰りはボランティア。",
                    "The big hospitals are outside Abira. Commuters to Tomakomai and Chitose take patients in the "
                    "morning; volunteers bring them home."),
                   ("片道30分以上の長距離。通勤の流れに乗せると運転の追加が小さい。帰りは長距離のボランティア頼み。",
                    "Trips of 30 minutes and more. Riding along with commuters adds little driving; the trips home "
                    "depend on volunteers willing to drive far."))


def s_cross():
    b = Builder(seed=10, weekday=4)
    b.appt(N["阿部"], "oiwake", "clinic", at(10))
    b.errand(N["石川"], "oiwake", "townhall")
    b.appt(N["山下"], "toasa", "oiwake_clinic", at(10, 30))
    b.appt(N["中島"], "toasa", "oiwake_clinic", at(11))
    b.appt(N["石井"], "abira", "dentist", at(9, 30))
    b.errand(N["小川"], "hayakita", "ibuki")
    b.commuter("c5", N["村上"], "oiwake", "townhall", at(7, 45), at(8, 45))
    b.commuter("c2", N["中村"], "hayakita", "care_home", at(8, 45), at(10, 30), detour=25)
    b.commuter("c1", N["渡辺"], "toasa", "townhall", at(7, 45), at(8, 45))
    b.volunteer("v1", N["山本"], "abira", [(at(9), at(12))])
    return b.build("cross", ("10. 地区をまたぐ移動", "10. Trips across districts"),
                   ("追分から早来の医院や役場へ、遠浅から追分のクリニックへ。町のデマンドバスは地区をまたげず、"
                    "循環バスは1日5便。",
                    "From Oiwake to Hayakita's clinic and town office, from Toasa to the Oiwake clinic. The town's "
                    "demand bus never crosses districts and the circular bus runs five times a day."),
                   ("町を南北に通う通勤の車が、地区をまたぐ移動の受け皿になる。",
                    "Commuters driving up and down the town carry people across districts."))


SCENARIOS = {
    "basic": s_basic, "cancel": lambda: s_basic(cancel_default=True), "returns": s_returns,
    "full_day": s_full_day, "rush": s_rush, "saturday": s_saturday, "snow": s_snow,
    "wheelchair": s_wheelchair, "outside": s_outside, "cross": s_cross,
}
TITLES = {
    "basic": ("1. 基本：木曜の朝（5件）", "1. Basic: Thursday morning (5 requests)"),
    "cancel": ("2. 運転手の急なキャンセル", "2. A driver cancels"),
    "returns": ("3. 帰り便つき（診察後の迎え）", "3. With trips home after the clinic"),
    "full_day": ("4. 平日1日・町全体（約25件）", "4. A full weekday, whole town (about 25)"),
    "rush": ("5. 通院ラッシュで運転手不足", "5. Morning rush, too few drivers"),
    "saturday": ("6. 土曜日（バスもデマンドもなし）", "6. Saturday: no buses at all"),
    "snow": ("7. 大雪の日（所要時間1.5倍）", "7. Heavy snow (travel takes 1.5 times longer)"),
    "wheelchair": ("8. 車いすの人と2人連れ", "8. A wheelchair user and a couple"),
    "outside": ("9. 町外の病院（苫小牧・千歳）", "9. Hospitals outside town (Tomakomai, Chitose)"),
    "cross": ("10. 地区をまたぐ移動", "10. Trips across districts"),
}


def load(key: str) -> Scenario:
    return SCENARIOS[key]()
