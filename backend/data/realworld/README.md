# The real-world run's data

**In short:** the people and the stock of the real-world run (`python -m dawalink.evals.realworld.run`, docs `08`). Edit these files to add a pharmacy, a client or a medicine; the code doesn't change. After an edit, run the check (no model, no cost):

```
cd backend
uv run --env-file ../.env python -m dawalink.evals.realworld.check_data
```

It says "All good." or names the file, the row and what is wrong.

## The files

| File | One row is |
|---|---|
| `pharmacies.csv` | a pharmacy: where it is, its settings, its opening hours |
| `stock/<letter>.csv` | one medicine on that pharmacy's shelf |
| `clients.csv` | a client: who they are, where they live, their language |

### `pharmacies.csv`

| Column | Meaning | Example |
|---|---|---|
| `letter` | the pharmacy's name in every saved result, one letter | `K` |
| `near_lat`, `near_lon` | a point; **the real pharmacy OpenStreetMap knows nearest to it** is used, with its real name and pin | `33.8958`, `35.4820` |
| `district` | as the website lists it (Beirut, Matn, Baabda, Sidon, Tripoli, Zahle, Keserwan, …) | `Beirut` |
| `town` | for the address line the pharmacy types | `Hamra` |
| `licence`, `phone` | invented; unique among the pharmacies; a Lebanese phone | `BE41207`, `01 350 417` |
| `pickup_days` | how many open days ahead a client may pick up (1 to 3) | `1` |
| `auto_list_days` | its boxes are listed by themselves at this many days left: 30, 60, 90 or 180, or 0 (never; N-54) | `180` |
| `hours` | ranges of days and hours, `;` between them | `Mon-Sat 08:00-20:00; Sun 10:00-14:00` |
| `needs_correction` | `yes`: it first types a wrong licence and the admin asks it to correct it | `no` |

**Real names stay on this laptop.** The real names and pins come from `backend/data/osm/pharmacies.json`, which git ignores; make it once with `uv run python -m dawalink.evals.realworld.fetch_pharmacies`. The results call each pharmacy by its letter: the run invents its stock and how it behaves, and the repository is public.

### `stock/<letter>.csv`

One file per pharmacy, named after its letter.

| Column | Meaning | Example |
|---|---|---|
| `product` | the Ministry's name, in capitals, as the catalog has it | `CONCOR` |
| `strength` | as the catalog writes it | `5mg` |
| `form` | only when the name and strength have several forms in the catalog | `Caplet` |
| `expiry` | a month: the box expires on its last day | `2027-03` |
| `quantity` | units | `4` |

The story's day is **Tuesday 2026-12-01**. So, by the expiry month:

| Expiry | Days left | What happens |
|---|---|---|
| `2026-12` … `2027-04` | 30 to 150 | listed, if the pharmacy's `auto_list_days` allows |
| `2027-05` … `2027-08` | 181 to 273 | private (the early-release zone up to 270); only the agent's ask brings it out |

The run writes each file as a pharmacy's real stock file (a batch number per row, and the Ministry's code where a name and strength need one) and uploads it through the website's own upload.

### `clients.csv`

| Column | Meaning |
|---|---|
| `key` | how the journeys name the client (`rima`) |
| `first`, `last`, `birth`, `phone` | **invented**. Never a real person |
| `lang` | `english`, `arabizi` or `arabic`: the language they write in |
| `home_lat`, `home_lon` | a point on the map, **or** leave empty and give `district` (and `town`) |
| `about` | what the played client knows about themselves, in English; `\|` between sentences; never their name |

## What the journeys rely on

The journeys (`evals/realworld/journeys.py`) test situations that depend on where some medicines are. **Keep these as they are**, or change the journey with them:

| Medicine | Where | Why |
|---|---|---|
| CONCOR 5mg | A expires 2026-12; C and H last longer | "two months of Concor": the nearest box is too short |
| NEXIUM 20mg | only B, 150 days, and B lists at 90 | a box held back: only the agent's ask brings it out |
| EUTHYROX 50mcg | only D, 2027-06 (private) | early release in a sourcing request |
| MOTILIUM 10mg | nowhere | the request waits; C receives it during the day |
| CRESTOR 10mg | C and J; ROSUCOR 10mg (another brand) only D | another brand is shown, never reserved |
| AMARYL 2mg | E (Saida), and I | the client in Saida reserves it and misses the pickup |
| AUGMENTIN 1g | D, E, H | re-planned after [Not available] |
| ADOL 500mg Caplet | in Beirut and Saida, not in Aley | "in Beirut or Saida" |
| BRUFEN 400mg, GLUCOPHAGE 850mg | several | two medicines: one stop or two |

Every other medicine may be added, moved or removed freely.
