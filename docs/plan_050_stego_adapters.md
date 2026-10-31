# 0.5.0 File Format Steganography Adapters

Target: 25 new adapters, all using stdlib unless noted.
Existing stego (7): steganography, audio-stego, exif, id3_tags, pdf-metadata, css-stego, unicode-stego.

## Image formats

| Name | File | Substrate | Deps |
|------|------|-----------|------|
| jpeg-com | jpeg_com_adapter.py | JPEG COM marker (0xFFFE) | stdlib |
| png-chunk | png_chunk_adapter.py | PNG tEXt/zTXt custom chunk | stdlib + zlib |
| gif-appext | gif_appext_adapter.py | GIF Application Extension block | stdlib |
| svg-comment | svg_comment_adapter.py | SVG XML comment node | stdlib xml |
| webp-xmp | webp_xmp_adapter.py | WebP XMP metadata chunk | stdlib |
| ico-reserved | ico_reserved_adapter.py | ICO/CUR reserved field bytes | stdlib |
| bmp-reserved | bmp_reserved_adapter.py | BMP reserved header fields | stdlib |

## Audio formats

| Name | File | Substrate | Deps |
|------|------|-----------|------|
| wav-smpl | wav_smpl_adapter.py | WAV smpl (sample loop) chunk | stdlib |
| wav-bext | wav_bext_adapter.py | WAV BEXT broadcast extension | stdlib |
| midi-sysex | midi_sysex_adapter.py | MIDI SysEx manufacturer-specific | stdlib |
| flac-vorbis | flac_vorbis_adapter.py | FLAC Vorbis COMMENT block | mutagen |
| ogg-vorbis | ogg_vorbis_adapter.py | OGG Vorbis user comment fields | mutagen |

## Video formats

| Name | File | Substrate | Deps |
|------|------|-----------|------|
| mp4-udta | mp4_udta_adapter.py | MP4 udta/free box | stdlib |
| avi-junk | avi_junk_adapter.py | AVI JUNK chunk | stdlib |
| mkv-tag | mkv_tag_adapter.py | Matroska SimpleTag element | stdlib |

## Document formats

| Name | File | Substrate | Deps |
|------|------|-----------|------|
| docx-custom-xml | docx_custom_xml_adapter.py | DOCX customXml part | stdlib zipfile/xml |
| pptx-notes | pptx_notes_adapter.py | PPTX notes slide XML | stdlib zipfile/xml |
| odt-meta | odt_meta_adapter.py | ODT meta.xml user-defined field | stdlib zipfile/xml |
| epub-meta | epub_meta_adapter.py | EPUB OPF dc:description field | stdlib zipfile/xml |

## Binary/executable formats

| Name | File | Substrate | Deps |
|------|------|-----------|------|
| wasm-custom | wasm_custom_section_adapter.py | WASM custom section | stdlib |
| elf-note | elf_note_adapter.py | ELF .note section (custom) | stdlib |
| pe-overlay | pe_overlay_adapter.py | PE/EXE file overlay appended data | stdlib |
| font-name | font_name_record_adapter.py | OpenType name table record | stdlib |

## Archive formats

| Name | File | Substrate | Deps |
|------|------|-----------|------|
| zip-extra | zip_extra_adapter.py | ZIP local file extra field | stdlib |
| tar-pax | tar_pax_adapter.py | TAR PAX extended header | stdlib |

## Encoding approach

All adapters follow the same PICARD methodology:
- Each write_chunk call produces one file
- file_id = `{manifest_id}_{block_index}_{chunk_index}` (from Chunk.decode)
- location = `"scheme://absolute/path"`
- list_chunks: glob files containing manifest_id in stem
- No in-memory registry (pure file-on-disk cold-reads)
- asyncio.to_thread for all file I/O
- health_check: dir writable
- capacity: shutil.disk_usage + glob count
