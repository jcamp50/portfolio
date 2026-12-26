# jordancampbell.me

The site is plain files in `public/` (`index.html` starts everything). Next.js serves them on Vercel, along with the two APIs in `app/api`. `tools/` holds the scripts that make the 3D clothes, furniture and the face photo.

To run it locally, `node scripts/serve.mjs` and open http://localhost:4321. It needs no install. `npm run build && npm start` runs it the way Vercel does.

## Real Spotify songs

`/api/songs` returns the top five songs of the last four weeks. Visitors can also search for a song, play it and add it to a playlist. Each visitor can add three songs a day, and all visitors together 25.

To connect it (needs Spotify Premium):

1. In the [Spotify dashboard](https://developer.spotify.com/dashboard), create an app with the Web API and the redirect URI `http://127.0.0.1:8888/callback`.
2. Put its keys in `.env.local`, which git ignores:

   ```
   SPOTIFY_CLIENT_ID=...
   SPOTIFY_CLIENT_SECRET=...
   SPOTIFY_PLAYLIST=https://open.spotify.com/playlist/...
   ```

   `SPOTIFY_PLAYLIST` is the link from Share > Copy link to playlist. It must be a playlist you made, and you can change it at any time without signing in again.

3. Run `node scripts/spotify-connect.mjs` and approve. It adds `SPOTIFY_REFRESH_TOKEN` to the same file.
4. Add the same four variables to the Vercel project.

Spotify ends each sign-in after six months. When that happens `/api/songs` answers `{"error":"expired"}`: repeat steps 3 and 4.

## Fit photos by email

"Send photo" in the closet posts to `/api/fit`, which emails the photo with the visitor's name, note and outfit through [Resend](https://resend.com). Each visitor can send three a day. Resend's free plan stops at 100 emails a day in total.

It needs two variables, in `.env.local` and in the Vercel project:

```
RESEND_API_KEY=...
TO_EMAIL=...
```

`TO_EMAIL` gets the photos and must be the address of the Resend account, because the emails come from Resend's shared `onboarding@resend.dev`. To use another inbox or your own sender, verify a domain in Resend and change `FROM` in `lib/fit-api.mjs`.
