# Qazaq Republic — Visual Design System

## Product interpretation

This is a retail business information system for the Qazaq Republic course project, not a personal portfolio. The interface therefore follows a real retail journey: collection discovery, variant selection, cart and checkout, order tracking, store fulfilment, inventory replenishment, CRM, BI and AI-assisted demand planning.

The visual direction translates the supplied hand-drawn manhwa / cinematic industrial-fantasy brief into an original Qazaq Republic treatment. It uses broad aesthetic qualities—paper grain, pencil-like linework, expressive editorial typography, parchment callouts, painterly light, warm amber rim-light and restrained magenta-violet accents—without copying protected characters, art, logos or layouts from any existing series.

## Architecture decision

The existing application is FastAPI + SQLite with a semantic HTML/CSS/vanilla JavaScript frontend served from `static/index.html`. That architecture is retained deliberately: it keeps the redesigned user experience connected to the existing authenticated `/api/*` routes and avoids replacing a tested backend or duplicating business logic in a second application. The design uses modular global CSS (`tokens.css`, `globals.css`) and small reusable HTML/CSS patterns rather than introducing Next.js or Astro solely for presentation.

## Visual mapping

| Design brief element | Qazaq Republic adaptation |
|---|---|
| Hero / protagonist | Qazaq Republic editorial entry panel; a custom abstract garment silhouette stands for the collection, not a character portrait |
| World / atmosphere | Kazakhstan retail context, industrial teal shadows, warm amber light and layered ink backgrounds |
| Story chapters | Discover → Fulfil → Evolve journey, plus operational chapters inside the authenticated application |
| Character cards | Product cards with abstract garment illustrations, category and SKU metadata |
| Speech bubbles | Parchment-toned brand statement and explanatory retail callouts |
| Gallery strip | Editorial product-art placeholders generated in CSS; clearly identified as placeholders because the database currently contains no product-photo assets |
| Contact / epilogue | Adapted to an academic prototype notice and role-based system entry, not an unconnected contact form |
| Footer | Brand close, scope notice and prototype status |
| Chapter divider | Warm central diamond and hand-drawn-feel curved/stepped separators |
| Grain / vignette | Tiny SVG turbulence texture and a fixed non-interactive vignette |
| Parallax / reveals | Restrained hero scroll offset, IntersectionObserver reveals and scroll progress indicator |
| Reduced motion | Stops parallax, disables animated reveals/pulses/grain drift and makes content visible immediately |

## Tokens

`static/tokens.css` is the single source of truth for palette, semantic colours, typography stacks, spacing, radii, shadows and motion timing. Components use variables rather than hard-coded palette values. Inline SVG artwork uses literal colour values only for its illustration strokes and fills.

### Palette logic

- Ink and paper: `--ink-800`, `--ink-700`, `--ink-600`, `--paper-100` and supporting parchment tones.
- Hextech warm: amber/gold highlights for actions, chapter markers, selection and inventory signals.
- Shimmer: magenta/violet for secondary accents and error/danger emphasis; used sparingly.
- Teal: shadow partner for depth and industrial atmosphere.
- Acid green: reserved for positive inventory/payment/order statuses.

### Typography

The live prototype uses local system stacks with editorial serif display, system sans body copy, a handwritten accent fallback and monospaced metadata. No remote font request is made, reducing first-load dependencies. Self-hosted WOFF2 font files can be added later if the team supplies licensed font assets.

## Interaction and accessibility

- Skip-to-main link is the first focusable item.
- Login/register panels have tab roles and selected states.
- Dynamic feedback uses `aria-live` regions.
- Form controls have explicit labels on the landing screen and use native keyboard-accessible controls.
- The role navigation uses buttons with `aria-current` on the active view.
- Decorative art, grain and vignette are hidden from assistive technology or marked aria-hidden.
- `:focus-visible`, high-contrast mode and reduced-motion rules are provided.
- Product-art is decorative; product names, categories, variants and prices remain real text from the catalog API.

## Performance choices

The interface has no third-party scripts, remote fonts or stock-photo dependencies. The paper grain is an inline SVG data URI; product artwork is CSS and the hero silhouette is inline SVG. Below-the-fold content is rendered as needed by the existing role screens. The app uses CSS transforms/opacity for reveals and a requestAnimationFrame-throttled scroll listener for progress/parallax.

A production Lighthouse score, LCP/INP/CLS and gzip JavaScript size have not been measured in this environment. The project should not claim a 95+ Lighthouse result until run against a deployed or locally served production build on a representative mobile profile. Since the app uses vanilla JS and FastAPI, the application script can be measured directly after extraction/minification if needed.
