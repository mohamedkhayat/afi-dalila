# Licences and cost: language models, training data, Brain tools (BNF12, story 112)

The models run on our own GPU through llama-swap; nothing is sent to an external API. Cost: none beyond the machine.
Training data: commercially usable licences only (SPEC « Derja data »); non-commercial sets are for evaluation at most.

| What | Used for | Licence | Cost |
|---|---|---|---|
| Gemma 4 31B (`google/gemma-4-31B-it`), served as `gemma4-31b` | the agent (Dalila), teacher and filter for the 12B, cahier reading (vision) | Apache-2.0 | free |
| Gemma 4 12B (`google/gemma-4-12B-it`, Unsloth copy `unsloth/gemma-4-12b-it`) | the distilled model (ADR 0002), only if it passes the gate | Apache-2.0 | free |
| `d1-3b` | relevance judge on a sample of answers | see the model card on mohamed-pc's llama-swap config | free |
| Unsloth, TRL, Transformers, PyTorch | QLoRA fine-tuning of the 12B | Apache-2.0 (Unsloth, TRL, Transformers), BSD-3-Clause (PyTorch) | free |
| llama.cpp / llama-swap | serving | MIT | free |
| rdflib, owlready2 (HermiT) | ontology, Turtle export, consistency check | BSD-3-Clause / LGPL-3.0 (library, unmodified) | free |
| `Syrinesmati/tunisian-question-response-dataset` | derja Q&A for the 12B (filtered by the 31B) | CC-BY-4.0 | free |
| `tunis-ai/tunisian-msa-parallel-corpus-evaluated` | derja ↔ standard Arabic pairs for the 12B | CC-BY-4.0 | free |
| `CohereLabs/aya_dataset` (arb, ary, fra, eng, deu, tur) | standard Arabic, Moroccan, French, English, German, Turkish instructions for the 12B | Apache-2.0 | free |
| Traces of Dalila's own agent (generated questions, real tools) | tool use and replies in every language for the 12B; no holder, no personal data, golden questions excluded | ours | free |
| poppler (`pdftocairo`), dev only | scan pages in the zone-rule check page (`scripts/team_tools.py`) | GPL-2.0 (separate program, not shipped) | free |
