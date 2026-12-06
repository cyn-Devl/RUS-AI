# Android on-device inference

RUS uses ONNX Runtime for React Native to execute its own exported model locally on Android. The app does not send prompts to an external AI provider.

## Model files required

Publish these three files at stable HTTPS URLs:

- `rus-model.onnx` — exported model graph.
- `tokenizer.json` — tokenizer paired with that exact checkpoint.
- `rus-model.json` — manifest emitted by `python -m rus_model.export_onnx`.

The model and tokenizer must come from the same training run. Do not mix files from different checkpoints.

## Configure the Android build

Add these GitHub Actions repository variables under **RUS-AI → Settings → Secrets and variables → Actions → Variables**:

- `RUS_MODEL_URL`
- `RUS_TOKENIZER_URL`
- `RUS_MANIFEST_URL`

Each value must be a public HTTPS download URL. The Android workflow maps them to the Expo public environment variables used by the app. These URLs are embedded in the app bundle, so they must not contain private credentials or signed secrets.

If the variables are absent, the app still builds, but it clearly reports that the model package has not been configured. It will not invent an AI reply.

## Runtime behavior

- The model is downloaded once into the app's private document storage.
- ONNX Runtime loads the model from its local file path.
- The matching tokenizer converts text to and from the model's byte-level BPE tokens.
- Inference runs on the device using the CPU execution provider.
- User and assistant messages continue to be saved in the signed-in user's Supabase conversation.

The current training prototype is small and its generated text has not yet passed quality evaluation. Treat this integration as an engineering preview until the model has been retrained on a much larger, reviewed corpus and its responses have been evaluated. A working ONNX session does not mean the assistant is already reliable.
