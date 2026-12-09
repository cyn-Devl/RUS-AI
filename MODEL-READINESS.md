# RUS model readiness and v0.0.4 release gate

RUS v0.0.3 remains the current release. v0.0.4 is development-only until every gate in this document is demonstrated with evidence.

## Current honest status

- The app chat preview currently uses deterministic offline reply logic; it is not connected to the trained neural model.
- The neural network is an experimental decoder-only Transformer trained from random initialization. Its development architecture has been increased to 256 hidden width, 8 layers, 8 heads, 1,024-token context, and 6,842,880 parameters; this is a capacity increase, not evidence of improved answer quality.
- The checked-in original raw corpus is about 97 KB. The manual training workflow now imports a filtered English subset of the Apache-2.0 OpenAssistant OASST1 dataset before corpus preparation. Each training run records final corpus bytes, training/validation tokens, document counts, and hashes. The filtered dataset still requires human review, and its presence does not establish general assistant capability.
- Passing tokenizer, training-pipeline, or model-configuration tests proves that code paths execute. It does not prove that generated answers are coherent, accurate, or useful.
- The evaluation script writes 62 held-out benchmark completions for human review, including algebra, biology, chemistry, physics, Earth science, history, civics, social studies, economics, JAG-style career readiness, and multi-turn follow-up continuity.
- The output gate rejects empty, extremely short, highly repetitive, or malformed text. It also checks selected unambiguous benchmark answers for required facts (such as arithmetic results, science vocabulary, and government branches), and the training workflow now generates a two-turn neural conversation that must contain at least two readable, context-relevant assistant responses about a Python learning follow-up. These checks catch specific failures; they do not grade every answer, prove broad reasoning, or replace human review.
- An additional original curriculum file teaches multi-turn conversational continuity, beginner Python, paragraph and essay structure, grammar, revision, summaries, source evaluation, uncertainty, and career-readiness examples. It is registered in the source manifest.

## Required work before v0.0.4

### 1. Training data

- Build a substantially larger, varied corpus from original, public-domain, or explicitly licensed material.
- Keep a source manifest with provenance and permissions for every source.
- Remove duplicates, corrupted text, private information, secrets, and unsafe or low-quality material.
- Split by source/document before training so near-duplicate passages cannot leak between train, validation, and test sets.
- Record corpus size, source counts, token counts, split hashes, tokenizer version, and dataset revision for every run.
- Never treat user chats as training data by default.

### 2. Model and training

- Select model size and context length based on realistic compute and Android memory/latency limits.
- Train from random initialization only on the approved corpus; do not quietly load another provider's pretrained model or call another AI API.
- Track training and validation loss, actual training sequence length, parameter count, checkpoint provenance, and reproducibility.
- Inspect generated samples at multiple checkpoints. A falling loss alone is not proof of useful language ability.
- Compare tokenizer and architecture changes using the same held-out benchmark.

### 3. Capability evaluation

Maintain a fixed, held-out 62-prompt evaluation set with independently written examples covering:

- Natural English, grammar, and clear explanations
- Mathematics and algebra
- Biology, chemistry, physics, and Earth science
- History, civics, geography, social studies, and economics
- JAG-style career and workplace readiness
- Multi-turn conversation and follow-up references
- Summarization and rewriting without changing meaning
- Structured writing (paragraphs, essays, plans, and messages)
- Basic arithmetic and multi-step reasoning
- Coding explanations and simple debugging
- General knowledge with explicit uncertainty when evidence is missing
- Instruction following, refusal behavior, and safe handling of risky requests

For every model candidate:

- Save the exact prompt, generated answer, model/checkpoint hash, decoding settings, and evaluation date.
- Score correctness, relevance, coherence, instruction-following, and unsupported claims using a documented rubric.
- Have a human review samples; automated format and selected fact checks alone are insufficient.
- Compare against the previous candidate and investigate regressions.
- Do not use training examples as proof of generalization.

### 4. App integration and reliability

Only after a model candidate passes capability evaluation:

- Integrate local inference behind a lazy-loaded runtime so model initialization cannot crash app startup.
- Verify tokenizer/checkpoint compatibility and inference parity.
- Test cold start, repeated turns, long conversations, low-memory behavior, offline behavior, and recovery from model-load failures.
- Verify the model actually produces the displayed answer; the scripted preview must not masquerade as neural inference.
- Perform real-device testing on supported Android hardware.

### 5. Release decision

Do not create a v0.0.4 release APK or publish v0.0.4 until:

- The model's evaluated capabilities meet the published product claims.
- The app is genuinely connected to the evaluated model.
- All required automated checks pass.
- Human review finds no release-blocking quality or safety regressions.
- Real-device tests pass and the release artifact is verified.

No finite test suite can prove that an assistant can answer literally everything. Release claims must describe demonstrated capabilities and limitations honestly.

## Current development rule

Pull requests may run lightweight code, model-pipeline, and evaluation checks. APK generation is held behind manual dispatch or the exact `v0.0.4` tag and must not be triggered until the release gate above is met.
