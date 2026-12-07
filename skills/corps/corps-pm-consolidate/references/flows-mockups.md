# Flows and mockups

`{skill-root}` below is the `corps-pm-consolidate` folder; `{pm}` and `{profile}` hold the values resolved on activation.

Flows and mockups let the requester see what they asked for before anyone designs it. They are low fidelity on purpose: they settle *what*, and the UX designer later settles how it looks.

## Flows

Write `{pm}/flows.md` from `{skill-root}/assets/template-flows.md`, as Mermaid diagrams so they render on GitHub and in docs. Draw the flows the template lists that apply. For a change to an existing feature, take the current flow from the feature map and the code; a "before" drawn from memory hides exactly the change the requester needs to see.

Set `ui: true` in its frontmatter when the feature changes a screen's layout, controls or content; a fix that only corrects a value already shown keeps `ui: false`.

## Mockups

For UI work, write one self-contained HTML wireframe per key screen to `{pm}/mockups/<screen>.html`: grey boxes and real labels, layout, content and actions, and the key states (empty, loading, error, no permission) switchable on the page. Name the components after the ones in `{profile}/ui-system.md`, so the wireframe already says what can be reused. For an existing screen, start from its current structure (from the code, or a screenshot the requester gave) and change only what the feature changes, so nobody reviews a redesign nobody asked for. Skip mockups for backend-only work.

Open each wireframe in a browser or the host's preview when you can, at a desktop width and a phone width (1280 and 390 pixels), and check what you can measure yourself (labels, states, nothing cut off) before showing it; when you cannot render it, say so.

The requester confirms the flows and mockups with the batch of questions; their feedback updates them, and confirmation sets `flows.md` to `status: confirmed`.
