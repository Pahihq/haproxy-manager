# Relay Control visual system

## Intent
An operational workspace that a person can read without knowing HAProxy terminology.
Use the WOW HAProxy network-switch mark and green identity; prioritize legibility, clear actions, and visible state.

## Layout
Compact dark navigation rail; dark workspace by default, optional light theme.
Page hierarchy: purpose and action, relevant status, work area, contextual help.
A traffic chart is the principal overview element. Summaries use a flat inline strip.
Directions use readable rows on desktop and labelled stacked rows on phones.
Editing uses a focused right-side drawer with grouped basics, bandwidth and optional TLS fields.

## Tokens
Light: background #f5f7f8, surface #ffffff, ink #16232b, secondary #52636f,
border #dce3e7, primary #17644a, primary-hover #11523c.
Dark: background #10171b, surface #172127, ink #f1f6f7, secondary #afbdc5,
border #32434c, primary #b8ed8c, primary-ink #172716.
Light chart colors: #2f7768, #6269c8, #c17b36, #b45380, #3387a2, #6e8d35.
Dark chart colors: #70c7ac, #a5aaff, #e0ad71, #e69dbd, #6bbbd4, #c4d988.
Fonts: system sans, 14px base, tabular numbers; monospace only for endpoints/code.
Spacing: 4, 8, 12, 16, 20, 24, 32, 40. Content max-width 1600px.
Radius: 8px controls, 12px panels, small semantic badges.

## Behavior
Chart legend toggles nodes, range selects 1h/6h/24h/7d, direction selects download/upload/total.
Hover and arrow-key exploration show per-node values at the same timepoint.
Use native controls, SVG icons, visible focus, reduced-motion support and explicit save/apply states.
No decorative animation, external fonts, stock images, or unexplained English interface labels.
