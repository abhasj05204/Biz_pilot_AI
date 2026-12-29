# F08 — Glacier & Cobalt experience

The owner approved the "Make Your Next Move Count" reference, not a pixel-for-pixel reconstruction. Claude's concepts are secondary inspiration; Stitch is not a design dependency. A new logo is deferred. The product uses the existing BizPilot AI wordmark.

## Materials and typography
- Deep ink #071228, cobalt #335BFF, ice #A8E7FF, platinum #C5D5E8, snow #F5FAFF; darker readable accents for light mode.
- ThemeProvider persists dark, light or system preference; controls have clear focus, contrast-aware surfaces and reduced motion.
- Layered transparent optical surfaces, backdrop blur, edge highlights, inner reflections, and controlled glow. The original hero uses a real Three.js transmission ribbon and sphere with environment lighting and pointer response. Adaptive render size, lazy loading, context-loss recovery, mobile/reduced-motion fallback and cleanup keep the experience usable.
- Three branded loading states: sequential glass letters for navigation/retrieval/project updates, platinum/cobalt metallic fill for calculation/research/strategy/report operations, perspective cinematic reveal for entry/authentication. No minimum artificial waiting time.

## Journey
Public landing -> product and workflow explanation, use cases, FAQ -> authenticated workspace -> onboarding -> overview, project advisor, saved projects/plans, financial and market intelligence, strategy, scenarios, reports, settings and guide.

The workspace prioritizes actual confirmed calculations and saved records. Landing illustrations are explicitly illustrative and contain no claims of real usage. The overview selects a project, reads its latest confirmed answer, and shows empty/error states when data is unavailable. Market explorer asks for country or two countries, supported indicator and year; it never substitutes a different location or period.

Existing backend contracts, session memory, deterministic calculations, guarded inference, database, evidence source IDs and PDF endpoint are retained. Neither paid APIs nor a new model are required. Public deployment, commercial source licensing and PDF refinements are separate release gates.

## Implementation
`frontend/src/experience.css`, `Theme.tsx`, `GlassSculpture.tsx`, `BrandedLoader.tsx`, `Landing.tsx`, `AccountGate.tsx`, `Studio.tsx`, `WorkspaceRoot.tsx`, `Overview.tsx`, `MarketExplorer.tsx` and existing tool components. Vite lazy chunks isolate Three.js and workspace code. See [F08 verification](F08.md).
