---
name: improve-codebase-architecture
description: Scan a codebase for deepening opportunities, present them as a visual HTML report, then grill through whichever one you pick.
disable-model-invocation: true
---

# Improve Codebase Architecture

Surface architectural friction and propose **deepening opportunities** — refactors that turn shallow modules into deep ones. The aim is testability and AI-navigability.

This command is _informed_ by the project's domain model and built on a shared design vocabulary:

- Load and read the [codebase-design skill](../codebase-design/SKILL.md) for the architecture vocabulary (**module**, **interface**, **depth**, **seam**, **adapter**, **leverage**, **locality**) and its principles (the deletion test, "the interface is the test surface", "one adapter = hypothetical seam, two = real"). Use these terms exactly in every suggestion — don't drift into "component," "service," "API," or "boundary."
- The domain language in `GLOSSARY.md` gives names to good seams; ADRs in `docs/adr/` record decisions this command should not re-litigate.

## Process

### 1. Explore

**Scope before you scan — YAGNI.** Deepening a module pays off by making future changes to it easier, so put extra weight on the parts of the codebase that have recently changed. Decide *where* to look before you look:

- If the user named a direction — a module, a subsystem, a pain point — take it, and skip the inference below.
- Otherwise, walk back a good stretch of the commit history (`git log --oneline`) to find the codebase's hot spots — the files and areas that keep coming up — and let those paths pull your attention first. If the changes are scattered with no clear hot spot, widen the net.

Read the project's domain glossary (`GLOSSARY.md`) and any ADRs in the area you're touching first.

Then spawn a sub-agent to walk the codebase. Don't follow rigid heuristics — explore organically and note where you experience friction:

- Where does understanding one concept require bouncing between many small modules?
- Where are modules **shallow** — interface nearly as complex as the implementation?
- Where have pure functions been extracted just for testability, but the real bugs hide in how they're called (no **locality**)?
- Where do tightly-coupled modules leak across their seams?
- Which parts of the codebase are untested, or hard to test through their current interface?

Apply the **deletion test** to anything you suspect is shallow: would deleting it concentrate complexity, or just move it? A "yes, concentrates" is the signal you want.

### 2. Present candidates as an HTML report

Load and follow the [visual-explainer skill](../visual-explainer/SKILL.md) to render a review/comparison HTML report (use `<ve-ask>` so the user can select a candidate to explore). Routine architecture reports use `visual-explainer` without loading `frontend-design`.

Follow the global language policy for all rendered prose, including labels and diagram text. Keep HTML, CSS, JavaScript, identifiers, and code comments in English.

Lead the report with a localized **Top recommendation** section: which candidate to tackle first and why, linked to its evidence below.

For each candidate, present:

- **Files** — which files/modules are involved, linked to code and diffs where useful (embed full source only when needed for the decision or a requested offline archive)
- **Problem** — why the current architecture is causing friction, tied to observed code
- **Solution** — concise description of what would change
- **Benefits** — concrete gains in locality, leverage, or depth, and how tests improve (distinguish expected benefits from measured results)
- **Before / After diagram** — side-by-side figure illustrating the shallowness and the deepening (dependency/call graph, cross-section, mass diagram, or call-graph collapse as appropriate)
- **Recommendation strength** — a localized status chip expressing `Strong`, `Worth exploring`, or `Speculative`

**Use GLOSSARY.md vocabulary for the domain, and the `/codebase-design` vocabulary for the architecture.** If `GLOSSARY.md` defines "Order," talk about "the Order intake module" — not "the FooBarHandler," and not "the Order service." In a non-English report, retain canonical architecture terms inline or explain each once.

**ADR conflicts**: if a candidate contradicts an existing ADR, only surface it when the friction is real enough to warrant revisiting the ADR. Mark the ADR identifier and reason clearly in a localized warning callout. Don't list every theoretical refactor an ADR forbids.

Run `visual-explainer`'s render check, fix reported issues, and hand the user a brief summary with a clickable path to the report. Ask which candidate the user wants to explore (or use their `<ve-ask>` response), unless they have already selected one. Interface design follows that choice.

### 3. Grilling loop

Once the user picks a candidate, load and read the [grilling skill](../grilling/SKILL.md) to walk the decision tree with them — constraints, dependencies, the shape of the deepened module, what sits behind the seam, what tests survive.

Side effects happen inline as decisions crystallize — load and read the [domain-modeling skill](../domain-modeling/SKILL.md) to keep the domain model current as you go:

- **Naming a deepened module after a concept not in `GLOSSARY.md`?** Add the term to `GLOSSARY.md`. Create the file lazily if it doesn't exist.
- **Sharpening a fuzzy term during the conversation?** Update `GLOSSARY.md` right there.
- **User rejects the candidate with a load-bearing reason?** Offer an ADR, framed as: _"Want me to record this as an ADR so future architecture reviews don't re-suggest it?"_ Only offer when the reason would actually be needed by a future explorer to avoid re-suggesting the same thing — skip ephemeral reasons ("not worth it right now") and self-evident ones.
- **Want to explore alternative interfaces for the deepened module?** Load and read the [codebase-design skill](../codebase-design/SKILL.md) and use its design-it-twice parallel sub-agent pattern.
