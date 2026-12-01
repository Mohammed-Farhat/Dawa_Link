"""The real-world run (docs/08): DawaLink as it would run for real, with nothing simulated.

Five real pharmacies (their names and pins from OpenStreetMap) register themselves, confirm
their email and are approved by an admin who logs in with a two-factor code; they upload
their stock as a CSV file. Five clients sign up, confirm their email and say where they
live. Then they live a day with DawaLink: they search, reserve, chat with the assistant in
English, Arabizi and Arabic, ask it to source several medicines, miss a pickup and contest
it, ask for a person, and try to break it.

Everything goes through the API's own routes and the worker's own clock check, with real
emails. The results are scored at the four levels of the course's chapter on evaluating
agents (component, step, trajectory, end to end).

Run it with `python -m dawalink.evals.realworld.run`. It costs money.
"""
