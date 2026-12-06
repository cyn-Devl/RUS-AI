# RUS

RUS is a custom AI assistant for Android, built around an animated crab mascot and a minimal dark interface inspired by futuristic AI development tools.

## Current status

The first Expo / React Native app scaffold is in place. It includes:
- A black minimalist chat home screen
- RUS mascot image
- A slide-out navigation drawer
- New conversation interaction
- A message composer and local message display
- A placeholder model selector

The chat is currently a UI preview. It does not call an AI model yet.

## Stack

- React Native + Expo + TypeScript
- Python API planned for the AI backend
- PyTorch planned for model experiments and training

## Run locally

1. Install Node.js and npm.
2. Run `npm install`.
3. Run `npx expo start`.
4. Open the project with Expo Go, or configure an Android development build.

## Roadmap

1. Android UI foundation
2. Animated RUS mascot and interaction states
3. Conversation persistence
4. Python AI API and internet-connected tools
5. Small custom language-model training experiments
6. Model evaluation, memory, and app integration

## Important

The current UI is a prototype. No API keys or secrets belong in the mobile app. AI provider credentials must stay on the backend.
