; hud.asm — HUD rendering, BCD score arithmetic, difficulty scaling.

; Convert three packed-BCD bytes to six digit values.
; Input: ptr1 points at the MOST significant BCD byte (low->high stored
; in memory at ptr1-2..ptr1). Output: digits[0..5], most significant first.
bcd_to_digits6:
    ldx #0
    lda #3
    sta tmp2
b2d_byte_loop:
    ldy #0
    lda (ptr1),y
    sta tmp1
    lsr a
    lsr a
    lsr a
    lsr a
    sta digits,x
    inx
    lda tmp1
    and #$0F
    sta digits,x
    inx
    lda ptr1
    bne b2d_dec_lo
    dec ptr1+1
b2d_dec_lo:
    dec ptr1
    dec tmp2
    bne b2d_byte_loop
    rts

draw_digits6:
    ldy #0
dd6_loop:
    lda digits,y
    ora #$30
    sta (ptr2),y
    iny
    cpy #6
    bne dd6_loop
    rts

; Write the landing number (level - 1, capped display 99) as two screen
; digits at ptr2.
draw_level_digits:
    lda level
    sec
    sbc #1
    cmp #100
    bcc dld_ok
    lda #99
dld_ok:
    ldx #0
dld_loop:
    cmp #10
    bcc dld_done
    sec
    sbc #10
    inx
    jmp dld_loop
dld_done:
    sta tmp1
    txa
    ora #$30
    ldy #0
    sta (ptr2),y
    iny
    lda tmp1
    ora #$30
    sta (ptr2),y
    rts

; Add 16-bit binary value in add_lo/add_hi to BCD score; clamp at 999999;
; award extra life at each 10,000 boundary; update high score.
add_score_16:
    ; Convert 0..9999 binary to bcd_hi (thousands/hundreds), bcd_lo (tens/ones).
    ldx #0
as_thousands:
    lda add_hi
    cmp #$03
    bcc as_th_done
    bne as_th_sub
    lda add_lo
    cmp #$E8
    bcc as_th_done
as_th_sub:
    lda add_lo
    sec
    sbc #$E8
    sta add_lo
    lda add_hi
    sbc #$03
    sta add_hi
    inx
    jmp as_thousands
as_th_done:
    txa
    asl a
    asl a
    asl a
    asl a
    sta bcd_hi
    ldx #0
as_hundreds:
    lda add_hi
    bne as_hu_sub
    lda add_lo
    cmp #100
    bcc as_hu_done
as_hu_sub:
    lda add_lo
    sec
    sbc #100
    sta add_lo
    lda add_hi
    sbc #0
    sta add_hi
    inx
    jmp as_hundreds
as_hu_done:
    txa
    ora bcd_hi
    sta bcd_hi
    ldx #0
as_tens:
    lda add_lo
    cmp #10
    bcc as_te_done
    sec
    sbc #10
    sta add_lo
    inx
    jmp as_tens
as_te_done:
    txa
    asl a
    asl a
    asl a
    asl a
    sta bcd_lo
    lda add_lo
    ora bcd_lo
    sta bcd_lo

    ; Decimal add into score bytes.
    sed
    clc
    lda score0
    adc bcd_lo
    sta score0
    lda score1
    adc bcd_hi
    sta score1
    lda score2
    adc #0
    sta score2
    cld
    bcc as_no_overflow
    lda #$99
    sta score0
    sta score1
    sta score2
as_no_overflow:

    ; Extra life at each 25,000 points (three-byte BCD threshold $00,$50,$02).
as_extra_loop:
    lda score2
    cmp extra_hi
    bcc as_extra_done
    bne as_extra_award
    lda score1
    cmp extra_mid
    bcc as_extra_done
    bne as_extra_award
    lda score0
    cmp extra_lo
    bcc as_extra_done
as_extra_award:
    lda lives
    cmp #LIVES_CAP
    bcs as_skip_life
    inc lives
    lda hud_dirty
    ora #HUD_LIVES
    sta hud_dirty
as_skip_life:
    sed
    clc
    lda extra_lo
    adc #$00
    sta extra_lo
    lda extra_mid
    adc #$50
    sta extra_mid
    lda extra_hi
    adc #$02
    sta extra_hi
    cld
    bcc as_extra_loop
    lda #$FF
    sta extra_hi
as_extra_done:

    ; Update high score if score > hi_score.
    lda score2
    cmp hi2
    bcc as_no_hi
    bne as_set_hi
    lda score1
    cmp hi1
    bcc as_no_hi
    bne as_set_hi
    lda score0
    cmp hi0
    bcc as_no_hi
as_set_hi:
    lda score0
    sta hi0
    lda score1
    sta hi1
    lda score2
    sta hi2
as_no_hi:
    lda hud_dirty
    ora #HUD_SCORE
    sta hud_dirty
    rts

; Recompute all level-dependent values.
update_difficulty:
    ; Fighters turn pink from level 5 onward.
    lda #FIGHTER_COLOR_GREEN
    ldx level
    cpx #FIGHTER_PINK_LEVEL
    bcc ud_fx_color
    lda #FIGHTER_COLOR_PINK
ud_fx_color:
    sta VIC_SPR_COL+3
    sta VIC_SPR_COL+4

    lda level
    sec
    sbc #1
    sta tmp1

    ; max_fighters = (level == 1) ? 1 : 2
    lda #2
    ldx tmp1
    bne ud_max_store
    lda #1
ud_max_store:
    sta max_fx

    ; fighter_speed = min($00C0 + $0020*(level-1), $0300)
    lda tmp1
    cmp #19
    bcc ud_fs_ok
    lda #18
ud_fs_ok:
    sta tmp2
    lda #$C0
    sta fx_speed
    lda #$00
    sta fx_speed+1
ud_fs_loop:
    lda tmp2
    beq ud_fs_done
    lda fx_speed
    clc
    adc #$20
    sta fx_speed
    lda fx_speed+1
    adc #$00
    sta fx_speed+1
    dec tmp2
    jmp ud_fs_loop
ud_fs_done:

    ; patrol_speed = min($0100 + $0010*(level-1), $0200)
    lda tmp1
    cmp #17
    bcc ud_ps_ok
    lda #16
ud_ps_ok:
    sta tmp2
    lda #$00
    sta pt_speed
    lda #$01
    sta pt_speed+1
ud_ps_loop:
    lda tmp2
    beq ud_ps_done
    lda pt_speed
    clc
    adc #$10
    sta pt_speed
    lda pt_speed+1
    adc #$00
    sta pt_speed+1
    dec tmp2
    jmp ud_ps_loop
ud_ps_done:

    ; fighter_points = min(20 + 10*(level-1), 90)
    lda tmp1
    cmp #8
    bcc ud_fp_ok
    lda #7
ud_fp_ok:
    sta tmp2
    lda #20
    sta fx_points
ud_fp_loop:
    lda tmp2
    beq ud_fp_done
    lda fx_points
    clc
    adc #10
    sta fx_points
    dec tmp2
    jmp ud_fp_loop
ud_fp_done:

    ; rescue_pts = min(50 + 50*(level-1), 1000)
    lda tmp1
    cmp #20
    bcc ud_rp_ok
    lda #19
ud_rp_ok:
    sta tmp2
    lda #50
    sta rescue_pts
    lda #0
    sta rescue_pts+1
ud_rp_loop:
    lda tmp2
    beq ud_rp_done
    lda rescue_pts
    clc
    adc #50
    sta rescue_pts
    lda rescue_pts+1
    adc #0
    sta rescue_pts+1
    dec tmp2
    jmp ud_rp_loop
ud_rp_done:

    ; patrol_allowed = (level >= 2) && ((level % 2 == 0) || (level >= 21))
    lda #0
    sta pt_allowed
    lda level
    cmp #2
    bcc ud_done
    cmp #21
    bcs ud_pt_yes
    and #$01
    beq ud_pt_yes
    jmp ud_done
ud_pt_yes:
    lda #1
    sta pt_allowed
ud_done:
    rts

; ---- HUD update ----
hud_update:
    lda hud_dirty
    beq hu_done

    lda hud_dirty
    and #HUD_SCORE
    beq hu_level
    lda #<(score_bcd+2)
    sta ptr1
    lda #>(score_bcd+2)
    sta ptr1+1
    jsr bcd_to_digits6
    lda #<(SCREEN + 6)
    sta ptr2
    lda #>(SCREEN + 6)
    sta ptr2+1
    jsr draw_digits6
hu_level:
    lda hud_dirty
    and #HUD_LEVEL
    beq hu_lives
    lda #<(SCREEN + 0*40 + 22)
    sta ptr2
    lda #>(SCREEN + 0*40 + 22)
    sta ptr2+1
    jsr draw_level_digits
hu_lives:
    lda hud_dirty
    and #HUD_LIVES
    beq hu_fuel
    jsr render_lives
hu_fuel:
    lda hud_dirty
    and #HUD_FUEL
    beq hu_cargo
    jsr render_fuel
hu_cargo:
    lda hud_dirty
    and #HUD_CARGO
    beq hu_clear
    jsr render_cargo
hu_clear:
    lda #0
    sta hud_dirty
hu_done:
    rts

render_lives:
    lda #<(SCREEN + 0*40 + 34)
    sta ptr2
    lda #>(SCREEN + 0*40 + 34)
    sta ptr2+1
    ldy #0
rl_loop:
    tya
    cmp lives
    bcc rl_fill
    lda #32
    jmp rl_store
rl_fill:
    lda #GLYPH_SHIP
rl_store:
    sta (ptr2),y
    iny
    cpy #5
    bne rl_loop
    rts

render_fuel:
    lda #<(SCREEN + 1*40 + 5)
    sta ptr2
    lda #>(SCREEN + 1*40 + 5)
    sta ptr2+1
    lda ptr2
    sta ptr3
    lda ptr2+1
    clc
    adc #$D4
    sta ptr3+1
    lda fuel
    sta tmp1
    ldy #0
rf_loop:
    lda tmp1
    beq rf_empty
    sec
    sbc #5
    bcs rf_have
    lda #0
rf_have:
    sta tmp1
    lda fuel
    cmp #21
    bcs rf_filled
    lda fuel_flash_on
    bne rf_empty
rf_filled:
    lda #GLYPH_FUEL
    jmp rf_store
rf_empty:
    lda #32
rf_store:
    sta (ptr2),y
    lda #5
    cpy #4
    bcs rf_color
    lda #2
rf_color:
    sta (ptr3),y
    iny
    cpy #20
    bne rf_loop
    rts

render_cargo:
    lda #<(SCREEN + 1*40 + 32)
    sta ptr2
    lda #>(SCREEN + 1*40 + 32)
    sta ptr2+1
    lda ptr2
    sta ptr3
    lda ptr2+1
    clc
    adc #$D4
    sta ptr3+1
    lda #1
    ldx cargo
    cpx #CARGO_MAX
    bcc rc_color_ready
    lda #7
rc_color_ready:
    sta tmp2
    ldy #0
rc_loop:
    tya
    cmp cargo
    bcc rc_fill
    lda #32
    jmp rc_store
rc_fill:
    lda #GLYPH_POD
rc_store:
    sta (ptr2),y
    lda tmp2
    sta (ptr3),y
    iny
    cpy #CARGO_MAX
    bne rc_loop
    rts
