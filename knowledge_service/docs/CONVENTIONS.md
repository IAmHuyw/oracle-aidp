# Documentation conventions

This is the canonical documentation contract for **VietABank Customer 360 & AI Sales Copilot**. The folder layout, file names, and YAML front-matter are stable so multiple developers and AI coding agents collaborate without creating fragmented or duplicate docs.

## When to write docs

Write docs when the work has **long-term value to a future reader**:
- A new user-facing capability or microservice module.
- A non-trivial bug fix whose root cause isn't obvious from the diff.
- An architectural or security decision that constrains future work.
- Implementation tradeoffs that future maintainers would otherwise have to re-derive.

Skip separate docs for trivial typo fixes, formatting, or routine dependency bumps.

## Folder shape

```text
docs/
├── README.md                            index of features, ADRs, fixes & deliverables
├── CONVENTIONS.md                       this contract (read first)
├── features/
│   └── NNNN-slug/
│       ├── README.md                    summary, current focus & stage table
│       ├── 01-discovery.md              problem framing, research (optional)
│       ├── 02-spec.md                   requirements & acceptance criteria
│       ├── 03-plan.md                   architecture & task breakdown (optional)
│       ├── 04-impl-log.md               append-only dated decisions & verification
│       ├── 05-review.md                 retrospective (optional)
│       └── _branches/                   ephemeral per-branch scratch (git-ignored)
├── fixes/
│   └── NNNN-slug.md                     non-trivial bug fix (Symptom/Root cause/Resolution/Prevention)
├── architecture/
│   └── adr/
│       └── NNNN-slug.md                 Architecture Decision Records
└── _archived/                           superseded plans/features — never deleted
```

### Invariants
- **Numeric IDs (`0001-`) are immutable.** Never renumber or reuse an ID.
- **Stage filenames (`01-discovery.md` … `05-review.md`) are stable.** Never create `02-spec-v2.md`; use git history and append to `04-impl-log.md`.
- **Never delete `_archived/` content** — past commits and links still reference it.
- **Dates use `Asia/Ho_Chi_Minh` (`YYYY-MM-DD`).**

## Front-matter schema

Every `.md` file under `features/`, `fixes/`, and `architecture/adr/` starts with YAML front-matter:

```yaml
---
id: 0001-slug                # immutable, matches folder/file name
stage: impl                  # discovery | spec | plan | impl | review (features only)
status: done                 # draft | in-progress | approved | done | archived
owner: huy
contributors: ["huy"]        # exact `git config user.name` values
method: mixed                # bmad | speckit | superpowers | gsd | mixed | none
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0001-feature-centric-documentation
---
```

For ADRs, `status` is `proposed | accepted | superseded | deprecated`, and fields include `date`, `deciders`, `supersedes`, `superseded-by`.  
For Fixes, include `type: fix` and `affects: [features/NNNN-slug]`.

## Multi-agent rules
- **Read before write:** Open the feature's `README.md` and target file before editing.
- **Append-only `04-impl-log.md`:** Record date, author (plus agent attribution), actual branch, scope, reasoning, affected files, and actual verification commands/results.
- **Exact Git identity for `contributors`:** Run `git config user.name` and copy verbatim; never put agent names in `contributors`.
- **Always bump `updated`** on edits and keep `status` honest.
