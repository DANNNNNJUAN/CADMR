# Comparative Architecture Matrix

References are architectural lenses, not prose or section templates. Only STALE, LongMemEval, LoCoMo, and Mem2ActBench have approved Section 3 citation keys; the other sources inform this internal review only.

| Reference | Central capability | Scientific abstraction | Strong presentation choice | Useful CADMR principle | Incompatible principle | Affected location | Recommendation |
|---|---|---|---|---|---|---|---|
| STALE | Resolve memories implicitly invalidated by later evidence | Evolving latent state and implicit conflict | Formalization drives construction and three probes | Make each probe answer a distinct diagnostic question | Treat invalidation or its Type I/II taxonomy as the complete usability problem | 3.1, 3.3 | ADAPT_TO_CADMR |
| STALE | Implicit conflict taxonomy | Co-referential and propagated conflict | Compact conflict distinctions | General value of controlled distinctions | Import its notation, taxonomy, or subsection order | Whole section | REJECT_AS_INCOMPATIBLE |
| LongMemEval | Recall, update, temporal reasoning, and abstention | Capability-centered task taxonomy | Reader-facing diagnostic decomposition | Explain what each CADMR probe isolates | Recast CADMR as a recall-ability taxonomy | 3.1, 3.3 | ADAPT_TO_CADMR |
| LoCoMo | Memory and reasoning over coherent long conversations | Semantic event planning realized as dialogue | Separates event grounding, realization, and human editing | Make the Core-to-Long boundary explicit | Import persona or event-graph machinery | 3.2, Figure 1 | ADAPT_TO_CADMR |
| AMemGym | Interactive memory operation and utilization | Structured state evolution exposed through free-form interaction | Structured contracts align generation and diagnosis | Present session contracts as semantic controls | Describe CADMR as on-policy or interactive | 3.2 | BORROW_ARCHITECTURAL_PRINCIPLE |
| Mem2ActBench | Apply memory to downstream tool action | Memory evolution chain grounded to an executable target | Demonstrates memory value through action | Motivate Execution and observable envelopes beyond recall | Imply all CADMR actions are tool calls | 3.3, 3.4 | ADAPT_TO_CADMR |
| LoCoMo-Plus | Apply implicit constraints under cue-trigger disconnect | Constraint consistency beyond surface overlap | Evaluates observable constraint-respecting behavior | Tie required and forbidden behavior to exact scope | Collapse five policies into one consistency label | 3.3, 3.4 | BORROW_ARCHITECTURAL_PRINCIPLE |
| ImplicitMemBench | Behavioral adaptation without explicit recall | Experience-conditioned action | Returns repeatedly from recollection to enactment | Keep the model-facing target behavioral | Import cognitive-memory categories absent from CADMR | 3.1, 3.3, 3.4 | BORROW_ARCHITECTURAL_PRINCIPLE |
| Current CADMR draft | Compositional authorization of memory-grounded action | Per-memory factors, state, policy, and action envelope | Five-state table and verified composition table | Preserve the existing scientific identity | None | Tables 1 and 2 | NO_REVISION_NEEDED |

The revision adopts presentation functions only. It copies no sentence, equation, figure layout, subsection title, or comparator-specific taxonomy.
