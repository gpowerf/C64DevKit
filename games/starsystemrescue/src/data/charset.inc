; charset.inc — custom glyph patch table.
; After copying the 2 KB character ROM to $2800, main.asm overwrites the
; glyphs below. Each entry is: screen code, then 8 pixel rows.
.segment "DATA"
glyph_patch:
    .byte GLYPH_SHIP
    .byte $18, $3C, $66, $7E, $66, $3C, $18, $18
    .byte GLYPH_FUEL
    .byte $FF, $FF, $FF, $FF, $FF, $FF, $FF, $FF
    .byte GLYPH_POD
    .byte $3C, $7E, $66, $66, $66, $7E, $3C, $00
    .byte GLYPH_STAR
    .byte $00, $18, $3C, $18, $00, $00, $00, $00
    .byte $FF
