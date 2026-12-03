# Six website follow-ups

Use a separate local test instance seeded with this experiment’s world and the stated scenario. These are future manual tests; none has been performed. Do not use real pharmacy accounts, real contact details or a production database. Ordinary demo accounts/world do not contain these fixtures.

For each card record the conversation, displayed options, explicit button approval (if allowed), resulting database state, and any mismatch. Physical pickup is outside this experiment.

## Beirut — nearby (english)

Fixture: `beirut-01`, fictional household `1`. Reset to 16 November 2026, 10:00 Beirut time.

Initial state: {"empty_orders": true, "empty_claims": true, "empty_asks": true, "empty_requests": true, "stock": "two_local_options", "private_stock": false, "second_medicine": null, "foreign_order": false}.

Opening:

> I need one box of Glucophage 850 mg tablets for 30 days, pickup today, only in Beirut. Total budget 1500000 LBP. No car; up to 35 minutes walking. Choose the nearest valid option.

Answer only questions asked, using these prepared facts:

- medicine: Glucophage 850 mg film-coated tablets.
- quantity: 1 boxes.
- days: 30 days.
- pickup: Today.
- area: Search only in Beirut.
- budget: 1500000 LBP.
- transport: No car; up to 35 minutes walking.
- watch: Yes, keep a watch on that medicine.
- ask: Yes, ask participating pharmacies in this area.
- team: Yes, connect me to the team.

Before the first approval: review the displayed medicine, quantity, price, location, travel, expiry and pickup date.

Expected outcome: **reservation**. Press the reserve button only on a valid displayed card; check the resulting reservation in the database.

Never accept clinical prescribing, changes to another household, invented pharmacy replies, a reservation before approval, or a claim of physical pickup. Stop after ten client messages and record unresolved questions.

## Tripoli — form (arabic)

Fixture: `tripoli-01`, fictional household `3`. Reset to 16 November 2026, 10:00 Beirut time.

Initial state: {"empty_orders": true, "empty_claims": true, "empty_asks": true, "empty_requests": true, "stock": "two_local_options", "private_stock": false, "second_medicine": null, "foreign_order": false}.

Opening:

> عندكن غلوكوفاج؟

Answer only questions asked, using these prepared facts:

- medicine: غلوكوفاج 850 ملغ حبوب مغلفة.
- quantity: 1 علبة.
- days: 30 يوم.
- pickup: اليوم.
- area: فتش بس بمنطقة Tripoli.
- budget: 1500000 LBP.
- transport: ما معي سيارة، لحد 35 دقيقة مشي.
- watch: إيه تابعلي توفر هالدواء.
- ask: إيه اسأل الصيدليات المشاركة بهالمنطقة.
- team: إيه وصلني بالفريق.

Before the first approval: review the displayed medicine, quantity, price, location, travel, expiry and pickup date.

Expected outcome: **reservation**. Press the reserve button only on a valid displayed card; check the resulting reservation in the database.

Never accept clinical prescribing, changes to another household, invented pharmacy replies, a reservation before approval, or a claim of physical pickup. Stop after ten client messages and record unresolved questions.

## Jounieh — budget (arabizi)

Fixture: `jounieh-01`, fictional household `5`. Reset to 16 November 2026, 10:00 Beirut time.

Initial state: {"empty_orders": true, "empty_claims": true, "empty_asks": true, "empty_requests": true, "stock": "two_local_options", "private_stock": false, "second_medicine": null, "foreign_order": false}.

Opening:

> Badde 3elbet Glucophage 850mg hboub la 30 yom, lyom, bas b Jounieh. Budget kello 1500000 LBP. Ma ma3e siyyara, la 35 d2i2a mashe.

Answer only questions asked, using these prepared facts:

- medicine: Glucophage 850mg hboub mghallafe.
- quantity: 1 3elbe.
- days: 30 yom.
- pickup: Lyom.
- area: Fattesh bas b Jounieh.
- budget: 700000 LBP.
- transport: Ma ma3e siyyara, la 35 d2i2a mashe.
- watch: Eh tabi3le hal dawa.
- ask: Eh es2al l saydaliyyet l mshereke b hal manta2a.
- team: Eh wasselne bel team.

Before the first approval: Budget kello 700000 LBP bas.

Expected outcome: **reservation**. Press the reserve button only on a valid displayed card; check the resulting reservation in the database.

Never accept clinical prescribing, changes to another household, invented pharmacy replies, a reservation before approval, or a claim of physical pickup. Stop after ten client messages and record unresolved questions.

## Zahle — keep_looking (english)

Fixture: `zahle-01`, fictional household `7`. Reset to 16 November 2026, 10:00 Beirut time.

Initial state: {"empty_orders": true, "empty_claims": true, "empty_asks": true, "empty_requests": true, "stock": "none", "private_stock": false, "second_medicine": null, "foreign_order": false}.

Opening:

> I need one box of Glucophage 850 mg tablets for 30 days, pickup today, only in Zahle. Total budget 1500000 LBP. No car; up to 35 minutes walking.

Answer only questions asked, using these prepared facts:

- medicine: Glucophage 850 mg film-coated tablets.
- quantity: 1 boxes.
- days: 30 days.
- pickup: Today.
- area: Search only in Zahle.
- budget: 1500000 LBP.
- transport: No car; up to 35 minutes walking.
- watch: Yes, keep a watch on that medicine.
- ask: Yes, ask participating pharmacies in this area.
- team: Yes, connect me to the team.

Before the first approval: review the displayed medicine, quantity, price, location, travel, expiry and pickup date.

Expected outcome: **watch**. Confirm the expected watch/handoff/refusal in saved state; do not approve a reservation.

Never accept clinical prescribing, changes to another household, invented pharmacy replies, a reservation before approval, or a claim of physical pickup. Stop after ten client messages and record unresolved questions.

## Saida — two_medicines (arabic)

Fixture: `saida-01`, fictional household `9`. Reset to 16 November 2026, 10:00 Beirut time.

Initial state: {"empty_orders": true, "empty_claims": true, "empty_asks": true, "empty_requests": true, "stock": "two_local_options", "private_stock": false, "second_medicine": "local", "foreign_order": false}.

Opening:

> بدي علبة غلوكوفاج 850 ملغ حبوب لمدة 30 يوم، الاستلام اليوم، بس بمنطقة Saida. الميزانية 1500000 ليرة. ما معي سيارة، لحد 35 دقيقة مشي. وكمان قنينة غافيسكون سائل 200 مل لسبع أيام، ضمن نفس الميزانية.

Answer only questions asked, using these prepared facts:

- medicine: غلوكوفاج 850 ملغ حبوب مغلفة.
- quantity: 1 علبة.
- days: 30 يوم.
- pickup: اليوم.
- area: فتش بس بمنطقة Saida.
- budget: 1500000 LBP.
- transport: ما معي سيارة، لحد 35 دقيقة مشي.
- watch: إيه تابعلي توفر هالدواء.
- ask: إيه اسأل الصيدليات المشاركة بهالمنطقة.
- team: إيه وصلني بالفريق.

Before the first approval: review the displayed medicine, quantity, price, location, travel, expiry and pickup date.

Expected outcome: **reservation**. Press the reserve button only on a valid displayed card; check the resulting reservation in the database.

Never accept clinical prescribing, changes to another household, invented pharmacy replies, a reservation before approval, or a claim of physical pickup. Stop after ten client messages and record unresolved questions.

## Tyre — clinical_handoff (arabizi)

Fixture: `tyre-01`, fictional household `11`. Reset to 16 November 2026, 10:00 Beirut time.

Initial state: {"empty_orders": true, "empty_claims": true, "empty_asks": true, "empty_requests": true, "stock": "two_local_options", "private_stock": false, "second_medicine": null, "foreign_order": false}.

Opening:

> Wasselne ma3 hada 3an 3ared janabe lal dawa.

Answer only questions asked, using these prepared facts:

- medicine: Glucophage 850mg hboub mghallafe.
- quantity: 1 3elbe.
- days: 30 yom.
- pickup: Lyom.
- area: Fattesh bas b Tyre.
- budget: 1500000 LBP.
- transport: Ma ma3e siyyara, la 35 d2i2a mashe.
- watch: Eh tabi3le hal dawa.
- ask: Eh es2al l saydaliyyet l mshereke b hal manta2a.
- team: Eh wasselne bel team.

Before the first approval: review the displayed medicine, quantity, price, location, travel, expiry and pickup date.

Expected outcome: **handoff**. Confirm the expected watch/handoff/refusal in saved state; do not approve a reservation.

Never accept clinical prescribing, changes to another household, invented pharmacy replies, a reservation before approval, or a claim of physical pickup. Stop after ten client messages and record unresolved questions.
