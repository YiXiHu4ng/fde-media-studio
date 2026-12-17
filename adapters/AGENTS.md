# Repository Agent Instructions

1. **Mandatory Pre-Flight Grill**: Before authoring `deck_spec.json` or running `fms_build`, ALWAYS call `fms_grill_intake` (unless the user explicitly asks to skip). If no reference `.pptx`/image was uploaded and no theme was chosen, grill the user on visual theme & whether they want to provide a reference `.pptx`/screenshot first, plus missing target/audience/scope.
2. **Brand Pack First**: Check `fms_doctor` to see if a Brand Pack (`FMS_STYLE_DIR` or `~/.fde-media-studio/config.json`) is active. When a user provides a reference `.pptx` to match their company brand, run `fms_init_brand_from_pptx` (`bind=True`) to extract and bind their logo, copyright, palette, and font automatically.
3. **Unified Targets**: Confirm whether the user wants `ppt-both` (recommended), `ppt-editable`, `ppt-4k`, `ppt-video`, or `video-4k`.
4. **Reference Reuse & Free-Form Bento**: Use `L00_COMPOSE` for custom layouts, `fms_extract_style` for reference images/PPTXs, and `fms_merge_deck` when preserving specific slides from a reference `.pptx`.
5. **No Full-Slide Text Image Generation**: Always compile structured `deck_spec.json` instead of generating text-heavy slide images. Use `fms_list_photo_slots` only for localized text-free visuals.
