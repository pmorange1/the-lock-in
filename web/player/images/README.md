
# Player app images

Images are served from the player image folders. File extensions are case-sensitive on the server.

## Brand (`brand/`)

- `logo-wordmark.png` — full Lock-In logo (900 px wide, optimised).
- `logo-seal.png` — small Lock-In mark (256 px, optimised).

Use lowercase extensions. The server is case-sensitive, and lowercase `.png` is tried first.

## Today case-file header (`../locations/`)

- `chalet.jpeg` — Chalet Étoile.
- `cotswolds.jpeg` — Meadowbrook Farmhouse.
- `offsite.jpeg` — Fernhill.
- `wedding.jpeg` — Thornbury Manor.

The player app requests these through `/player/locations/{name}.jpg`.
The location resolver maps venue names to the correct image files.

## Clue images (`evidence/`)

The evidence image resolver looks for matching clue image names using
`.jpg`, `.jpeg`, `.png` and `.webp` extensions.

Existing clue images should retain their current filenames. Use lowercase extensions (`.PNG` is not matched).
The sealed private-file cover is `top-secret.jpg`.
