# Frontline

Frontline is a separate World of Tanks mod for standard 15v15 Random Battles and their replays. It draws a nearest-tank boundary using positions exposed by the native minimap.

## Approaches

Contact segments would show local fights. A team-influence contour would weight groups and leave gaps in sparse areas. The selected nearest-tank boundary divides the full map from observed positions and makes a single contact influential. Visual styles distinguish current sightings, remembered positions, and fallback lines.

## Battle behavior

- At the opening, draw a faint dotted perpendicular bisector between two distinct opposing bases. Maps without such a pair open blank.
- After contact, tint allied territory green and enemy territory red. Draw a cream boundary with a dark edge, using solid segments for spotted enemies and dashed segments for last-known positions. Use the actual position from a fresh sighting.
- Remember a last-known position until any ally passes within the selected distance, the enemy is destroyed, or a fresh sighting replaces it. One observed pass is enough. An enemy that has never been spotted supplies no position.
- If all usable positions disappear and an enemy remains alive, show the last computed line as a faint dashed outline. Clear it once the last enemy is destroyed.
- Offer persistent presets of 50, 100, and 150 m, defaulting to 50 m. The distance is shared by all allies.
