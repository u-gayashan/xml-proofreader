# Samples

The files from the assignment pack, copied byte-for-byte. The XML files have Windows (CRLF) line
endings, and `.gitattributes` stops git from converting them, so they stay exactly as provided.

| File | What it is |
| --- | --- |
| `example_input.xml` | The small input from the brief. |
| `example_output.xml` | The expected output for `example_input.xml`, and the reference for the `<error>` format. |
| `sample_input.xml` | A larger input that exercises most of the style guide. No expected output was given. |
| `Style Guide.docx` | The style guide the tool is given. Git-ignored because it is a third-party in-house document: copy it here from the assignment pack. |

## What `example_output.xml` shows

- One `<error>` per mistake, wrapped around the original text, which stays unchanged. The fix goes in `correction`.
- A span can cover several words: `new york` is one error with the correction `New York`.
- `type` is lowercase. `reason` is required on `styleguide` errors and is also given on the
  `punctuation` one, which is the extra credit.
- The attributes come in the order `type`, `correction`, `reason`.
- The last paragraph has no errors and is left exactly as it was.

## Answer key for `sample_input.xml`

Made by hand from the brief and the style guide, to check the tool's output against. Each item is
the span to wrap, its correction and a likely type, with the rule for `styleguide` items. Types
other than `styleguide` are judgment calls. Corrections use curly apostrophes because the style
guide asks for them.

46 errors: 28 against the style guide and 18 grammar, spelling, punctuation or clarity errors.

### `sec-1`

1. `have` (undergone) → `has`: grammar
2. `January, 2020` → `January 2020`: styleguide, no comma between month and year
3. `has` (impacted) → `have`: grammar
4. `organisations` → `organizations`: spelling, **for US English only**; correct with `--lang en-GB`
5. `HIPPA` → `HIPAA`: styleguide, acronym list
6. `1200` → `1,200`: styleguide, commas in numbers of 1,000 and up
7. `publicly-owned` → `publicly owned`: styleguide, no hyphen after an "-ly" adverb
8. `third party` (vendors) → `third-party`: styleguide, hyphenated when used as an adjective
9. `administration` (Biden) → `Administration`: styleguide, capitalized for a presidential administration
10. `May 12 2021` → `May 12, 2021`: punctuation
11. `in a more efficient way that is better and more effective` → `more efficiently and effectively`: clarity
12. `advisor's` → `advisors`: punctuation, a plural, not a possessive
13. `their` (are) → `there`: grammar
14. `cross border` → `cross-border`: styleguide, "cross-" words take a hyphen

### `sec-2`

15. `then` (their peers) → `than`: grammar
16. `non-compliance` → `noncompliance`: styleguide, most "non" words are one word
17. `$3,000,000` → `$3 million`: styleguide, spell out million, billion, etc.
18. `June, 2024` → `June 2024`: styleguide, no comma between month and year
19. `judgement` → `judgment`: styleguide, preferred spelling
20. `a important` → `an important`: grammar
21. `web sites` → `websites`: styleguide, one word, lowercase
22. `Workers compensation` → `Workers’ compensation`: styleguide, plural possessive
23. `1930's` → `1930s`: styleguide, no apostrophe in plural years
24. `time-frames` → `time frames`: styleguide, two words, no hyphen
25. `pre-existing` → `preexisting`: styleguide, one word, no hyphen
26. `6:00 AM` → `6:00 a.m.`: styleguide, lowercase "a.m." with periods
27. `buisness` → `business`: spelling

### `sec-3`

28. `acknowledgement` → `acknowledgment`: styleguide, preferred spelling
29. `wholly-owned` → `wholly owned`: styleguide, no hyphen after an "-ly" adverb
30. `common law` (principles) → `common-law`: styleguide, hyphenated when used as an adjective
31. `attorney client` → `attorney-client`: styleguide, hyphenated
32. `it's` (legal counsel) → `its`: punctuation, a possessive takes no apostrophe
33. `effect` → `affect`: grammar
34. `firms` (compliance status) → `firm’s`: punctuation, possessive
35. `set-off` → `setoff`: styleguide, noun is one word
36. `Its` (important) → `It’s`: punctuation
37. `U.C.C` → `U.C.C.`: styleguide, include all periods
38. `there` (legal advisors) → `their`: grammar
39. `3:30PM` → `3:30 p.m.`: styleguide, lowercase "p.m." after a space
40. `non profit` → `nonprofit`: styleguide, one word
41. `organizations` (request) → `organization’s`, or `organizations’`: punctuation, possessive
42. `post petition` → `post-petition`: styleguide, hyphenated
43. `super priority` → `superpriority`: styleguide, one word

### `sec-4`

44. `US $4.5 million` → `US$4.5 million`: styleguide, no space between currency and amount
45. `then` (companies who) → `than`: grammar
46. `sucess` → `success`: spelling

### Judgment calls

Decide whether the tool should flag these, then keep the choice consistent:

- `supply chain` (vulnerabilities) → `supply-chain`: compound modifier
- `firms who`, `companies which`, `companies who` → `that`: "that" for things and restrictive clauses
- `IP` (protections) → `intellectual property`: the guide prefers it spelled out outside texts about IP
- `fifteen percent` → `15 percent`: the guide spells out one to ninety-nine, but its exceptions
  ("measurements … etc.") are vague and percentages are usually figures
- `When reviewing third-party contracts, the acknowledgement …`: a dangling modifier (clarity)

### Traps: correct as written, must not be flagged

- `healthcare`, `cybersecurity`, `antifraud`, `recordkeeping`, `bylaws`: one word, as the guide prefers
- `Executive Order 14028`: Executive Orders never get a thousands comma, despite the 1,000-and-up rule
- `Sections 2-302 and 2A-108`: section numbers keep their hyphens and take no commas
- `In March 2023`, `$50 million`, `one-half` (the guide's own example), `toward`, `long-term`, `zero-trust`
- `third-party contracts`, `third-party audit`, `cross-border` (sec-2): hyphenated adjectives, already right
- `breakup` (a noun), `intellectual property` (spelled out), `Financial advisor` and `legal advisors`
  ("adviser" is only for investment advisers)

### Headings: outside `<p>`, so outside the brief as written

These break the style guide's title-case rule but are not `<p>` elements:

- `Key findings and recommendations` → `Key Findings and Recommendations`
- `implementation Guidelines For Compliance Teams` → `Implementation Guidelines for Compliance Teams`
- `Conclusion: the path Forward` → `Conclusion: The Path Forward`
