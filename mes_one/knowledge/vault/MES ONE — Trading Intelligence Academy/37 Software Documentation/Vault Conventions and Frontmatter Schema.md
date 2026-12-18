---
title: "Vault Conventions and Frontmatter Schema"
type: method
tags: [documentation, schema, conventions]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Reading List and Verification Status]]", "[[Current Weaknesses - Starting Stub]]", "[[Research Roadmap - Starting Stub]]"]
testable_hypothesis: "n/a"
---

# Vault Conventions and Frontmatter Schema

## Definition

The rules every note in this vault follows, so that the Python indexer can parse it and so that readers can judge how far to trust it.

## In simple English

Every note starts with a small block of labelled facts (title, type, how good the evidence is, where it came from). The body always uses the same headings in the same order.

## Mathematical definition

**Frontmatter keys (YAML), in this order:**

| Key | Values |
|---|---|
| `title` | string; equals the file name without `.md` |
| `type` | `concept`, `specification`, `paper`, `method` or `hypothesis` |
| `tags` | list of lower-case hyphenated tags |
| `evidence_grade` | `A`, `B`, `C`, `D` or `U` |
| `status` | always `educational`; only the software may record a rule as validated, and it does so outside these notes |
| `available_from` | ISO date from which the note's content may be used by the simulator without look-ahead (creation date) |
| `sources` | list of URLs actually seen in the authoring session, or `[]` |
| `related` | list of quoted wikilinks |
| `testable_hypothesis` | one sentence, or `n/a` |

**Evidence grades:**
- **A**: official specification or regulatory fact verified at the primary source.
- **B**: supported by peer-reviewed research that was checked.
- **C**: mixed or limited academic evidence.
- **D**: practitioner lore, or a method with no rigorous support found.
- **U**: unverified, or (for a few purely mathematical notes) no external source was consulted.

**Body headings (H2), in order:** Definition; In simple English; Mathematical definition; How to recognise it; What it may indicate; When it fails; Relevant timeframes and sessions; Entry, stop and target implications; Risk implications; Evidence and sources; Experimental results; Open questions. A heading is omitted only when it truly does not apply.

**Fixed text:** until the software has run experiments on real market data, every note's Experimental results section reads exactly `No project experiments yet.`

**Index files:** every folder has an `_index.md` (tagged `index`) describing the folder and linking its notes. Folders 30-33, 35, 36, 38, 43, 44 and 45 are populated by the software.

**Marker:** the word `UNVERIFIED` in a note flags a specific statement that could not be confirmed in the authoring session.

## How to recognise it

Any note that lacks the frontmatter block or the fixed Experimental results text is non-conforming.

## What it may indicate

Not applicable to this note.

## When it fails

- Grades describe the *sourcing* available when the note was written, not eternal truth. Specifications (fees, margins, limits, hours) change; re-verify periodically.
- **Important caveat on grade A and B notes in the initial vault:** the build environment could not fetch web pages directly (cmegroup.com, federalreserve.gov and others were blocked), so verification was through search-engine extracts of the cited pages, which quote but may truncate or garble them. Each affected note says so.

## Relevant timeframes and sessions

Not applicable to this note.

## Entry, stop and target implications

Not applicable to this note.

## Risk implications

Not applicable to this note.

## Evidence and sources

This note documents the project's own conventions.

## Experimental results

No project experiments yet.

## Open questions

- Should the indexer treat `available_from` as a hard filter when replaying history?
