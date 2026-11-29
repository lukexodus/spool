# The Science of Learning

**How humans learn, understand, retain, synthesize, and apply knowledge — and what separates deep learning from shallow learning**

| | |
|---|---|
| **Document type** | Foundational evidence base ("science layer") |
| **Version / date** | 1.0 · 29 November 2026 |
| **Intended use** | Reference for an AI agent that designs learning materials; the upstream "why" document for later design specifications (including spaced-repetition flashcard generation). |
| **Scope** | Findings from cognitive psychology, neuroscience, and educational psychology on acquiring, understanding, retaining, integrating, and using knowledge. |
| **Out of scope** | System architecture, prompts, tool integrations, scheduler/Anki implementation, subject-matter content. |

## How to use this document

- **Fast path (operational digest):** §1 (the model on one page), §2 (principle index), §11 (shallow-vs-deep diagnostics), §15 (integrated model and alignment matrix).
- **Deep path (evidence base):** §3–§10 give each principle's mechanism, evidence, and limits. Each ends with a short *design implications* block that bridges to the later design specification. Those blocks are deliberately brief and can be stripped without affecting the science.
- **Principle IDs (P1–P24)** are stable identifiers. Downstream documents should reference them instead of restating the science.
- **Citations** are Author (Year) pointers so claims can be traced (§17). Effect sizes are approximate, vary by study, and mostly come from short-term lab or classroom studies. Key quantitative claims were spot-checked against abstracts or full texts (see the verification note in §17); others are quoted from the literature as known. Verify before formal citation.
- **Uncertainty is stated.** Where evidence is mixed or incomplete the text says so; §14 collects the main open questions.
- **Size management.** The reference list (§17) exists for traceability and can be omitted when this document is loaded into an agent's context; the glossary (§16) can be kept as a compact vocabulary.

### Evidence ratings used throughout

| Rating | Meaning |
|---|---|
| **Strong** | Replicated across many studies, labs, materials and populations; supported by meta-analyses and classroom/field evidence; boundary conditions reasonably understood. |
| **Good** | Robust in controlled studies with some field support, but narrower materials or populations, or notable heterogeneity. |
| **Moderate** | Positive but limited, mixed, or mostly short-term lab evidence; promising rather than settled. |
| **Mixed** | Findings conflict or depend heavily on conditions. |
| **Weak** | Thin evidence, low-quality studies, or failed replications. |
| **Refuted** | Evidence against the claim. |

*Reading effect sizes.* Hedges' g or Cohen's d of 0.2 is conventionally "small," 0.5 "medium," 0.8 "large," but lab effects are usually larger than effects at scale: across 747 randomized education trials with standardized achievement outcomes, the median effect was about 0.10 SD (Kraft 2020). The meta-analyses cited below also show large heterogeneity (I² roughly 50–90%), meaning true effects vary with materials, learners, and implementation.

## Contents

1. The model on one page
2. Principle index (P1–P24)
3. What learning is: outcomes, knowledge types, depth
4. The machinery: attention, working memory, long-term memory, brain mechanisms
5. Encoding: how information becomes meaningful
6. Understanding: building explanatory models
7. Retention: forgetting, retrieval, spacing, interleaving, feedback, sleep
8. Synthesis: integration, association, and convergence of knowledge
9. Transfer, application, and skill
10. The learner: metacognition, motivation, emotion, individual differences
11. Shallow vs deep learning: diagnostics, illusions, and why verbose content fails
12. Technique ledger and myths
13. Measuring learning: what counts as evidence
14. Boundary conditions and open questions
15. Integrated model: cycle, time scales, alignment matrix
16. Glossary
17. References

---

## 1. The model on one page

### 1.1 Core thesis

Durable, flexible knowledge is built when a learner (a) attends to information that connects to what they already know, (b) processes it meaningfully within working-memory limits, (c) constructs an explanatory model rather than a copy of the surface text, (d) retrieves it repeatedly and effortfully over increasing time spans, with sleep in between, and (e) connects it to other knowledge, abstracts across varied cases, and uses it in new situations.

**Shallow learning is what remains when one or more of these steps is skipped.** Typically it substitutes exposure and familiarity for construction, retrieval, and connection. The result is a predictable ladder of failures: *familiarity without recall, recall without understanding, understanding without transfer.*

### 1.2 The pipeline

```
PRIOR KNOWLEDGE (schemas, vocabulary, misconceptions) ... shapes every stage below

 1. ATTEND ................ select what enters processing (gate; limited capacity)
        |
 2. WORKING MEMORY ........ hold and manipulate ~4 novel chunks for seconds (bottleneck)
        |
 3. ENCODE MEANINGFULLY ... relate to prior knowledge; generate, explain, organize
        |
 4. UNDERSTAND ............ build causal/relational mental models; repair misconceptions
        |
 5. CONSOLIDATE ........... sleep + time + reactivation stabilize and integrate the trace
        |
 6. RETRIEVE (loop) ....... effortful, spaced, varied recall strengthens, updates, exposes gaps
        |                   (each retrieval re-encodes the memory and feeds back into 3 and 5)
 7. INTEGRATE ............. link to other knowledge; abstract across examples; build schemas
        |
 8. TRANSFER / APPLY ...... use in new contexts; practice with feedback; automate routines

REGULATION (throughout): metacognitive monitoring · motivation · curiosity · emotion
```

### 1.3 The central paradox

Conditions that make learning feel fluent (rereading, massed practice, watching a clear explanation, being handed answers) maximize in-the-moment performance and confidence but tend to produce weaker long-term retention and transfer. Conditions that feel harder (retrieval, spacing, interleaving, generating answers before seeing them, explaining) tend to produce stronger durable learning, **provided the difficulty is within the learner's reach** (Bjork's "desirable difficulties"). Learners and instructors systematically misjudge which is which (Kornell & Bjork 2008; Deslauriers et al. 2019). Any design that relies on how learning *feels* will drift toward shallow learning.

### 1.4 Twelve claims that carry most of the weight

1. What learners already know is the strongest determinant of what and how fast they can learn (P3).
2. Working memory is a narrow bottleneck for new information; instruction must manage load (P2).
3. How deeply and meaningfully information is processed at encoding largely determines whether it can be used later (P4, P5).
4. Understanding is a constructed model; it requires explanation, comparison, and repair of misconceptions, not mere exposure (P9).
5. Retrieval is a learning event, not just a measurement (P11).
6. Spacing beats massing for long-term retention across almost all materials studied (P12).
7. Variation and interleaving help learners discriminate between confusable concepts and generalize (P13, P19).
8. Informative feedback, especially after errors, converts mistakes into learning (P15).
9. Sleep and time consolidate and integrate memories; forgetting is normal and cue-dependent (P16).
10. Synthesis and transfer do not happen automatically; they must be practiced explicitly (P18–P20).
11. Learners' feelings of learning are unreliable; design must not depend on them (P22).
12. Motivation, curiosity, and emotion gate attention and persistence, but matching instruction to "learning styles" is unsupported (P23, P24).

### 1.5 Three caveats up front

- **Evidence is strongest for retention of well-defined knowledge** (facts, vocabulary, concepts) and thinner for deep, complex, or long-horizon outcomes (§14).
- **No technique is universally best.** Value depends on knowledge type, learner expertise, and goal. The same support that helps a novice can hinder an expert (P24).
- **The principles are complementary,** acting at different stages and time scales (§15). Maximizing one in isolation (for example, spacing shallow items) produces efficient retention of shallow knowledge.

---

## 2. Principle index

| ID | Principle | Pillar | Evidence | Section |
|---|---|---|---|---|
| P1 | Learning is durable change in long-term memory; performance during study is an unreliable proxy for it. | Foundations | Strong | 3.1 |
| P2 | Working memory is a narrow bottleneck for novel information; cognitive load must be managed. | Encode | Strong | 4.2 |
| P3 | Prior knowledge is the dominant determinant of learning rate and comprehension. | Encode | Strong | 5.2 |
| P4 | Meaningful (deep) processing and elaboration beat shallow processing, matched to intended use. | Encode | Strong | 5.1 |
| P5 | Learning requires constructive, generative cognitive activity, not passive reception. | Encode / Understand | Strong | 5.4 |
| P6 | Novices need explicit guidance (worked examples, scaffolds); fade support as expertise grows. | Encode | Strong | 5.5 |
| P7 | Knowledge is stored in organized structures; organization and chunking aid learning and retrieval. | Encode | Strong | 5.3 |
| P8 | Words plus relevant visuals, designed to avoid extraneous load, aid learning. | Encode | Good | 5.6 |
| P9 | Understanding is an accurate, explanatory mental model; it requires explanation and repair of misconceptions. | Understand | Good | 6 |
| P10 | Conceptual and procedural knowledge develop iteratively and reinforce each other. | Understand | Good | 6.2 |
| P11 | Retrieval practice strengthens memory more than restudy and supports transfer. | Retain | Strong | 7.2 |
| P12 | Spaced practice beats massed practice. | Retain | Strong | 7.3 |
| P13 | Interleaving and varying practice improve discrimination and generalization (conditions apply). | Retain / Synthesize | Good | 7.4 |
| P14 | Desirable difficulties help only when surmountable. | Retain | Good | 7.5 |
| P15 | Informative feedback, especially after errors, accelerates learning; type and timing matter. | Retain | Strong (that it matters); variable effects | 7.6 |
| P16 | Sleep and time consolidate memory; forgetting is normal, cue-dependent, and partly adaptive. | Retain | Strong | 7.1, 7.8 |
| P17 | Repeat retrieval to criterion across sessions; massed overlearning has diminishing returns. | Retain | Good | 7.7 |
| P18 | Linking new knowledge to existing schemas speeds learning and strengthens retention. | Synthesize | Good | 8 |
| P19 | Abstraction emerges from comparing varied examples and analogies. | Synthesize | Good | 8.5–8.6 |
| P20 | Transfer is not automatic; it must be designed for and practiced. | Synthesize / Apply | Strong (that it is hard); Good (remedies) | 9.1 |
| P21 | Skill requires practice with feedback on whole, authentic tasks; automaticity frees capacity. | Apply | Strong | 9.2–9.4 |
| P22 | Learners' monitoring is error-prone; fluency creates illusions of competence. | Regulate | Strong | 10.1 |
| P23 | Motivation, interest, curiosity, and emotion modulate attention and persistence. | Regulate | Good (specific interventions vary) | 10.2–10.3 |
| P24 | Instruction should fit learner expertise; matching to "learning styles" is unsupported. | Regulate | Strong | 10.4 |

---

## 3. What learning is: outcomes, knowledge types, depth

### 3.1 Learning is not performance (P1)

Learning is best defined as a relatively durable change in knowledge, skill, or understanding, stored in long-term memory, that supports future performance (Kirschner, Sweller & Clark 2006; Soderstrom & Bjork 2015). *Performance* is what can be observed now. The two can dissociate:

- Conditions that boost performance during acquisition (massed practice, repeated reading, immediate answers, blocked practice) often yield little durable learning.
- Conditions that depress performance during acquisition (spaced, interleaved, retrieval-based practice) often improve retention and transfer (Schmidt & Bjork 1992; Soderstrom & Bjork 2015).

Canonical demonstration: after five minutes, students who reread a passage outperformed those who practiced recalling it; after one week, the retrieval group remembered much more (Roediger & Karpicke 2006). A short-delay test would have led to the opposite, wrong conclusion.

**Evidence: Strong.** Consequence: valid evidence of learning requires a delay, a changed format or context, and no aids (§13).

### 3.2 Kinds of knowledge

| Type | What it is | Example | Typical failure |
|---|---|---|---|
| Declarative: semantic | Facts, terms, concepts, propositions | "The hippocampus supports new episodic memories" | Isolated, easily forgotten, unusable |
| Declarative: episodic | Specific events and their context | Remembering a particular lab session | Context-bound; hard to generalize |
| Conceptual / relational | Principles, causal models, relations among concepts | Why spacing helps; how supply and demand interact | Recited but not understood |
| Procedural | Skills and procedures, including cognitive skills | Solving quadratic equations; debugging | Brittle: works only on familiar problem types |
| Conditional / strategic (incl. metacognitive) | When, why, and under what conditions to use knowledge; choosing strategies | Knowing which method fits which problem | Inert knowledge: possessed but not retrieved when needed |

**Three families of learning process** (Knowledge–Learning–Instruction framework; Koedinger, Corbett & Perfetti 2012). Different goals engage different processes with different optimal conditions:

| Process family | Targets | What tends to work |
|---|---|---|
| Memory and fluency | Arbitrary associations; making recall fast and reliable | Retrieval practice, spacing, feedback; mnemonic scaffolds for first encoding |
| Induction and refinement | Patterns, categories, procedures; generalizing from examples | Varied examples, comparison, worked examples then practice with feedback, interleaving |
| Understanding and sense-making | Principles, causal explanations, relationships | Explanation, self-explanation, elaboration, analogy, prediction, targeted instruction on principles |

A single learning goal usually engages all three (for example, learning a physics law needs its terms memorized, its application patterns induced, and its rationale understood). Techniques that are excellent for one family can be irrelevant to another.

### 3.3 The four outcomes

The document uses four outcome pillars. They interact rather than form a strict sequence: understanding improves retention (meaningful encoding); retrieval improves understanding (Karpicke & Blunt 2011); and synthesis improves retention (more retrieval routes, §8.2).

| Outcome | What it means | Evidence it happened | Shallow-learning signature |
|---|---|---|---|
| **Acquisition (encoding)** | Information is attended to and represented meaningfully | Can restate in own words; can answer right away | Never encoded (inattention) or encoded as a surface string |
| **Understanding** | Learner holds an explanatory model: can explain why/how, predict, infer, detect errors | Quality of self-explanations; answers to novel questions | Recites but cannot explain; illusion of explanatory depth (§6.4) |
| **Retention** | Available after a delay; retrievable from cues | Delayed free recall or application | Rapid forgetting; recognition without recall ("feels familiar") |
| **Synthesis and transfer** | Connected to other knowledge, abstracted, usable in new contexts | Cross-topic questions; novel problems; analogical use | Inert, compartmentalized knowledge; works only in the original context |

### 3.4 The depth continuum: shallow to deep

**Surface vs deep approaches.** In Marton & Säljö's (1976) studies, students who read an article intending to *reproduce* it focused on the text itself and remembered disconnected details; students who tried to *grasp what the author meant* understood the argument. Subsequent work (Entwistle & Ramsden 1983; Biggs 1996; Ramsden 2003) showed that approach is not a fixed trait: it responds to assessment demands, workload, and perceived expectations. Assessments that reward recall push learners toward surface approaches ("constructive alignment" argues that goals, activities, and assessments must target the same depth).

**SOLO taxonomy** (Biggs & Collis 1982) describes the structure of understanding:

| Level | Description | Typical behavior | Depth |
|---|---|---|---|
| Prestructural | Misses the point | Irrelevant or wrong answers | None |
| Unistructural | One relevant element | Names or identifies one fact | Surface |
| Multistructural | Several relevant elements, not connected | Lists, enumerates, describes | Surface (quantitative) |
| Relational | Elements integrated into a coherent structure; relations explained | Compares, explains causes, analyzes, applies | Deep |
| Extended abstract | Generalizes beyond the given case or domain | Hypothesizes, generalizes, creates | Deep / transfer |

Shallow learning typically plateaus at **multistructural**: many facts, few relations. What this document calls *synthesis* or *convergence of knowledge* corresponds to the **relational** and **extended-abstract** levels.

**Bloom's revised taxonomy** (Anderson & Krathwohl 2001) classifies cognitive processes (remember, understand, apply, analyze, evaluate, create) across knowledge types (factual, conceptual, procedural, metacognitive). It is a classification scheme, not a learning sequence: higher-order practice does not require first exhausting lower levels (Agarwal 2019, §7.2), though some domain knowledge is indispensable for higher-order thinking (Willingham 2009).

**Phase-matching.** Hattie & Donoghue (2016) argue that learning moves through *surface* (acquiring), *deep* (consolidating and connecting), and *transfer* phases, and that strategies should be matched to the phase. Donoghue & Hattie (2021) found most underlying studies measured surface or factual outcomes, so generalizing findings to deeper outcomes needs caution.

**Memorization vs understanding is a false dichotomy.** Facts held in long-term memory free working memory and supply the raw material for understanding; understanding supplies the organization that makes facts memorable and retrievable (Rittle-Johnson, Siegler & Alibali 2001; Willingham 2009). The failure is not memorization as such but *isolated* memorization: knowledge that is never organized, explained, connected, or used.

> **Design implications**
> - State each learning goal by *outcome level* (recall, explain, discriminate, apply, transfer, integrate), not just by topic. Materials and checks should target the same level.
> - Treat "shallow" and "deep" as properties of what the learner does and the structure of what they end up with, not of how long or detailed the content is.
> - Choose techniques by knowledge type and process family (§15.3), not by one favorite method.
---

## 4. The machinery: attention, working memory, long-term memory, brain mechanisms

### 4.1 Attention is the gate

- Learning requires attention at encoding. Dividing attention while encoding sharply reduces later memory, while dividing it at retrieval costs much less (Craik et al. 1996).
- Task switching and multitasking carry measurable costs (Rubinstein, Meyer & Evans 2001). In classrooms, laptop multitasking harmed learning for the user and for nearby peers (Sana, Weston & Cepeda 2013).
- Mind wandering during reading and lectures reduces comprehension (Smallwood & Schooler 2006). Interpolated retrieval questions during an online lecture reduced mind wandering and improved learning (Szpunar, Khan & Schacter 2013).
- Attention is steered by goals, prior knowledge, novelty or surprise, and interest (§5.7, §10.2).

### 4.2 Working memory and cognitive load (P2)

**Working memory (WM)** holds and manipulates information over seconds (Baddeley & Hitch 1974). For *novel, unrelated* items its capacity is roughly four chunks (Cowan 2001; the older "7 ± 2" figure of Miller 1956 applies to familiar, chunkable material). Without rehearsal, novel information fades within tens of seconds (Peterson & Peterson 1959).

**The limits apply to novel information, not to knowledge already in long-term memory.** Experts use organized long-term structures as "long-term working memory" (Ericsson & Kintsch 1995), so one expert chunk can stand for what a novice must hold as many separate items. This is why prior knowledge (P3) is the main route around the bottleneck.

**Cognitive load theory (CLT)** (Sweller 1988; Sweller, Ayres & Kalyuga 2011) derives instructional design from these limits:

| Load | Source | Design lever |
|---|---|---|
| **Intrinsic** | Complexity of the material *relative to the learner's knowledge*, driven by *element interactivity* (how many elements must be processed together because they depend on each other; Sweller 2010) | Sequence from isolated to interacting elements (Pollock, Chandler & Sweller 2002); segment; build prerequisites first |
| **Extraneous** | Poor presentation: split attention, redundancy, irrelevant detail, unclear wording | Remove, integrate, or simplify |
| **Germane** | Originally a third load; now usually treated as WM resources devoted to processing the intrinsic load and building schemas (Sweller, van Merriënboer & Paas 2019) | Direct freed capacity to schema-building activities (explaining, comparing) |

Well-replicated instructional effects include the worked-example, split-attention, redundancy, and expertise-reversal effects (§5.5, §5.6, §10.4).

*Boundary conditions.* Load is hard to measure directly, and some constructs (especially "germane" load) have been revised. The instructional predictions, however, have been repeatedly supported, mostly for novices learning complex material. Differences in WM capacity matter most when load is high; training WM does not reliably improve general cognition (Melby-Lervåg, Redick & Hulme 2016).

**Evolutionary framing (theoretical).** Geary (2007) and Sweller distinguish *biologically primary* knowledge (acquired spontaneously, e.g. spoken language) from *biologically secondary* knowledge (reading, algebra, most academic content), which does not develop spontaneously and requires explicit instruction and extended practice.

### 4.3 Long-term memory

- **Systems.** Declarative (semantic, episodic; Tulving 1972) and procedural memory depend on partly different brain systems and are learned differently.
- **Capacity is effectively unlimited; access is the constraint.** Forgetting is mostly failure to *retrieve*, not loss of storage (§7.1).
- **Cue-dependence.** Retrieval succeeds to the extent that cues present at retrieval match what was encoded (encoding specificity; Tulving & Thomson 1973). Knowledge that is richly connected to many cues is more accessible.
- **Memory is reconstructive.** Recall rebuilds from fragments and schemas (Bartlett 1932), and retrieval itself changes the memory (§4.4).
- **Storage strength vs retrieval strength** (Bjork & Bjork 1992). *Storage strength* (how well learned and interconnected) accumulates and does not decay; *retrieval strength* (current accessibility) is high right after study and decays quickly. Two asymmetries explain much of the retention literature: (1) the higher the storage strength, the more easily retrieval strength is regained; (2) the *lower* the current retrieval strength, the *larger* the gain in storage strength from a successful retrieval. Hence spaced and retrieval-based practice are more potent than massed re-exposure. This is a conceptual theory; the strengths are not directly measurable.

### 4.4 What the brain does (high level)

| Mechanism | Summary | Why it matters for learning |
|---|---|---|
| **Synaptic plasticity** | Co-active neurons strengthen their connections (Hebb 1949; long-term potentiation, Bliss & Lømo 1973), with weakening and homeostatic regulation. Early changes are fragile; stabilization takes hours (synaptic consolidation). | Learning needs repeated activation and time; one exposure leaves a fragile trace. |
| **Hippocampus** | Rapidly binds the elements of an experience into an episodic memory and acts as an index to distributed cortical representations (Teyler & DiScenna 1986); necessary for forming new declarative memories (Scoville & Milner 1957). | Fast learning of specifics, but those memories are initially hippocampus-dependent and vulnerable. |
| **Neocortex** | Slowly learns structured, generalized knowledge. In *complementary learning systems* theory, fast hippocampal learning plus slow, interleaved cortical learning avoids catastrophic interference, and replay (especially in sleep) gradually trains the cortex (McClelland, McNaughton & O'Reilly 1995; Kumaran, Hassabis & McClelland 2016). | Durable, integrated knowledge builds over days to years through repeated reactivation. |
| **Schema effects** | New information consistent with an existing schema is consolidated much faster (rats: Tse et al. 2007); medial prefrontal cortex supports schema-congruent encoding, while hippocampus supports novel or incongruent information (van Kesteren et al. 2012). | Anchoring new material to existing structure speeds and stabilizes learning (P3, P18). |
| **Prediction error and novelty** | Dopamine signals reward prediction errors (Schultz, Dayan & Montague 1997); surprise and novelty enhance encoding. Curiosity engages reward circuitry and improves memory for the information and for incidentally encountered material (Kang et al. 2009; Gruber, Gelman & Ranganath 2014). | Eliciting predictions and creating knowledge gaps can enhance learning (§5.7). |
| **Reconsolidation** | A reactivated memory can become labile and re-stabilize, allowing updating (Nader, Schafe & LeDoux 2000). Human evidence is more limited and mixed. | Retrieval is also an opportunity to strengthen, correct, or distort a memory. |
| **Sleep** | Slow-wave sleep, spindles, and hippocampal replay support consolidation (Diekelmann & Born 2010). | See §7.8. |
| **Emotion and arousal** | Amygdala-mediated arousal enhances consolidation of emotionally salient material (McGaugh 2004); intense stress impairs attention and retrieval. | Moderate arousal and engagement help; anxiety and stress consume capacity (§10.3). |

### 4.5 Using neuroscience wisely

Direct prescriptions from neuroimaging to instruction are rarely warranted. Irrelevant neuroscience language makes poor explanations seem more convincing (Weisberg et al. 2008), and brain images increase perceived credibility (McCabe & Castel 2008). Neuroscience contributes **mechanisms and constraints** (plasticity, consolidation, schema effects, sleep), while instructional recommendations rest mainly on behavioral and classroom experiments. Learning materials should not use neuroscience as decoration, and should avoid neuromyths (§12).

> **Design implications**
> - Size each unit of new material to working memory *relative to the learner's knowledge*; the same unit may overload a novice and bore an expert.
> - Protect attention at encoding: one idea at a time, no competing demands, learner-paced segments.
> - Build in repeated, spaced reactivation rather than single exposures; rely on cue-rich, connected encodings.
> - Do not decorate with brain facts; use mechanism only where it changes a design decision.
---

## 5. Encoding: how information becomes meaningful

### 5.1 Meaningful processing and elaboration (P4)

- **Levels of processing.** Information processed for meaning is remembered better than information processed for surface form (Craik & Lockhart 1972; Craik & Tulving 1975).
- **Transfer-appropriate processing.** "Deep" is relative to use: encoding that matches how knowledge will later be retrieved and used works best (Morris, Bransford & Franks 1977). Encoding for meaning best supports meaning-based tasks such as understanding and application; encode *the way you intend to retrieve and use*.
- **Elaboration.** Relating new information to existing knowledge by generating reasons, examples, and implications improves memory and understanding. *Precise* elaborations beat vague ones (Stein & Bransford 1979). Self-referencing helps (Rogers, Kuiper & Kirker 1977). *Elaborative interrogation* ("why would this be true?") has moderate utility and works best when learners have relevant prior knowledge (Woloshyn, Pressley & Schneider 1992; Dunlosky et al. 2013).
- **Generation effect.** Information the learner produces is remembered better than information read (Slamecka & Graf 1978; meta-analytic d ≈ 0.4, Bertsch et al. 2007). Generation helps most when the attempt is feasible or followed by feedback.
- **Distinctiveness plus relations.** Durable memory benefits from both item-specific information (what makes this item distinct) and relational information (how items relate) (Hunt & McDaniel 1993). For concepts: provide contrast *and* connection.

**Evidence: Strong.**

### 5.2 Prior knowledge is the scaffold (P3)

- **Comprehension and memory depend heavily on what the learner already knows.** Students with high baseball knowledge, including poor readers, understood and recalled a baseball passage better than good readers with low baseball knowledge (Recht & Leslie 1988). Child chess experts outperformed adults at remembering chess positions but not digit strings (Chi 1978). The same passage is incomprehensible or clear depending on whether an organizing context is supplied beforehand (Bransford & Johnson 1972). Perspective shapes what is encoded (Anderson & Pichert 1978). Domain knowledge can compensate for lower working-memory capacity in comprehension (Hambrick & Engle 2002).
- **Mechanisms.** Prior knowledge supplies (a) schemas that chunk information (reducing load), (b) cues for later retrieval, (c) inference to fill gaps, and (d) faster consolidation (§4.4).
- **Coherence interacts with knowledge.** Low-knowledge readers learn more from explicit, coherent text; high-knowledge readers can learn more from less explicit text that forces inference (McNamara et al. 1996).
- **Knowledge is cumulative.** Those who know more learn more per unit of exposure, so early gaps compound (the "Matthew effect"; Stanovich 1986).
- **Prior knowledge can mislead.** Schemas distort recall (Bartlett 1932), and misconceptions are prior knowledge too (§6.3).
- **Expert blind spot.** Experts underestimate how hard material is for novices and skip steps that feel obvious to them (Nathan & Petrosino 2003).

**Evidence: Strong.**

### 5.3 Organization and chunking (P7)

- **Chunking** is the main way experts bypass working-memory limits (Miller 1956; Chase & Simon 1973; Gobet et al. 2001). Chess masters' recall advantage vanishes for random positions, showing that it reflects stored knowledge, not general capacity.
- **Organized material is learned and recalled better.** Hierarchically organized word lists were recalled roughly two to three times better than randomly arranged ones (Bower et al. 1969).
- **Advance organizers** (Ausubel 1960) produce small but reliable benefits for learning and retention (Luiten, Ames & Ackerson 1980).
- **Structure should mirror the domain's conceptual structure** (hierarchy, causal chain, compare-contrast, problem-solution), and learners benefit when that structure is signaled (§5.6).

**Evidence: Strong.**

### 5.4 Constructive, generative processing (P5)

- **ICAP** (Chi & Wylie 2014) predicts that learning increases from *Passive* (receiving) to *Active* (manipulating) to *Constructive* (generating inferences, self-explanations, new representations) to *Interactive* (co-constructing with a partner who contributes). It is a well-supported framework rather than a law.
- **Behavioral activity is not cognitive activity** (Mayer 2004). Clicking, highlighting, or hands-on tasks that do not require selecting, organizing, and integrating ideas are not generative.
- **Active learning in classrooms** outperformed lecturing in a large meta-analysis of STEM courses (225 studies; exam scores about 0.47 SD higher; failure rates about 22% vs 34%; Freeman et al. 2014).
- **Generative strategies** (Fiorella & Mayer 2016): summarizing, mapping, drawing, imagining, self-testing, self-explaining, teaching, enacting. Their effect depends on guidance, prior knowledge, and whether the activity truly forces selection, organization, and integration.
- **Self-explanation** (explaining to oneself why a step or fact holds) improves understanding and problem solving (Chi et al. 1989, 1994; meta-analytic g ≈ 0.55, Bisra et al. 2018). It works best with specific prompts and some prior knowledge.
- **Learning by teaching.** Preparing to teach, and then explaining without notes (a form of retrieval), improves learning (Fiorella & Mayer 2013; Nestojko et al. 2014; Koh, Lee & Lim 2018).

**Evidence: Strong** for the general principle; **Good** for specific strategies.

### 5.5 Guidance, worked examples, and scaffolding (P6)

- **Worked-example effect.** Novices learn faster and transfer better from studying worked solutions than from solving equivalent problems, because problem solving by search overloads working memory without building schemas (Sweller & Cooper 1985; Renkl 2014). Benefits increase with self-explanation prompts and with *fading* (gradually removing solution steps; Renkl & Atkinson 2003).
- **Expertise reversal.** The same guidance that helps novices can hinder more knowledgeable learners by duplicating what they already know (Kalyuga et al. 2003). Support must fade adaptively.
- **Guidance vs discovery.** Minimally guided instruction is ineffective for novices (Kirschner, Sweller & Clark 2006). A meta-analysis found unassisted discovery generally worse than explicit instruction, while *enhanced* discovery (with scaffolds, feedback, worked examples) was better (Alfieri et al. 2011). Problem-based and inquiry approaches that are heavily scaffolded are not "minimal guidance" (Hmelo-Silver, Duncan & Chinn 2007).
- **Scaffolding** is support at the edge of competence that is progressively withdrawn (Vygotsky 1978; Wood, Bruner & Ross 1976).
- **Sequencing.** Teach isolated elements before interacting ones (Pollock, Chandler & Sweller 2002), and move from simple whole tasks to complex ones (§9.3).
- **Problem-first designs** can outperform instruction-first for conceptual understanding under specific conditions (§6.6).

**Evidence: Strong** (for novices).

### 5.6 Words, pictures, and presentation design (P8)

**Dual coding** (Paivio 1986): verbal and imagistic information are processed in partly separate systems; combining them yields more retrieval routes, and pictures are remembered well. **Cognitive theory of multimedia learning** (Mayer 2009, 2021) adds limited capacity per channel and the need for active processing.

| Principle | Gist | Evidence | Main caveat |
|---|---|---|---|
| Multimedia | Words plus *relevant* pictures beat words alone | Good | Decorative images add nothing (Carney & Levin 2002) |
| Coherence | Remove interesting but irrelevant material (seductive details, extraneous sound, decoration) | Good | Effects vary; seductive details have small negative effects on average (Rey 2012) |
| Signaling | Cue organization and key information (headings, emphasis, outlines) | Good | Benefits mainly lower-knowledge learners |
| Spatial contiguity | Place text next to the part of the graphic it explains | Good | Prevents split attention |
| Segmenting | Break complex material into learner-paced parts | Good | |
| Pre-training | Teach key terms/components before the main material | Good | Mainly for complex content and novices |
| Redundancy | Do not duplicate identical text and narration | Mixed | Depends on complexity and pacing |
| Modality | Narration with graphics instead of on-screen text with graphics | Good with conditions | System-paced, graphic-heavy, short; less for text-heavy or symbolic content |

*Caveat.* Most evidence is from short lab lessons with novices and immediate or short-delay tests. These are best read as **load-reducing "do no harm" rules**, not as guarantees of durable learning, which also requires retrieval, spacing, and generation. Images must be relevant and integrated, not ornamental.

### 5.7 Priming learning: prequestions, curiosity, organizers

- **Prequestions and pretests.** Attempting questions *before* studying, even unsuccessfully, followed by feedback or instruction, typically improves later learning of the targeted material compared with studying alone; benefits are mainly for the asked content, and feedback or subsequent instruction is required (Pan & Carpenter 2023). Proposed mechanisms: heightened attention, activation of related knowledge, and curiosity. **Evidence: Moderate to Good.**
- **Curiosity.** Curiosity arises from a perceived gap in knowledge (Loewenstein 1994), is most likely when learners know something but sense a gap, and improves memory (Kang et al. 2009; Gruber et al. 2014). Moderate uncertainty and complexity attract attention ("Goldilocks effect"; Kidd, Piantadosi & Aslin 2012, in infants).
- **Prediction before reveal** creates prediction errors that aid encoding and sets up *hypercorrection* of confident errors (§6.3, §7.6).

> **Design implications**
> - Relate every new idea to something the learner plausibly already knows; state prerequisites; diagnose and bridge missing ones.
> - Make the learner do constructive work (explain, predict, compare, generate) with each unit of exposition; keep exposition short relative to that work.
> - For novices: worked examples with explanation prompts, then faded examples, then problems. For more knowledgeable learners: fewer hints.
> - Organize content around the domain's structure and signal that structure. Remove decorative or redundant material.
> - Open units with a question or prediction the learner must commit to before the answer is shown.
---

## 6. Understanding: building explanatory models

### 6.1 What understanding is (P9)

**Operational definition.** Understanding is the ability to use knowledge *flexibly*: to explain why and how, justify, predict, infer, generate examples and non-examples, apply to new cases, relate to other concepts, detect errors, and translate between representations (Perkins & Blythe 1994).

**Cognitive basis.**
- **Mental models** (Johnson-Laird 1983; Gentner & Stevens 1983) are runnable internal representations of how something works, allowing prediction and explanation.
- **Situation models in comprehension** (Kintsch 1998): reading produces a *textbase* (the surface content) and a *situation model* (an integrated representation of what the text is about, combined with prior knowledge through inference). Memory for the text can be good while the situation model is poor, and vice versa. Learners with little prior knowledge struggle to build situation models; explicit connections help them (McNamara et al. 1996).
- **Understanding is graded and domain-specific** (§3.4): a learner can be relational in one area and multistructural in another.

**Evidence: Good.**

### 6.2 Conceptual and procedural knowledge develop together (P10)

- Gains in conceptual knowledge and in procedural skill predict and support each other iteratively (Rittle-Johnson, Siegler & Alibali 2001).
- Procedures learned without concepts are brittle, and learners generate "buggy" procedures (Brown & VanLehn 1980). Concepts without procedural fluency are slow and impractical.
- Comparing alternative solution methods improved both procedural flexibility and conceptual knowledge in algebra (Rittle-Johnson & Star 2007).

**Evidence: Good.**

### 6.3 Misconceptions and conceptual change

- Learners arrive with **intuitive theories** shaped by everyday experience (McCloskey 1983; Vosniadou & Brewer 1992). These are coherent enough to feel true and are resilient.
- **Misconceptions persist after instruction.** Even science-educated adults respond more slowly to statements that conflict with earlier intuitions, indicating suppression rather than replacement (Shtulman & Valcarcel 2012). They can resurface under time pressure or when retrieval cues are weak.
- **Conditions for change** (Posner et al. 1982): the learner must be dissatisfied with the existing conception and find the new one *intelligible, plausible, and fruitful*. Chi (2008) distinguishes belief revision, mental-model transformation, and categorical shift; the last is hardest (for example, re-categorizing "force" from a substance-like thing to an interaction).
- **What helps.**
  - Eliciting and committing to predictions before the correct answer (predict-observe-explain; White & Gunstone 1992).
  - **Refutation texts** that state the misconception, refute it, and give the correct explanation; these reliably outperform standard expository text (Tippett 2010).
  - **Bridging analogies** that link an intuitive anchor to the target idea (Clement 1993).
  - Contrasting cases and repeated retrieval of the correct conception, because misconceptions can resurface.
- **Hypercorrection.** Errors made with *high confidence* are more likely to be corrected after feedback than low-confidence errors (Butterfield & Metcalfe 2001). Surfacing confident wrong answers is productive if followed by clear correction.
- **Telling alone** often fails to dislodge intuitive theories; engagement with the conflict is required.

**Evidence: Good.**

### 6.4 Illusions of understanding

- **Illusion of explanatory depth.** People rate their understanding of everyday mechanisms (zippers, toilets) as high until asked to explain step by step, after which ratings drop; the illusion is stronger for causal and explanatory knowledge than for facts, procedures, or narratives (Rozenblit & Keil 2002).
- **Illusion of knowing from reading.** Fluent reading and clear explanations inflate perceived comprehension (Glenberg, Wilkinson & Epstein 1982). Metacomprehension accuracy is typically poor but improves when learners generate keywords or summaries after a delay (Thiede, Anderson & Therriault 2003).
- Consequence: **understanding must be tested by production** (explain, predict, solve novel problems), not by self-report or recognition (§13).

### 6.5 Mechanisms that build understanding

| Mechanism | What it does | Evidence |
|---|---|---|
| Self-explanation and why/how questions | Forces integration of new information with prior knowledge and exposes gaps | Good (§5.4) |
| Comparison and contrasting cases | Reveals deep structure and the features that matter (Schwartz & Bransford 1998; Alfieri et al. 2013, g ≈ 0.50) | Good |
| Analogy with explicit mapping | Transfers a known structure to a new domain (§8.5) | Good |
| Prediction before observation | Creates prediction error and commitment; sets up hypercorrection | Moderate–Good |
| Multiple representations, explicitly linked | Verbal, visual, symbolic, and concrete forms constrain each other (Ainsworth 2006) | Moderate |
| Concreteness fading | Grounds ideas in concrete cases, then fades toward abstraction (Fyfe et al. 2014; §8.6) | Moderate–Good |
| Retrieving explanations (not only facts) | Practicing recall of reasons and relations strengthens connected knowledge (Karpicke & Blunt 2011; §7.2) | Good |
| Teaching or explaining to others | Requires organizing and retrieving; reveals gaps (§5.4) | Moderate–Good |
| Peer discussion and co-construction | Interactive processing; peer discussion improved concept-question performance (Smith et al. 2009; Crouch & Mazur 2001) | Good (when partners contribute and challenge) |
| Productive struggle | Exposes gaps and prepares learners for instruction (§6.6) | Good (conditional) |

### 6.6 Guided instruction vs productive struggle: a reconciled view

Two evidence streams appear to conflict:

1. **Explicit guidance and worked examples** are superior for novices on well-defined problems with high element interactivity (Sweller; Kirschner et al. 2006; Alfieri et al. 2011).
2. **Problem-solving first, then instruction** (productive failure; Kapur 2008) shows a moderate advantage for *conceptual understanding and transfer*. A meta-analysis of 53 studies (166 comparisons) found g ≈ 0.36 favoring problem-first designs, larger (about 0.37–0.58) when implemented with high fidelity to productive-failure principles, but with opposite trends for younger learners (grades 2–5) and for domain-general skills (Sinha & Kapur 2021).

**Reconciliation.** What decides the outcome:
- *Prior knowledge:* learners need enough to generate partial, plausible solutions. With none, explain and model first.
- *Element interactivity:* when very high, explicit-first can be better (Ashman, Kalyuga & Sweller 2020).
- *Consolidation:* the struggle phase helps only when followed by instruction that compares learner-generated solutions with the canonical one and states the principle (Loibl, Roll & Rummel 2017).
- *Target outcome:* procedural fluency favors explicit-first; conceptual understanding and transfer favor try-first with consolidation.
- *Preparation for future learning* (Schwartz & Martin 2004; Bransford & Schwartz 1999): attempts to invent or compare make later explanations more meaningful.

**Rule of thumb:** *unguided* discovery fails; *structured* struggle followed by explicit consolidation can deepen understanding when learners have some foundation.

> **Design implications**
> - Define "understood" operationally (what the learner must be able to explain, predict, discriminate, apply) and include prompts that elicit exactly that.
> - Anticipate likely misconceptions per concept; elicit a prediction, then refute and explain; revisit through later retrieval.
> - Pair each procedure with its rationale; pair each concept with a use.
> - Treat polished explanations as input to be processed, not as evidence of understanding; require explanation or application in the learner's own words.
> - Use struggle-first only when learners have foundations and when a consolidation step compares attempts with the principle.
---

## 7. Retention: forgetting, retrieval, spacing, interleaving, feedback, sleep

### 7.1 Forgetting (P16)

- **The forgetting curve.** Retention falls steeply soon after learning and then more slowly (Ebbinghaus 1885; replicated by Murre & Dros 2015), approximately a power function of time (Wixted & Ebbesen 1991; Wixted & Carpenter 2007). The rate depends on meaningfulness, prior knowledge, depth of learning, and number and spacing of prior retrievals.
- **Why we forget.**
  - *Retrieval failure from cue mismatch.* Many "forgotten" memories remain available but inaccessible without the right cue (Tulving & Pearlstone 1966).
  - *Interference.* Similar memories compete (proactive and retroactive interference).
  - *Retrieval-induced forgetting.* Retrieving some items can suppress related, unpracticed competitors (Anderson, Bjork & Bjork 1994). In integrated, meaningful material retrieval more often *facilitates* related information (Chan 2009), so the risk is highest for sets of unconnected, competing items.
  - *Weak consolidation* or low storage strength (§4.3).
  - *Decay* may contribute, but its independent role is contested.
- **Forgetting is partly adaptive.** Memory prioritizes information likely to be needed, estimated from recency, frequency, and context of use (Anderson & Schooler 1991). Repeated retrieval and real use signal "needed."

**Evidence: Strong.**

### 7.2 Retrieval practice (P11)

**The finding.** Attempting to recall information from memory strengthens it more than re-exposure does, and benefits grow with delay.

- After five minutes, rereading outperformed recall practice; after a week, recall practice produced far better retention (Roediger & Karpicke 2006).
- Once an item has been recalled once, **continued retrieval** yields large long-term gains, whereas continued restudy adds little, and dropping items from retrieval after one success hurts later retention (Karpicke & Roediger 2008).
- **Meta-analyses.** Testing vs restudy: g ≈ 0.50 (Rowland 2014; larger with feedback and with recall rather than recognition). Classroom quizzing: g ≈ 0.50 across 222 studies and about 48,000 students (Yang et al. 2021). Practice testing and distributed practice were the two most effective of ten techniques reviewed (Donoghue & Hattie 2021; Dunlosky et al. 2013).
- **Transfer.** Repeated retrieval improved performance on new inferential questions more than repeated study (Butler 2010); a meta-analysis found positive transfer of test-enhanced learning, generally larger when practice and criterion tasks overlap and when feedback is given (Pan & Rickard 2018).
- **Retrieval vs elaborative study.** One week later, retrieval practice beat concept mapping on both verbatim and inference questions, even though students predicted the opposite (Karpicke & Blunt 2011).
- **Match the cognitive level of practice to the target.** Fact-based quizzes improved fact tests but did not improve higher-order test performance; higher-order and mixed quizzes improved higher-order performance (Agarwal 2019). Retrieval practice builds what is retrieved: recall of facts builds facts; recall of explanations, comparisons, and applications builds those.

**Mechanisms (not mutually exclusive).** Retrieval effort (Pyc & Rawson 2009); elaborative retrieval, which activates related knowledge and creates additional cues (Carpenter 2009); a bifurcation effect in which successfully retrieved items gain much, while failures gain mainly via feedback (Kornell, Bjork & Garcia 2011); and transfer-appropriate processing (Yang et al. 2021).

**Conditions and boundaries.**
- *Feedback* raises benefits, especially after failed retrieval.
- *Format.* Free recall and short-answer generally outperform recognition (Rowland 2014), but well-constructed multiple-choice questions can help and can also promote retrieval of related, non-tested alternatives (Little & Bjork 2015). Uncorrected lures can leave false knowledge (Roediger & Marsh 2005).
- *Covert retrieval* (thinking the answer without writing or saying it) benefits retention about as much as overt retrieval (Smith, Roediger & Karpicke 2013).
- *Complexity.* The testing effect shrinks for very complex materials (van Gog & Sweller 2015). For complex procedural skills in early learning, studying worked examples can beat retrieval or practice (Yeo & Fazio 2019). A 2025 meta-analysis found robust spacing benefits in mathematics (g ≈ 0.28) but no conclusive retrieval-practice effect there (Murray et al. 2025).
- *Learner preferences.* Students underuse retrieval; most prefer rereading (Karpicke, Butler & Roediger 2009).

**Evidence: Strong** (retention of facts and concepts); **Good** (transfer, higher-order); **Moderate** (complex procedural domains).

### 7.3 Spacing (P12)

**The finding.** Distributing study across time yields better long-term retention than the same amount massed together.

- A synthesis of 317 experiments found spaced practice better than massed in the large majority, with larger benefits as the retention interval grew (Cepeda et al. 2006).
- **Optimal gap scales with the delay to the test.** In 1,350+ learners with tests from a week to a year later, performance rose with the gap up to an optimum, then declined *gradually* (a "ridgeline"). The optimal gap was about 20–40% of a one-week delay and about 5–10% of a one-year delay (Cepeda et al. 2008). Because the decline past the optimum is gradual, **too short a gap is costlier than too long**.
- **Spaced retrieval beats massed retrieval** (g ≈ 0.74 across 29 studies) but **expanding schedules are not reliably better than uniform ones** (g ≈ 0.03) (Latimier, Peyre & Ramus 2021; Karpicke & Roediger 2007; Karpicke & Bauernschmidt 2011). What matters is that retrievals are spaced out, not that intervals grow.
- **Generality.** Benefits hold for facts and vocabulary, concepts, math (Murray et al. 2025), problem-solving (Rohrer & Taylor 2006), and classroom learning including higher-level questions (Kapler, Weston & Wiseheart 2015; Carpenter et al. 2012). With flashcards, spacing outperformed cramming for most learners, although most believed massing was as good or better (Kornell 2009).

**Mechanisms (not mutually exclusive).** Study-phase retrieval (the second presentation reminds the learner of the first, and recalling it takes effort); encoding variability (different contexts yield more cues); deficient processing under massing (attention to repeated items declines); consolidation between sessions, including sleep (§7.8).

**Practical regularities** (with caveats): the gap should grow with the desired retention interval; reviewing as items begin to be forgotten maximizes the gain per review; spacing across days beats spacing within a session; spaced practice *feels* harder and produces lower immediate performance (Kornell & Bjork 2008).

**Evidence: Strong.**

### 7.4 Interleaving and variation (P13)

**Definitions.** *Interleaving* mixes different topics, problem types, or categories within practice (ABCABC) instead of blocking them (AAABBBCCC). *Variation* varies features within a category.

- **Findings.** Interleaving improved category learning of painting styles, although most learners believed blocking was better (Kornell & Bjork 2008). In classroom mathematics, interleaved practice produced large advantages on delayed tests (Rohrer & Taylor 2007; Rohrer, Dedrick & Stershic 2015; Rohrer et al. 2020).
- **Meta-analysis** (59 studies, 238 effects): overall g ≈ 0.42; about 0.34 for mathematics; larger for visual categories such as paintings; **negative (g ≈ −0.39) for words**, with caution for expository texts. Effects were stronger when categories were similar to each other, dissimilar within categories, and more complex (Brunmair & Richter 2019). Heterogeneity is high.
- **Mechanism: discriminative contrast plus spacing.** Blocking draws attention to what is shared *within* a category; interleaving draws attention to what differs *between* categories (Carvalho & Goldstone 2015). Choose by what the learner needs: blocked when within-category similarities are hard to see, interleaved when between-category differences are hard to see.
- **For novices:** a reasonable synthesis is brief blocked exposure to form each basic concept, then interleaved practice to discriminate and to select strategies.
- **Variability of practice.** Varied examples and conditions promote generalization (Schmidt 1975; Raviv, Lupyan & Green 2022). Random (high contextual interference) practice depresses acquisition performance but improves retention and transfer (Shea & Morgan 1979).
- Learners resist interleaving and prefer blocking.

**Evidence: Good** (conditions matter; not for every verbal material).

### 7.5 Desirable difficulties (P14)

- **Concept** (Bjork 1994; Bjork & Bjork 2011): difficulties that trigger encoding and retrieval processes beneficial for long-term retention and transfer, including spacing, interleaving, retrieval practice, generation, and varied conditions. They depress performance during practice but raise later retention.
- **Desirable only if surmountable.** The learner needs enough prior knowledge to succeed with effort, and feedback to correct errors. Otherwise the difficulty is *undesirable* (missing prerequisites, unclear wording, overload).
- **Not every difficulty helps.** Disfluent fonts, once claimed to enhance learning (Diemand-Yauman, Oppenheimer & Vaughan 2011), show no reliable effect in a meta-analysis (Xie, Zhou & Liu 2018). Extraneous load (split attention, poor writing) simply hurts (§4.2).
- **Calibration.** There is no universal optimum difficulty. Effective retrieval practice typically involves a high-but-not-perfect success rate. (A theoretical analysis of certain training tasks found about 85% accuracy optimal for learning algorithms, but its generality to human learning is unproven; Wilson et al. 2019.)

**Evidence: Good** (as a framework; individual manipulations vary).

### 7.6 Feedback and errors (P15)

- **Feedback is influential but variable.** Average effect around d ≈ 0.48, with wide variability (Hattie & Timperley 2007; Wisniewski, Zierer & Hattie 2020). A substantial fraction of feedback interventions *reduced* performance, particularly when feedback focused attention on the self rather than the task (Kluger & DeNisi 1996).
- **Levels of feedback** (Hattie & Timperley 2007): task, process, self-regulation, and self (personal praise), with praise least effective.
- **Content.** Elaborated feedback (explaining why) is more effective than correctness-only for higher-order outcomes; correct-answer feedback often suffices for simple fact retrieval (Van der Kleij, Feskens & Eggen 2015).
- **Timing is not settled.** Immediate feedback tends to help novices on complex or procedural tasks; short delays can aid retention for simple verbal items (Butler, Karpicke & Roediger 2007; Shute 2008). Whatever the timing, feedback should arrive after the learner commits to an answer and before they move on.
- **Feedback helps after errors and after correct but low-confidence answers** (Pashler et al. 2005; Butler, Karpicke & Roediger 2008).
- **Errors are not harmful when corrected.** Unsuccessful retrieval attempts followed by feedback enhance later learning (Kornell, Hays & Bjork 2009; Metcalfe 2017). High-confidence errors are hypercorrected (Butterfield & Metcalfe 2001). Uncorrected errors, however, can persist (Roediger & Marsh 2005).
- **Guidance hypothesis.** Constant feedback can create dependence in motor tasks; fading feedback supports retention (Salmoni, Schmidt & Walter 1984; Schmidt & Bjork 1992).

**Evidence: Strong** that feedback matters; effects vary by type, timing, and learner.

### 7.7 Dosage: criterion, successive relearning, diminishing returns (P17)

- **Practice to criterion, then relearn later.** Recalling an item correctly several times in an initial session, then relearning it in later sessions, produced durable retention more efficiently than other schedules (Rawson & Dunlosky 2011). In a real course, *successive relearning* improved exam performance and long-term retention (Rawson, Dunlosky & Sciartelli 2013).
- **One success is not mastery.** Dropping an item after one correct recall forfeits most of the benefit (Karpicke & Roediger 2008).
- **Massed overlearning has diminishing returns.** Extra practice immediately after mastery in the same session yields small gains that fade within weeks (Rohrer et al. 2005; Rohrer & Taylor 2006). The same practice is better reallocated to later sessions.
- **Items differ.** Harder, more confusable, or less meaningful items need more repetitions; scheduling should be item-specific.

**Evidence: Good.**

### 7.8 Sleep, consolidation, and lifestyle (P16)

- **Sleep after learning improves retention** relative to equal time awake (Jenkins & Dallenbach 1924; Plihal & Born 1997; Walker & Stickgold 2006). In active systems consolidation, slow oscillations, spindles, and hippocampal replay coordinate transfer of memories toward neocortex (Diekelmann & Born 2010). REM sleep may contribute to integration and emotional memory (less settled).
- **Sleep before learning** matters: sleep deprivation produced a roughly 40% deficit in forming new memories (Yoo et al. 2007).
- **Short naps** can aid declarative memory (Lahl et al. 2008).
- **Relational memory and inference** improved after delays that include sleep (Ellenbogen et al. 2007).
- **Exercise.** A meta-analysis found modest benefits for memory, mostly when exercise followed learning (Roig et al. 2013). **Evidence: Moderate.**
- **Stress and anxiety.** Moderate arousal can help consolidate salient material, but intense or chronic stress impairs attention and retrieval, and test anxiety consumes working memory (Ashcraft & Kirk 2001).
- **Implication of spacing across days:** it builds sleep-dependent consolidation into the schedule.

**Evidence: Strong** (retention); **Moderate** (integration and creativity claims).

### 7.9 Memory models and the science of scheduling

Computational models formalize the findings above and underlie modern spaced-repetition schedulers:

- **Power-law forgetting** and **activation-based accounts** (ACT-R; Anderson & Lebiere 1998): each practice adds activation that decays with time; the spacing effect emerges from how decay depends on activation at the time of practice (Pavlik & Anderson 2005, 2008).
- **Half-life regression** estimates item- and learner-specific forgetting rates from large datasets (Settles & Meeder 2016); **stochastic and optimal-control approaches** schedule reviews to optimize recall (Tabibian et al. 2019).
- **Difficulty–Stability–Retrievability (DSR) models** (Ye, Su & Cao 2022): the probability of recall (*retrievability*) decays over time at a rate set by the memory's *stability*; each successful review raises stability, by more when retrievability was lower at review and by less for harder items; failure sharply reduces stability. This mirrors Bjork's storage/retrieval strength asymmetry (§4.3).
- **Workload–retention trade-off.** Raising the target recall probability demands disproportionately more reviews; schedulers expose a "desired retention" parameter (commonly set near 90%) to trade effort against retention.
- **Personalization.** Items differ in difficulty (complexity, interference with other items, cue quality) and people differ in forgetting rates; personalized scheduling outperforms fixed schedules on platform data.

**Limits.** These models describe *retrieval of discrete items*. They do not capture whether knowledge was understood, integrated, or transferable, and they only partly model relations among items (mutual cueing, interference, concept dependencies). Scheduling optimizes retention of what was learned; it cannot repair shallow learning.

### 7.10 Mnemonics and explicit memory techniques

- **What they do.** Method of loci, peg systems, keyword imagery, and acronyms create vivid, organized, cue-rich encodings for *arbitrary* associations (names, terms, lists, vocabulary) (Bower 1970; Bellezza 1981; Raugh & Atkinson 1975).
- **Limits.** Benefits can fade over delays without continued retrieval (Wang & Thomas 1995); a major review rated the keyword mnemonic low-utility because of limited generality and durability (Dunlosky et al. 2013). Mnemonics support the *what*, not the *why*, and do not by themselves create understanding.
- **Best use.** As a first foothold for arbitrary material, then consolidated through spaced retrieval.

**Evidence: Moderate** (arbitrary associations); **Weak** for conceptual learning.

> **Design implications for retention**
> - Make recall the default learning activity: prompts that require producing an answer from memory (free or short-answer) rather than rereading, with feedback after each attempt.
> - Retrieve at the target cognitive level: ask for explanations, comparisons, and applications, not only definitions.
> - Space repeated retrieval over days and weeks; increase the gap with the desired retention horizon; err toward longer gaps; do not drop an item after one success.
> - Interleave confusable concepts and problem types once each is minimally understood; vary examples.
> - Write cues that are specific and unambiguous with one retrieval target; separate confusable items with discriminating features to limit interference.
> - Use mnemonic scaffolds only for arbitrary associations, then move to retrieval.
> - Remember that schedulers optimize retention of the items as written; the quality, depth, and connectedness of the items themselves determines what is retained.
---

## 8. Synthesis: integration, association, and convergence of knowledge

### 8.1 What synthesis is (P18)

**Synthesis** (integration, "convergence") is the process by which separate pieces of knowledge become a connected, coherent, and more general structure. It lets a learner see how ideas relate, reconcile apparent contradictions, recognize the same principle in different guises, and generate inferences that were never explicitly taught. Cognitively it comprises:

- **network connectivity** (more links mean more retrieval routes and more possible inferences),
- **schema abstraction** (extracting what is common across cases), and
- **relational and structural mapping** (matching relations, not surface features, across situations).

In SOLO terms (§3.4) it is the move from multistructural to relational to extended-abstract understanding.

**A working taxonomy of integration** (an organizing aid assembled for this document, not a standard classification):

| Type | What is connected | Cognitive mechanism | Example prompts |
|---|---|---|---|
| Vertical | General principles and specific cases; superordinate and subordinate concepts | Categorization, abstraction | "What general rule does this case illustrate?" |
| Horizontal | Peer concepts: similarities, differences, causes, dependencies | Comparison, discrimination, causal modeling | "How does A differ from B? When would you use each? How does A limit B?" |
| Cross-domain | The same structure in different fields | Analogical structure mapping | "Where else does this pattern appear, and where does the analogy break?" |
| Temporal / causal | Events and steps linked into a causal sequence | Event and situation models | "Why did this lead to that?" |
| Cross-representational | Verbal, visual, symbolic, concrete forms | Multiple representations | "Translate this equation into a graph and a story." |
| Theory-to-practice | Principles and authentic problems | Application, conditional knowledge | "Which principle applies here, and why?" |

### 8.2 Why connections matter for memory and inference

- **Semantic memory is organized as an associative network** in which activation spreads from a concept to related ones (Collins & Loftus 1975; Anderson 1983). Retrieval depends on cues, and richly connected knowledge has more cues and routes.
- **Isolated facts interfere; integrated facts do not.** The more unrelated facts a person learns about a concept, the slower and less accurate retrieval of any one of them (the *fan effect*; Anderson 1974). When the facts are integrated into a coherent theme, that interference disappears (Smith, Adams & Schorr 1978).
- **Therefore synthesis is not an optional luxury.** It is a retention mechanism (more routes, less interference) and a usability mechanism (inference and transfer). Piles of disconnected facts are both harder to retain and less useful.

### 8.3 Schemas, three modes of learning, and "grasping"

- A **schema** is an abstract knowledge structure that organizes experience, guides attention, supports inference, and chunks information (Bartlett 1932; Piaget's assimilation and accommodation).
- **Three modes of learning** (Rumelhart & Norman 1978): *accretion* (adding facts to an existing schema), *tuning* (refining a schema), and *restructuring* (creating or reorganizing a schema). Restructuring is the slowest and most effortful; it corresponds to conceptual change and to the "aha" of sudden understanding.
- **Insight** (the moment of "grasping") reflects a representational change after an impasse (Ohlsson 1992; Knoblich et al. 1999). It is more likely after sustained attempts that expose the limits of the current representation (compare productive failure, §6.6) and with well-timed hints or contrasting cases.
- **Schema construction and automation** make schemas both knowledge structures and load-reducing units (Sweller).
- **Threshold concepts** (Meyer & Land 2003) are concepts whose acquisition transforms how a domain is understood. This is a descriptive framework with limited experimental evidence, but a useful heuristic for identifying "hub" ideas that deserve extra integration effort.

### 8.4 Mechanisms of integration in the brain and mind

- **Complementary learning systems.** Slow, interleaved cortical learning, driven by hippocampal and sleep-related replay, extracts shared structure across episodes (§4.4).
- **Schema-consistent information consolidates faster** (Tse et al. 2007; van Kesteren et al. 2012), so connecting new content to existing structure helps both integration and retention.
- **Memory integration.** When new learning reactivates related prior memories, the hippocampus can link overlapping episodes (A–B, B–C), enabling inference of unlearned relations (A–C) (Shohamy & Wagner 2008; Zeithamova & Preston 2010; Schlichting & Preston 2015). Integration can occur at encoding and at retrieval ("on-the-fly" inference).
- **Time and sleep** improve relational inference (Ellenbogen et al. 2007).
- **Educational translation: reminding.** Cuing learners to recall relevant earlier material *while* learning new material promotes integration. Cross-links usually need to be cued explicitly; learners seldom make them spontaneously.

**Evidence: Good** (behavioral); **Moderate** (neural mechanisms and their direct educational implications).

### 8.5 Analogy, comparison, and structure mapping (P19)

- **Structure-mapping** (Gentner 1983): analogies work by aligning *relations*, not surface attributes.
- **Novices are captured by surface similarity.** Memory retrieval is driven largely by surface similarity (Forbus, Gentner & Law 1995). In Duncker's radiation problem, only a small minority of participants spontaneously used an analogous story, yet most could when told it was relevant (Gick & Holyoak 1980). Experts categorize problems by deep structure (Chi, Feltovich & Glaser 1981).
- **Comparing two cases builds schemas.** Comparing analogous cases improves schema formation and transfer (Gick & Holyoak 1983). Negotiators who compared two training cases were roughly three times as likely to apply the strategy later as those who studied the cases separately (Loewenstein, Thompson & Gentner 1999). A meta-analysis of case comparison found g ≈ 0.50 (Alfieri, Nokes-Malach & Schunn 2013); effects are strongest with aligned cases, prompts to find the shared structure, and a stated principle. Comparing solution methods in algebra improved flexibility and understanding (Rittle-Johnson & Star 2007).
- **Analogies can mislead.** Every analogy breaks somewhere; flag where, and use multiple analogies for complex concepts (Spiro et al. 1989).
- **Effective sequence:** two or more varied examples side by side, a prompt to articulate what they share and how they differ, a named principle, and then a new case to test.

**Evidence: Good.**

### 8.6 Abstraction, concreteness, and variation

- **Concrete examples support initial understanding; abstract representations support transfer.** *Concreteness fading* moves from concrete to idealized to abstract and supports both (Fyfe et al. 2014; Goldstone & Son 2005).
- A claimed advantage of purely abstract over concrete examples for transfer (Kaminski, Sloutsky & Heckler 2008) has been contested; the consensus view favors **multiple, varied concrete instances plus explicit abstraction** over either alone.
- **Varied examples with the same underlying structure** improve transfer of problem-solving skills (Paas & van Merriënboer 1994) and generalization more broadly (Raviv et al. 2022).

**Evidence: Good.**

### 8.7 What expert integration looks like

Experts (Bransford, Brown & Cocking 2000; Chi et al. 1981) (a) notice meaningful patterns, (b) organize knowledge around core concepts ("big ideas") rather than surface features, (c) hold knowledge **conditionalized** to the contexts where it applies (the "when and why," not only the "what"), (d) retrieve relevant knowledge fluently with little attention, and (e) adapt rather than rigidly apply. These are the targets of synthesis-oriented instruction.

### 8.8 Tasks and structures that promote synthesis

- **Retrieval-based concept mapping:** recalling concepts and relations from memory and then mapping them (Blunt & Karpicke 2014). Concept maps generally improve learning compared with reading or outlines (Nesbit & Adesope 2006), but retrieval beats passive map-making for retention (Karpicke & Blunt 2011).
- **Compare, contrast, categorize, and explain relationships** (cause–effect, dependency, trade-off).
- **Writing arguments from multiple sources** produced more integration than summaries or narratives (Wiley & Voss 1999). *Knowledge-transforming* writing, as opposed to *knowledge-telling*, reorganizes ideas (Bereiter & Scardamalia 1987). Writing-to-learn has a small average effect, larger with metacognitive prompts (Bangert-Drowns, Hurley & Wilkinson 2004).
- **Teaching or explaining connections** to others (§5.4).
- **Spiral and cumulative revisiting.** Return to earlier concepts in new contexts at greater depth (Bruner 1960); include earlier material in later retrieval (cumulative, interleaved review).
- **Cross-topic retrieval prompts** at spaced intervals ("How does X from Unit 2 constrain Y from Unit 5?").
- **The knowledge integration cycle** (Linn 2006): elicit existing ideas, add new ideas, distinguish among them, and reflect to sort out and integrate.
- **Integrative problems** that require several concepts at once.

> **Design implications for synthesis**
> - Treat the *links* between ideas as first-class learning targets: write explicit relation questions (why, how it differs, how it depends, when it applies) and retrieve them on schedule, not only the nodes.
> - Place new material in the existing map: state where it fits, what it extends or contradicts, and cue recall of the related earlier idea.
> - Present at least two varied examples of each principle with a prompt to extract the shared structure; add a new case to test it. Where analogies are used, state where they break.
> - Revisit earlier concepts in new contexts; mix earlier topics into later retrieval.
> - Aim learning goals at the relational level; verify with cross-topic and novel-context questions (§13).
---

## 9. Transfer, application, and skill

### 9.1 Transfer is hard and must be engineered (P20)

**Definition.** Transfer is applying learning in a context different from the one in which it was learned. Barnett & Ceci (2002) describe it along dimensions of knowledge domain, physical, temporal, functional, and social context, and modality; "near" and "far" are ends of these continua.

**Why it often fails.**
- *Inert knowledge.* Learners possess knowledge they do not retrieve when it applies (Whitehead 1929; Renkl, Mandl & Gruber 1996).
- *Surface-driven retrieval.* Memory retrieval is cued by surface similarity, so structurally relevant knowledge goes unretrieved when the surface differs (Forbus et al. 1995; Gick & Holyoak 1980).
- *Spontaneous transfer is rare* (Detterman 1993).
- *Some context dependence.* Context at encoding can matter for retrieval (Godden & Baddeley 1975), although average effects are small (Smith & Vela 2001).
- *Far transfer from general training is largely unsupported.* Brain-training, chess, and music training show little transfer to general cognition (Simons et al. 2016; Sala & Gobet 2017; Melby-Lervåg et al. 2016).

**What promotes transfer** (converging evidence):
1. **Understanding of principles** rather than rote procedures (Bransford, Brown & Cocking 2000).
2. **Varied examples and contexts, plus comparison** (Gick & Holyoak 1983; Paas & van Merriënboer 1994; Alfieri et al. 2013).
3. **Explicit abstraction and bridging.** Perkins & Salomon (1988) distinguish *hugging* (make practice resemble the target situation) from *bridging* (prompt learners to abstract and connect to other contexts).
4. **Conditionalized knowledge:** when, why, and under what conditions a method applies.
5. **Retrieval and application practiced in new contexts, with spacing** (Butler 2010; Pan & Rickard 2018).
6. **Preparation for future learning** (Bransford & Schwartz 1999): activities that make later learning more efficient.
7. **Metacognitive prompts** to look for relevance and similarity.
8. **Sufficient initial mastery.** Poorly learned material does not transfer.

Because transfer does not follow from retention, **it must be measured directly** (§13).

**Evidence: Strong** that transfer is difficult; **Good** for the remedies.

### 9.2 From knowledge to skill: stages and automaticity (P21)

- **Three stages** (Fitts & Posner 1967): *cognitive* (declarative, effortful, error-prone), *associative* (refinement, errors drop), *autonomous* (fast, low working-memory demand).
- **Declarative to procedural.** Practice compiles declarative knowledge into procedures (Anderson 1982). Performance improves as a power function of practice (Newell & Rosenbloom 1981), and automaticity can be seen as retrieval of stored solutions (Logan 1988).
- **Consequence.** Early stages need explicit instruction, worked examples, and immediate feedback; later stages need large volumes of varied, spaced practice. Automating sub-skills frees working memory for higher-level reasoning (for example, arithmetic fluency enabling algebra; decoding enabling comprehension).

### 9.3 Deliberate practice and practice design

- **Deliberate practice** (Ericsson, Krampe & Tesch-Römer 1993): well-defined goals just beyond current ability, full concentration, immediate informative feedback, repetition with refinement, often with a coach. A meta-analysis found it explained a substantial but variable share of performance variance (about 26% in games, 21% in music, 18% in sports, 4% in education, under 1% in professions), so it is important but not the whole story (Macnamara, Hambrick & Oswald 2014). The "10,000 hours" rule is a misreading.
- **Optimal challenge** depends on skill level and task difficulty (Guadagnoli & Lee 2004).
- **Whole-task practice with scaffolds**, plus part-task practice for routine components that must be automated (4C/ID model; van Merriënboer & Kirschner 2018).
- **The "doer effect."** In an online course, doing interactive practice was associated with more than six times the learning benefit per standard deviation of activity compared with reading or watching (Koedinger et al. 2015). The evidence is correlational with supportive causal-inference analyses; later work probes causality (Koedinger et al. 2016). Read it as: practice with feedback beats passive consumption.

### 9.4 Situated learning and authentic tasks

- Situated cognition (Brown, Collins & Duguid 1989) and cognitive apprenticeship (Collins, Brown & Newman 1989: modeling, coaching, scaffolding, articulation, reflection, exploration) emphasize authentic tasks that reveal the conditions under which knowledge applies.
- Strong claims that knowledge is inseparable from context are not supported; transfer does occur when abstractions are taught and practiced (Anderson, Reder & Simon 1996). **Use authentic contexts and explicit principles together.**

> **Design implications**
> - Build transfer in rather than hoping for it: varied contexts, explicit "what's the same underneath" prompts, and a final application in a new setting.
> - State conditions of use (when this method applies and when it does not) as part of each concept.
> - Sequence skill work: worked examples, then faded examples, then varied practice problems with feedback; automate routines separately.
> - Prefer doing (practice with feedback) to consuming (reading, watching) for skills.

---

## 10. The learner: metacognition, motivation, emotion, individual differences

### 10.1 Metacognition and self-regulation (P22)

- **Monitoring and control** (Nelson & Narens 1990): learners judge what they know and then decide what and how to study. Faulty monitoring produces faulty control.
- **Learners monitor with unreliable cues:** ease and fluency of processing, and familiarity (Koriat 1997; Koriat & Bjork 2005). After rereading, text feels familiar and confidence rises without commensurate learning.
- **Delayed judgments after attempting recall are much more accurate** than immediate judgments (Nelson & Dunlosky 1991; Thiede et al. 2003).
- **Study choices.** Most students favor rereading, highlighting, and massing and rarely self-test (Karpicke, Butler & Roediger 2009). Students who self-test and schedule their study tend to earn higher grades (Hartwig & Dunlosky 2012).
- **Feeling of learning vs actual learning.** Students in active-learning sessions felt they learned less but learned more (Deslauriers et al. 2019); instructor fluency increased perceived but not actual learning (Carpenter et al. 2013).
- **Self-regulated learning** (Zimmerman 2002) cycles through forethought (goals, planning), performance (strategies, monitoring), and self-reflection (evaluation, attribution). Strategy instruction improves outcomes (Dignath & Büttner 2008; Donker et al. 2014). See also Bjork, Dunlosky & Kornell (2013).
- **Calibration improves** with practice testing and corrective feedback.

**Evidence: Strong.**

### 10.2 Motivation, interest, and curiosity (P23)

- **Self-determination theory** (Ryan & Deci 2000): needs for competence, autonomy, and relatedness support intrinsic motivation.
- **Expectancy–value** (Eccles & Wigfield 2002): effort follows expected success times perceived value. **Self-efficacy** (Bandura 1997) predicts persistence; mastery experiences are its strongest source.
- **Interest** develops from triggered to maintained to individual interest (Hidi & Renninger 2006). **Utility-value interventions** (relating material to learners' lives) improved interest and performance, particularly for those with low expectations of success (Hulleman & Harackiewicz 2009).
- **Curiosity** (§5.7) can be elicited by knowledge gaps and questions.
- **Growth mindset.** Beliefs about malleability matter, but intervention effects are small on average (Sisk et al. 2018) and heterogeneous; a national experiment found modest benefits concentrated among lower-achieving students (Yeager et al. 2019). Treat it as supportive framing, not a major lever. **Evidence: Mixed (small average effects).**
- **Rewards.** Tangible rewards can undermine intrinsic motivation under some conditions (Deci, Koestner & Ryan 1999). **Evidence: Mixed.**

**Evidence (overall): Good** that motivation moderates effort and persistence; **Mixed** for specific interventions.

### 10.3 Emotion and attention

- **Control–value theory** (Pekrun 2006): achievement emotions (enjoyment, hope, pride; anxiety, boredom, shame) arise from perceived control and value. Boredom and hopelessness impair learning; anxiety consumes working memory (Ashcraft & Kirk 2001).
- **Confusion can be productive** when it is resolvable and the learner stays engaged; persistent unresolved confusion tends to slide into frustration and boredom (D'Mello & Graesser 2012).
- **Psychological safety.** Making and correcting errors is central to retrieval and feedback; fear of error suppresses it.
- Mind wandering and interpolated testing: §4.1.

### 10.4 Individual differences and expertise (P24)

- **Prior knowledge is the largest individual difference** in learning (§5.2). The **expertise-reversal effect** is the best-supported aptitude-by-treatment interaction: instruction must adapt to expertise (Kalyuga et al. 2003).
- **Working-memory capacity** matters most when load is high.
- **"Learning styles" matching is unsupported.** There is no credible evidence that matching instruction to self-reported styles (visual, auditory, kinesthetic) improves learning (Pashler et al. 2008; Rogowsky, Calhoun & Tallal 2015; Willingham, Hughes & Dobolyi 2015). What does matter is **fitting the modality to the content** for everyone (maps for geography, audio for pronunciation).
- Techniques often help lower-prior-knowledge learners more (Donoghue & Hattie 2021).
- **Age and development.** Retrieval and spacing benefit children and adults; young learners need more support for working memory and metacognition. Sensitive periods are real for some domains (phonology, vision) but do not bar adult learning of academic content.
- **Neurodiversity** (dyslexia, ADHD, others) calls for specific supports; the general principles still apply, with attention to reducing extraneous load and offering multiple representations.

**Evidence: Strong** (prior knowledge and expertise reversal); **Refuted** (learning-styles matching).

> **Design implications**
> - Do not rely on learners' sense of progress or on self-reported understanding; build in checks that reveal real recall and understanding (and feed accurate results back to the learner).
> - Make the effective-but-effortful strategy the default path, and explain briefly why it feels harder.
> - Support competence and autonomy: achievable challenge, visible progress, choice where it does not undermine effectiveness, and relevance of each topic.
> - Adapt to expertise: more scaffolding for novices, faster fading and less redundancy for experts. Do not personalize by "learning style."

---

## 11. Shallow vs deep learning: diagnostics, illusions, and why verbose content fails

### 11.1 Contrast table

| Dimension | Shallow learning | Deep learning |
|---|---|---|
| Learner's aim | Reproduce what was presented; get through it | Grasp what it means; build a model |
| Processing | Reading, listening, highlighting, copying, rote repetition | Explaining, questioning, relating, comparing, generating examples |
| Unit of knowledge | Isolated facts, labels, steps | Structured relations, principles, conditions of use |
| Relation to prior knowledge | Ignored or unconnected | Explicitly anchored and linked; misconceptions confronted |
| Memory operation | Recognition and familiarity | Recall and reconstruction from cues; retrieval practiced |
| Timing | Massed, just-in-time | Spaced, cumulative, revisited |
| Examples | One, or very similar ones | Varied, contrasted, with non-examples |
| Errors | Avoided, hidden, or uncorrected | Elicited, diagnosed, corrected |
| Assessment | Immediate, same format, recognition | Delayed, new format, transfer, explanation |
| Metacognition | Feeling of fluency | Calibrated by testing |
| Outcome | Fast forgetting; brittle; context-bound | Durable; flexible; transferable |

### 11.2 Why learning ends up shallow: causes

1. **Passive consumption** (reading, watching, listening) without constructive work (P5).
2. **Coverage over mastery**, "a mile wide and an inch deep" (Schmidt, McKnight & Raizen 1997).
3. **Assessment that rewards recall**, which pushes learners to surface approaches (Biggs 1996).
4. **Fluency illusions** and learner preference for strategies that feel easy (P22).
5. **No retrieval and no spacing** (P11, P12).
6. **Overload**: too many new elements, extraneous detail, or poor organization (P2).
7. **Missing prerequisites**, so new material cannot be anchored (P3).
8. **Isolated facts** without organizing principles or links (P18).
9. **Lack of feedback**, so errors and misconceptions persist (P15, P9).
10. **Low perceived value or competence**, so learners do the minimum (P23).

### 11.3 Catalog of learning illusions

| Illusion | What happens | Source of the feeling | Antidote |
|---|---|---|---|
| **Fluency** | A clear, well-written explanation feels like understanding | Ease of processing (Koriat & Bjork 2005; Carpenter et al. 2013) | Require the learner to produce the explanation or application |
| **Familiarity** | Recognizing something is mistaken for knowing it | Rereading raises familiarity (Karpicke et al. 2009) | Free or cued recall without looking |
| **Explanatory depth** | "I understand how it works" until asked to explain | Gist-level familiarity (Rozenblit & Keil 2002) | Ask for step-by-step mechanism |
| **Hindsight** | After seeing the answer, it seems obvious ("I knew that") | Outcome knowledge (Fischhoff 1975) | Commit to a prediction before the reveal |
| **Massing** | Cramming yields good immediate performance and feels effective | Short-term retrieval strength (Kornell 2009) | Delayed tests; spaced schedule |
| **Blocking** | Practicing one type at a time feels more effective than mixing | Smooth performance during practice (Kornell & Bjork 2008) | Interleaved practice with delayed assessment |
| **Watching the expert** | Seeing a solution feels like being able to produce it | Understanding a worked step is not generating it (Koedinger et al. 2015) | Attempt-then-compare; faded examples |
| **Highlighting as studying** | Marking text feels active and productive | Behavioral activity (Dunlosky et al. 2013; Mayer 2004) | Convert to questions and retrieve |
| **Learning-styles** | "I learn best visually," used to justify one mode | Folk belief (Pashler et al. 2008) | Fit modality to content, not to self-label |

### 11.4 Why verbose, informational content fails the human brain

Verbose, well-organized information is among the easiest things to produce and one of the weakest things to learn from. Mechanistically:

1. **Information is not knowledge.** Knowledge is a structured representation in long-term memory built by the learner's own processing. Text delivers information; converting it requires work the text does not make anyone do (P5).
2. **Fluent exposition creates illusions of understanding** and provides no error signal (§6.4, §11.3).
3. **No retrieval event.** Nothing is strengthened, and no gap is revealed (P11).
4. **Volume exceeds working memory.** Long, unsegmented explanations overload novices, and extra detail, decoration, and redundancy reduce signal (P2, P8; the coherence principle).
5. **The organization is the author's, not the learner's.** The learner never builds links to their own prior knowledge, so the information stays isolated and inert (P3, P18).
6. **Uniform treatment.** Ignoring prerequisites and expertise leaves some learners lost and others bored (P24).
7. **Telling does not dislodge misconceptions.** Without elicitation and conflict, intuitive theories persist beneath correct-sounding words (§6.3).
8. **Examples are too few, too similar, or too clean,** producing surface-bound schemas that do not transfer (P19, P20).
9. **No spacing or revisiting.** Single exposures fade; coverage "once" is a recipe for forgetting (P12).
10. **More words are not more learning.** Added length typically lowers the proportion of text that is essential, and experts writing for novices tend to include everything they know (expert blind spot; §5.2).

**Diagnostic question for any learning material:** *What must the learner do, with their own mind, to turn this into knowledge, and how will they be made to retrieve, apply, and connect it later?* If the answer is "read it," the material delivers information, not learning.

### 11.5 AI-specific considerations

**What the science predicts.** AI makes fluent exposition almost free, so the bottleneck shifts largely to learner cognition. Polished AI text amplifies fluency illusions; answer-giving short-circuits retrieval and productive struggle; and the pattern "performance rises while learning falls" (Soderstrom & Bjork 2015) is exactly what unguarded assistance can produce.

**What early experiments show (a fast-moving literature; several sources are working papers):**
- **Harm without guardrails.** In a field experiment with about 1,000 Turkish high-school math students, an unrestricted GPT-4 interface raised practice performance by about 48% but left students about 17% worse than controls on an unassisted exam. A tutor-style version with hints and teacher-designed prompts largely eliminated the harm (Bastani et al. 2025, *PNAS*).
- **Benefit with pedagogical design.** In a Harvard physics randomized trial (about 190 students, crossover design), an AI tutor built around research-based pedagogy (scaffolded, stepwise, expert-written guidance) produced more learning in less time than an active-learning class. Caveats: one course and topic, an elite sample, short-term outcomes (Kestin et al. 2025).
- **Depends on how it is used.** In a randomized experiment with 211 undergraduates, access to AI raised unassisted test scores by about 0.28 SD immediately and about 0.21 SD one week later; gains persisted for students who used AI to explain concepts ("augmentation") and faded for those who had it write for them ("automation"). A summary of 14 other AI-and-learning experiments showed an average effect around 0.19 SD with wide variation (Contractor & Reyes 2026, working paper). Related work found programmers who asked for explanations learned more than those who delegated (Shen & Tamkin 2026, as summarized there).
- **Can reduce outcomes in real courses.** A 2026 randomized trial with 2,379 undergraduates found access to a course-integrated AI tutor *lowered* final grades by roughly 0.3 SD and reduced course engagement, with larger losses for first-generation students (University of Maryland trial, EdWorkingPaper 26-1598, preprint).

**Reading across studies:** effects are neither uniformly positive nor negative; they track whether the AI *adds* effortful, learner-produced cognition (hints, questions, feedback after attempts) or *replaces* it (answers, drafts, summaries). Evidence is early, partly non-peer-reviewed, mostly short-term, and concentrated in a few domains.

**Further risks.**
- **Errors can be learned.** Novices cannot reliably detect fabricated or wrong content, and exposure to plausible errors can leave false knowledge unless corrected (Roediger & Marsh 2005).
- **Unassisted performance is the key valid measure of learning** when aids are present (§13).
- **Verbosity is cheap for AI and costly for learners** (§11.4).

> **Design implications**
> - Test every material against the diagnostic question in §11.4. If the learner's required mental work is only reading, redesign.
> - Keep exposition short and put the learner to work (predict, explain, compare, retrieve, apply) at each step; give hints before answers; give feedback after the learner commits.
> - Plan retrieval, spacing, and cross-topic integration *as part of the material*, not as afterthoughts.
> - Verify accuracy of generated content before it reaches a novice; novices cannot do it themselves.
> - Evaluate with delayed, unassisted, novel-format checks; never treat completion, satisfaction, or immediate scores as evidence of learning.

---

## 12. Technique ledger and myths

### 12.1 Technique ledger

Ratings reflect the strength of evidence for improving durable learning of the targeted outcome. In a meta-analysis of ten learning techniques, the overall mean effect was about 0.56, distributed practice and practice testing were most effective, and underlining and summarization least (Donoghue & Hattie 2021). The same authors caution that most underlying studies measured surface or factual outcomes.

| Technique | Evidence | Strongest for | Key conditions and caveats |
|---|---|---|---|
| Retrieval practice (self-testing, flashcards, low-stakes quizzes) | Strong | Retention of facts and concepts; transfer with feedback | Feedback; match cognitive level to target; less established for complex procedural math |
| Spaced (distributed) practice | Strong | Long-term retention across materials | Gap scaled to retention goal; feels harder |
| Successive relearning | Strong–Good | Durable mastery of key items | Needs multi-session scheduling |
| Worked examples with fading | Strong (novices) | Early skill and schema acquisition | Reverses for experts |
| Feedback (task-focused, elaborated when needed) | Strong (variable) | All learning | Avoid person-focused feedback; timing context-dependent |
| Self-explanation | Good | Understanding of principles; problem solving | Needs prompts and some prior knowledge |
| Comparison and contrasting cases; analogical encoding | Good | Abstraction and transfer | Aligned cases; explicit prompts |
| Interleaving | Good (conditions) | Category discrimination; problem-type selection | Weak or negative for some verbal material; brief blocking first for novices |
| Relevant visuals and multimedia design rules | Good (lab) | Reducing load; comprehension | Relevance is essential; mostly short-term evidence |
| Prequestions and pretests | Moderate–Good | Focusing attention; targeted content | Requires feedback; benefits mainly the asked content |
| Productive failure | Moderate–Good | Conceptual understanding and transfer (learners with foundations) | Needs consolidation; opposite trends for young children and general skills |
| Elaborative interrogation | Moderate | Fact learning when prior knowledge exists | Weak without prior knowledge |
| Teaching or explaining to others | Moderate | Understanding; retrieval | Best without notes; preparing to teach helps |
| Concept mapping | Moderate | Organization; retrieval-based mapping best | Passive map-making inferior to retrieval |
| Mnemonics (loci, keyword) | Moderate | Arbitrary associations | Not for understanding; fade without retrieval |
| Writing arguments from sources | Moderate | Integration | Depends on prompt quality |
| Summarization | Weak (untrained) | None established | Improves with training and when done after retrieval |
| Highlighting or underlining | Weak | None established | Can create false confidence |
| Rereading (massed) | Weak | Immediate familiarity only | Distributed rereading is better but inferior to retrieval |
| Imagery for text | Weak–Mixed | Some narrative material | Limited generality |
| Matching to "learning styles" | Refuted | None | No benefit shown |
| Disfluent fonts | Weak | None | No reliable effect |
| Cramming | Poor | Immediate test only | Poor long-term retention |

### 12.2 Myths and misconceptions about learning

| Myth | What the evidence says |
|---|---|
| People have learning styles and learn best when taught in their style | No benefit from matching (Pashler et al. 2008; Willingham et al. 2015) |
| "We remember 10% of what we read, 20% of what we hear…" (learning pyramid, Dale's cone) | Percentages are unsupported (Lalley & Miller 2007) |
| We use only 10% of our brains; left-brain vs right-brain learners | False (Dekker et al. 2012; Howard-Jones 2014) |
| Listening to Mozart makes you smarter | No general intelligence effect (Pietschnig, Voracek & Formann 2010) |
| Brain-training games make you smarter in general | Little far transfer (Simons et al. 2016; Sala & Gobet 2017) |
| Learners can multitask effectively | Costs to attention and learning (§4.1) |
| 10,000 hours of practice guarantees expertise | Misreading; practice matters but explains variable shares of variance (Macnamara et al. 2014) |
| Memorization is the enemy of understanding | False dichotomy (§3.4) |
| Discovery learning is best, or lectures never work | Overgeneralizations; guided activity beats both unassisted discovery and passive lecture (Alfieri et al. 2011; Freeman et al. 2014) |
| If learning feels easy, it is working | Fluency misleads (P22) |
| If it feels hard, you are not learning | Desirable difficulties, provided they are surmountable (P14) |
| Highlighting and rereading are effective study methods | Low utility (Dunlosky et al. 2013) |
| Errors should be avoided because they get "stamped in" | Errors followed by feedback aid learning (Metcalfe 2017) |
| Growth-mindset messages are a major lever | Small average effects (Sisk et al. 2018) |
| One-to-one tutoring typically yields two standard deviations (Bloom's "2 sigma") | Later meta-analyses of tutoring show about 0.3 SD (Nickow, Oreopoulos & Quan 2024); Bloom's figure is an upper-bound case |
| Adults cannot learn effectively after a critical period | Sensitive periods apply to particular domains (e.g., phonology), not academic learning generally |
| Gamification inherently improves learning | Mixed; depends on whether game elements align with learning processes |

---

## 13. Measuring learning: what counts as evidence

**Principle.** Measure the outcome you care about, at the right time, without aids. Because performance can dissociate from learning (P1), indicators differ greatly in validity.

| Indicator | What it shows | Validity concerns |
|---|---|---|
| Time on task, completion, clicks, satisfaction ratings | Engagement and experience | **Not evidence of learning**; may correlate negatively with effort-demanding methods |
| Immediate same-format quiz | Encoding and short-term performance | Inflated by recency and familiarity |
| Delayed free recall or short-answer (days to weeks) | Retention | Strong evidence of durable learning |
| Recognition or multiple-choice | Recognition, partial knowledge | Can reflect familiarity or test-wiseness; use plausible lures |
| Explanation quality, "teach-back," prediction accuracy | Understanding | Needs rubric; avoid scoring fluency of wording |
| Novel problems, new contexts, cross-topic integration tasks | Synthesis and transfer | Must be genuinely novel in surface form |
| Error and misconception patterns | Where models are wrong | Needs diagnostic items |
| Confidence vs accuracy | Calibration (metacognition) | Collect confidence before feedback |
| Learning curves and knowledge tracing | Skill growth over practice (Corbett & Anderson 1995) | Assumes well-defined skills |
| **Unassisted** performance when aids exist | Whether learning, not just assisted output, occurred | Essential in AI-supported settings (Bastani et al. 2025) |

**Interpreting effect sizes.** Lab effects of about 0.5 should not be expected at scale; typical effects in rigorous field trials are far smaller, and effects of 0.05–0.20 SD can be meaningful (Kraft 2020). Heterogeneity across materials, learners, and implementation is large.

> **Design implications**
> - Build assessment into every learning object: a delayed, unassisted retention check; an explanation or prediction check; a novel-context application; a cross-topic integration question.
> - Record confidence before showing answers, and report calibration to the learner.
> - Do not use engagement, completion, or satisfaction as success metrics.

---

## 14. Boundary conditions and open questions

1. **Lab-to-field gap and heterogeneity.** Effects shrink at scale and vary widely; long-term classroom follow-up is rarer than short-term lab testing.
2. **Surface vs deep outcomes.** Most strong evidence concerns retention of facts and well-defined concepts. Evidence for effects on understanding, synthesis, and far transfer is thinner (Donoghue & Hattie 2021).
3. **Transfer.** The largest gap between what instruction aims for and what the evidence can currently deliver.
4. **Combinations.** Few studies examine combinations of techniques (spacing × interleaving × retrieval × elaboration) at curriculum scale; additive benefits are assumed rather than established.
5. **Optimal parameters are unsettled.** Exact intervals, number of repetitions, target success rates, and how to schedule *related* items (rather than isolated ones) remain open.
6. **Complex and ill-structured domains.** Retrieval and spacing evidence is strongest for well-defined knowledge; weaker for complex procedural skills, design, and judgment.
7. **Aptitude–treatment interactions.** Beyond expertise reversal, few robust interactions have been found; individualization by profile is mostly unsupported.
8. **Adherence and motivation.** Effective techniques are effortful and feel unproductive, so learners avoid them; sustaining use is a motivation and design problem as much as a cognitive one.
9. **AI-mediated learning.** New, fast-moving, and partly based on preprints; effects depend heavily on design and use; long-term and developmental effects unknown.
10. **Replication and publication bias.** Several celebrated effects have faded (disfluent fonts) or shrunk (mindset interventions). Prefer meta-analyses and replicated findings to single studies.
11. **Samples.** Much of the literature uses university students from Western, educated, industrialized, rich, and democratic populations (Henrich, Heine & Norenzayan 2010); generalization to other populations, languages, and cultures should be tested.
12. **What science cannot decide.** Which knowledge is worth learning, and why, is a values question the science of learning does not answer.

---

## 15. Integrated model: cycle, time scales, alignment matrix

### 15.1 The learning cycle

The principles act at different stages. A complete learning episode for one idea passes through these phases, often looping. Skipping a phase produces the failure shown.

| Phase | The learner's cognitive job | Principles | If skipped |
|---|---|---|---|
| 1. Orient and activate | Set a goal; activate prior knowledge; surface misconceptions; commit to a prediction | P3, P9, P23 | No anchor; low relevance; misconceptions untouched |
| 2. Present and model | Take in a concise, structured, example-based explanation sized to working memory | P2, P6, P7, P8 | Overload or misinterpretation |
| 3. Process and construct | Explain, compare, predict, elaborate, generate | P4, P5, P9, P19 | Passive exposure; fluency illusion |
| 4. Retrieve and correct | Attempt recall without looking; receive feedback | P11, P15, P22 | Illusion of knowing; errors persist |
| 5. Space and revisit | Retrieve again over growing intervals, with sleep between | P12, P16, P17 | Rapid forgetting |
| 6. Vary and interleave | Practice mixed and varied cases; discriminate confusable ideas | P13, P19 | Confusion between similar concepts; brittle schemas |
| 7. Integrate and abstract | Connect to other concepts; state the shared principle; map relations | P18, P19 | Isolated, interfering facts |
| 8. Apply and transfer | Use in new problems and contexts, with feedback; automate routines | P20, P21 | Inert knowledge |
| 9. Reflect and calibrate | Compare confidence with performance; plan next study | P22, P23 | Miscalibration; poor study choices |

### 15.2 Time scales

| Scale | What is happening | Dominant principles |
|---|---|---|
| Seconds to minutes (within a unit) | Attention, working-memory load, generation, immediate retrieval and feedback | P2, P4, P5, P6, P8, P15 |
| Hours to days | Consolidation, sleep, first spaced retrievals, error correction | P12, P15, P16 |
| Weeks to months | Repeated spaced retrieval, interleaving, cross-topic integration, spiral revisiting | P12, P13, P17, P18, P19 |
| Months to years | Schema restructuring, expertise, automaticity, durable retention | P18, P20, P21 |

### 15.3 Alignment matrix: learning goal → process → conditions

| Learning goal | Process family | Highest-leverage conditions | Common shallow substitute |
|---|---|---|---|
| Arbitrary facts, terms, codes, vocabulary | Memory and fluency | Retrieval practice with feedback; spacing; specific, unambiguous cues; discrimination of confusable items; mnemonic scaffold for first encoding | Rereading, highlighting, massed review |
| Concepts and categories | Induction and understanding | Definition plus varied examples and non-examples; contrast confusable concepts; interleaving; self-explanation | One definition and one example |
| Principles and causal models | Understanding and sense-making | Why/how explanations; analogy with explicit mapping; prediction; misconception targeting; retrieval of explanations | Statement of the rule; narrative description |
| Procedures and problem solving | Induction and fluency | Worked examples, then faded examples, then varied practice; interleaving problem types; feedback; deliberate practice; part-task drill for routines | Watching demonstrations; copying solutions |
| Integration across ideas | Understanding and induction | Comparison and relation questions; cross-topic retrieval; spiral revisiting; synthesis writing | Topic-by-topic coverage with no links |
| Transfer to new situations | All three | Varied contexts; explicit abstraction; novel problems; conditional knowledge; delayed unassisted checks | Practice only in the original context |
| Persistence and motivation | Affective and metacognitive | Competence, autonomy, relevance; achievable challenge; calibrated feedback | Praise or rewards unrelated to progress |

### 15.4 One-sentence summary

**Deep, durable, usable knowledge comes from meaningfully processing and explaining ideas in terms of what you already know, retrieving them effortfully and repeatedly across time, connecting and comparing them across varied cases, and applying them in new situations, while regularly checking what you actually know rather than what feels familiar.**

---

## 16. Glossary

| Term | Definition |
|---|---|
| **Acquisition vs retention** | Performance during learning vs durable knowledge after a delay (P1). |
| **Chunk** | A familiar unit that working memory treats as one item. |
| **Cognitive load (intrinsic, extraneous, germane)** | Working-memory demand from material complexity, from presentation design, and from schema-building processing, respectively (§4.2). |
| **Conceptual change** | Replacing or restructuring an intuitive theory with a scientifically adequate one. |
| **Consolidation** | Processes (synaptic and systems-level; sleep-dependent) that stabilize and integrate new memories. |
| **Contextual interference** | Benefit to retention and transfer from randomized rather than blocked practice, despite worse acquisition performance. |
| **Cue-dependent forgetting** | Failure to retrieve a stored memory because available cues do not match its encoding. |
| **Desirable difficulty** | A difficulty that lowers immediate performance but improves long-term retention or transfer, provided the learner can succeed with effort. |
| **Dual coding** | Processing in separate verbal and imagistic systems, yielding multiple retrieval routes. |
| **Element interactivity** | Degree to which elements of material depend on one another and must be processed together; the source of intrinsic load. |
| **Elaboration** | Relating new information to existing knowledge by adding reasons, examples, or implications. |
| **Encoding specificity** | Retrieval is best when cues at retrieval match those at encoding. |
| **Expertise reversal** | Instructional support that helps novices can hinder experts. |
| **Fan effect** | Retrieval slows as more unrelated facts attach to one concept; integration removes it. |
| **Fluency illusion** | Mistaking ease of processing for learning. |
| **Forgetting curve** | Steep early loss of memory followed by slower loss. |
| **Generation effect** | Better memory for information produced by the learner than for information read. |
| **Hypercorrection** | Higher-confidence errors are more likely corrected after feedback. |
| **ICAP** | Passive < Active < Constructive < Interactive engagement framework (Chi & Wylie 2014). |
| **Inert knowledge** | Knowledge possessed but not retrieved or applied when relevant. |
| **Interleaving** | Mixing different topics or problem types in practice. |
| **Judgment of learning (JOL)** | A learner's estimate of how well they have learned or will remember. |
| **Metacognition** | Knowledge and regulation of one's own thinking and learning. |
| **Mental model / situation model** | Internal representation of how something works or of what a text describes. |
| **Prequestion / pretest** | Questions attempted before instruction; benefits learning of targeted content when followed by feedback. |
| **Productive failure** | Problem solving before instruction, followed by consolidation, to deepen understanding. |
| **Retrieval practice** | Attempting to recall information from memory without re-exposure. |
| **Retrieval vs storage strength** | Current accessibility vs depth and interconnection of a memory (Bjork & Bjork 1992). |
| **Schema** | Abstract knowledge structure organizing experience and supporting inference. |
| **SOLO taxonomy** | Levels of understanding from unistructural to extended abstract (§3.4). |
| **Spacing effect** | Distributed practice yields better long-term retention than massed practice. |
| **Successive relearning** | Retrieving to criterion in one session and relearning in later sessions. |
| **Transfer** | Applying learning in a context different from the learning context. |
| **Worked example** | A fully solved problem with explained steps, studied before or alongside practice. |
| **Zone of proximal development** | The range of tasks a learner can do with support but not yet independently. |

---

## 17. References

Author–year pointers for traceability, listed alphabetically by first author. Journal volume and page details are omitted where not needed to locate the source. Entries marked as preprints or working papers have not been peer reviewed.

**Verification note (November 2026).** The following were spot-checked against abstracts, full texts, or reliable summaries while preparing this document: Bastani et al. (2025); Kestin et al. (2025); Contractor & Reyes (2026); Yang et al. (2021); Rowland (2014); Latimier et al. (2021); Donoghue & Hattie (2021); Brunmair & Richter (2019); Sinha & Kapur (2021); Cepeda et al. (2008); Agarwal (2019); Koedinger et al. (2015); Pan & Carpenter (2023); Murray et al. (2025); Nickow et al. (2024); Kraft (2020). All other figures are quoted from the literature as known and should be verified before formal citation. The AI-and-learning studies (§11.5) are recent, partly non-peer-reviewed, and likely to be superseded.

- Agarwal, P. K. (2019). Retrieval practice & Bloom's taxonomy: Do students need fact knowledge before higher order learning? Journal of Educational Psychology, 111.
- Ainsworth, S. (2006). DeFT: A conceptual framework for considering learning with multiple representations. Learning and Instruction, 16.
- Alfieri, L., Brooks, P. J., Aldrich, N. J., & Tenenbaum, H. R. (2011). Does discovery-based instruction enhance learning? Journal of Educational Psychology, 103.
- Alfieri, L., Nokes-Malach, T. J., & Schunn, C. D. (2013). Learning through case comparisons: A meta-analytic review. Educational Psychologist, 48.
- Anderson, J. R. (1974). Retrieval of propositional information from long-term memory. Cognitive Psychology, 6.
- Anderson, J. R. (1982). Acquisition of cognitive skill. Psychological Review, 89.
- Anderson, J. R. (1983). The Architecture of Cognition. Harvard University Press.
- Anderson, J. R., & Lebiere, C. (1998). The Atomic Components of Thought. Erlbaum.
- Anderson, J. R., & Schooler, L. J. (1991). Reflections of the environment in memory. Psychological Science, 2.
- Anderson, J. R., Reder, L. M., & Simon, H. A. (1996). Situated learning and education. Educational Researcher, 25.
- Anderson, L. W., & Krathwohl, D. R. (Eds.). (2001). A Taxonomy for Learning, Teaching, and Assessing: A Revision of Bloom's Taxonomy of Educational Objectives. Longman.
- Anderson, M. C., Bjork, R. A., & Bjork, E. L. (1994). Remembering can cause forgetting: Retrieval dynamics in long-term memory. Journal of Experimental Psychology: Learning, Memory, and Cognition, 20.
- Anderson, R. C., & Pichert, J. W. (1978). Recall of previously unrecallable information following a shift in perspective. Journal of Verbal Learning and Verbal Behavior, 17.
- Ashcraft, M. H., & Kirk, E. P. (2001). The relationships among working memory, math anxiety, and performance. Journal of Experimental Psychology: General, 130.
- Ashman, G., Kalyuga, S., & Sweller, J. (2020). Problem-solving or explicit instruction: Which should go first when element interactivity is high? Educational Psychology Review, 32.
- Ausubel, D. P. (1960). The use of advance organizers in the learning and retention of meaningful verbal material. Journal of Educational Psychology, 51.
- Baddeley, A. D., & Hitch, G. (1974). Working memory. In G. H. Bower (Ed.), The Psychology of Learning and Motivation (Vol. 8). Academic Press.
- Bandura, A. (1997). Self-Efficacy: The Exercise of Control. Freeman.
- Bangert-Drowns, R. L., Hurley, M. M., & Wilkinson, B. (2004). The effects of school-based writing-to-learn interventions on academic achievement: A meta-analysis. Review of Educational Research, 74.
- Barnett, S. M., & Ceci, S. J. (2002). When and where do we apply what we learn? A taxonomy for far transfer. Psychological Bulletin, 128.
- Bartlett, F. C. (1932). Remembering: A Study in Experimental and Social Psychology. Cambridge University Press.
- Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. (2025). Generative AI without guardrails can harm learning: Evidence from high school mathematics. Proceedings of the National Academy of Sciences, 122(26), e2422633122.
- Bellezza, F. S. (1981). Mnemonic devices: Classification, characteristics, and criteria. Review of Educational Research, 51.
- Bereiter, C., & Scardamalia, M. (1987). The Psychology of Written Composition. Erlbaum.
- Bertsch, S., Pesta, B. J., Wiscott, R., & McDaniel, M. A. (2007). The generation effect: A meta-analytic review. Memory & Cognition, 35.
- Biggs, J. (1996). Enhancing teaching through constructive alignment. Higher Education, 32.
- Biggs, J. B., & Collis, K. F. (1982). Evaluating the Quality of Learning: The SOLO Taxonomy. Academic Press.
- Bisra, K., Liu, Q., Nesbit, J. C., Salimi, F., & Winne, P. H. (2018). Inducing self-explanation: A meta-analysis. Educational Psychology Review, 30.
- Bjork, E. L., & Bjork, R. A. (2011). Making things hard on yourself, but in a good way: Creating desirable difficulties to enhance learning. In M. A. Gernsbacher et al. (Eds.), Psychology and the Real World. Worth.
- Bjork, R. A. (1994). Memory and metamemory considerations in the training of human beings. In J. Metcalfe & A. Shimamura (Eds.), Metacognition: Knowing about Knowing. MIT Press.
- Bjork, R. A., & Bjork, E. L. (1992). A new theory of disuse and an old theory of stimulus fluctuation. In A. Healy, S. Kosslyn, & R. Shiffrin (Eds.), From Learning Processes to Cognitive Processes: Essays in Honor of William K. Estes (Vol. 2). Erlbaum.
- Bjork, R. A., Dunlosky, J., & Kornell, N. (2013). Self-regulated learning: Beliefs, techniques, and illusions. Annual Review of Psychology, 64.
- Bliss, T. V. P., & Lømo, T. (1973). Long-lasting potentiation of synaptic transmission in the dentate area of the anaesthetized rabbit following stimulation of the perforant path. Journal of Physiology, 232.
- Blunt, J. R., & Karpicke, J. D. (2014). Learning with retrieval-based concept mapping. Journal of Educational Psychology, 106.
- Bower, G. H. (1970). Analysis of a mnemonic device. American Scientist, 58.
- Bower, G. H., Clark, M. C., Lesgold, A. M., & Winzenz, D. (1969). Hierarchical retrieval schemes in recall of categorized word lists. Journal of Verbal Learning and Verbal Behavior, 8.
- Bransford, J. D., & Johnson, M. K. (1972). Contextual prerequisites for understanding: Some investigations of comprehension and recall. Journal of Verbal Learning and Verbal Behavior, 11.
- Bransford, J. D., & Schwartz, D. L. (1999). Rethinking transfer: A simple proposal with multiple implications. Review of Research in Education, 24.
- Bransford, J. D., Brown, A. L., & Cocking, R. R. (Eds.). (2000). How People Learn: Brain, Mind, Experience, and School (expanded ed.). National Academy Press.
- Brown, J. S., & VanLehn, K. (1980). Repair theory: A generative theory of bugs in procedural skills. Cognitive Science, 4.
- Brown, J. S., Collins, A., & Duguid, P. (1989). Situated cognition and the culture of learning. Educational Researcher, 18.
- Bruner, J. S. (1960). The Process of Education. Harvard University Press.
- Brunmair, M., & Richter, T. (2019). Similarity matters: A meta-analysis of interleaved learning and its moderators. Psychological Bulletin, 145.
- Butler, A. C. (2010). Repeated testing produces superior transfer of learning relative to repeated studying. Journal of Experimental Psychology: Learning, Memory, and Cognition, 36.
- Butler, A. C., Karpicke, J. D., & Roediger, H. L. (2007). The effect of type and timing of feedback on learning from multiple-choice tests. Journal of Experimental Psychology: Applied, 13.
- Butler, A. C., Karpicke, J. D., & Roediger, H. L. (2008). Feedback enhances the positive effects and reduces the negative effects of multiple-choice testing. Memory & Cognition, 36.
- Butterfield, B., & Metcalfe, J. (2001). Errors committed with high confidence are hypercorrected. Journal of Experimental Psychology: Learning, Memory, and Cognition, 27.
- Carney, R. N., & Levin, J. R. (2002). Pictorial illustrations still improve students' learning from text. Educational Psychology Review, 14.
- Carpenter, S. K. (2009). Cue strength as a moderator of the testing effect: The benefits of elaborative retrieval. Journal of Experimental Psychology: Learning, Memory, and Cognition, 35.
- Carpenter, S. K., Cepeda, N. J., Rohrer, D., Kang, S. H. K., & Pashler, H. (2012). Using spacing to enhance diverse forms of learning: Review of recent research and implications for instruction. Educational Psychology Review, 24.
- Carpenter, S. K., Wilford, M. M., Kornell, N., & Mullaney, K. M. (2013). Appearances can be deceiving: Instructor fluency increases perceptions of learning without increasing actual learning. Psychonomic Bulletin & Review, 20.
- Carvalho, P. F., & Goldstone, R. L. (2015). The benefits of interleaved and blocked study: Different tasks benefit from different schedules of study. Psychonomic Bulletin & Review, 22.
- Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T., & Rohrer, D. (2006). Distributed practice in verbal recall tasks: A review and quantitative synthesis. Psychological Bulletin, 132.
- Cepeda, N. J., Vul, E., Rohrer, D., Wixted, J. T., & Pashler, H. (2008). Spacing effects in learning: A temporal ridgeline of optimal retention. Psychological Science, 19.
- Chan, J. C. K. (2009). When does retrieval induce forgetting and when does it induce facilitation? Implications for retrieval inhibition, testing effect, and text processing. Journal of Memory and Language, 61.
- Chase, W. G., & Simon, H. A. (1973). Perception in chess. Cognitive Psychology, 4.
- Chi, M. T. H. (1978). Knowledge structures and memory development. In R. S. Siegler (Ed.), Children's Thinking: What Develops? Erlbaum.
- Chi, M. T. H. (2008). Three types of conceptual change: Belief revision, mental model transformation, and categorical shift. In S. Vosniadou (Ed.), International Handbook of Research on Conceptual Change. Routledge.
- Chi, M. T. H., & Wylie, R. (2014). The ICAP framework: Linking cognitive engagement to active learning outcomes. Educational Psychologist, 49.
- Chi, M. T. H., Bassok, M., Lewis, M. W., Reimann, P., & Glaser, R. (1989). Self-explanations: How students study and use examples in learning to solve problems. Cognitive Science, 13.
- Chi, M. T. H., de Leeuw, N., Chiu, M.-H., & LaVancher, C. (1994). Eliciting self-explanations improves understanding. Cognitive Science, 18.
- Chi, M. T. H., Feltovich, P. J., & Glaser, R. (1981). Categorization and representation of physics problems by experts and novices. Cognitive Science, 5.
- Clement, J. (1993). Using bridging analogies and anchoring intuitions to deal with students' preconceptions in physics. Journal of Research in Science Teaching, 30.
- Collins, A. M., & Loftus, E. F. (1975). A spreading-activation theory of semantic processing. Psychological Review, 82.
- Collins, A., Brown, J. S., & Newman, S. E. (1989). Cognitive apprenticeship: Teaching the crafts of reading, writing, and mathematics. In L. B. Resnick (Ed.), Knowing, Learning, and Instruction: Essays in Honor of Robert Glaser. Erlbaum.
- Contractor, Z., & Reyes, G. (2026). Experimental evidence on the learning impact of generative AI (working paper). arXiv:2607.08849.
- Corbett, A. T., & Anderson, J. R. (1995). Knowledge tracing: Modeling the acquisition of procedural knowledge. User Modeling and User-Adapted Interaction, 4.
- Cowan, N. (2001). The magical number 4 in short-term memory: A reconsideration of mental storage capacity. Behavioral and Brain Sciences, 24.
- Craik, F. I. M., & Lockhart, R. S. (1972). Levels of processing: A framework for memory research. Journal of Verbal Learning and Verbal Behavior, 11.
- Craik, F. I. M., & Tulving, E. (1975). Depth of processing and the retention of words in episodic memory. Journal of Experimental Psychology: General, 104.
- Craik, F. I. M., Govoni, R., Naveh-Benjamin, M., & Anderson, N. D. (1996). The effects of divided attention on encoding and retrieval processes in human memory. Journal of Experimental Psychology: General, 125.
- Crouch, C. H., & Mazur, E. (2001). Peer instruction: Ten years of experience and results. American Journal of Physics, 69.
- D'Mello, S., & Graesser, A. (2012). Dynamics of affective states during complex learning. Learning and Instruction, 22.
- Deci, E. L., Koestner, R., & Ryan, R. M. (1999). A meta-analytic review of experiments examining the effects of extrinsic rewards on intrinsic motivation. Psychological Bulletin, 125.
- Dekker, S., Lee, N. C., Howard-Jones, P., & Jolles, J. (2012). Neuromyths in education: Prevalence and predictors of misconceptions among teachers. Frontiers in Psychology, 3.
- Deslauriers, L., McCarty, L. S., Miller, K., Callaghan, K., & Kestin, G. (2019). Measuring actual learning versus feeling of learning in response to being actively engaged in the classroom. Proceedings of the National Academy of Sciences, 116.
- Detterman, D. K. (1993). The case for the prosecution: Transfer as an epiphenomenon. In D. K. Detterman & R. J. Sternberg (Eds.), Transfer on Trial. Ablex.
- Diekelmann, S., & Born, J. (2010). The memory function of sleep. Nature Reviews Neuroscience, 11.
- Diemand-Yauman, C., Oppenheimer, D. M., & Vaughan, E. B. (2011). Fortune favors the bold (and the italicized): Effects of disfluency on educational outcomes. Cognition, 118.
- Dignath, C., & Büttner, G. (2008). Components of fostering self-regulated learning among students: A meta-analysis on intervention studies at primary and secondary school level. Metacognition and Learning, 3.
- Donker, A. S., de Boer, H., Kostons, D., Dignath van Ewijk, C. C., & van der Werf, M. P. C. (2014). Effectiveness of learning strategy instruction on academic performance: A meta-analysis. Educational Research Review, 11.
- Donoghue, G. M., & Hattie, J. A. C. (2021). A meta-analysis of ten learning techniques. Frontiers in Education, 6, 581216.
- Dunlosky, J., Rawson, K. A., Marsh, E. J., Nathan, M. J., & Willingham, D. T. (2013). Improving students' learning with effective learning techniques: Promising directions from cognitive and educational psychology. Psychological Science in the Public Interest, 14.
- Ebbinghaus, H. (1885). Über das Gedächtnis. Duncker & Humblot. (English translation: Memory: A Contribution to Experimental Psychology, 1913.)
- Eccles, J. S., & Wigfield, A. (2002). Motivational beliefs, values, and goals. Annual Review of Psychology, 53.
- Ellenbogen, J. M., Hu, P. T., Payne, J. D., Titone, D., & Walker, M. P. (2007). Human relational memory requires time and sleep. Proceedings of the National Academy of Sciences, 104.
- Entwistle, N. J., & Ramsden, P. (1983). Understanding Student Learning. Croom Helm.
- Ericsson, K. A., & Kintsch, W. (1995). Long-term working memory. Psychological Review, 102.
- Ericsson, K. A., Krampe, R. T., & Tesch-Römer, C. (1993). The role of deliberate practice in the acquisition of expert performance. Psychological Review, 100.
- Fiorella, L., & Mayer, R. E. (2013). The relative benefits of learning by teaching and teaching expectancy. Contemporary Educational Psychology, 38.
- Fiorella, L., & Mayer, R. E. (2016). Eight ways to promote generative learning. Educational Psychology Review, 28.
- Fischhoff, B. (1975). Hindsight is not equal to foresight: The effect of outcome knowledge on judgment under uncertainty. Journal of Experimental Psychology: Human Perception and Performance, 1.
- Fitts, P. M., & Posner, M. I. (1967). Human Performance. Brooks/Cole.
- Forbus, K. D., Gentner, D., & Law, K. (1995). MAC/FAC: A model of similarity-based retrieval. Cognitive Science, 19.
- Freeman, S., Eddy, S. L., McDonough, M., et al. (2014). Active learning increases student performance in science, engineering, and mathematics. Proceedings of the National Academy of Sciences, 111.
- Fyfe, E. R., McNeil, N. M., Son, J. Y., & Goldstone, R. L. (2014). Concreteness fading in mathematics and science instruction: A systematic review. Educational Psychology Review, 26.
- Geary, D. C. (2007). Educating the evolved mind: Conceptual foundations for an evolutionary educational psychology. In J. S. Carlson & J. R. Levin (Eds.), Psychological Perspectives on Contemporary Educational Issues. Information Age.
- Gentner, D. (1983). Structure-mapping: A theoretical framework for analogy. Cognitive Science, 7.
- Gentner, D., & Stevens, A. L. (Eds.). (1983). Mental Models. Erlbaum.
- Gick, M. L., & Holyoak, K. J. (1980). Analogical problem solving. Cognitive Psychology, 12.
- Gick, M. L., & Holyoak, K. J. (1983). Schema induction and analogical transfer. Cognitive Psychology, 15.
- Glenberg, A. M., Wilkinson, A. C., & Epstein, W. (1982). The illusion of knowing: Failure in the self-assessment of comprehension. Memory & Cognition, 10.
- Gobet, F., Lane, P. C. R., Croker, S., et al. (2001). Chunking mechanisms in human learning. Trends in Cognitive Sciences, 5.
- Godden, D. R., & Baddeley, A. D. (1975). Context-dependent memory in two natural environments: On land and underwater. British Journal of Psychology, 66.
- Goldstone, R. L., & Son, J. Y. (2005). The transfer of scientific principles using concrete and idealized simulations. Journal of the Learning Sciences, 14.
- Gruber, M. J., Gelman, B. D., & Ranganath, C. (2014). States of curiosity modulate hippocampus-dependent learning via the dopaminergic circuit. Neuron, 84.
- Guadagnoli, M. A., & Lee, T. D. (2004). Challenge point: A framework for conceptualizing the effects of various practice conditions in motor learning. Journal of Motor Behavior, 36.
- Hambrick, D. Z., & Engle, R. W. (2002). Effects of domain knowledge, working memory capacity, and age on cognitive performance: An investigation of the knowledge-is-power hypothesis. Cognitive Psychology, 44.
- Hartwig, M. K., & Dunlosky, J. (2012). Study strategies of college students: Are self-testing and scheduling related to achievement? Psychonomic Bulletin & Review, 19.
- Hattie, J. A. C., & Donoghue, G. M. (2016). Learning strategies: A synthesis and conceptual model. npj Science of Learning, 1, 16013.
- Hattie, J., & Timperley, H. (2007). The power of feedback. Review of Educational Research, 77.
- Hebb, D. O. (1949). The Organization of Behavior. Wiley.
- Henrich, J., Heine, S. J., & Norenzayan, A. (2010). The weirdest people in the world? Behavioral and Brain Sciences, 33.
- Hidi, S., & Renninger, K. A. (2006). The four-phase model of interest development. Educational Psychologist, 41.
- Hmelo-Silver, C. E., Duncan, R. G., & Chinn, C. A. (2007). Scaffolding and achievement in problem-based and inquiry learning: A response to Kirschner, Sweller, and Clark (2006). Educational Psychologist, 42.
- Howard-Jones, P. A. (2014). Neuroscience and education: Myths and messages. Nature Reviews Neuroscience, 15.
- Hulleman, C. S., & Harackiewicz, J. M. (2009). Promoting interest and performance in high school science classes. Science, 326.
- Hunt, R. R., & McDaniel, M. A. (1993). The enigma of organization and distinctiveness. Journal of Memory and Language, 32.
- Jenkins, J. G., & Dallenbach, K. M. (1924). Obliviscence during sleep and waking. American Journal of Psychology, 35.
- Johnson-Laird, P. N. (1983). Mental Models. Harvard University Press.
- Kalyuga, S., Ayres, P., Chandler, P., & Sweller, J. (2003). The expertise reversal effect. Educational Psychologist, 38.
- Kaminski, J. A., Sloutsky, V. M., & Heckler, A. F. (2008). The advantage of abstract examples in learning math. Science, 320.
- Kang, M. J., Hsu, M., Krajbich, I. M., et al. (2009). The wick in the candle of learning: Epistemic curiosity activates reward circuitry and enhances memory. Psychological Science, 20.
- Kapler, I. V., Weston, T., & Wiseheart, M. (2015). Spacing in a simulated undergraduate classroom: Long-term benefits for factual and higher-level learning. Learning and Instruction, 36.
- Kapur, M. (2008). Productive failure. Cognition and Instruction, 26.
- Karpicke, J. D., & Bauernschmidt, A. (2011). Spaced retrieval: Absolute spacing enhances learning regardless of relative spacing. Journal of Experimental Psychology: Learning, Memory, and Cognition, 37.
- Karpicke, J. D., & Blunt, J. R. (2011). Retrieval practice produces more learning than elaborative studying with concept mapping. Science, 331.
- Karpicke, J. D., & Roediger, H. L. (2007). Expanding retrieval practice promotes short-term retention, but equally spaced retrieval enhances long-term retention. Journal of Experimental Psychology: Learning, Memory, and Cognition, 33.
- Karpicke, J. D., & Roediger, H. L. (2008). The critical importance of retrieval for learning. Science, 319.
- Karpicke, J. D., Butler, A. C., & Roediger, H. L. (2009). Metacognitive strategies in student learning: Do students practise retrieval when they study on their own? Memory, 17.
- Kestin, G., Miller, K., Klales, A., Milbourne, T., & Ponti, G. (2025). AI tutoring outperforms in-class active learning: An RCT introducing a novel research-based design in an authentic educational setting. Scientific Reports, 15, 17458.
- Kidd, C., Piantadosi, S. T., & Aslin, R. N. (2012). The Goldilocks effect: Human infants allocate attention to visual sequences that are neither too simple nor too complex. PLoS ONE, 7.
- Kintsch, W. (1998). Comprehension: A Paradigm for Cognition. Cambridge University Press.
- Kirschner, P. A., Sweller, J., & Clark, R. E. (2006). Why minimal guidance during instruction does not work: An analysis of the failure of constructivist, discovery, problem-based, experiential, and inquiry-based teaching. Educational Psychologist, 41.
- Kluger, A. N., & DeNisi, A. (1996). The effects of feedback interventions on performance: A historical review, a meta-analysis, and a preliminary feedback intervention theory. Psychological Bulletin, 119.
- Knoblich, G., Ohlsson, S., Haider, H., & Rhenius, D. (1999). Constraint relaxation and chunk decomposition in insight problem solving. Journal of Experimental Psychology: Learning, Memory, and Cognition, 25.
- Koedinger, K. R., Corbett, A. T., & Perfetti, C. (2012). The Knowledge-Learning-Instruction framework: Bridging the science-practice chasm to enhance robust student learning. Cognitive Science, 36.
- Koedinger, K. R., Kim, J., Jia, J. Z., McLaughlin, E. A., & Bier, N. L. (2015). Learning is not a spectator sport: Doing is better than watching for learning from a MOOC. Proceedings of the Second ACM Conference on Learning @ Scale.
- Koedinger, K. R., McLaughlin, E. A., Jia, J. Z., & Bier, N. L. (2016). Is the doer effect a causal relationship? How can we tell and why it's important. Proceedings of the Sixth International Conference on Learning Analytics & Knowledge.
- Koh, A. W. L., Lee, S. C., & Lim, S. W. H. (2018). The learning benefits of teaching: A retrieval practice hypothesis. Applied Cognitive Psychology, 32.
- Koriat, A. (1997). Monitoring one's own knowledge during study: A cue-utilization approach to judgments of learning. Journal of Experimental Psychology: General, 126.
- Koriat, A., & Bjork, R. A. (2005). Illusions of competence in monitoring one's knowledge during study. Journal of Experimental Psychology: Learning, Memory, and Cognition, 31.
- Kornell, N. (2009). Optimising learning using flashcards: Spacing is more effective than cramming. Applied Cognitive Psychology, 23.
- Kornell, N., & Bjork, R. A. (2008). Learning concepts and categories: Is spacing the "enemy of induction"? Psychological Science, 19.
- Kornell, N., Bjork, R. A., & Garcia, M. A. (2011). Why tests appear to prevent forgetting: A distribution-based bifurcation model. Journal of Memory and Language, 65.
- Kornell, N., Hays, M. J., & Bjork, R. A. (2009). Unsuccessful retrieval attempts enhance subsequent learning. Journal of Experimental Psychology: Learning, Memory, and Cognition, 35.
- Kraft, M. A. (2020). Interpreting effect sizes of education interventions. Educational Researcher, 49.
- Kumaran, D., Hassabis, D., & McClelland, J. L. (2016). What learning systems do intelligent agents need? Complementary learning systems theory updated. Trends in Cognitive Sciences, 20.
- Lahl, O., Wispel, C., Willigens, B., & Pietrowsky, R. (2008). An ultra short episode of sleep is sufficient to promote declarative memory performance. Journal of Sleep Research, 17.
- Lalley, J. P., & Miller, R. H. (2007). The learning pyramid: Does it point teachers in the right direction? Education, 128.
- Latimier, A., Peyre, H., & Ramus, F. (2021). A meta-analytic review of the benefit of spacing out retrieval practice episodes on retention. Educational Psychology Review, 33.
- Linn, M. C. (2006). The knowledge integration perspective on learning and instruction. In R. K. Sawyer (Ed.), The Cambridge Handbook of the Learning Sciences. Cambridge University Press.
- Little, J. L., & Bjork, E. L. (2015). Optimizing multiple-choice tests as tools for learning. Memory & Cognition, 43.
- Loewenstein, G. (1994). The psychology of curiosity: A review and reinterpretation. Psychological Bulletin, 116.
- Loewenstein, J., Thompson, L., & Gentner, D. (1999). Analogical encoding facilitates knowledge transfer in negotiation. Psychonomic Bulletin & Review, 6.
- Logan, G. D. (1988). Toward an instance theory of automatization. Psychological Review, 95.
- Loibl, K., Roll, I., & Rummel, N. (2017). Towards a theory of when and how problem solving followed by instruction supports learning. Educational Psychology Review, 29.
- Luiten, J., Ames, W., & Ackerson, G. (1980). A meta-analysis of the effects of advance organizers on learning and retention. American Educational Research Journal, 17.
- Macnamara, B. N., Hambrick, D. Z., & Oswald, F. L. (2014). Deliberate practice and performance in music, games, sports, education, and professions: A meta-analysis. Psychological Science, 25.
- Marton, F., & Säljö, R. (1976). On qualitative differences in learning: I. Outcome and process. British Journal of Educational Psychology, 46.
- Mayer, R. E. (2004). Should there be a three-strikes rule against pure discovery learning? American Psychologist, 59.
- Mayer, R. E. (2009). Multimedia Learning (2nd ed.). Cambridge University Press. (3rd ed., 2021.)
- McCabe, D. P., & Castel, A. D. (2008). Seeing is believing: The effect of brain images on judgments of scientific reasoning. Cognition, 107.
- McClelland, J. L., McNaughton, B. L., & O'Reilly, R. C. (1995). Why there are complementary learning systems in the hippocampus and neocortex: Insights from the successes and failures of connectionist models of learning and memory. Psychological Review, 102.
- McCloskey, M. (1983). Intuitive physics. Scientific American, 248.
- McGaugh, J. L. (2004). The amygdala modulates the consolidation of memories of emotionally arousing experiences. Annual Review of Neuroscience, 27.
- McNamara, D. S., Kintsch, E., Songer, N. B., & Kintsch, W. (1996). Are good texts always better? Interactions of text coherence, background knowledge, and levels of understanding in learning from text. Cognition and Instruction, 14.
- Melby-Lervåg, M., Redick, T. S., & Hulme, C. (2016). Working memory training does not improve performance on measures of intelligence or other measures of "far transfer." Perspectives on Psychological Science, 11.
- Metcalfe, J. (2017). Learning from errors. Annual Review of Psychology, 68.
- Meyer, J. H. F., & Land, R. (2003). Threshold concepts and troublesome knowledge: Linkages to ways of thinking and practising within the disciplines (ETL Project Occasional Report 4). University of Edinburgh.
- Miller, G. A. (1956). The magical number seven, plus or minus two: Some limits on our capacity for processing information. Psychological Review, 63.
- Morris, C. D., Bransford, J. D., & Franks, J. J. (1977). Levels of processing versus transfer appropriate processing. Journal of Verbal Learning and Verbal Behavior, 16.
- Murray, E., Horner, A. J., & Göbel, S. M. (2025). A meta-analytic review of the effectiveness of spacing and retrieval practice for mathematics learning. Educational Psychology Review.
- Murre, J. M. J., & Dros, J. (2015). Replication and analysis of Ebbinghaus' forgetting curve. PLoS ONE, 10.
- Nader, K., Schafe, G. E., & LeDoux, J. E. (2000). Fear memories require protein synthesis in the amygdala for reconsolidation after retrieval. Nature, 406.
- Nathan, M. J., & Petrosino, A. (2003). Expert blind spot among preservice teachers. American Educational Research Journal, 40.
- Nelson, T. O., & Dunlosky, J. (1991). When people's judgments of learning (JOLs) are extremely accurate at predicting subsequent recall: The "delayed-JOL effect." Psychological Science, 2.
- Nelson, T. O., & Narens, L. (1990). Metamemory: A theoretical framework and new findings. Psychology of Learning and Motivation, 26.
- Nesbit, J. C., & Adesope, O. O. (2006). Learning with concept and knowledge maps: A meta-analysis. Review of Educational Research, 76.
- Nestojko, J. F., Bui, D. C., Kornell, N., & Bjork, E. L. (2014). Expecting to teach enhances learning and recall. Memory & Cognition, 42.
- Newell, A., & Rosenbloom, P. S. (1981). Mechanisms of skill acquisition and the law of practice. In J. R. Anderson (Ed.), Cognitive Skills and Their Acquisition. Erlbaum.
- Nickow, A., Oreopoulos, P., & Quan, V. (2024). The promise of tutoring for PreK-12 learning: A systematic review and meta-analysis of the experimental evidence. American Educational Research Journal, 61.
- Ohlsson, S. (1992). Information-processing explanations of insight and related phenomena. In M. T. Keane & K. J. Gilhooly (Eds.), Advances in the Psychology of Thinking (Vol. 1). Harvester Wheatsheaf.
- Paas, F. G. W. C., & van Merriënboer, J. J. G. (1994). Variability of worked examples and transfer of geometrical problem-solving skills: A cognitive-load approach. Journal of Educational Psychology, 86.
- Paivio, A. (1986). Mental Representations: A Dual Coding Approach. Oxford University Press.
- Pan, S. C., & Carpenter, S. K. (2023). Prequestioning and pretesting effects: A review of empirical research, theoretical perspectives, and implications for educational practice. Educational Psychology Review, 35, 97.
- Pan, S. C., & Rickard, T. C. (2018). Transfer of test-enhanced learning: Meta-analytic review and synthesis. Psychological Bulletin, 144.
- Pashler, H., Cepeda, N. J., Wixted, J. T., & Rohrer, D. (2005). When does feedback facilitate learning of words? Journal of Experimental Psychology: Learning, Memory, and Cognition, 31.
- Pashler, H., McDaniel, M., Rohrer, D., & Bjork, R. (2008). Learning styles: Concepts and evidence. Psychological Science in the Public Interest, 9.
- Pavlik, P. I., & Anderson, J. R. (2005). Practice and forgetting effects on vocabulary memory: An activation-based model of the spacing effect. Cognitive Science, 29.
- Pavlik, P. I., & Anderson, J. R. (2008). Using a model to compute the optimal schedule of practice. Journal of Experimental Psychology: Applied, 14.
- Pekrun, R. (2006). The control-value theory of achievement emotions: Assumptions, corollaries, and implications for educational research and practice. Educational Psychology Review, 18.
- Perkins, D. N., & Blythe, T. (1994). Putting understanding up front. Educational Leadership, 51.
- Perkins, D. N., & Salomon, G. (1988). Teaching for transfer. Educational Leadership, 46.
- Peterson, L. R., & Peterson, M. J. (1959). Short-term retention of individual verbal items. Journal of Experimental Psychology, 58.
- Pietschnig, J., Voracek, M., & Formann, A. K. (2010). Mozart effect-Shmozart effect: A meta-analysis. Intelligence, 38.
- Plihal, W., & Born, J. (1997). Effects of early and late nocturnal sleep on declarative and procedural memory. Journal of Cognitive Neuroscience, 9.
- Pollock, E., Chandler, P., & Sweller, J. (2002). Assimilating complex information. Learning and Instruction, 12.
- Posner, G. J., Strike, K. A., Hewson, P. W., & Gertzog, W. A. (1982). Accommodation of a scientific conception: Toward a theory of conceptual change. Science Education, 66.
- Pyc, M. A., & Rawson, K. A. (2009). Testing the retrieval effort hypothesis: Does greater difficulty correctly recalling information lead to higher levels of memory? Journal of Memory and Language, 60.
- Ramsden, P. (2003). Learning to Teach in Higher Education (2nd ed.). RoutledgeFalmer.
- Raugh, M. R., & Atkinson, R. C. (1975). A mnemonic method for learning a second-language vocabulary. Journal of Educational Psychology, 67.
- Raviv, L., Lupyan, G., & Green, S. C. (2022). How variability shapes learning and generalization. Trends in Cognitive Sciences, 26.
- Rawson, K. A., & Dunlosky, J. (2011). Optimizing schedules of retrieval practice for durable and efficient learning: How much is enough? Journal of Experimental Psychology: General, 140.
- Rawson, K. A., Dunlosky, J., & Sciartelli, S. M. (2013). The power of successive relearning: Improving performance on course exams and long-term retention. Educational Psychology Review, 25.
- Recht, D. R., & Leslie, L. (1988). Effect of prior knowledge on good and poor readers' memory of text. Journal of Educational Psychology, 80.
- Renkl, A. (2014). Toward an instructionally oriented theory of example-based learning. Cognitive Science, 38.
- Renkl, A., & Atkinson, R. K. (2003). Structuring the transition from example study to problem solving in cognitive skill acquisition: A cognitive load perspective. Educational Psychologist, 38.
- Renkl, A., Mandl, H., & Gruber, H. (1996). Inert knowledge: Analyses and remedies. Educational Psychologist, 31.
- Rey, G. D. (2012). A review of research and a meta-analysis of the seductive detail effect. Educational Research Review, 7.
- Rittle-Johnson, B., & Star, J. R. (2007). Does comparing solution methods facilitate conceptual and procedural knowledge? An experimental study on learning to solve equations. Journal of Educational Psychology, 99.
- Rittle-Johnson, B., Siegler, R. S., & Alibali, M. W. (2001). Developing conceptual understanding and procedural skill in mathematics: An iterative process. Journal of Educational Psychology, 93.
- Roediger, H. L., & Karpicke, J. D. (2006). Test-enhanced learning: Taking memory tests improves long-term retention. Psychological Science, 17.
- Roediger, H. L., & Marsh, E. J. (2005). The positive and negative consequences of multiple-choice testing. Journal of Experimental Psychology: Learning, Memory, and Cognition, 31.
- Rogers, T. B., Kuiper, N. A., & Kirker, W. S. (1977). Self-reference and the encoding of personal information. Journal of Personality and Social Psychology, 35.
- Rogowsky, B. A., Calhoun, B. M., & Tallal, P. (2015). Matching learning style to instructional method: Effects on comprehension. Journal of Educational Psychology, 107.
- Rohrer, D., & Taylor, K. (2006). The effects of overlearning and distributed practise on the retention of mathematics knowledge. Applied Cognitive Psychology, 20.
- Rohrer, D., & Taylor, K. (2007). The shuffling of mathematics problems improves learning. Instructional Science, 35.
- Rohrer, D., Dedrick, R. F., & Stershic, S. (2015). Interleaved practice improves mathematics learning. Journal of Educational Psychology, 107.
- Rohrer, D., Dedrick, R. F., Hartwig, M. K., & Cheung, C.-N. (2020). A randomized controlled trial of interleaved mathematics practice. Journal of Educational Psychology, 112.
- Rohrer, D., Taylor, K., Pashler, H., Wixted, J. T., & Cepeda, N. J. (2005). The effect of overlearning on long-term retention. Applied Cognitive Psychology, 19.
- Roig, M., Nordbrandt, S., Geertsen, S. S., & Nielsen, J. B. (2013). The effects of cardiovascular exercise on human memory: A review with meta-analysis. Neuroscience & Biobehavioral Reviews, 37.
- Rowland, C. A. (2014). The effect of testing versus restudy on retention: A meta-analytic review of the testing effect. Psychological Bulletin, 140.
- Rozenblit, L., & Keil, F. (2002). The misunderstood limits of folk science: An illusion of explanatory depth. Cognitive Science, 26.
- Rubinstein, J. S., Meyer, D. E., & Evans, J. E. (2001). Executive control of cognitive processes in task switching. Journal of Experimental Psychology: Human Perception and Performance, 27.
- Rumelhart, D. E., & Norman, D. A. (1978). Accretion, tuning, and restructuring: Three modes of learning. In J. W. Cotton & R. L. Klatzky (Eds.), Semantic Factors in Cognition. Erlbaum.
- Ryan, R. M., & Deci, E. L. (2000). Self-determination theory and the facilitation of intrinsic motivation, social development, and well-being. American Psychologist, 55.
- Sala, G., & Gobet, F. (2017). Does far transfer exist? Negative evidence from chess, music, and working memory training. Current Directions in Psychological Science, 26.
- Salmoni, A. W., Schmidt, R. A., & Walter, C. B. (1984). Knowledge of results and motor learning: A review and critical reappraisal. Psychological Bulletin, 95.
- Sana, F., Weston, T., & Cepeda, N. J. (2013). Laptop multitasking hinders classroom learning for both users and nearby peers. Computers & Education, 62.
- Schlichting, M. L., & Preston, A. R. (2015). Memory integration: Neural mechanisms and implications for behavior. Current Opinion in Behavioral Sciences, 1.
- Schmidt, R. A. (1975). A schema theory of discrete motor skill learning. Psychological Review, 82.
- Schmidt, R. A., & Bjork, R. A. (1992). New conceptualizations of practice: Common principles in three paradigms suggest new concepts for training. Psychological Science, 3.
- Schmidt, W. H., McKnight, C. C., & Raizen, S. A. (1997). A Splintered Vision: An Investigation of U.S. Science and Mathematics Education. Kluwer.
- Schultz, W., Dayan, P., & Montague, P. R. (1997). A neural substrate of prediction and reward. Science, 275.
- Schwartz, D. L., & Bransford, J. D. (1998). A time for telling. Cognition and Instruction, 16.
- Schwartz, D. L., & Martin, T. (2004). Inventing to prepare for future learning: The hidden efficiency of encouraging original student production in statistics instruction. Cognition and Instruction, 22.
- Scoville, W. B., & Milner, B. (1957). Loss of recent memory after bilateral hippocampal lesions. Journal of Neurology, Neurosurgery & Psychiatry, 20.
- Settles, B., & Meeder, B. (2016). A trainable spaced repetition model for language learning. Proceedings of the 54th Annual Meeting of the Association for Computational Linguistics.
- Shea, J. B., & Morgan, R. L. (1979). Contextual interference effects on the acquisition, retention, and transfer of a motor skill. Journal of Experimental Psychology: Human Learning and Memory, 5.
- Shen, J. H., & Tamkin, A. (2026). Study of AI assistance and skill formation in programming. Cited as summarized in Contractor & Reyes (2026); title not independently verified.
- Shohamy, D., & Wagner, A. D. (2008). Integrating memories in the human brain: Hippocampal-midbrain encoding of overlapping events. Neuron, 60.
- Shtulman, A., & Valcarcel, J. (2012). Scientific knowledge suppresses but does not supplant earlier intuitions. Cognition, 124.
- Shute, V. J. (2008). Focus on formative feedback. Review of Educational Research, 78.
- Simons, D. J., Boot, W. R., Charness, N., et al. (2016). Do "brain-training" programs work? Psychological Science in the Public Interest, 17.
- Sinha, T., & Kapur, M. (2021). When problem solving followed by instruction works: Evidence for productive failure. Review of Educational Research, 91.
- Sisk, V. F., Burgoyne, A. P., Sun, J., Butler, J. L., & Macnamara, B. N. (2018). To what extent and under what circumstances are growth mind-sets important to academic achievement? Two meta-analyses. Psychological Science, 29.
- Slamecka, N. J., & Graf, P. (1978). The generation effect: Delineation of a phenomenon. Journal of Experimental Psychology: Human Learning and Memory, 4.
- Smallwood, J., & Schooler, J. W. (2006). The restless mind. Psychological Bulletin, 132.
- Smith, E. E., Adams, N., & Schorr, D. (1978). Fact retrieval and the paradox of interference. Cognitive Psychology, 10.
- Smith, M. A., Roediger, H. L., & Karpicke, J. D. (2013). Covert retrieval practice benefits retention as much as overt retrieval practice. Journal of Experimental Psychology: Learning, Memory, and Cognition, 39.
- Smith, M. K., Wood, W. B., Adams, W. K., et al. (2009). Why peer discussion improves student performance on in-class concept questions. Science, 323.
- Smith, S. M., & Vela, E. (2001). Environmental context-dependent memory: A review and meta-analysis. Psychonomic Bulletin & Review, 8.
- Soderstrom, N. C., & Bjork, R. A. (2015). Learning versus performance: An integrative review. Perspectives on Psychological Science, 10.
- Spiro, R. J., Feltovich, P. J., Coulson, R. L., & Anderson, D. K. (1989). Multiple analogies for complex concepts: Antidotes for analogy-induced misconception in advanced knowledge acquisition. In S. Vosniadou & A. Ortony (Eds.), Similarity and Analogical Reasoning. Cambridge University Press.
- Stanovich, K. E. (1986). Matthew effects in reading: Some consequences of individual differences in the acquisition of literacy. Reading Research Quarterly, 21.
- Stein, B. S., & Bransford, J. D. (1979). Constraints on effective elaboration: Effects of precision and subject generation. Journal of Verbal Learning and Verbal Behavior, 18.
- Sweller, J. (1988). Cognitive load during problem solving: Effects on learning. Cognitive Science, 12.
- Sweller, J. (2010). Element interactivity and intrinsic, extraneous, and germane cognitive load. Educational Psychology Review, 22.
- Sweller, J., & Cooper, G. A. (1985). The use of worked examples as a substitute for problem solving in learning algebra. Cognition and Instruction, 2.
- Sweller, J., Ayres, P., & Kalyuga, S. (2011). Cognitive Load Theory. Springer.
- Sweller, J., van Merriënboer, J. J. G., & Paas, F. (2019). Cognitive architecture and instructional design: 20 years later. Educational Psychology Review, 31.
- Szpunar, K. K., Khan, N. Y., & Schacter, D. L. (2013). Interpolated memory tests reduce mind wandering and improve learning of online lectures. Proceedings of the National Academy of Sciences, 110.
- Tabibian, B., Upadhyay, U., De, A., et al. (2019). Enhancing human learning via spaced repetition optimization. Proceedings of the National Academy of Sciences, 116.
- Teyler, T. J., & DiScenna, P. (1986). The hippocampal memory indexing theory. Behavioral Neuroscience, 100.
- Thiede, K. W., Anderson, M. C. M., & Therriault, D. (2003). Accuracy of metacognitive monitoring affects learning of texts. Journal of Educational Psychology, 95.
- Tippett, C. D. (2010). Refutation text in science education: A review of two decades of research. International Journal of Science and Mathematics Education, 8.
- Tse, D., Langston, R. F., Kakeyama, M., et al. (2007). Schemas and memory consolidation. Science, 316.
- Tulving, E. (1972). Episodic and semantic memory. In E. Tulving & W. Donaldson (Eds.), Organization of Memory. Academic Press.
- Tulving, E., & Pearlstone, Z. (1966). Availability versus accessibility of information in memory for words. Journal of Verbal Learning and Verbal Behavior, 5.
- Tulving, E., & Thomson, D. M. (1973). Encoding specificity and retrieval processes in episodic memory. Psychological Review, 80.
- University of Maryland research team (2026). The effects of course-integrated AI tutoring on student performance and engagement: A randomized university trial (EdWorkingPaper 26-1598). Preprint; author list not independently verified.
- Van der Kleij, F. M., Feskens, R. C. W., & Eggen, T. J. H. M. (2015). Effects of feedback in a computer-based learning environment on students' learning outcomes: A meta-analysis. Review of Educational Research, 85.
- van Gog, T., & Sweller, J. (2015). Not new, but nearly forgotten: The testing effect decreases or even disappears as the complexity of learning materials increases. Educational Psychology Review, 27.
- van Kesteren, M. T. R., Ruiter, D. J., Fernández, G., & Henson, R. N. (2012). How schema and novelty augment memory formation. Trends in Neurosciences, 35.
- van Merriënboer, J. J. G., & Kirschner, P. A. (2018). Ten Steps to Complex Learning (3rd ed.). Routledge.
- Vosniadou, S., & Brewer, W. F. (1992). Mental models of the earth: A study of conceptual change in childhood. Cognitive Psychology, 24.
- Vygotsky, L. S. (1978). Mind in Society: The Development of Higher Psychological Processes. Harvard University Press.
- Walker, M. P., & Stickgold, R. (2006). Sleep, memory, and plasticity. Annual Review of Psychology, 57.
- Wang, A. Y., & Thomas, M. H. (1995). Effect of keywords on long-term retention: Help or hindrance? Journal of Educational Psychology, 87.
- Weisberg, D. S., Keil, F. C., Goodstein, J., Rawson, E., & Gray, J. R. (2008). The seductive allure of neuroscience explanations. Journal of Cognitive Neuroscience, 20.
- White, R., & Gunstone, R. (1992). Probing Understanding. Falmer Press.
- Whitehead, A. N. (1929). The Aims of Education and Other Essays. Macmillan.
- Wiley, J., & Voss, J. F. (1999). Constructing arguments from multiple sources: Tasks that promote understanding and not just memory for text. Journal of Educational Psychology, 91.
- Willingham, D. T. (2009). Why Don't Students Like School? Jossey-Bass.
- Willingham, D. T., Hughes, E. M., & Dobolyi, D. G. (2015). The scientific status of learning styles theories. Teaching of Psychology, 42.
- Wilson, R. C., Shenhav, A., Straccia, M., & Cohen, J. D. (2019). The Eighty Five Percent Rule for optimal learning. Nature Communications, 10.
- Wisniewski, B., Zierer, K., & Hattie, J. (2020). The power of feedback revisited: A meta-analysis of educational feedback research. Frontiers in Psychology, 10.
- Wixted, J. T., & Carpenter, S. K. (2007). The Wickelgren power law and the Ebbinghaus savings function. Psychological Science, 18.
- Wixted, J. T., & Ebbesen, E. B. (1991). On the form of forgetting. Psychological Science, 2.
- Woloshyn, V. E., Pressley, M., & Schneider, W. (1992). Elaborative-interrogation and prior-knowledge effects on learning of facts. Journal of Educational Psychology, 84.
- Wood, D., Bruner, J. S., & Ross, G. (1976). The role of tutoring in problem solving. Journal of Child Psychology and Psychiatry, 17.
- Xie, H., Zhou, Z., & Liu, Q. (2018). Null effects of perceptual disfluency on learning outcomes in a text-based educational context: A meta-analysis. Educational Psychology Review, 30.
- Yang, C., Luo, L., Vadillo, M. A., Yu, R., & Shanks, D. R. (2021). Testing (quizzing) boosts classroom learning: A systematic and meta-analytic review. Psychological Bulletin, 147.
- Ye, J., Su, J., & Cao, Y. (2022). A stochastic shortest path algorithm for optimizing spaced repetition scheduling. Proceedings of the 28th ACM SIGKDD Conference on Knowledge Discovery and Data Mining.
- Yeager, D. S., Hanselman, P., Walton, G. M., et al. (2019). A national experiment reveals where a growth mindset improves achievement. Nature, 573.
- Yeo, D. J., & Fazio, L. K. (2019). The optimal learning strategy depends on learning goals and processes: Retrieval practice versus worked examples. Journal of Educational Psychology, 111.
- Yoo, S.-S., Hu, P. T., Gujar, N., Jolesz, F. A., & Walker, M. P. (2007). A deficit in the ability to form new human memories without sleep. Nature Neuroscience, 10.
- Zeithamova, D., & Preston, A. R. (2010). Flexible memories: Differential roles for medial temporal lobe and prefrontal cortex in cross-episode binding. Journal of Neuroscience, 30.
- Zimmerman, B. J. (2002). Becoming a self-regulated learner: An overview. Theory Into Practice, 41.
