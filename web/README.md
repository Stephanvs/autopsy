# gutted.dev

Use Node 24 and npm from this directory.

```sh
npm ci
npm run dev
```

Restart the server to rebuild after editing. The static build uses the repository README as Getting Started and renders Markdown under ../docs with Marked. The landing page lives in home.html. Links to source files and feature tables open on GitHub.

## Verify

```sh
npm run build
npx playwright install chromium
npm test
```

To use an existing Chrome installation, set CHROME_CHANNEL to chrome and skip the Chromium download. The tests serve the generated pages through Playwright's local request interception.

## Cloudflare Pages

1. Create a Direct Upload Pages project named **gutted** with production branch **main**. With an authenticated Wrangler installation, run `wrangler pages project create gutted --production-branch main`.
2. Add GitHub Actions repository secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. Scope the token to the target account with Cloudflare Pages Edit permission.
3. Merge to main or run the Gutted website workflow on main. Check the deployment at https://gutted.pages.dev (or the project URL assigned by Cloudflare).
4. With gutted.dev active as a zone in the same Cloudflare account, open the Pages project's Custom domains tab, add gutted.dev and complete DNS validation. Verify HTTPS after the certificate is active.

Pull requests build and test without deployment credentials. Changes to the website, docs, root README or workflow on main publish web/dist directly through Wrangler. No Git integration or deploy hook is needed.

## Illustrations

The red plates are cropped and recolored public-domain illustrations from the 1918 US edition of Gray's Anatomy via Wikimedia Commons.
[Heart](https://commons.wikimedia.org/wiki/File:Gray492.png) · [Lungs](https://commons.wikimedia.org/wiki/File:Gray490.png) · [Cutaway](https://commons.wikimedia.org/wiki/File:Gray493.png).
Font licenses are copied into the output alongside the self-hosted fonts.
