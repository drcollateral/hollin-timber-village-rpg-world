# Atlas writing and plate specifications

For prose use [Civilization style](CIVILIZATION_STYLE.md) and [the workflow](CIVILIZATION_WORKFLOW.md). The field list in plan.json and checks in pack.py govern the short entry. These specifications apply only when drawing a replacement SVG. A PNG in art_user takes precedence.

## Legacy SVG plate

- viewBox="0 0 900 600", with xmlns, no width/height, no text, no scripts, no filters, no <image>, no external things, under 16 KB. At most 3 linear gradients (sky, water). Use only solid shapes: path, polygon, rect, circle, ellipse, line, g, use, defs.
- Look: a flat, layered poster print, like a good national-park poster. 5 to 8 strong colours that belong to that place, warm light against cool shade. Fill the whole frame edge to edge: sky, far layer, middle layer, near layer.
- The strange thing about the landscape is the biggest thing in the picture and must be recognisable at a glance. Buildings, boats, bridges or ladders show how people live on it. Two to six small people give the scale (simple silhouettes: head circle, body path, legs), doing something from your entry.
- Work out coordinates with care: things stand on the ground, nothing floats that shouldn't, near things are bigger, lower and stronger in tone, far things paler. Draw irregular, natural outlines with many points for rock, dunes and trees rather than bare triangles and rectangles. Light comes from one side: give big shapes a lit side and a shaded side.

Vary viewpoint, weather, hour and palette between plates. Check local clothes, materials and scale against the text. Work outside book/art until the SVG parses and the picture has been checked at reading size.
