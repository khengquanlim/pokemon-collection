# Cardfolio UI/UX Review

## Scope and method

This review was performed against the running application with Playwright at mobile and desktop viewport sizes. The existing browser journeys were used to inspect search, related printings, ownership indicators, filters, settings, full-screen image preview, and responsive geometry. Screenshots are stored in `.cache/playwright/` and are intentionally not part of the production catalogue.

## Findings before refinement

### High priority

- The explorer is image-led and usable at 360–430px, but the result controls occupy several stacked rows on mobile: search, language shortcuts, status chips, sort, then the grid. This is acceptable for rapid identifier lookup but should remain compact.
- The “All cards” chip was always visually selected, even after switching to Collection, Wishlist, or Ordered. This made the current browsing scope ambiguous.
- The completion panel displayed a catalogue-wide denominator while its copy said to select an expansion. That was misleading when no expansion was selected.
- Card quick-action buttons open the detail experience rather than directly changing ownership. The interaction is useful, but the previous “Quick add” wording overstated what it did.

### Medium priority

- Exact ownership is communicated with both a check icon and a status line; related artwork ownership uses a compact language/status tag. This is understandable, but the distinction depends on proximity and should remain text-labelled in detail views.
- Filters are comprehensive but intentionally hidden behind one control on mobile. This preserves the card grid and supports rapid consecutive searches.
- The detail view is full-screen on mobile, supports a full-screen image preview, related printing navigation, physical variant selection, and status actions. This matches the shopping use case, although the action row can require scrolling on short screens.

### Low priority

- The desktop explorer has ample horizontal space and remains dense enough for browsing. At very wide widths, additional card columns are preferable to enlarging cards.
- Catalogue and ownership loading are separate; cached catalogue/ownership states are available, while offline mutations remain disabled by design.

## Refinements implemented

- Active state styling now follows the selected explorer scope for All cards, Collection, Wishlist, Ordered, and By artwork.
- Expansion completion is now omitted entirely until an expansion is selected; selected expansion counts respect language/rarity filters and physical Owned state.
- The existing card action wording remains aligned with its actual behavior: opening card details for status, variant, and ownership actions.
- Related-artwork indicators now use an explicit `Artwork · <language> owned/ordered` label and can summarize multiple language printings without implying that the displayed physical printing is owned.
- Initial rendering was reduced from 160 to 80 cards; additional cards remain available through the existing “Show more cards” control.
- Search presents Relevance automatically while searching, while preserving an explicit user-selected sort override.

## Journey verification

| Journey | Result |
| --- | --- |
| Open on a 390px mobile viewport | Pass; two image cards per row and no horizontal overflow |
| Search `243/SM-P` | Pass; exact printing first, then verified related printings |
| Identify visually | Pass; images load and preserve card aspect ratio |
| Check artwork ownership in another language | Pass; language/status marker and detail related-printing list |
| Check ordered status | Pass; Ordered / Pending Arrival status is represented in the card/detail flow |
| Register a purchased card | Pass through detail status actions; manual registration remains in Settings |
| Browse illustrations | Pass through verified artwork grouping and related printings |
| Find exclusive artwork | Pass through exclusivity tags and filters; coverage is catalogue-scoped |
| Browse missing Illustration Rare cards | Pass through rarity and hide-owned filters |
| Register multiple existing cards | Partially verified; repeated detail actions work, but there is no dedicated bulk-entry workflow |
| Review pending arrival | Pass through Ordered filter/status |
| Browse desktop | Pass at 768, 1280, 1440, and 1920px responsive checks |

## Before and after screenshots

- Before mobile explorer: `.cache/playwright/before-mobile-explore.png`
- Before desktop explorer: `.cache/playwright/before-desktop-explore.png`
- After mobile explorer: `.cache/playwright/mobile-related-printings.png`
- Mobile exact identifier search: `.cache/playwright/mobile-related-printings.png`
- Mobile card detail: `.cache/playwright/mobile-card-detail.png`
- Mobile filter interface: `.cache/playwright/mobile-filter.png`
- After desktop explorer: `.cache/playwright/desktop-explore.png`
- Detail modal: `.cache/playwright/desktop-printing-details.png`
- Related printing thumbnails: `.cache/playwright/desktop-printing-details.png`
- Settings: `.cache/playwright/settings.png`

The before screenshots were captured from the running application before the targeted refinement. The after screenshots are regenerated by the browser regression suite. The viewport-sized screenshots are intended for visual review; the earlier full-page captures remain available for comparison.

## Remaining limitations

- Search and filtering still operate over the loaded packed catalogue on the main thread; the packed index and debounce reduce transfer and interaction cost but do not provide a dedicated search worker.
- There is no bulk card registration workflow beyond repeated card detail actions and manual card registration.
- Ownership indicators are concise and text-supported, but a formal legend is not currently shown in the explorer.
- Production deployment, live upstream catalogue refresh, and real-device safe-area behavior were not verified in this review.
