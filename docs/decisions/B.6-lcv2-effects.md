# B.6 — Lighting-controller moods as light effects (`light.md` §6)

Status: **decided** in WP-B.6 within the room `light.md` §6 leaves; the
display order of mixed moods stays open under `LC-I.F8-2`.

## Context

`light.md` §6 exposes a `LightControllerV2`'s moods as the controller light's
`effect` list and plays a mood with `changeTo/{moodId}`. It fixes how the
*active* effect is chosen (first `activeMoods` token that names a listed,
non-off mood) but not which moods the list offers, nor what a duplicate mood
name means.

## Decision

1. **The list is the non-off moods, by name, verbatim, in `moodList` order.**
   The names are the project's own text (the owner typed them in Loxone
   Config): never translated, never invented ("Manual" is not a mood). A mood
   whose token is in the library's off set (`lcv2_mood_is_off`: `0`, `778`, and
   their `ID…` spellings) is **not** offered: the reported effect can never be
   an off mood (§6), so offering one would show an effect that the dropdown
   then never displays, and turning a light *off* through `turn_on` is what
   `turn_off` (`changeTo/0`) is for. The all-on mood (`777`) is a real mood
   and is offered.
2. **One entry per name.** Home Assistant addresses an effect by its name. When
   two moods share a name, the list offers it once and the first non-off mood
   with that name (in list order) is the one `changeTo` plays and the one the
   display maps the name to.
3. **Activation and display address the mood by its normalised token**
   (`Mood.id`), never by a position, and the map is rebuilt from the latest
   `moodList` on every read, so a renumbering (`setmoodid`) or a learned or
   deleted mood is picked up when the Miniserver pushes the new list.
4. **An effect name the controller does not offer is refused** with the
   translated `ServiceValidationError` `effect_unknown`, before anything is
   sent (the library would refuse an unlisted token too; this answers with the
   user's own word instead of a token).
5. With no active non-off mood the effect is `None` (Home Assistant shows no
   effect); the light's on/off then follows circuits and master (§2).

## Consequences

The scene platform (WP-B.7) exposes every mood, the off mood included, as a
scene with its frozen `<uuidAction>-<moodId>` id; the effect list is the
light's own, smaller view and has no identity to keep.
