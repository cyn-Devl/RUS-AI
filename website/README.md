# RUS Website

This is a separate Vite web client inside the RUS-AI repository. It does not change the Expo Android app at the repository root.

## Local development

From the `website` directory:

```bash
npm install
npm run dev
```

## Environment variables

Set these in the website hosting project's environment settings:

- `VITE_SUPABASE_URL`: URL for the dedicated RUS Supabase project.
- `VITE_SUPABASE_PUBLISHABLE_KEY`: that project's publishable key.

Never put a Supabase secret or service-role key in a browser environment variable.

## Supabase setup

1. Create a dedicated Supabase project for RUS. Do not reuse another application's database.
2. Run `supabase/schema.sql` in the project's SQL Editor.
3. In Authentication > Providers, enable Google.
4. Configure the Google OAuth client in Google Cloud and add the Supabase callback URL shown in the provider settings to the authorized redirect URIs.
5. In Supabase Authentication URL Configuration, add the deployed RUS website URL to the allowed redirect URLs.
6. Add the Supabase project URL and publishable key to the website hosting environment.

The app uses Supabase Auth's Google OAuth flow. Google handles the password entry; RUS never receives a Google password.

## Current model connection status

The website currently implements Google sign-in, per-user conversation storage, and private chat history. It deliberately does not fabricate assistant replies. The independently trained RUS model still needs a deployed inference service and a secure server endpoint before the website can generate answers.
