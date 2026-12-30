# English short-clip ASR outlier — diagnosis

Fixture: `m1/fixtures/speech/fleurs_en_us_02.wav`, 4.14 s, FLEURS `en_us` validation.

Reference transcript:
> "then lakkha singh took the lead in singing the bhajans"

| Engine / model | WER | CER | Hypothesis |
| --- | --- | --- | --- |
| faster-whisper base (int8) | 0.800 | 0.500 | "Then lock a scene to delete and scene the passions." |
| faster-whisper small (int8) | 0.600 | 0.2037 | "Then like a sing to the lead and singing the basjams" |
| whisper.cpp base-q5_1 | 0.800 | 0.463 | "Then lock us in to delete and syncing the passions." |
| whisper.cpp small-q5_1 | 0.400 | 0.2222 | "Then Laka Singh to the lead and singing the Pashtuns." |

## Diagnosis

The failure is concentrated in rare Indic proper nouns and terms (`Lakkha Singh`, `bhajans`) inside a 4.14 s clip. Every tested model substitutes phonetically similar common English words; no engine is uniquely broken. Larger `small` models approximately halve character error (0.20–0.22 vs 0.46–0.50), confirming vocabulary/capacity rather than decoding failure.

## Product mitigation (M2)

1. Manual caption editing is a first-class stage (`zkr caption edit/split/merge/drop/keep`), with undo and render invalidation — fixed text can always be corrected before rendering.
2. `FasterWhisperAdapter` accepts an optional user-supplied `initial_prompt` for domain-specific names/terms, stored in `project.json`, never injected automatically from external services.
3. M2 acceptance reports per-language CER honestly on FLEURS clean speech and does not extrapolate to spontaneous speech or rare names.
