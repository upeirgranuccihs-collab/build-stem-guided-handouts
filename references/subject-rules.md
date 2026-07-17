# Subject-Specific Rules

## Mathematics

For every definition, formula, and transformation, check:

- domain and parameter range;
- denominator nonzero;
- radicand and logarithm restrictions;
- equivalence of each transformation;
- equality or extremum conditions;
- endpoints, zero cases, and degenerate figures;
- whether the selected notation preserves direction and reference point.

Present natural language, symbolic language, and graph or diagram language as translations of the same idea.

Use this minimum solution audit:

1. Solve independently from the stem.
2. Substitute the result back or test it on a second representation.
3. Check special values and boundary cases.
4. Confirm that no hidden condition was used without being stated.
5. Compare the student and teacher stems by normalized hash.

For geometry and vectors, verify every endpoint, direction, orientation, and diagram label. Do not infer a figure property from visual appearance alone.

## Physics

Before substitution, require:

- research object or system;
- process and time interval;
- reference frame;
- positive direction;
- applicable law and conditions.

Check vectors, units, significant assumptions, graph slope or area meaning, limiting cases, conservation conditions, and numerical magnitude.

For experiments, separate purpose, principle, apparatus, measured quantities, procedure, data processing, errors, and safety.

Use dimensional analysis as a verification method, not as the primary teaching route when the student lacks formula meaning.

## Chemistry

For every chemical statement, connect:

- macroscopic observation;
- microscopic particles and changes;
- symbolic equation, formula, or quantitative relationship.

Verify:

- atom, charge, and electron conservation;
- reaction conditions, physical states, gas or precipitate symbols, and reversible arrows;
- limiting and excess reagents;
- units, signs, stoichiometric ratios, and significant assumptions;
- whether the phenomenon supports the stated conclusion;
- whether the magnitude is experimentally plausible.

For equilibrium and solution calculations, state temperature assumptions and distinguish concentration from amount. For electrochemistry, audit electrode polarity, oxidation or reduction, electron flow, ion migration, and total-reaction consistency.

## Chemistry experiment safety gate

Set `internal.experimental_content` explicitly. If true, create one or more `experiments` records and classify each record with both a mode and safety class.

Allowed modes:

- `student-micro`: student operation at micro scale;
- `teacher-demonstration`: supervised demonstration in an equipped location;
- `official-video-data`: official video, supplied observations, or verified data only;
- `formal-lab-only`: the original operation may occur only in a formal laboratory.

Allowed safety classes:

- `low`: low-hazard and compatible with a supervised micro experiment;
- `controlled`: requires school-laboratory controls, PPE, labeling, and waste collection;
- `formal-lab-only`: requires formal ventilation, apparatus, or professional handling;
- `prohibited-residential`: never reproduce in a residential tutoring setting.

The `experiments` record must state purpose, setting, student-operation flag, hazards, PPE, waste plan, replacement evidence and limitations, and source IDs. Residential tutoring permits only `low` safety class. A student-operated record must use `student-micro` and list PPE.

Mode and setting must agree: `official-video-data` uses `video-or-data`; `formal-lab-only` uses `formal-laboratory`; a `teacher-demonstration` cannot be assigned to `residential-tutoring`. High-risk reagents or operations must disable student operation, use `official-video-data` or `formal-lab-only`, and use safety class `formal-lab-only` or `prohibited-residential`.

Do not reproduce textbook concentrations in a residential tutoring setting merely because they appear in a textbook. Experiments involving concentrated acids or bases, chromium(VI), nitrogen dioxide, chlorine, heavy-metal waste, high pressure, open flame, or unknown plating solutions must be moved to a formal laboratory or replaced by verified video/data.

For a replacement, record:

1. the original experiment purpose;
2. the evidence the replacement supplies;
3. what the replacement cannot prove;
4. hazards and waste route.

Safety identification questions must reach full accuracy before student operation.
