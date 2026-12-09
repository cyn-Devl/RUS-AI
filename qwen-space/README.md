---
title: RUS Qwen Engine
emoji: 🧠
colorFrom: blue
colorTo: purple
sdk: gradio
sdk_version: 5.49.0
app_file: app.py
pinned: false
---

# RUS Qwen Engine

This Space runs Qwen3-0.6B on Hugging Face ZeroGPU and exposes a Gradio API endpoint named `/chat`.

RUS's own backend calls this engine. RUS owns user authentication, identity, retrieved knowledge, conversation context, and token accounting. This Space only generates language.

## Hardware

Create this as a **private Gradio Space** and select **ZeroGPU** in its hardware settings. Keep it private: the RUS server will authenticate to it using a Hugging Face read token. Free personal accounts in good standing can host up to two ZeroGPU Gradio Spaces. Free ZeroGPU quota is limited (currently 5 GPU minutes per day for an authenticated free account); this is suitable for a proof-of-concept, not a production service with many users. Requests through a single RUS service token consume that account's quota.

## Connect to RUS

In the RUS Render service, configure:

- `QWEN_BACKEND=gradio`
- `QWEN_BASE_URL=https://YOUR-SPACE-SUBDOMAIN.hf.space`
- `QWEN_MODEL=Qwen/Qwen3-0.6B`
- `QWEN_API_KEY=YOUR_HUGGING_FACE_READ_TOKEN`

Keep the Hugging Face token in Render's secret environment variables only. Do not commit it to GitHub or the Android app.

Create a Hugging Face read token that has access to this private Space, then store it only as `QWEN_API_KEY` in Render. The RUS API uses `gradio_client` and this Space's `/chat` API endpoint. Never paste the token into ChatGPT, commit it, or put it in the Android app. See `QWEN-RUS-ARCHITECTURE.md`.

## Model

Qwen3-0.6B is an open-weight model. Its generation quality and knowledge are limited by its size; RUS adds retrieved knowledge and conversation context before calling it.
