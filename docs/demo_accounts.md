# The demo accounts

**In short:** a local DawaLink starts with 60 invented pharmacies and 40 invented clients, in all 26 districts of Lebanon. Log in as any of them at http://localhost:5173 with the email below and **the demo password written in the README** (the same one for every demo account and on every clone; it is the `DEMO_ACCOUNTS_PASSWORD` line of `.env.example`, which `python setup_env.py` copies into your `.env`).

- Every name is made up. A likeness to a real pharmacy or person is a coincidence.
- Each pharmacy stands on the centre of a real named place (a town or a neighbourhood), taken from our own list of places. Where no place is named below, it is the named place nearest to the district's centre.
- The phone numbers and licence numbers are invented. The phones start with `+961 2`, which no Lebanese area or mobile code we know of does.
- The stock is drawn again whenever an empty database is prepared: the expiry dates run from a few days to three years after that day.
- This page is written by `python -m dawalink.ops.seed_demo --list` (inside `backend/`). Don't edit it by hand.

## Pharmacies

A pharmacy's login opens the pharmacy's portal. Size is how much it stocks: L about 300 to 420 medicines, M 200 to 300, S 120 to 200.

| Email | Pharmacy | District | Place | Size |
|---|---|---|---|---|
| `pharmacy01@demo.dawalink.test` | Sanawbar Pharmacy | Beirut | Hamra | L |
| `pharmacy02@demo.dawalink.test` | Daraj Pharmacy | Beirut | Achrafieh | L |
| `pharmacy03@demo.dawalink.test` | Qamar Pharmacy | Beirut | Verdun | L |
| `pharmacy04@demo.dawalink.test` | Rayhan Pharmacy | Beirut | Mar Elias | M |
| `pharmacy05@demo.dawalink.test` | Bayader Pharmacy | Beirut | Tariq el Jdideh | L |
| `pharmacy06@demo.dawalink.test` | Horsh Pharmacy | Beirut | Badaro | M |
| `pharmacy07@demo.dawalink.test` | Nahr Pharmacy | Matn | Jdeideh | L |
| `pharmacy08@demo.dawalink.test` | Mawj Pharmacy | Matn | Antelias | L |
| `pharmacy09@demo.dawalink.test` | Araz Pharmacy | Matn | Bourj Hammoud | L |
| `pharmacy10@demo.dawalink.test` | Dawwar Pharmacy | Matn | Sin el Fil | M |
| `pharmacy11@demo.dawalink.test` | Snoubar Hill Pharmacy | Matn | Broummana | M |
| `pharmacy12@demo.dawalink.test` | Karaz Pharmacy | Matn | Bikfaya | S |
| `pharmacy13@demo.dawalink.test` | Tallet Al Ward Pharmacy | Baabda | Hazmieh | L |
| `pharmacy14@demo.dawalink.test` | Saha Pharmacy | Baabda | Hadath | L |
| `pharmacy15@demo.dawalink.test` | Bustan Pharmacy | Baabda | Chiyah | M |
| `pharmacy16@demo.dawalink.test` | Rawda Pharmacy | Baabda | Haret Hreik | L |
| `pharmacy17@demo.dawalink.test` | Wadi Al Karaz Pharmacy | Baabda | Hammana | S |
| `pharmacy18@demo.dawalink.test` | Balakon Pharmacy | Aley | (nearest to the centre) | M |
| `pharmacy19@demo.dawalink.test` | Zaytoun Pharmacy | Aley | Choueifat | L |
| `pharmacy20@demo.dawalink.test` | Sahar Pharmacy | Aley | Bhamdoun | S |
| `pharmacy21@demo.dawalink.test` | Mawz Pharmacy | Chouf | Damour | M |
| `pharmacy22@demo.dawalink.test` | Sindyan Pharmacy | Chouf | Baakline | M |
| `pharmacy23@demo.dawalink.test` | Khalij Pharmacy | Keserwan | Jounieh | L |
| `pharmacy24@demo.dawalink.test` | Nawl Pharmacy | Keserwan | Zouk Mosbeh | M |
| `pharmacy25@demo.dawalink.test` | Qarmid Pharmacy | Keserwan | Ghazir | S |
| `pharmacy26@demo.dawalink.test` | Thalj Pharmacy | Keserwan | Ajaltoun | S |
| `pharmacy27@demo.dawalink.test` | Abjad Pharmacy | Jbeil | (nearest to the centre) | L |
| `pharmacy28@demo.dawalink.test` | Nakhil Pharmacy | Jbeil | Amchit | M |
| `pharmacy29@demo.dawalink.test` | Saa Pharmacy | Tripoli | (nearest to the centre) | L |
| `pharmacy30@demo.dawalink.test` | Qalaa Pharmacy | Tripoli | (nearest to the centre) | L |
| `pharmacy31@demo.dawalink.test` | Khan Pharmacy | Tripoli | (nearest to the centre) | M |
| `pharmacy32@demo.dawalink.test` | Fanar Pharmacy | Tripoli | El Mina | M |
| `pharmacy33@demo.dawalink.test` | Sahl Pharmacy | Akkar | Halba | M |
| `pharmacy34@demo.dawalink.test` | Shouh Pharmacy | Akkar | Al Qoubaiyat | S |
| `pharmacy35@demo.dawalink.test` | Laymoun Pharmacy | Miniyeh-Danniyeh | Minieh | M |
| `pharmacy36@demo.dawalink.test` | Joz Pharmacy | Zgharta | (nearest to the centre) | M |
| `pharmacy37@demo.dawalink.test` | Nabaa Pharmacy | Zgharta | Ehden | S |
| `pharmacy38@demo.dawalink.test` | Zayt Pharmacy | Koura | Amioun | M |
| `pharmacy39@demo.dawalink.test` | Sour Al Bahr Pharmacy | Batroun | (nearest to the centre) | M |
| `pharmacy40@demo.dawalink.test` | Sakhr Pharmacy | Batroun | Chekka | S |
| `pharmacy41@demo.dawalink.test` | Wadi Pharmacy | Bsharri | (nearest to the centre) | S |
| `pharmacy42@demo.dawalink.test` | Karma Pharmacy | Zahle | (nearest to the centre) | L |
| `pharmacy43@demo.dawalink.test` | Mafraq Pharmacy | Zahle | Chtaura | M |
| `pharmacy44@demo.dawalink.test` | Qamh Pharmacy | Zahle | Bar Elias | M |
| `pharmacy45@demo.dawalink.test` | Buhaira Pharmacy | West Beqaa | Joub Jannine | M |
| `pharmacy46@demo.dawalink.test` | Jabal Al Sheikh Pharmacy | Rashaya | (nearest to the centre) | S |
| `pharmacy47@demo.dawalink.test` | Aamoud Pharmacy | Baalbek | (nearest to the centre) | L |
| `pharmacy48@demo.dawalink.test` | Loz Pharmacy | Baalbek | Deir El Ahmar | S |
| `pharmacy49@demo.dawalink.test` | Assi Pharmacy | Hermel | (nearest to the centre) | S |
| `pharmacy50@demo.dawalink.test` | Qalaat Al Bahr Pharmacy | Sidon | (nearest to the centre) | L |
| `pharmacy51@demo.dawalink.test` | Bayyara Pharmacy | Sidon | Ghazieh | M |
| `pharmacy52@demo.dawalink.test` | Zahr Al Laymoun Pharmacy | Sidon | Abra | M |
| `pharmacy53@demo.dawalink.test` | Urjuwan Pharmacy | Tyre | (nearest to the centre) | L |
| `pharmacy54@demo.dawalink.test` | Jalil Pharmacy | Tyre | Qana | S |
| `pharmacy55@demo.dawalink.test` | Shallal Pharmacy | Jezzine | (nearest to the centre) | S |
| `pharmacy56@demo.dawalink.test` | Hakoura Pharmacy | Nabatieh | (nearest to the centre) | L |
| `pharmacy57@demo.dawalink.test` | Zaatar Pharmacy | Nabatieh | Habboush | S |
| `pharmacy58@demo.dawalink.test` | Marj Pharmacy | Marjeyoun | (nearest to the centre) | M |
| `pharmacy59@demo.dawalink.test` | Hasbani Pharmacy | Hasbaya | (nearest to the centre) | S |
| `pharmacy60@demo.dawalink.test` | Rummana Pharmacy | Bint Jbeil | (nearest to the centre) | M |

## Clients

A client gave either an area (a district, with or without a town) or a place on the map, never both. No client has a reservation, a request or a chat yet.

| Email | Name | Home |
|---|---|---|
| `client01@demo.dawalink.test` | Rami Haddad | Beirut |
| `client02@demo.dawalink.test` | Maya Khoury | Beirut |
| `client03@demo.dawalink.test` | Karim Saade | Matn |
| `client04@demo.dawalink.test` | Lina Mansour | Baabda |
| `client05@demo.dawalink.test` | Ziad Nassar | Tripoli |
| `client06@demo.dawalink.test` | Hala Abboud | Sidon |
| `client07@demo.dawalink.test` | Nour Fakhoury | Achrafieh, Beirut |
| `client08@demo.dawalink.test` | Omar Itani | Tariq el Jdideh, Beirut |
| `client09@demo.dawalink.test` | Tala Sabbagh | A place on the map, in Verdun (Beirut) |
| `client10@demo.dawalink.test` | Elie Maalouf | Antelias, Matn |
| `client11@demo.dawalink.test` | Joelle Azar | A place on the map, in Broummana (Matn) |
| `client12@demo.dawalink.test` | Hadi Zein | Hadath, Baabda |
| `client13@demo.dawalink.test` | Rana Darwish | Haret Hreik, Baabda |
| `client14@demo.dawalink.test` | Samir Kanaan | Choueifat, Aley |
| `client15@demo.dawalink.test` | Dima Hamdan | Baakline, Chouf |
| `client16@demo.dawalink.test` | Fadi Rahme | A place on the map, in Damour (Chouf) |
| `client17@demo.dawalink.test` | Nadine Farah | Jounieh, Keserwan |
| `client18@demo.dawalink.test` | Tarek Chami | Ajaltoun, Keserwan |
| `client19@demo.dawalink.test` | Sara Harb | Amchit, Jbeil |
| `client20@demo.dawalink.test` | Georges Tannous | Chekka, Batroun |
| `client21@demo.dawalink.test` | Mira Awad | Amioun, Koura |
| `client22@demo.dawalink.test` | Tony Yammine | Ehden, Zgharta |
| `client23@demo.dawalink.test` | Rita Nehme | Bsharri |
| `client24@demo.dawalink.test` | Khaled Merhi | El Mina, Tripoli |
| `client25@demo.dawalink.test` | Bilal Yassine | Minieh, Miniyeh-Danniyeh |
| `client26@demo.dawalink.test` | Mahmoud Osman | Halba, Akkar |
| `client27@demo.dawalink.test` | Carla Daher | A place on the map, in Al Qoubaiyat (Akkar) |
| `client28@demo.dawalink.test` | Zeina Karam | Chtaura, Zahle |
| `client29@demo.dawalink.test` | Walid Sleiman | Joub Jannine, West Beqaa |
| `client30@demo.dawalink.test` | Ghada Abou Zeid | Rashaya |
| `client31@demo.dawalink.test` | Hassan Fayad | Baalbek |
| `client32@demo.dawalink.test` | Ali Hijazi | Hermel |
| `client33@demo.dawalink.test` | Jana Kassem | Ghazieh, Sidon |
| `client34@demo.dawalink.test` | Hussein Chahine | Tyre |
| `client35@demo.dawalink.test` | Layal Hachem | Qana, Tyre |
| `client36@demo.dawalink.test` | Charbel Moussa | Jezzine |
| `client37@demo.dawalink.test` | Aya Hammoud | Nabatieh |
| `client38@demo.dawalink.test` | Nabil Jaber | Khiam, Marjeyoun |
| `client39@demo.dawalink.test` | Roula Ghanem | Hasbaya |
| `client40@demo.dawalink.test` | Ahmad Bazzi | Tibnine, Bint Jbeil |

## The admin

There is no demo admin. An admin is made with a command, which asks for a password and shows the authenticator key once (see the README).
