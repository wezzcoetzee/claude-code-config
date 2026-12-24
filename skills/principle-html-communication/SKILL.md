---
name: principle-html-communication
description: Use when a plan, design doc, audit or review report, research summary, status write-up, comparison, or UI mock should go out as a hosted page instead of long terminal markdown.
model: sonnet
---

# HTML communication

Long markdown in a terminal is hard to read. Anything with structure, comparison, or a diagram in it goes out as a hosted page, and the URL is the answer.

## When

Plans, proposals, reports and audits, research summaries, status write-ups, option comparisons, and any UI or copy mock. A short answer, a single command, or a snippet stays in the terminal. Files that live in the repo (`ARCHITECTURE.md`, `AGENTS.md`, PR descriptions) stay markdown.

Write one self-contained HTML file to the scratchpad directory, with all CSS inline. Publish it with the Artifact tool and report only the URL; leave the content out of the terminal. Redeploy the same file path to update it in place. In a harness without the Artifact tool, give the file path instead.

## Documents

A document is read to understand something quickly, so monochrome keeps the eye on the content and visuals carry what prose would bury.

- **Palette**: black and white in both themes, with a true black `#000` ground in dark mode. Grays only for gridlines, axes and rules. Color is a signal: spend it on the one thing each visual is about, with at most one accent plus red for bad and green for good.
- **Visual first**: numbers over time or across categories get a chart, a flow or architecture gets a diagram, options on several dimensions get a table, a headline number gets a large figure with its delta. Each chart's title states the finding ("p95 latency halved after the cache"), with labelled axes and direct labels instead of a legend where they fit.
- **Layout**: dense, with headings, tables and diagrams carrying the structure. No decorative cards, pills, badges or gradients. Each section opens on its heading and its conclusion, holds one idea, and cuts throat-clearing. No em dashes.

Artifacts render Mermaid natively from ```` ```mermaid ```` fences or `<pre class="mermaid">` blocks. Anywhere else Mermaid will not render, so use inline SVG.

## Mocks

For any non-trivial UI, layout, or copy change, build several distinct static mocks rather than editing real components. Their look follows the `principle-ui` skill. Put them on one page side by side, label each one, and make them genuinely different approaches rather than shades of one idea. Publish, report the URL, and stop. Wait for a pick before touching real code.

## Every page

- Wide content (tables, diagrams, code) scrolls inside its own container; the page body never scrolls horizontally.
- Motion is one-shot transitions; looping CSS animation (pulse, shimmer, blur, spinners) pegs the GPU on high-refresh displays.
