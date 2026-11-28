# One distilled Gemma 4 12B for both projects, the 31B as fallback

Both apps (Dalila and the procurement assistant) are built and demoed on `gemma4-31b` (llama-swap, `google/gemma-4-31B-it`), model name in config. The 31B is then used as a teacher: from H1 it cleans existing derja and arabizi datasets and generates language data (Tunisian in Arabic script, arabizi and code-switched with French, paired with MSA and French); after each project's H14 merge it runs both full agents, with their real tools, on generated questions, and only traces that pass automatic checks are kept (every figure from a tool result, tags preserved, the right tool, the asker's language and script, no confidential data). One LoRA on `google/gemma-4-12B-it` is trained on the mix (H15–H18), merged and served as one model.

At H18–H19 the 12B replaces the 31B in both apps only if it reaches about 90 % of the 31B on Dalila's derja test set and on Project 2's grid questions, with 100 % of figures and tags preserved. Otherwise both demos run on the 31B and the pitch shows the measurement.

Why: a 12B in Q4 fits where a 31B cannot (AFI's server has 16 GB of RAM and no GPU; our 5090 is shared by two projects), and the card stays free for development until H14 instead of being held by training from H3. The traces teach behaviour (which tool, how to say it in derja), never prices or availability, so BNF1 holds.

Language scope: MSA, French and Tunisian in all its forms (Arabic script, arabizi, code-switching) are the targets for data and evaluation. Algerian, Libyan, English, German and Turkish get Gemma's native ability only, with no data or tuning of ours.

Confidentiality reaches the weights: Project 2 traces use synthetic dossiers only (no tracker supplier or amount); Project 1 traces never contain a lot holder (`LOT_PROMOTEUR`) or personal data.
