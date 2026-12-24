---
name: demo-video
description: Use when asked for a demo video to show the team a feature in the user's own web app ("show the team", "demo what I built", walkthrough), or a promo video of one. Filmed from the live page in Chrome as a Motion animation.
---

# Demo video

Use this when the user wants to share a feature they built in their own web app, usually with the page open in their browser (often a localhost dev build). The usual audience is their team: "I built this, here's how it works, what do you think?"

The result is a Motion animation that rebuilds their real screens from the running page. It is not a screen recording. The Motion type's own instructions always win on how to build, ask and close. This skill adds the workflow around them.

It needs the Chrome browser tools (`get_page_text`, `find`, JavaScript on the page) and the Motion Artifact type. If either is missing, tell the user which one and stop.

## 1. Decide what kind of video it is

Default to a **team demo**.

- **Team demo** (the default; "show the team", "demo what I built", "walkthrough"): about 45–60 s, one scene per capability, ending on a recap and feedback card. Read the Motion type's walkthrough.md as well.
- **Promo**, only when the user says "promo", "teaser" or "for social": 15–30 s, 3–4 scenes, one clear story such as upload → result → end card.

A team demo explains every state; a promo sells one story.

## 2. Look at the page first

In the user's current tab (do not open a new one):

1. Take a screenshot to find the feature.
2. **Explore everything the feature does before you design anything.** Click through every tab, panel, button and state: empty, loading, results, side panels, search, add/remove/restore, re-check. Zoomed screenshots give you the layout; `get_page_text` gives you the exact copy.
3. **Lift their real things** with short JavaScript calls, keeping each output small (long outputs with URLs or query strings can be blocked):
   - computed colors, font family and the `:root` CSS variables (brand tokens);
   - the logo: `document.elementsFromPoint(x, y)` on the logo, then decode its `src` data URI or `outerHTML`, read in slices if it's long.
4. Use `find` refs for clicks rather than guessed coordinates. The viewport can change size between steps, and keys like Delete can close panels.
5. **Ask before any action that changes data** (Remove, Delete, Send, Save), even on a dev build. Say what you'll do and that you'll undo it, wait for a yes, then put things back afterwards and say so.
6. **Files:** the browser can't reach the operating system's file picker or the user's Downloads folder. If the feature needs a file uploaded, ask the user to upload it in the app (or attach it to the chat), then film the result state.

Note every real string, number and state you saw. These are the film's script.

## 3. Ask the upfront questions, once

Follow the Motion type: `list_types` → `describe_type` on Motion → read the pages it names (drawing.md and questions.md first), and look for design systems. Then ask **one** question card (AskUserQuestion with the metadata the type asks for):

- **Style:** 3–4 looks made for this feature, each one framing their real screens and never restyling them (e.g. "Drop and fill", "Cursor tour", "Bold cuts"), each with its small drawing.
- **Colors:** their app's palette first (built from the tokens you lifted: ground, main, ink, accent), plus two palettes of your own, one dark and one light.
- **Length:** three choices that fit the kind of video.
- **Facts:** a free-text question for points to call out and the PR or branch to point to (for a promo: a tagline and call to action).

Ask one card per film. A later ask to redo it (e.g. team demo → promo) reuses the answers.

## 4. Build it

Go by the Motion type's steps (first batch, finalize.md, motion.md, film-api.md, recreate-ui.md, sound.md). The patterns that worked:

- **Layout:** a soft-shadowed app window on the right (about 1220×920 on a 1920×1080 stage), with one short line and a sub-line on the left for each scene. Keep the UI clear of titles.
- **The page in `shared.js`:** rebuild the screen in the app's own CSS pixels from the screenshots: same copy, colors, radii and font (their Google font in `fonts`). Keep every state in one markup (empty, results, panel, tabs, rows) and add helpers:
  - `W.build(kit, id, line, sub)`: the desk, the window, the words, and handles to every element;
  - `W.set(r, state)`: puts the page into a state (counts, bar widths, panel open, active tab, search text, busy, hover), each field with a resting value;
  - `W.cam(page, cx, cy, z)` and `W.path(keys, t, ease)`: an eased camera inside the window;
  - `W.errand(r, z, t, stops, clicks)`: a cursor that arcs between targets, with a press dip and click ring, counter-scaled to about 30 px.
- **Scenes:** one capability per scene, with the camera zoomed 1.6–2.4× on the part being shown, so UI text reads at 25 px or more. Show cause and effect: click → state change → counts update.
- **Data:** use their real numbers and copy. **Swap any real people's names or emails for made-up ones** (example.com addresses are fine as they are). Film only features and copy you saw on the page.
- **End card:** their logo and the feature name, then:
  - team demo: one recap chip per capability and a feedback line such as "What do you think?" with the PR or branch;
  - promo: the tagline and call to action.
- **Score:** a light marimba, electric piano and kit groove, with clicks, pops and whooshes on the exact frames of each click and change, and the end card on a downbeat.

## 5. Close

Use the Motion type's close (the url, plus the muted-start note). Then tell the user briefly:

- what the film covers;
- what you swapped (made-up names) or drew yourself (icons, the dragged file card);
- anything you couldn't show (e.g. a file picker) and why;
- that you changed and restored data, if you did;
- that you haven't watched it play through, so they should scrub it once;
- that Export on the film's page saves an MP4.
