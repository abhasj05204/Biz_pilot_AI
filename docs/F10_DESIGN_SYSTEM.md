# F10 Glacier & Cobalt — UI design implementation

## Design decisions

The provided references show (1) an atmospheric navy analytics interface with luminous cobalt depth, and (2) clear optical-glass, glossy blue and crystal controls. BizPilot borrows material principles, **not** the references' product identities, layouts or artwork. The existing temporary wordmark remains unchanged. No new third-party visual asset is embedded from either reference.

The public page retains its original hero and business-workflow content, adding stronger optical layering, an elevated floating header, a dimensional blue primary control and actual shaded crystal fragments. The application combines that material direction with quieter surfaces, a coherent collection of dimensional tool icons and clearly labeled business information. Empty workspaces never invent metrics.

## Material system

- `frontend/src/liquidGlass.css`: semantic palette, transparent gradients, specular top edges, simulated glass thickness, directional inset and outer shadows, clear and matte surfaces, glossy action controls, themed fields and tabs, reports, tables, charts, conversation and authentication surfaces. CSS refraction-like edges/highlights are **approximations**, not physically accurate refraction.
- Deep Ink #071228, Cobalt #335BFF, Glacier #A8E7FF, Platinum #C5D5E8 and Crystal #F5FAFF remain the design foundations. Light mode uses pale platinum/blue surroundings and dark ink; dark mode uses dark navy with cobalt and glacier light.
- `GlassIcon.tsx`: reusable dimensional Lucide icon capsule. Cobalt, glacier, violet, mint and amber accents distinguish tool categories while small navigational icons retain familiar symbols. Icons are decorative/aria-hidden when a text label conveys the action.
- `GlassEffects.tsx`: one delegated pointer handler, one active surface at a time, one animation-frame update, restrained perspective tilt and cursor-following highlight. Touch and reduced-motion users do not receive pointer tilt. Focus styles remain independent of hover. The card controls and their accessible names remain responsible for real navigation or actions.
- Explicit reduced-motion rules, feature-detected scroll choreography, no invented animation delay on real requests, and persistent theme selection through the existing theme provider.

## Genuine 3D

`SculpturalScene.tsx` and `GlassSculpture.tsx` are shared by the landing page and overview. The lazy Three.js scene uses a custom twisted ribbon mesh, glossy cobalt sphere, floating crystal fragments, physically based transmission material with thickness/IOR/dispersion, environment reflection and real lights. The shader-rendered environment supplies genuine transmitted background information. The sphere and ribbon are not pictures. Workspace uses a lower transmission resolution, smaller composition and quiet surrounding content; desktop-only lazy loading avoids paying WebGL bundle cost on small or reduced-motion displays. A static CSS fallback is provided on eligible preference changes, WebGL initialization failure and context loss. Rendering is capped by visible host size and device pixel ratio, offscreen/hidden document work is suppressed, and software WebGL renders only when dirty. This is an implementation of optical rendering for showcase components, not an assertion that every CSS surface is a physically simulated object.

## Screen and interaction coverage

| Area | Improvements |
| --- | --- |
| Public landing, features, workflow, solutions, FAQ, footer | Ambient blue environment, floating glass navigation, actual 3D hero with floating crystal fragments, glass feature icons, tilt and specular edges, responsive CTAs and refined interactive previews. Existing illustrative labels retained. |
| Login, registration, onboarding | Updated shared glass hierarchy, fields, controls and theme treatment; authentication protocol and user-account features are documented separately. |
| Overview | Actual WebGL overview sculpture, polished project snapshot, no-data state, real metric precision, source project selector, exact cash projection data with zero line and hover titles, recent records and dimensional quick actions. |
| Project advisor/projects | Context and empty-state icons, clearer project list, professional glass composer, suggestion pills, response hierarchy, copy visible response text with error/status feedback, explicit existing missing-input/evidence/result labels. No model-confidence fabrication. |
| Financial, market, scenario, business strategy, tools/guide | Shared material and page heading icons, refined responsive forms, select/checkbox/tab behavior preserved, historical evidence and deterministic data retained, projection and market sizing visualization. |
| Reports/saved plans | Seven report-type icon cards synchronized with the existing select and canonical configuration, preview header/content navigation, themed charts with exact tooltip values and report controls. No changes to canonical reporting or PDF engine. |
| Settings | Existing accessible theme controls, persistent device preference, shared glass treatment. |

All three previous loaders keep their real operation-bound lifecycle and accessible pending labels. Liquid Glass uses a sequential optical reveal and reflective capsule; Metallic Fill uses gold-specular type; Cinematic 3D uses depth/rotation and layered shadows. Letter sequence remains B I Z P I L O T AI. No fake delays are introduced.

## Numerical integrity and bug fixes

- Scenario comparison chart's x-axis now scales to the actual maximum month, fixing the prior hard-coded twelve-month plot that could overflow at 24/36 months. Zero line, signed values and exact decimal-string tooltip/legend data are preserved.
- Reusable `ProjectionChart.tsx` visualizes returned monthly closing cash and revenue/operating cash flow as separate real-series charts. Axes are compact labels for readability; the exact decimal strings remain in hover titles and the existing monthly/annual tables.
- Overview's cash bars use the zero midpoint and signed values with exact named month/currency hover titles.
- Market-size bars use backend TAM-normalized sizes with exact returned currency strings, rather than decorative market figures. Canonical F09 chart figures preserve the report document data and add point/bar tooltips.
- Advisor's copy action uses the displayed response text and the browser clipboard, with a clear manual-copy fallback if unavailable.
- Resolved a visual specificity issue where styling unclassified action buttons could inadvertently apply cobalt fill to inactive sidebar items; action rule now scopes to the workspace canvas.

Real financial data is intentionally not counted up through fabricated intermediate values. The exact numbers and semantic context take priority over decorative animation. The user-requested logo remains deferred.

## Visual and build evidence

- Build verified with `npm run build` (TypeScript and Vite production compilation). WebGL remains lazy; the largest three.js scene chunk was approximately 493 KB uncompressed / 125 KB gzip in the verified build; the app index JavaScript was approximately 195 KB / 62 KB gzip.
- Desktop Chromium rendered real canvas in **both themes** on both the public page and overview; actual screenshots were captured with WebGL status `live`. Mobile 390 px responsive preview with reduced motion used the fallback and measured zero horizontal overflow, both on landing and overview.
- Visual-only overview/report/advisor screenshot capture used deliberately empty persisted lists and an intercepted auth-optional mode when the isolated server was unavailable. These screenshots demonstrate layout/materials, not a real authenticated production workflow. Full integration tests are run separately by the project release audit.
- The existing fallback/context-loss and test selector contracts are retained. Final integrated browser, accessibility, CI, and repository status should be read from the F10 release audit instead of inferred from this design document.
- Physical glass effects remain device dependent; software WebGL is slower than hardware. System fallback and preference controls are intentional. Browser-level clipboard permissions may require selecting response text manually. No unsupported performance or accessibility certification is asserted.
- On small displays the layered gradients, highlights and borders are retained while expensive background filtering and fixed-background repainting are disabled; WebGL remains excluded. This is a device-oriented production policy, not test-specific behavior. Software-only rendering can still be measurably slower than hardware or the browser's non-GPU fallback; release performance evidence must identify which environment was measured.
