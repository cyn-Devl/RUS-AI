# RUS Neural API deployment

This container runs the **RUS-owned Transformer** in `rus_model`. It does not call an external AI provider.

## Required model files

The API intentionally starts without a model and reports `neural_ready: false` until both matching files exist:

- `checkpoints/rus-small.pt`
- `checkpoints/tokenizer.json`

These must be a compatible checkpoint/tokenizer pair produced by this repository's current training code. Do not substitute a random checkpoint or a tokenizer from another run.

## Deploy as a container

Build with:

```sh
docker build -f Dockerfile.neural -t rus-neural-api .
```

Run with the checkpoint directory mounted:

```sh
docker run --rm -p 7860:7860 \
  -e RUS_API_TOKEN="replace-with-a-long-random-secret" \
  -v "$PWD/checkpoints:/app/checkpoints:ro" \
  rus-neural-api
```

The server listens on the platform-provided `PORT` (7860 by default).

## Configure the RUS Android build

Set these Expo build environment variables:

- `EXPO_PUBLIC_RUS_API_URL`: the HTTPS base URL of the deployed API (no trailing slash).
- `EXPO_PUBLIC_RUS_API_TOKEN`: the same bearer token configured as `RUS_API_TOKEN` on the server.

Add both values as GitHub repository Actions secrets named `EXPO_PUBLIC_RUS_API_URL` and `EXPO_PUBLIC_RUS_API_TOKEN`. The Android workflow now checks that both are present and injects them into the app bundle. Then build a new APK. An already-installed APK does not receive these settings or code changes.

**Security note:** Expo public environment variables are bundled into the app and can be extracted. This bearer token is suitable only for a private prototype with limited access. Before a public release, put user authentication and rate limiting in front of the neural service rather than relying on a shared app-embedded secret.

## Verify before connecting the app

- `GET /health` should return `checkpoint_present: true`, `tokenizer_present: true`, and `neural_ready: true`.
- `POST /chat` requires `Authorization: Bearer <RUS_API_TOKEN>` and a JSON body containing a non-empty `history` whose last role is `user`.

A successful HTTP health check alone is not proof of model quality. Review real generated conversations and the benchmark before calling the model release-ready.
