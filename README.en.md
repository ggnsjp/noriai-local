# Noriai Local | Shared rides in Abira, Hokkaido

[日本語で読む](README.md)

**“I've got an appointment at Watanabe Clinic in Hayakita at nine on Thursday morning. Could someone give me a ride?”** Noriai helps a community transport coordinator turn a request like this into a plan. It works out who needs to go where and by when, then looks for a seat in a commuter's car, a volunteer driver's car or on the town bus. The demo covers four districts of Abira in northern Japan: Toasa, Hayakita, Abira and Oiwake. The roads, facilities and bus timetable come from real sources. The residents and drivers are fictional.

We built the prototype in response to idea 06, “Noriai,” at Hack × Hokkaido Build Week 2026. We did not enter it in the event's final submissions. This repository brings the Abira ride-pooling demo from that prototype into its own project. [Original prototype](https://github.com/ggnsjp/noriai/tree/bd10984)

If an autonomous shuttle comes to town, Sato should still be able to ask for “the clinic at nine.” The longer-term aim is a common place to request a ride, where a coordinator can see which combination of cars, buses and future shuttles can get each rider there on time.

![Two car routes on Abira's road network. Watanabe drives Sato and Ito, Nakamura drives Suzuki and Tanaka, and Takahashi takes town bus service 12.](docs/img/abira-route.png)

On Thursday morning, four of the five residents can share two commuters' cars. The fifth can reach the town office by bus. Planning all five requests together saves one car and cuts the drivers' combined extra driving time **from 49 minutes to 7 minutes**. Both model runs use the same residents, drivers and timetable.

[The five riders](#five-riders-on-thursday-morning) · [Autonomous shuttles](#where-autonomous-shuttles-fit) · [One request in three dialects](#one-request-in-three-dialects) · [When to ask a follow-up](#when-to-ask-a-follow-up) · [Run the demo](#run-the-demo)

## Five riders on Thursday morning

Sato needs to get from Toasa to a medical appointment. Takahashi has paperwork to drop off at the town office and can go any time in the morning. Two residents already drive to work: Watanabe to the town office and Nakamura to Oiwake Yokoen Nursing Home. Yamamoto, a volunteer, can set out from home if someone needs a lift.

> **Sato's request** — “Good evening. I've got an appointment at Watanabe Clinic in Hayakita at nine on Thursday morning. Could someone pick me up at home? It's just me.”
>
> **The coordinator's reply** — “Watanabe will pick you up at 8:29 on Thursday morning. You should reach Watanabe Clinic at 8:40.”

“Good evening” tells us when Sato is speaking. **9:00 is the appointment time.** The request gives the day, the trip from home to the clinic, the outbound direction and one passenger. The planner uses the drivers' schedules and road travel times to calculate the 8:29 pickup. Sato says nothing about a wheelchair, so the transcript leaves that field unknown.

| Rider | Destination | Ride | Pickup or boarding | Arrival | Appointment or preference |
|---|---|---|---|---|---|
| Sato | Watanabe Clinic, Hayakita | Watanabe's car | 8:29 | 8:40 | 9:00 appointment |
| Suzuki | Abira Oiwake Clinic | Nakamura's car | 9:37 | 9:50 | 10:00 appointment |
| Takahashi | Abira Town Office, to file paperwork | Town bus, service 12 | 9:36 at the Deer Park dog run stop | 10:09 | Any time in the morning |
| Tanaka | Abira Oiwake Clinic | Nakamura's car | 9:27 | 9:52 | 10:30 appointment |
| Ito | Watanabe Clinic, Hayakita | Watanabe's car | 8:26 | 8:42 | 9:00 appointment |

Times are rounded to the nearest minute. The model allows time for each person to get in and out, including when two people visit the same clinic. Takahashi's 9:36 is the time the bus leaves the boarding stop. The 10:09 arrival at the town office includes the final walk. [Full plan data](public/plans.json)

![Thursday timeline for the two cars and bus service 12. Tanaka rides from 9:27 to 9:52, then waits until the 10:30 appointment.](docs/img/abira-timetable.png)

The timeline shows the same plan from each rider's perspective. Dark segments mark time on board. Pale segments just before an appointment show the wait after arrival. A vertical line marks the appointment itself. Tanaka boards before Suzuki, gets out of the same car at 9:52 and waits 38 minutes for the 10:30 appointment.

## What changes when requests are handled one at a time?

| How the five requests are handled | Cars used | Total extra driving | Bus riders | Riders without a plan |
|---|---:|---:|---:|---:|
| Find a car for each request in the order it arrives | 3 | 49 min | 0 | 0 |
| Plan all five together | 2 | 7 min | 1 | 0 |
| Plan all five again after Nakamura cancels | 2 | 62 min | 0 | 0 |

**Extra driving** is the time each driver spends driving beyond their direct trip from their usual starting point to their destination, summed across drivers. Passenger travel time and the bus's scheduled running time are separate measures.

The first-come planner assigns a car whenever one can fit the request, so Yamamoto makes a volunteer trip to take Takahashi to the town office. When the planner considers all five requests together, it finds a bus that gets Takahashi there within the morning window. Yamamoto can stay home.

If Nakamura cancels, Yamamoto picks up Tanaka, Suzuki and Takahashi. Sato and Ito still travel with Watanabe. The car count stays at two, but the loss of one commuter changes who drives and raises the combined extra driving time to 62 minutes.

## Where autonomous shuttles fit

Sato and Ito are both travelling from Toasa to the same clinic in Hayakita for 9:00 appointments. Suppose a future autonomous shuttle serves that corridor. A coordinator still needs to know whether both residents can reach the designated stop, share the trip and arrive on time. A common booking and dispatch platform could take each request once and compare the transport options available in town.

| Thursday morning situation | What the booking and dispatch platform would do | What operators and local people would do |
|---|---|---|
| The shuttle serves Toasa and Hayakita and has two seats free | Check the walk to the stop, boarding time and 9:00 appointment. Compare the feasible shuttle trip with a ride in a commuter's car. | Provide the service area, operating hours and vehicle availability. Confirm whether the operator can accept the trip. |
| A resident says “walking is *kowai* today” | Ask how far the person can walk and whether they need help boarding. Use the confirmed answers when selecting a vehicle. | Find someone who can accompany the rider to the stop or assist with wheelchair boarding if needed. |
| Snow leads the operator to suspend shuttle service | Remove the suspended trip and replan using the bus and human drivers. Flag anyone who can no longer arrive on time. | Decide when service can resume, arrange alternatives and contact affected riders. |

There is a precedent in Ishiodai, a district of Kasugai in Aichi Prefecture, where a community service connected ride reservations, dispatch and route registration to on-demand automated transport. Japan's transport ministry also identifies location, speed and weather among the operating conditions for last-mile automated vehicles. [Kasugai, Nagoya University, KDDI and partners](https://newsroom.kddi.com/news/detail/kddi_pr-775.html) · [Ministry of Land, Infrastructure, Transport and Tourism guidelines](https://www.mlit.go.jp/report/press/jidosha07_hh_000346.html)

**The Abira demo evaluates human-driven cars and the scheduled town bus.** Connecting to a real autonomous vehicle, exchanging booking acceptances and cancellations, and evaluating its operating and boarding constraints are future work. The first questions for a trial with real stops and service boundaries are how many more people can reach appointments on time, how far they must walk and where they still need assistance.

## One request in three dialects

Each speaker asks for the same trip: one passenger from home to Watanabe Clinic for a Thursday 9:00 appointment. Keeping the place, time and intent fixed lets us check whether regional wording changes the extracted request. Abira is the setting for all three examples.

| Speech variety | Original Japanese transcript | What the reader needs to understand |
|---|---|---|
| Hokkaido | おばんです。木曜の朝9時、早来の渡邉医院に予約してるんだわ。うちから一人、乗せてもらえるかい。 | *Oban desu* means “good evening.” The appointment is on Thursday morning. *Uchi kara* means “from home.” |
| Tosa, central Kochi Prefecture | 木曜の朝9時に渡邉医院を予約しちゅうき、うちから一人、乗せていってもらえんろうか。 | *Yoyaku shichū ki* gives the reason for the request: “because I've booked an appointment.” |
| Tsugaru, Aomori Prefecture | 木曜の朝9時に渡邉医院さ行ぐんだ。予約したはんで、家から一人、乗せでけねが。 | *Iin sa* marks the clinic as the destination. *Yoyaku shita hande* explains why the speaker wants a lift. |

We wrote these **fictional examples** using regional sources. In Hokkaido, *kowai* can mean “tiring.” Hearing “walking tires me out” is a reason to ask what help the person needs. It does not establish that they use a wheelchair. Speech also varies within Kochi and Aomori. Review by speakers from Abira, central Kochi and Tsugaru, followed by tests with actual speech recognition, is still needed. [Hokkaido expressions](https://www.visit-hokkaido.jp/lsc/upfile/document/0000/0028/28_1_file.pdf) · [Kochi University guide to dialect for healthcare workers](https://www.kochi-u.ac.jp/kms/ff_famed/pdf/tosaben.pdf) · [Kochi University study of teaching Tosa dialect](https://akebono.ei.kochi-u.ac.jp/kyosyokuin/pdf/20210327.pdf) · [Kuroishi Tourism Association's Tsugaru examples](https://kuroishi.or.jp/tsugaruben/tuga_gobi.htm)

## When to ask a follow-up

| What the resident says, in translation | What the words establish | How the coordinator should handle it |
|---|---|---|
| “Could I get a ride from home to the usual place on Thursday? I don't know the time yet.” | Thursday, outbound from home | Ask “Where would you like to go? What time would you like to arrive? Is it just you?” Keep the request pending until the missing details are known. |
| “Nine in the morning, oh sorry, the appointment's at half past nine. My daughter is coming for me afterwards, so I only need the ride there.” | A 9:30 appointment and an outbound trip only | Use the corrected time. The daughter picking the rider up explains why the return leg can be left out. |
| “Could you pick us up at Watanabe Clinic at three on Thursday afternoon? We'd like to go home. There are two of us, and one uses a wheelchair.” | Pickup at the clinic at 15:00, destination home, two riders, wheelchair required | Keep the pickup and destination in that order. Check the vehicle's capacity and wheelchair accessibility. |

### What the language model does

![The Japanese demo screen with Sato's transcript on the left and the eight reference fields on the right](docs/img/abira-screen.png)

Selecting a transcript in the Cloudflare Pages interface first shows a hand-labelled example. Pressing **LLM で読み取る** (“Read with the LLM”) sends the transcript through a Pages Function to Workers AI. The model sees the transcript without the answer key. It returns **eight fields**: day of the week, pickup location, destination, trip direction, what the stated time refers to, the time or time window, passenger count and wheelchair requirement. The server checks that evidence quoted for each value occurs in the transcript and validates the places, time and passenger count.

The demo then compares the eight values with the answer key. It names any fields that differ and highlights information that needs a follow-up. If the values match a precomputed request, the user can confirm them and open the corresponding ride plan. Checking the interpretation matters even when the model quotes the speaker accurately. [11 transcripts and their expected readings](public/examples.json) · [Extraction and validation](lib/extraction.js) · [Cloudflare JSON Mode](https://developers.cloudflare.com/workers-ai/features/json-mode/)

The demo offers 11 fictional transcripts to choose from. Recording audio, transcribing speech, generating new plans from open-ended requests, confirming real bookings and contacting drivers are future work. **Extraction accuracy on recordings of local speakers has yet to be measured.** A field evaluation would label a separate set of requests with alternate spellings (such as 早来 and はやきた for Hayakita), corrections, return trips and morning or afternoon times. Alongside agreement on each field, it would count requests that the system incorrectly passed on to dispatch when it should have asked a question.

To evaluate all 11 examples against a deployed instance, run `node scripts/evaluate_extraction.mjs <deployed-url>`. It calls the live model for each example and reports matches by field, matches across all eight fields, requests it could not evaluate and requests incorrectly passed to dispatch. The local tests use mocked responses to check the validation logic.

## How ride planning works

```mermaid
flowchart LR
    A["Resident's transcript"] --> B["Extract places, times and passenger count"]
    B --> C{"Enough information?"}
    C -->|Missing details| D["Ask about the missing fields"]
    C -->|Confirmed| E["Pickup, destination and time window"]
    E --> F["Enumerate feasible routes for each car"]
    G["Road times, seats and driver schedules"] --> F
    E --> H["Find bus trips that fit the walk and timetable"]
    F --> I["Optimize across all requests"]
    H --> I
    I --> J["Pickup times for riders and stop order for drivers"]
```

The diagram follows the information from the first request to the ride plan. The Pages interface serves plans computed in advance with Python. The local Streamlit app uses a rule-based reader for the scripted scenarios and recalculates plans when the user changes the conditions. This makes the example plans reproducible independently of the LLM.

- **Car routes.** For each commuter and volunteer, the planner considers pickup and drop-off sequences against the driver's start and end points, availability, seat count, detour allowance, appointment deadlines and wheelchair access. A return trip can also have an earliest pickup time, such as when a clinic visit ends.
- **Bus trips.** The planner searches the timetable for a boarding stop, an alighting stop and a service that reaches the destination in time, including the walks at both ends. The defaults allow up to 500 m per walk at 50 m per minute. Estimated walking distance is 1.3 times the straight-line distance.
- **Assignment.** For each request the solver chooses a shared ride, the bus or an unserved request. It minimizes a combined cost for extra driving, passenger detours, arriving too early and leaving someone without a ride. The coordinator can see any unserved requests. [Mathematical model](docs/model.md) · [Route enumeration and optimization](noriai/matching.py) · [Town bus search](noriai/bus.py)

## What you can try

| Where | What you can do |
|---|---|
| This README | Follow the residents' requests through to the map and five itineraries. Compare the first-come plan and the plan after a driver cancels. |
| Cloudflare Pages interface | Explore the map and switch among four precomputed plans: all five requests optimized together, first come first served, Nakamura cancels, and Sato travelling alone. With Workers AI connected, compare the model's readings and quoted evidence with the labelled examples. |
| Local Streamlit app (English and Japanese) | Try ten Abira scenarios. Reveal the requests one by one, change the allowed early arrival, the cost of taking the bus or the maximum ride duration, and recalculate with HiGHS. Export rider and driver schedules as CSV files. |

Scenarios include trips home after medical appointments, a morning rush, a full weekday across town, Saturday service, heavy snow, wheelchair access and two-person parties, appointments in Tomakomai and Chitose, and trips across districts. The heavy-snow scenario multiplies travel times by 1.5. [Scenario definitions](noriai/scenarios.py)

## Data sources and assumptions

| Input | How the demo uses it | Source |
|---|---|---|
| Roads and facilities | Routes follow the drivable road network, including road direction and estimated travel time. Clinics, workplaces and the town office are real places. Live congestion and closures are outside the model. | [OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright) |
| Population | The model draws 1 km cells from the 2020 Population Census in proportion to their counts of older people living alone. It places fictional homes on local roads within those cells. | [e-Stat GIS](https://www.e-stat.go.jp/gis), table T001140 |
| Town bus | All plans use the same weekday timetable stored as the April 2026 edition. Six of the 24 stop locations are interpolated along the road. Use the town's current information for an actual journey. | [Abira public transport](https://www.town.abira.lg.jp/chiikishinko/kokyo-kotsu) · [Timetable](data/curated/abira_circular_bus_2026-04.csv) · [Stops and position sources](data/curated/abira_bus_stops.csv) |
| Basemap | The interactive map loads tiles from the Geospatial Information Authority of Japan. The route figure at the top of this README is drawn from road data. | [GSI map tiles](https://maps.gsi.go.jp/development/ichiran.html) |
| People and conversations | Names, appointments, work shifts and acceptable waits are scenario assumptions. All home locations, bookings and ride histories in the demo are fictional. | [Basic scenario](noriai/scenario.py) · [Sample conversations](public/examples.json) |

Abira also lists reservation-based demand buses and hire cars. The scheduled town bus is the public transport option included in the calculation. Public holidays, the assistance an individual needs, steps or snow on the walk to a stop, and the time each person needs to board are matters to check locally. [Current public transport information from Abira](https://www.town.abira.lg.jp/chiikishinko/kokyo-kotsu)

## Run the demo

### View the precomputed plans

A fresh clone contains the maps, itineraries and labelled transcripts. Serve them with Python's built-in HTTP server. The interactive maps use an internet connection for map tiles and libraries.

```bash
git clone https://github.com/ggnsjp/noriai-local.git
cd noriai-local
python3 -m http.server 8000 --directory public
```

Open `http://localhost:8000`. In this mode, the **LLM で読み取る** button displays a message explaining that the live model needs a Cloudflare connection.

### Recalculate plans on Abira's roads

Use Python 3.12 or later and uv. On the first run, fetch the road network, facilities and census grid. Subsequent runs use the local cache. The default solver is the open-source HiGHS.

```bash
uv sync --frozen
uv run python scripts/fetch_data.py --area abira
uv run streamlit run streamlit_app.py
```

```bash
uv run python scripts/export_public_demo.py   # Generate the four plans, maps and planning figures
uv run pytest -q                              # Test planning, bus search, request parsing and Streamlit
node --test tests/extraction.test.mjs         # Test model response validation and comparison
```

If the underlying public data changes between downloads, travel times and assignments can change. The tables in this README use the snapshot committed to the repository. [Plan data used for the figures](public/plans.json)

### Deploy to Cloudflare

The Pages output directory is `public` and the production branch is `main`. The maps and schedules are already built, so deployment can use them directly. The Pages Function at `/api/extract` calls Workers AI through the server-side `AI` binding.

For GitHub integration, select this repository's `main` branch in Pages, leave the build command empty and set the output directory to `public`. For Direct Upload, run the commands below from the repository root, using the Pages project name for your account.

```bash
npx wrangler@4 login
npx wrangler@4 pages project create noriai-local --production-branch main  # First deployment
npx wrangler@4 pages deploy public --project-name noriai-local --branch main
```

At the deployment URL, open the map and try **LLM で読み取る**. A successful call replaces the labelled example with the model's reading and the supporting phrases from the original transcript. [Wrangler configuration](wrangler.toml) · [Pages Git integration](https://developers.cloudflare.com/pages/configuration/git-integration/) · [Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) · [Workers AI binding for Pages Functions](https://developers.cloudflare.com/pages/functions/bindings/#workers-ai)

## Repository guide

| To explore | Files |
|---|---|
| Demo interface and precomputed results | [Interface](public/index.html) · [Maps](public/maps) · [Ride plans](public/plans.json) |
| Dialects, follow-up questions and extraction rules | [Transcripts and expected values](public/examples.json) · [Prompt and validation](lib/extraction.js) · [API](functions/api/extract.js) |
| Planning inputs, constraints and assignments | [The five basic requests](noriai/scenario.py) · [Ten scenarios](noriai/scenarios.py) · [Mathematical model](docs/model.md) |
| Reproduce the results | [Fetch local data](scripts/fetch_data.py) · [Export the demo and figures](scripts/export_public_demo.py) · [Tests](tests) |

The code is available under the MIT license. Roads and facilities, map tiles and statistics are subject to their respective providers' terms. [License](LICENSE)
