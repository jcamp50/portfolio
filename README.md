This is a [Next.js](https://nextjs.org/) project bootstrapped with [`create-next-app`](https://github.com/vercel/next.js/tree/canary/packages/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or test
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/basic-features/font-optimization) to automatically optimize and load Inter, a custom Google Font.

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

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js/) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/deployment) for more details.
