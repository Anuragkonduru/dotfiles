---
name: people-photo-composite
description: Create a natural-looking group photo by combining specific people from supplied photos while preserving their real, recognizable appearance. Use for adding missing people to a group or assembling people from separate photographs; do not use when the user wants invented people or ordinary standalone portraits.
metadata:
  short-description: Combine people from photos while preserving identity
---

# People Photo Composite

Create a believable photo that brings the requested people together. Treat the supplied photographs as the source of truth for who each person is. The goal is careful compositing, not re-creating, improving, or re-imagining the people.

## Core Rules

- Use the original face pixels whenever possible. Do not generate, redraw, swap, beautify, reshape, smooth, sharpen, recolor, relight, or change a person's face, skin, hair, expression, age, or identity.
- Do not invent a face when the supplied photos do not show it clearly. Ask for a better reference or explain that exact preservation cannot be guaranteed.
- Include each requested person once. Track identities across all references and check the final image for duplicates, accidental omissions, or an unintended extra person.
- Never duplicate a person to fill space. Never substitute one person for another, merge identities, or infer that two photos show different people when uncertain; ask when identity is ambiguous.
- Keep natural differences between the source photos. Do not make everyone look like they were photographed with the same face, expression, age, or styling.
- Preserve each person's body, clothing, accessories, and distinctive features as closely as the sources allow. Do not fabricate missing body parts or clothing details that could change the person's appearance.
- Prefer realistic, restrained color and lighting. Avoid plastic skin, excessive retouching, dramatic relighting, oversaturation, halos, cutout outlines, and other obvious generative artifacts.
- Be transparent about limitations. If the tool must regenerate or materially alter a face, do not describe the result as preserving the original face.

## Workflow

1. Inspect every supplied image. Make a simple identity roster: one entry per intended person, the reference image(s) that identify them, and any uncertainty. Ask a concise question if a person, requested count, or identity is unclear.
2. Decide which source image provides the clearest usable view of each person. Prefer a source with a compatible pose, camera angle, resolution, and lighting. Do not use generated content to fill gaps in a person's face.
3. Plan a composition suited to the number of people and the requested setting. Keep proportions, eye-lines, scale, perspective, and spacing plausible. Avoid placing people so close that their silhouettes overlap unnaturally.
4. Preserve each person's source pixels through ordinary editing where feasible: mask/cut out, crop, uniformly scale, position, and composite. Do not run a supplied face through image generation or a generative fill/edit step. Generate or edit the background separately, then place the protected people over it.
5. Match the overall scene gently. If needed, adjust the background, ambient color, or non-face regions to accommodate the subjects. Do not alter a face to force a lighting or color match. Use only subtle, plausible contact shadows and edge cleanup; avoid bright outlines, glows, or artificial rim light.
6. Inspect the composite at full size and at the intended display size. Compare each face and visible distinctive features directly with its reference. Check the identity roster against the final people: every requested person appears once, with no duplicates or omissions.
7. Save or export in the requested format and dimensions. Keep an editable layered project when the chosen editor supports it and the user needs one.

## Image Tool Guidance

- Inspect source images before editing. Use non-generative selection, masking, and compositing for supplied people whenever available.
- Use image generation for a background or setting only when appropriate. Do not pass protected people or their faces into a generative step, including a step described as enhancement, harmonization, restoration, or relighting.
- If a tool cannot protect source faces from regeneration, do not use it on the people. Explain the limitation and choose a non-generative compositing workflow if available.
- Do not claim exact face preservation unless you have compared the final face regions with the source images at full resolution. If any face was regenerated or visibly changed, state that plainly.
- Follow the user's chosen tools and requested output format. Do not silently move files to a different destination if a requested location is unavailable.

## Visual QA

Before delivery, confirm all of the following:

- Every requested individual appears exactly once; no one is missing, duplicated, or accidentally added.
- Each person remains recognizable as the person in their reference, with face shape, features, expression, skin tone, hair, and age unaltered as far as the compositing method allows.
- Faces do not show generative seams, plastic texture, mismatched features, or unintended changes when compared with the references.
- Body scale, perspective, pose, edges, shadows, and placement feel coherent within the scene.
- Clothing and accessories remain consistent with the selected source; no conspicuous invented details have appeared.
- There are no cutout fringes, halos, outlines, warped limbs, extra fingers, duplicated features, or background artifacts.
- The result matches the requested aspect ratio and dimensions without accidental cropping or padding.

If any check fails, correct the composite and inspect it again. If a correction would require changing or inventing a face, stop and explain the tradeoff instead of presenting it as an identity-preserving result.

## Delivery QA

Before finishing:

1. Confirm the exported file exists at a user-accessible artifact path.
2. Verify its file type, dimensions, and size.
3. Present the verified result using an absolute local path that the current client can render or download.
4. Clearly state any remaining identity or compositing limitation.
