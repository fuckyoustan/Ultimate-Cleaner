# PingPimp v11.1 default WebUI styling

The user chose PingPimp's default full-width bottom bar for Ultimate Cleaner. The current fallback colors already match the supplied ZIP. Match the header, control shapes, grouped settings and app switches that make the reference recognizable across Cleaner, Protected and Activity.

## Approaches

The default bar keeps all three labels visible and matches the initial state of PingPimp. The optional floating variant would leave more background visible but take space from the labels on small screens. Use the approved default bar only. Adapt the existing Vue templates and local CSS so the build remains offline and uses no PingPimp runtime, fonts, artwork or network logic.

## Visual choices

Android cleaner for root-manager users, PingPimp Material styling, ENERGY 1 / RHYTHM 1 / MOTION 1. Keep the system sans stack for Android legibility and existing light/dark tones for familiar selected states. Reserve accent for identifying settings and active actions. A 76px header stays visible during normal scrolling. A 48px asymmetric tile identifies each page. The 500px column and 14px gutters keep settings readable. Group related rows on the first surface with 16px outer and 5px inner corners and 2px gaps. Use local SVGs to distinguish memory, storage, apps and search. Outlined 48px segments mark the saved level with a check. A 47x28px visual switch in a tappable app row communicates protection by position. Keep real 46px icons. The 80px bottom bar spans the viewport and marks the active tab with a 64x36px tonal indicator. Allow wrapping and relax fixed positioning on short screens for reachability. Press feedback respects reduced motion.

## Boundaries

Preserve theme choices, hash routes, native commands, independent levels, Extreme warning, Protected-only persistence, locked apps and Activity output. Keep zoom, focus, visible labels, safe areas and retry states. Verify in the production bundle with Playwright and the existing bridge fixture. No module or delivery changes.
