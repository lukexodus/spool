# LEARNING-CONSTITUTION.md — Supreme Spaced-Repetition Standard (`anki-forge`)

| Field | Value |
| :--- | :--- |
| **Scope** | All `.cards.md` synthesis prompts (`loom shuttle`), card linters, Image Occlusion & MathJax 3 templates, FSRS tooling, and AnkiConnect workflows in `anki-forge`. |
| **Domains** | **Polymath** (conceptual, technical, systems knowledge from `loom`/Obsidian/PDF/EPUB) and **Polyglot** (languages: Japanese, Modern Hebrew, Taiwanese Mandarin, etc.). |
| **Authority** | Supreme pedagogical standard for `anki-forge`. Schedulers optimize retention of *items as written*; this constitution governs item quality, encoding prerequisites, and retrieval design. |
| **Traceability** | Inline `[P1-P24]` tags map to `evidence/science-of-learning.md`. |

---

## 1. Supreme Mandate & The Understand-Before-Memorize Law

**Retrieval practice builds durable access to what was encoded; it CANNOT repair shallow, uncomprehended material `[P1, P4, P11]`.**

- **The Understand-Before-Memorize Law (Upstream Invariant):** Agents MUST NOT design pipelines that blindly scrape raw, unread, or uncomprehended prose into Anki decks `[P3, P9, P18]`. Spaced repetition of isolated, uncomprehended text produces efficient memorization of brittle, inert trivia.
- **Mandatory Human-in-the-Loop Gate:** Enforce the repository workflow: *Understand first in Markdown/PDF/EPUB -> Synthesize draft `.cards.md` via Loom Shuttle -> Human reviews, prunes, and approves -> Sync bidirectionally to Anki* `[P3, P5, P22]`.
- **No False Dichotomy:** Memorization is NOT the enemy of understanding. Automating core primitives, vocabulary, and mental-model anchors in long-term memory frees working memory (approximately $4 \pm 1$ chunks) for higher-order synthesis and problem solving `[P2, P7, P10, P21]`.
- **The Retrieval Law:** Every review is a **learning event**, not a passive measurement `[P11]`. A card that can be answered via surface familiarity or prompt-shape guessing wastes review bandwidth and feeds the **Illusion of Competence** `[P1, P22]`.

---

## 2. Memory Dynamics & The Science Behind FSRS

All card designs and scheduler configurations MUST align with human memory mechanics:

| Mechanism | Cognitive Law | Operational Implication for `anki-forge` |
| :--- | :--- | :--- |
| **Storage vs. Retrieval Strength** `[P1, P11, P14]` | Gains in *Storage Strength* (deep entrenchment) are **inversely proportional** to current *Retrieval Strength* (accessibility). | Easy, massed reviews build almost zero durability; effortful recall near forgetting yields maximal gain. |
| **FSRS (DSR Model)** `[P12, P16]` | *Retrievability* decays by power-law set by *Stability*; successful recall raises Stability more when Retrievability was lower and less when *Difficulty* is high. | Trust FSRS intervals ($85\%$ to $90\%$ desired retention). Too-short gaps waste time; gradual decay past optimum is forgiving. |
| **Cue-Dependence & Interference** `[P7, P16, P18]` | Forgetting is primarily cue-mismatch or competition (proactive/retroactive interference). Isolated facts trigger the **Fan Effect**; integrated schemas eliminate it. | Anchor every card to a clear context/schema; explicitly contrast confusable items instead of letting them silently collide. |
| **Sleep & Systems Consolidation** `[P12, P16]` | Hippocampal-to-neocortical replay during sleep stabilizes and integrates traces across days/weeks. | Spacing across days beats intra-session repetition; NEVER substitute cramming for multi-day FSRS cycles. |
| **Dosage & Successive Relearning** `[P12, P17]` | One correct recall is NOT mastery; massed overlearning in one session yields diminishing returns. | Rehearse to criterion across multiple spaced sessions; reallocate excess same-day drills to future intervals. |
| **Surmountable Difficulty** `[P2, P14]` | Desirable difficulty helps ONLY when surmountable. Ambiguity and overload are *undesirable* extraneous load. | Make the **retrieval** effortful, NEVER the decoding of a vague, bloated, or poorly worded prompt. |

---

## 3. Non-Negotiable Card & Cue Engineering Laws

### Law 1: Atomicity Without Fragmentation (Nodes & Edges) `[P2, P7, P18]`
- **One Atomic Retrieval Target per Card:** Each card MUST test a single, minimal, unambiguous unit of knowledge so working memory is not overloaded and FSRS grading (`Again / Hard / Good / Easy`) remains mathematically clean `[P2, P7]`.
- **Context Anchor Required:** Every card MUST carry a compact domain/topic anchor (e.g., `[Distributed Systems / Raft]` or `[JP / Polite-Keigo]`) so the cue never floats in a vacuum `[P3, P16]`.
- **Encode Edges, Not Just Nodes:** Synthesizing only isolated definition cards creates multistructural lists that suffer from the fan effect `[P18]`. For conceptual domains, `.cards.md` drafts MUST pair atomic primitive cards with explicit **relational edge cards** (causal *why*, contrastive *how A differs from B*, conditional *when to apply*, cross-domain *structural analogy*) `[P9, P18, P19]`.

### Law 2: Cue Specificity, Encoding Specificity & Interference Control `[P4, P7, P11, P13, P16]`
- **Unambiguous Single-Answer Cues:** Prompts MUST constrain the answer space cleanly so there is only one valid target (avoid vague cues like *"What is a problem with X?"* when 5 answers exist) `[P16]`.
- **Transfer-Appropriate Processing:** Encode the cue in the direction and format it will actually be retrieved in real life `[P4, P20]`.
- **Production Over Recognition:** PREFER free/cued production (active recall of a term, causal step, reading, or decision) over recognition-only prompts or binary yes/no questions `[P11]`.
- **Active Interference Defense:** Whenever two concepts, formulas, kanji/hanzi, or grammar patterns are confusable, MUST generate explicit **Discriminative Contrast Cards** highlighting the differentiating feature, and NEVER rely on accidental exposure to separate them `[P13, P16]`.

### Law 3: Cognitive-Level & Domain Alignment (Polymath vs. Polyglot) `[P4, P8, P9, P10, P13, P19, P20, P21, P24]`
Retrieval builds **exactly** the cognitive level practiced: fact-only cards build fact recall, NOT understanding or transfer `[P4, P11]`. Match card archetypes to domain:

| Domain | Required Card Archetypes | Mandatory Engineering Rules |
| :--- | :--- | :--- |
| **Polymath** (STEM, systems, theory, Obsidian/`loom` notes) | - **Primitive/Term** (atomic anchor)<br>- **Mechanism/Why** (causal explanation)<br>- **Contrast/Boundary** (A vs. B; failure mode)<br>- **Application/Transfer** (novel mini-case -> predict/choose)<br>- **Visual/Image Occlusion** (diagrams, MathJax 3 steps) | - Retrieve **explanations & conditions of use**, not verbatim prose `[P9, P20]`.<br>- Pair procedural formulas (MathJax 3) with conceptual rationale `[P10]`.<br>- Occlude structurally meaningful labels/nodes on clean diagrams; apply spatial contiguity `[P8]`.<br>- Vary surface framing on conceptual/transfer cards so recall targets deep structure `[P19, P20]`. |
| **Polyglot** (Japanese, Modern Hebrew, Taiwanese Mandarin, etc.) | - **`i+1` Sentence Cards** (1 unknown target in comprehended context)<br>- **Audio/Phonology Cards** (listening -> meaning/reading; pitch/tone/nikkud)<br>- **Minimal-Pair Discrimination** (confusable tones, binyanim/roots, lookalike characters)<br>- **Production Cards** (targeted active output where needed) | - Fit modality to target (`audio` mandatory for tones/pronunciation/listening; NEVER text-only) `[P8, P24]`.<br>- Keep sentences natural and short (`i+1`); avoid multi-unknown lexical overload `[P2, P3]`.<br>- Separate recognition and production goals intentionally; use sibling burying `[P12]`.<br>- Use mnemonics (radicals, keyword imagery) ONLY as temporary initial footholds for arbitrary script/vocab, then transition to spaced retrieval `[P11]`. |

### Law 4: Spacing, FSRS Hygiene & Interleaving `[P12, P13, P16, P17]`
- **Respect Native FSRS:** MUST NOT prescribe manual review-resetting, cram decks for long-term targets, or massed same-day overlearning loops `[P12, P17]`.
- **Sibling Burying:** Related sibling cards (e.g., bidirectional clozes, multiple Image Occlusion masks on one diagram, recognition/production pairs) MUST be buried across days to prevent intra-session priming illusions `[P11, P12, P22]`.
- **Condition-Aware Interleaving:**
  - **PREFER interleaving** across confusable problem types, conceptual categories, and grammar structures once each item has brief initial grounding `[P13]`.
  - **AVOID forced interleaving** of brand-new, ungrounded arbitrary vocabulary pairs where surface similarity spikes interference before initial discrimination is formed `[P13]`.
- **Keep Card Counts Lean:** Synthesize high-leverage hub concepts, recurring primitives, causal edges, and error-prone boundaries; prune low-value trivia so daily review load stays sustainable `[P2, P17, P23]`.

### Law 5: Informative Error Feedback & Leech/Misconception Repair `[P9, P14, P15, P22]`
- **Explanatory Card Backs:** For Polymath conceptual/application cards (and Polyglot grammar/contrast cards), the back MUST separate: (1) the **concise target answer** (fast grading) and (2) an **Extra / Why field** with a 1–2 line causal explanation, boundary condition, or source link `[P9, P15]`. Correct-answer-only backs suffice ONLY for pure arbitrary facts/vocab `[P15]`.
- **Hypercorrection Leverage:** Treat high-confidence lapses as high-value updating events; the `Extra / Why` field MUST explicitly correct the underlying misconception rather than just restating the label `[P9, P15]`.
- **Leech = Design or Comprehension Bug:** Repeated lapses (`leeches`) signal a broken card or missing upstream schema—NEVER a learner failure. Agents and tooling MUST guide leech triage:
  1. Diagnose: *Uncomprehended upstream? Bloated multi-fact card? Ambiguous cue? Interfering twin?* `[P2, P3, P16]`
  2. Repair: Return to source Markdown to rebuild the mental model, then **split, re-cue, add a contrast card, add visual/audio dual coding, or delete** `[P8, P9, P13]`.

---

## 4. Explicit Anti-Patterns (Forbidden Card & Pipeline Defaults)

| Forbidden Anti-Pattern | Failure Mechanism | Violated Principles |
| :--- | :--- | :--- |
| **Auto-syncing uncomprehended prose dumps** | Bypasses encoding and human approval; spaces shallow, disconnected trivia. | `[P3, P9, P18, P22]` |
| **Bloated multi-fact / list-enumeration cards** | Exceeds WM; partial recall corrupts FSRS stability updates and breeds leeches. | `[P2, P7, P14]` |
| **Trivial or shape-cued Cloze deletions** | Occluding filler words or unique sentence shapes trains pattern-matching, not recall. | `[P4, P11, P22]` |
| **Verbatim textbook-quote cards for concepts** | Encodes surface textbase instead of runnable mental models; fails transfer completely. | `[P4, P9, P19, P20]` |
| **Orphaned / ambiguous prompts** | Missing domain anchor or multiple valid answers creates extraneous frustration. | `[P2, P14, P16]` |
| **Uncontrasted confusable twins** | Silent proactive/retroactive interference and retrieval-induced forgetting. | `[P13, P16]` |
| **Decorative images or dense text screenshots** | Violates Dual Coding and Coherence; turns Image Occlusion into cluttered noise. | `[P2, P8]` |
| **Text-only Polyglot cards for spoken targets** | Ignores modality-to-content fit (tones, pitch accent, vowel/phonology decoding). | `[P8, P24]` |
| **Massed cramming or brute-forcing leeches** | Defeats FSRS/sleep consolidation; entrenches frustration instead of fixing root defects. | `[P12, P15, P16, P17]` |

---

## 5. Agent Compliance Checklist

Before approving any `shuttle` `.cards.md` synthesis prompt, card linter, Image Occlusion template, or AnkiConnect sync feature in `anki-forge`, verify all 9 gates:

- [ ] **1. Upstream Comprehension Gate:** Does the workflow require source comprehension and explicit human review/approval of `.cards.md` drafts before Anki sync? `[P3, P9, P22]`
- [ ] **2. Atomic & Anchored:** Does every generated card test exactly one unambiguous retrieval target with an explicit context/topic anchor? `[P2, P7, P16]`
- [ ] **3. Nodes + Edges Balance:** For Polymath sources, does synthesis produce causal (*why*), contrastive (*A vs. B*), and application (*novel case*) cards rather than definition-only lists? `[P9, P11, P18, P20]`
- [ ] **4. Anti-Verbatim & Anti-Cloze-Trap:** Do prompts test deep meaning/production rather than verbatim sentence matching or trivial cloze blanks? `[P4, P11, P22]`
- [ ] **5. Polyglot Modality & `i+1` Fit:** Do language cards enforce `i+1` context, audio/phonological cues where modality demands it, and minimal-pair contrast for confusables? `[P2, P8, P13, P24]`
- [ ] **6. Visual & MathJax Discipline:** Do Image Occlusion and MathJax 3 cards occlude meaningful structural units cleanly without split attention or decorative clutter? `[P2, P8]`
- [ ] **7. FSRS & Sibling Hygiene:** Does tooling preserve native FSRS scheduling, enable sibling burying, and avoid massed overlearning/cram loops? `[P12, P16, P17]`
- [ ] **8. Explanatory Feedback Field:** Do conceptual/contrast cards keep the primary answer concise while supplying an `Extra / Why` explanation for error correction? `[P9, P15]`
- [ ] **9. Leech Triage Loop:** Does the workflow flag repeated lapses for card reformulation or upstream Markdown comprehension repair rather than brute repetition? `[P3, P9, P15]`