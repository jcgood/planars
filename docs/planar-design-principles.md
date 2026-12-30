# Planar design principles

_Generated from `schemas/planar.yaml` by `render_planar_principles.py`; do not edit by hand. To change a sentence, change planar.yaml (and log it with `python -m coding log-change`)._

## Principles

### A planar is a sequence of positions

A planar structure lists, left to right, the positions of the domain being studied (for a verbal planar, the verb and what can occur around it), and for each position the elements that can fill it. One position, the keystone (v:verbstem), anchors every span the analyses compute.

**Why:** Every diagnostic is coded element by element against the same positions, so the spans different diagnostics yield can be compared position by position (Tallman, Auderset & Uchihara 2024).

**Status:** settled

### A variably ordered element has a position at each place it can occur

When an element can occur in more than one place in the order, the planar gives it a position at each attested place (a "maximal" planar): English "not" at v:neg1 to v:neg4, the Chichewa reciprocal -an before the Causative (v:recp1) as well as after the Applicative (v:recp). The copies are the same element, spelled the same way. Each added position cites its evidence in Notes.

**Why:** With element coding, the only way the tooling sees a permutation is one element occurring in two positions, or two elements sharing a Zone: nonpermutability's pair sheet is built from exactly those elements. A place an element can occur that has no position never reaches the coding. (Jeff and Adam, discussing how a span-based coding becomes an element coding.)

**Costs:** The planar then carries a nonpermutability result that every other diagnostic is coded against, so the evidence for each added position belongs in its Notes. Every class asks about the added positions, and spans counted in positions grow with how maximal a planar is, which a comparison across languages using span size has to allow for.

**Status:** draft (Jeff, 2026-12-29; to work through with Adam)

### An element is its form, unless a morpheme label says otherwise

Elements with the same spelling are the same element, wherever they occur. Different morphemes that share a form are told apart with a morpheme label giving each one's conventional gloss (see morpheme labels).

**Why:** Which elements are the same is what nonpermutability and the pair sheets read, so it has to be explicit: a repeated spelling means a repeated element, and nothing else does.

**Status:** settled (Jeff, 2026-12-29)

### Position types and class types

Each position is a Slot or a Zone, and its elements are a list, an open class or mixed (see Position_Type and Class_Type for what each means).

**Why:** Nonpermutability reads Position_Type, and the sheets and checks read Class_Type to know how a position's elements are written.

**Status:** settled, except what a Zone means (#343)

## Positions

The keystone is the position named `v:verbstem`.

### Position_Type

- **Zone:** A position whose elements may be variably ordered among themselves. Nonpermutability never counts a Zone as strictly non-permutable, and elements sharing a Zone are candidates for its pair sheet. Kept loosely defined for now: some planars also call a position a zone when it can hold several elements at once in a fixed order (Chichewa's tense-aspect markers). Open question, #343.
- **Slot:** A fixed place in the order, holding one element at a time.

### Class_Type

- **list:** An exhaustive enumeration of morphemes or forms, of any size (including a single element: there's no minimum count). Elements are lower-case orthographic or transcribed representations. Example: "-ed, -s, -ing".
- **open:** A position occupied by an open or semi-open class. Elements are ALL CAPS category labels, optionally refined with brace notation. Lower-case items may appear alongside ALL CAPS labels as shorthand for "additional closed-class items not listed". Example: "NP{S,A}, CONJUNCT, tso".
- **mixed:** A position that genuinely accepts, as true alternatives in the same slot, either an open or productive category (an ALL CAPS label) or one or more items from an exhaustively enumerated closed lexical paradigm (lower-case, nothing left unlisted). Distinct from open's lower-case shorthand, which implies a partial, unlisted sample: mixed's lower-case items are the complete set. No ALL CAPS convention is enforced on either form. Use it only when the closed set is genuinely exhaustive; if it's a representative sample with more unlisted members, use open. Introduced for #270 (English v:npsubj1 and v:obj-part: NP alongside the complete pronoun paradigm). Degrees of mixedness are deliberately not tracked yet. Example: "NP{S,A}, I, you, he, she, it, we, they".

## Elements

### The columns every annotation tab starts with

- **Element:** A terminal component of a planar structure: a morph, another planar structure, or a well-defined subspan of a planar structure. Elements occupy positions. Elements with leading or trailing hyphens are wrapped in brackets (e.g. [-ed]) to prevent misinterpretation by spreadsheet software.
- **Position_Name:** The label for the position in the planar structure. Positions in the verbal domain are prefixed with "v:". The special value "v:verbstem" marks the keystone position (see schemas/terms.yaml).
- **Position_Number:** Integer index of the position in the planar structure. Lower numbers are further left; higher numbers are further right. The keystone (v:verbstem) anchors all span computations.

### Telling apart different morphemes with the same form

An element is its form, so the same form in two positions is one element that occurs in both (English "not" at v:neg1 to v:neg4), which is what nonpermutability and the pair sheets read as variable ordering. When the same form is two different morphemes (homophones), end each with a morpheme label in square brackets, the morpheme's conventional gloss: Chichewa agreement marker ku-[2ndOBJ/15/17] and tense-aspect ku-[PROG] (progressive). The labelled elements are then different elements everywhere. Homophony is not syncretism: the biuniqueness analysis never compares the two (Jeff, 2026-12-29).

**Why a gloss:** The label names the morpheme, not the position: one label per morpheme, the same in every position it occurs in, and like position names a mnemonic (Jeff, 2026-12-29, replacing position names in brackets used earlier that day; called a "tag" until the same day). In a maximal planar one morpheme can occupy several positions (see the principle on variably ordered elements), and a label naming the position would make the copies two elements and hide the permutation. A form shared by several agreement positions has one label listing all its glosses there: Chichewa subject and object marker mu-[2ndPLSBJ/1OBJ/18].

**How to write one:** One label, at the end, after the form, with no space: ku-[PROG]. Write the gloss as in an interlinear gloss (Leipzig Glossing Rules abbreviations, Bantu noun classes as numbers). Sheets show the form bracketed as usual and the label after it: [ku-][PROG].

**Consistency:** A form labelled anywhere must be labelled everywhere it appears (an error otherwise), so no unlabelled copy is left to read as the same element. The same label in two positions means the same morpheme in both; the same form with two different labels means two homophones, and nothing else declares them. A slip in a label can therefore pass as a homophone, which is accepted: homophony is not a constituency concern (Jeff, 2026-12-29). #345 plans warnings that catch some slips.

**Within a position:** A form's meanings in one position are one element whose label joins their glosses with slashes: Chichewa subject a-[1SBJ/2SBJ/6SBJ], ti-[1stPL/13]. Splitting them would build homophony into the planar where vagueness suffices, and would hide deviations from biuniqueness the analysis should find. A meaning that combines with a piece in another position does not need a split: Chichewa object ku-[2ndOBJ/15/17] is one element although only its second person reading occurs with -ni at v:2pl, because that extended exponence is coded on the element's row (co_exponents) and its span is the same (Jeff, 2026-12-29). The slashes are a mnemonic too, but they record an analysis: a slash-joined label is one morpheme whose meaning is vague across those values, never homophones. Homophones are different morphemes that share a form, so each is its own element with its own label (agreement ku-[2ndOBJ/15/17], tense-aspect ku-[PROG]). This may treat more of a paradigm as vague than an analysis of the language would, which a constituency project can accept, since the basic facts are similar either way (Jeff, 2026-12-29).

**Gloss style:** Write person as 1st and 2nd (1stSG, 2ndPL, 2ndOBJ) so it is never read as a noun class (1, 2). A label shared by several positions adds the function (SBJ, OBJ) only to a value whose form differs between them: Chichewa mu-[2ndPLSBJ/1OBJ/18], since 2ndPL subject is mu- but object ku-, and class 1 object is mu- but subject a-; ti-[1stPL/13] has the same form in both, so no function.

**Mnemonic only:** A morpheme label is identity and nothing more: the tooling matches labels but never reads what they say. What a form means (its syncretism, its allomorphs) is annotated, in the biuniqueness elements tab, not read from its label, so the same fact is never recorded in two places (Jeff, 2026-12-29). A label and the annotation can still be checked against each other, as warnings (#345): a slash-joined label says the form is vague across several values, so its syncretism answer should list several meanings.

**Status:** One label per morpheme across positions, conventional glosses slash-joined for vagueness; homophones are separate elements (Jeff, 2026-12-29).

### Category labels and forms

A token (brace-enclosed role suffix stripped, e.g. the "{S,A}" in "NP{S,A}") is a category-label CANDIDATE if every cased character in it is uppercase, tested with Python's Unicode-aware str.isupper() — never an ASCII-only [A-Z] regex/character class, since formatives annotated for future languages may use non-ASCII orthographies (e.g. Cyrillic, Devanagari, IPA) and must not be miscategorized because a check assumed Latin letters. A category-label candidate MUST have a matching `label` entry with an explicit `element_type` under standard_labels above (phrase_types, adverb_scope_labels, or other_labels) — if it does not, classification is "unknown", which validate_planar.py treats as an error requiring the coordinator to register the label, not something to guess about. A token that is not a category-label candidate (i.e. not all-uppercase, in any script) is always "formative".

Ordinary lexical formatives that are conventionally capitalized in their language's orthography despite not being category labels, so they would otherwise wrongly test as ALL-CAPS category-label candidates under the typography_rule above (e.g. English "I" is a single uppercase letter but is the 1sg pronoun, not a code). Listed here explicitly, per language, rather than handled by a length or frequency heuristic.

- `I` (stan1293): 1sg pronoun; capitalized by English orthographic convention only.

### Standard labels

Canonical ALL CAPS category labels analogous to the Leipzig Glossing Rules. Use these wherever applicable for cross-language consistency. Language-specific labels are permitted but should be documented here when reused.

#### Phrase types

| Label | Meaning |
|---|---|
| `NP` | Noun phrase (any grammatical role unless further specified in braces) |
| `PP` | Adpositional phrase (prepositional or postpositional) |
| `S` | Clause / sentence |
| `AP` | Adjective phrase |
| `ADVP` | Adverb phrase (when scope is unspecified; prefer AD-S / AD-VP / AD-V when scope is known) |
| `VP` | Verb phrase |

#### Adverb scope labels

Project-specific labels for adverb positions classified by their scope of modification. Use a hyphen to separate the AD prefix from the scope domain letter.

| Label | Meaning |
|---|---|
| `AD-S` | Sentence-scoped adverb (modifies the entire clause) |
| `AD-VP` | VP-scoped adverb (modifies the verb phrase) |
| `AD-V` | V-scoped adverb (modifies the verb stem only) |

#### Other labels

| Label | Meaning |
|---|---|
| `PRON` | Pronoun |
| `CONJUNCT` | Coordinating conjunction or conjunct (use when the full list is open-ended) |
| `QWORDS` | Question words / wh-words (interrogative expressions) |
| `INTERROGATIVES` | Constituent interrogatives (arao1248-specific synonym of QWORDS; kept as its own label since it's already in committed annotation data) |
| `ADVERBIALS` | Adverbial elements, scope unspecified (arao1248-specific; see AD-S/AD-VP/AD-V for scope-marked equivalents) |
| `VERBPART` | Verbal particle |
| `KEYSTONE` | Reserved. Marks the v:verbstem position in the Elements column. |

#### Role labels (inside braces)

Labels used inside braces to restrict a phrase-type label to specific grammatical roles. Example: NP{S,A} = NPs in subject or agent role. Note: S used as a role label (subject) is distinct from S as a phrase type (clause) — context (braces vs. standalone) disambiguates.

| Label | Meaning |
|---|---|
| `S` | Subject |
| `A` | Agent (transitive subject) |
| `P` | Patient (transitive object) |
| `T` | Theme |
| `R` | Recipient / Goal |
| `O` | Object (when A/P distinction is not made) |
