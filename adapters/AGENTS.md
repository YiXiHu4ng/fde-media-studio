# Repository Agent Instructions

1. **Brand Pack First**: Check `fms_doctor` to see if a Brand Pack (`FMS_STYLE_DIR` or `~/.fde-media-studio/config.json`) is active. When a user provides a reference `.pptx` to match their company brand, run `fms_init_brand_from_pptx` (`bind=True`) to extract and bind their logo, copyright, palette, and font automatically.
2. **Unified Targets**: Ask or infer whether the user wants `ppt-editable`, `ppt-4k`, `ppt-both`, `ppt-video`, or `video-4k`.
3. **Reference Reuse**: Use `fms_extract_style` for reference images/PPTXs and `fms_merge_deck` when preserving specific slides from a reference `.pptx`.
4. **No Full-Slide Text Image Generation**: Always compile structured `deck_spec.json` instead of generating text-heavy slide images. Use `fms_list_photo_slots` only for localized text-free visuals.
