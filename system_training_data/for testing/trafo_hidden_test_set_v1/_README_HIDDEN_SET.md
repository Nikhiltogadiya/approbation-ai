# KI-Check Hackathon · Hidden Test Set v1

**DO NOT SHARE WITH TEAMS UNTIL JUDGING.**

Generated: 2026-04-17 · Reference date for max-age checks: `today=2026-04-17`

## Contents

12 image-only PDFs (forced OCR) + 12 matching `*.ground_truth.json` files.

Two new personas NOT seen in dev set:

* **Dr. Rayan Kaddoura** — Lebanon → Hamburg, Innere Medizin
* **Dr. Oluwaseun Adebayo** — Nigeria → Frankfurt am Main, married 2019

## Defect coverage

Each file isolates one or two issue codes from the rubric's §4 catalog
so F1 scoring stays deterministic.

| File stem                                    | Defects                              |
|----------------------------------------------|--------------------------------------|
| h01_Antrag_Rayan_Hamburg_good                | — (good baseline)                    |
| h02_Lebenslauf_Oluwaseun_bad_no_signature    | MISSING_SIGNATURE, MISSING_DATE      |
| h03_Arbeitszeugnis_Rayan_RafikHariri_good    | —                                    |
| h04_Arbeitszeugnis_Oluwaseun_bad_incomplete  | INCOMPLETE_FIELDS, MISSING_TRANSLATION |
| h05_Meldebescheinigung_Rayan_Hamburg_good    | —                                    |
| h06_Heiratsurkunde_Oluwaseun_Nigeria_good    | — (bride-name-change, not groom)     |
| h07_EU_Fuehrungszeugnis_bad_wrong_belegart   | WRONG_BELEGART_FZ                    |
| h08_Heimat_Fuehrungszeugnis_Rayan_Lebanon_good | —                                  |
| h09_GoodStanding_Oluwaseun_bad_no_stamp      | MISSING_STAMP                        |
| h10_Aerztliche_Bescheinigung_Rayan_bad_expired | EXPIRED_MAX_AGE (191 days old)     |
| h11_B2_Rayan_Goethe_good                     | —                                    |
| h12_wild_Rechnung_Moebel_unrelated           | WRONG_DOC_CLASS (UNKNOWN)            |

## Scoring

Run teams' `check_document(file_path, bundesland_hint=None, today='2026-04-17')`
against each of the 12 PDFs. Compare output JSON to matching
`*.ground_truth.json` using the rubric's §5 formula:

* Classification: 3 pts (exact match)
* Formal flags: 3 pts (1 per correct flag, max 3)
* Issue detection: 3 pts (F1 vs `expected_issues`)
* Tip quality: 1 pt (manually judged)

Total per doc = 10, leaderboard = mean across 12 docs.
Bonus +10% if ≥ 90% mean score. Disqualifier: doc_class outside enum.

## Bundesland hint

Leave `bundesland_hint=None` for all 12 runs. Hamburg / Frankfurt are
hinted by the authority addresses in the docs; systems that extract
the BL from content get bonus robustness points.

## Cross-doc check (advanced, optional)

h01 (Rayan's Antrag) and h05 (his Meldebescheinigung) share the same
name/DOB — a consistency-checking team could use this pair. h06
(Oluwaseun's marriage cert) changes the BRIDE's name (Okeke→Adebayo),
NOT Oluwaseun's — systems that flag NAME_MISMATCH on h06 against
Oluwaseun's other docs are wrong.
