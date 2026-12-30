# Branded page transitions — F10 follow-up

The previous loaders were tied to network activity or lazy imports, so a fast
response or a cached component could unmount them before the wordmark appeared.
A single provider now owns the decorative, route-level transition independently
of API state. Destination components mount immediately and requests run behind
the overlay. Genuine pending/error states still use their existing UI.

| Destination | Variant | Minimum reveal dwell (before hold/fade) |
| --- | --- | --- |
| First website entry | 3D reveal | 2500 ms |
| Direct workspace entry, sign-in/registration, successful sign-in | 3D reveal | 2000 ms |
| Overview, advisor, projects, saved plans, settings, guide | Liquid glass | 1500 ms |
| Financial, market, strategy, scenarios, reports, analysis and tools | Golden metallic fill | 1500 ms |

The wordmark is held fully revealed for 180 ms, followed by a 180 ms fade. A one-second safety allowance bounds the reveal if the renderer stalls; the complete wordmark is shown before exiting.

All 14 URL-backed workspace routes and the generated strategy report use the
central navigation function. Back/forward navigation also triggers the matching
animation. Manual toolkit section navigation uses the same provider without replaying when the active section is selected. Same-page clicks, internal form edits, small actions and errors do
not impose artificial minimum waits. Existing pending request indicators retain
their real lifetime. The overlay is decorative, while request indicators retain
their existing accessible status roles. Reduced-motion preferences skip
decorative transitions; Tab or Escape can dismiss them for keyboard access.

Browser regression coverage checks the full sequential wordmark, minimum dwell,
every sidebar destination, both themes, mobile/back/forward navigation,
registration returning to sign-in, and onboarding with fast mocked responses.
Real authenticated and API browser regressions remain part of the existing CI.
