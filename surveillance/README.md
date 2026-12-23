# NPS early-warning surveillance

A running record of **newly reported** new psychoactive substances (NPS), with an
emphasis on synthetic cannabinoids, compiled to keep an LC-QTOF suspect-screening
library current.

## Scope

This folder records substances that have **already been detected in casework or
seized material and formally reported** by an official monitoring body. It contains
no predicted, generated or hypothetical structures. The purpose is detection
readiness: a substance that has been reported somewhere should be in the screening
library before it is encountered locally.

## Sources

| Source | What is taken from it |
|---|---|
| [CFSRE NPS Discovery](https://www.cfsre.org/nps-discovery) | Quarterly synthetic cannabinoid trend reports; newly identified substance monographs |
| [UNODC Early Warning Advisory](https://www.unodc.org/LSS/Page/NPS) | Substances reported to UNODC for the first time, by country |
| [EUDA / EU Early Warning System](https://www.euda.europa.eu/) | Substances first notified in Europe |

## Layout

- `nps_early_warning.csv` — cumulative table, one row per substance, append-only
- `reports/YYYY-MM-DD.md` — the report produced by each weekly run

## Columns in `nps_early_warning.csv`

| Column | Meaning |
|---|---|
| `added_on` | Date this row was added to the file (YYYY-MM-DD) |
| `substance` | Name as reported |
| `systematic_name` | IUPAC or systematic name, where the source gives one |
| `chemical_class` | e.g. synthetic cannabinoid, synthetic opioid, cathinone |
| `first_reported` | Date of first official report, where stated |
| `reporting_country` | Country or region of first report |
| `source` | CFSRE, UNODC or EUDA |
| `source_url` | Link to the report or monograph |
| `exact_mass` | Monoisotopic mass, where the source reports it |
| `reported_metabolites` | Metabolites named in the source, where given |
| `notes` | Anything else relevant to screening |

Empty cells mean the source did not state the value. Values are not inferred or
filled in from elsewhere.

## Update cadence

Updated weekly by a scheduled run. If a week brings nothing new, the report for
that week says so and the CSV is left unchanged.
