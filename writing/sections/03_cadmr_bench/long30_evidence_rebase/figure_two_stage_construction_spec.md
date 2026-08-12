# Figure 1 Specification: Long-30 Construction and Lock Path

## Purpose

Show the scientific separation between fixed semantic gold and long-dialogue realization. The figure belongs in the main Section 3 because the distinction is central to interpreting Long-30; prompt screenshots belong in the appendix or evaluation section instead.

## Main Flow

1. **Locked semantic contract**
   - canonical memories;
   - visible evidence and order;
   - factors, usage states, and policies;
   - probes and action envelope;
   - optional counterpart intervention.
2. **Long-history plan**
   - 60 ordered session positions;
   - session semantic contracts;
   - target evidence, updates, distractors, reactivation, and noise roles.
3. **Micro-scenario planning**
   - dialogue function;
   - information-release map;
   - local-fact lifetime;
   - two-, four-, or six-message necessity.
4. **Dialogue realization**
   - natural visible interaction;
   - no new decision-relevant facts;
   - counterpart-atomic realization.
5. **Validation and bounded repair**
   - semantic, evidence, chronology, probe, envelope, and pair invariance;
   - repetition and preregistered surface-classifier checks;
   - registry-bounded corrections only.
6. **Human confirmation and lock**
   - completed affected-history review;
   - byte-identical promotion;
   - locked Long-30 release.

## Visual Encoding

- Use two horizontal bands: **Fixed semantic layer** and **Constrained conversational layer**.
- Use a lock icon only at the final node.
- Use one backward validation arrow from validation to dialogue realization, labeled `bounded repair`.
- Use a brace across steps 2-4 labeled `60 sessions per history`.
- Add a small side annotation: `30 histories; 1,800 sessions`.
- Avoid showing model prompts, benchmark answers, or evaluation results.

## Caption

**Figure 1: Two-stage CADMR-Bench construction and lock path.** A locked semantic contract fixes memories, evidence, policies, probes, and response boundaries. Session contracts and micro-scenarios realize that contract as a 60-session dialogue, after which semantic, chronology, counterpart, and surface checks constrain bounded repair before human confirmation and release locking.
