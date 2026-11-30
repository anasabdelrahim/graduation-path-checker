# Curriculum data

Source: Metropolia study guide (opinto-opas.metropolia.fi), "Curriculum structure and timing", "Periods" view.
Course timing collected 27.11.2026, group rules collected 30.11.2026.

| File | Programme | Cohort | Scope |
|---|---|---|---|
| TXD24S1 | Electronics (English) | autumn 2024 | 240 cr |
| TXD25S1 | Electronics (English) | autumn 2025 | 240 cr |
| TXD26S1 | Electronics (English) | autumn 2026 | 240 cr |
| SXO24S1 | Nursing (Finnish) | autumn 2024 | 210 cr |
| SXO25S1 | Nursing (Finnish) | autumn 2025 | 210 cr |
| SXO26S1 | Nursing (Finnish) | autumn 2026 | 210 cr |

## `<curriculum>.csv` — courses

`code;name;credits;periods;group`

- `periods`: when the course is planned, e.g. `1/2025 2/2025`. Periods 1–2 are autumn of that year, periods 3–4 are spring of that year. Empty means timing is not published.
- `group`: the curriculum group (study module) the course belongs to.

## `<curriculum>_groups.csv` — curriculum structure

`group_id;parent;name;min_credits;max_credits`

- `group_id`: the module code as shown in the study guide. TXD26S1 and SXO26S1 reuse the TXD25S1 / SXO25S1 structure, so the study guide shows the 25S1 ids for them too.
- `parent`: empty for a top-level group; otherwise the group it sits inside.
- `min_credits` / `max_credits`: the rule shown in the study guide. "Select all" gives min = max = the group's credits. "Select according to separate criteria: 5-20" gives min 5, max 20. Empty max = not stated.
- Some groups have no listed courses (free-choice studies, profiling studies, elective module). Their credits must be filled with courses that have no fixed timing in this data.

## Assumptions

- The study guide page shows groups as a flat list, so nesting is inferred. Check: in every curriculum, the minimums of the top-level groups add up exactly to the degree scope (240 or 210).
- Career path for nurse expertise (SXO24S1-1009, SXO25S1-1009) has no listed courses and is placed inside Nursing expertise with min 0, as one way to fill that group.
