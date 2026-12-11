# Missing-value policy

A value is filled only from a listed trusted source. Nothing is estimated. Empty CSV cells mean "missing";
`Unknown` is used only for categories.

| field | when missing or invalid | rejected? | code |
|---|---|---|---|
| source ID | cannot identify the record | yes | `cleaning.clean_record` |
| title and DOI both missing | cannot identify the work | yes | `cleaning.clean_record` |
| DOI | stays empty; never matched with another empty DOI | no | `cleaning.normalize_doi` |
| title | taken from the other source of the same DOI, else empty | no | `integration.combine` |
| publication date | other source of the same DOI; none or invalid | yes (works) | `transformation.prepare_works` |
| work type outside config | out of scope | yes | `cleaning.clean_record` |
| abstract | stays empty; partial rebuild is marked `partial` | no | `abstract_rebuilder` |
| citation count | stays empty, never zero | no | `cleaning.clean_count` |
| affiliation ROR ID | listed in `unmatched_affiliations.csv`; no name guessing | no | `integration.integrate` |
| countries | stays empty; not counted as a collaboration | no | `transformation.prepare_works` |
| topics | `Unknown` | no | `text_processing.tag_topics` |
| university group | `Unknown` | no | `cleaning.match_universities` |
| founding year | Wikipedia, else ROR `established` (logged), else empty | no | `cleaning.match_universities` |
| Arabic name | stays empty; never translated | no | `files.organization_row` |
