# RUS Android Google sign-in and chat history

RUS remains an Android app. Supabase is used only as its backend for account authentication and private chat storage.

## One-time Google provider setup
1. In Supabase Dashboard, open Authentication > Providers > Google and enable it.
2. Create a Google OAuth client in Google Cloud Console and configure its OAuth consent screen.
3. Add the Google client ID and client secret to the Supabase Google provider settings. Do not put the client secret in the app or GitHub.
4. Add the Supabase Auth callback URL shown in the Google provider settings to the Google OAuth client's authorized redirect URIs.
5. In Supabase Authentication > URL Configuration, add `rusai://auth/callback` to allowed redirect URLs.
6. Rebuild the Android APK after app configuration changes.

## Database
The dedicated RUS Supabase project has the `conversations` and `messages` tables and row-level security policies. Users can only access chats owned by their own account.

## Current behavior
Google sign-in is launched from the app's top bar or drawer. Sessions persist between app launches. Signed-in users can create, load, and delete cloud-saved conversations. Guest users can also create, reopen, and delete conversations stored locally on the device with AsyncStorage; this local history survives app restarts but does not sync to another device. RUS can quote earlier user messages when asked to recap the active conversation. Users can explicitly save non-sensitive facts by saying “Remember that …”, retrieve them with “What do you remember about me?”, and clear them with “Forget everything”. Personal facts are stored locally on the device, are not automatically inferred from ordinary messages, and do not sync to other devices. Passwords, account secrets, contact details, and sensitive personal information are rejected by the current safety filter. Clearing personal facts does not delete chat transcripts. RUS model inference is not connected yet, so assistant responses still come from the limited deterministic offline preview.
