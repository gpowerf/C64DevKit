; main.asm — STAR SYSTEM RESCUE entry point, init, frame loop, state machine.
.setcpu "6502"

.segment "LOADADDR"
.word $0801

.include "zeropage.inc"
.include "data/charset.inc"
.include "data/screens.inc"
.include "data/background.inc"

.segment "CODE"

; BASIC stub: 10 SYS 2061 ($080D)
    .word $080B
    .word 10
    .byte $9E
    .byte "2061"
    .byte 0
    .word 0

; ---- Macros ----
.macro SFX1 tbl
    lda #<tbl
    sta snd1_ptr
    lda #>tbl
    sta snd1_ptr+1
    jsr sound1_load
.endmacro

.macro SFX2 tbl
    lda #<tbl
    sta snd2_ptr
    lda #>tbl
    sta snd2_ptr+1
    jsr sound2_load
.endmacro

.macro PRINT str, addr
    lda #<str
    sta ptr1
    lda #>str
    sta ptr1+1
    lda #<(addr)
    sta ptr2
    lda #>(addr)
    sta ptr2+1
    jsr draw_text
.endmacro

; ---- Entry / init ----
start:
    sei
    ldx #$FF
    txs
    lda #$37
    sta $01

    ; Leave the splash's multicolor bitmap mode and blank the display before
    ; the charset copy overwrites the splash bitmap area ($2000-$3F3F).
    lda #$0B            ; text mode, display off
    sta VIC_CTRL1
    lda #$C8            ; hires, 40 columns, scroll 0
    sta VIC_CTRL2
    lda #$00
    sta VIC_BORDER
    sta VIC_BG
    sta VIC_SPR_EN

    ; Clear zero page variables $02-$8F.
    ldy #0
    lda #0
clr_zp_loop:
    sta $02,y
    iny
    cpy #$8E
    bne clr_zp_loop

    ; Disable IRQ sources.
    lda #$7F
    sta $DC0D
    lda #$00
    sta $D01A

    ; Copy 2 KB character ROM to $2800.
    lda $01
    pha
    lda #$33
    sta $01
    lda #<$D000
    sta ptr1
    lda #>$D000
    sta ptr1+1
    lda #<CHARSET
    sta ptr2
    lda #>CHARSET
    sta ptr2+1
    ldx #8
copy_pages:
    ldy #0
copy_chars:
    lda (ptr1),y
    sta (ptr2),y
    iny
    bne copy_chars
    inc ptr1+1
    inc ptr2+1
    dex
    bne copy_pages
    pla
    sta $01

    ; Patch custom glyphs into copied charset.
    ldx #0
patch_loop:
    lda glyph_patch,x
    bmi patch_done
    asl a
    asl a
    asl a
    tay
    lda #8
    sta tmp1
patch_bytes:
    inx
    lda glyph_patch,x
    sta CHARSET,y
    iny
    dec tmp1
    bne patch_bytes
    inx
    jmp patch_loop
patch_done:

    ; Clear the splash's screen and colour tables before enabling display.
    jsr clear_screen

    ; VIC setup.
    lda #$1B
    sta VIC_CTRL1
    lda #$C8
    sta VIC_CTRL2
    lda #$1A
    sta VIC_MEMPTR
    lda #$00
    sta VIC_BORDER
    sta VIC_BG
    sta VIC_SPR_MSB
    sta $D01C
    sta $D01D
    sta $D017
    sta $D01B
    sta VIC_SPR_EN

    ; SID setup: volume on, filters off, 50% pulse width for both voices.
    lda #$0F
    sta SID_VOLUME
    lda #$00
    sta $D416
    sta $D417
    sta SID_V1_PW_LO
    sta SID_V2_PW_LO
    sta SID_V1_CTRL
    sta SID_V2_CTRL
    lda #$08
    sta SID_V1_PW_HI
    sta SID_V2_PW_HI

    ; Sprite pointers $80-$87.
    ldx #0
set_spr_ptr:
    txa
    clc
    adc #$80
    sta $07F8,x
    inx
    cpx #8
    bne set_spr_ptr

    ; Hide all sprites (Y = 255).
    ldx #1
hide_init_sprites:
    lda #$FF
    sta VIC_SPR_X,x
    inx
    inx
    cpx #17
    bne hide_init_sprites

    ; Sprite colours: player white, shot yellow, patrol red, fighters green,
    ; pods cyan, enemy shot red.
    lda #1
    sta VIC_SPR_COL+0
    lda #7
    sta VIC_SPR_COL+1
    lda #2
    sta VIC_SPR_COL+2
    lda #5
    sta VIC_SPR_COL+3
    sta VIC_SPR_COL+4
    lda #3
    sta VIC_SPR_COL+5
    sta VIC_SPR_COL+6
    lda #2
    sta VIC_SPR_COL+7

    ; CIA1: joystick port 2 baseline.
    lda #$FF
    sta CIA1_DDRA
    sta CIA1_PRA

    ; Initial game variables.
    lda #START_LIVES
    sta lives
    lda #FUEL_MAX
    sta fuel
    lda #12
    sta fuel_tick
    lda #50
    sta fuel_warn_tmr
    lda #$00
    sta extra_lo
    lda #$50
    sta extra_mid
    lda #$02
    sta extra_hi
    lda #1
    sta level
    jsr update_difficulty

    ; Install direct raster IRQ vectors in RAM under KERNAL, keeping I/O
    ; mapped, so the hardware IRQ vector at $FFFE is our handler.
    lda #$35
    sta $01
    lda #<irq_handler
    sta $FFFE
    lda #>irq_handler
    sta $FFFF
    lda #<nmi_handler
    sta $FFFA
    lda #>nmi_handler
    sta $FFFB
    lda #0
    sta irq_state
    lda #194
    sta VIC_RASTER
    lda #$01
    sta $D019
    lda #$01
    sta $D01A
    cli
    jsr enter_intro

main_loop:
    jsr wait_raster
    inc frame_ctr
    jsr read_input
    jsr state_update
    jsr update_background
    jsr sound_update
    jmp main_loop

wait_raster:
    lda VIC_RASTER
    cmp #250
    bne wait_raster
    rts

; ---- Input ----
read_input:
    ; Joystick port 2: CIA1 port A input, bits 0-4 active low.
    lda #$00
    sta CIA1_DDRA
    lda CIA1_PRA
    eor #$FF
    and #$1F
    sta tmp1

    ; Keyboard fallback: Space (row 7, column 4) also fires.
    lda #$FF
    sta CIA1_DDRA
    lda #$EF
    sta CIA1_PRA
    lda CIA1_PRB
    and #$80
    bne no_space
    lda tmp1
    ora #IN_FIRE
    sta tmp1
no_space:
    lda #$FF
    sta CIA1_PRA

    lda tmp1
    sta input_state

    ; Fire rising-edge detect.
    lda #0
    sta fire_edge
    lda tmp1
    and #IN_FIRE
    beq no_fire_now
    lda fire_prev
    bne no_fire_now
    lda #1
    sta fire_edge
no_fire_now:
    lda tmp1
    and #IN_FIRE
    beq fire_released
    lda #1
    sta fire_prev
    rts
fire_released:
    lda #0
    sta fire_prev
    rts

; ---- State dispatch ----
state_update:
    lda game_state
    asl a
    tax
    lda state_table,x
    sta ptr1
    lda state_table+1,x
    sta ptr1+1
    jmp (ptr1)

.pushseg
.segment "DATA"
state_table:
    .word title_update, play_update, landing_update
    .word levelcomplete_update, death_update, gameover_update
    .word intro_update, disembark_update
.popseg

intro_update:
    lda fire_edge
    beq intro_wait
    jsr enter_title
intro_wait:
    rts

title_update:
    lda fire_edge
    beq title_update_done
    jsr start_game
title_update_done:
    rts

gameover_update:
    lda fire_edge
    beq gameover_update_done
    jsr enter_title
gameover_update_done:
    rts

; ---- State transitions ----
start_game:
    lda #0
    sta score_bcd
    sta score_bcd+1
    sta score_bcd+2
    lda #START_LIVES
    sta lives
    lda #1
    sta level
    lda #$00
    sta extra_lo
    lda #$50
    sta extra_mid
    lda #$02
    sta extra_hi
    lda #FUEL_MAX
    sta fuel
    lda #12
    sta fuel_tick
    lda #50
    sta fuel_warn_tmr
    lda #0
    sta fuel_flash_tmr
    sta fuel_flash_on
    sta cargo
    sta land_fuel
    jsr update_difficulty
    jsr setup_play_screen
    jsr reset_field
    jsr place_player_center
    lda #0
    sta p_invuln
    lda #$FF
    sta VIC_SPR_EN
    jsr write_player_sprite
    lda #$1F
    sta hud_dirty
    jsr hud_update
    lda #ST_PLAY
    sta game_state
    rts

reset_field:
    lda #0
    sta s_active
    sta es_active
    sta pt_active
    sta pod_active
    sta pod_active+1
    sta fx_active
    sta fx_active+1
    sta fx_double
    sta fx_double+1
    sta fx_fire_tmr
    sta fx_fire_tmr+1
    lda #30
    sta pod_spawn_tmr
    lda #20
    sta fx_spawn_tmr
    lda #0
    sta pt_cooldown
    sta VIC_SPR_MSB
    lda #$FF
    sta $D003
    sta $D005
    sta $D007
    sta $D009
    sta $D00B
    sta $D00D
    sta $D00F
    rts

place_player_center:
    lda #160
    sta p_x
    lda #0
    sta p_x+1
    sta p_xf
    sta p_y
    lda #100
    sta p_y+1
    lda #0
    sta p_facing
    sta p_land_latch
    rts

enter_intro:
    lda #0
    sta VIC_SPR_EN
    sta VIC_BORDER
    sta VIC_BG
    jsr seed_rng
    jsr clear_screen
    jsr draw_background
    jsr draw_stars
    PRINT str_intro_1, SCREEN + 4*40 + 5
    PRINT str_intro_2, SCREEN + 5*40 + 3
    PRINT str_intro_3, SCREEN + 6*40 + 4
    PRINT str_intro_4, SCREEN + 8*40 + 12
    PRINT str_intro_5, SCREEN + 9*40 + 3
    PRINT str_intro_6, SCREEN + 10*40 + 10
    PRINT str_intro_7, SCREEN + 11*40 + 2
    PRINT str_intro_8, SCREEN + 12*40 + 0
    PRINT str_press, SCREEN + 17*40 + 15
    ldx #0
intro_col:
    lda #7
    sta COLOR_RAM + 17*40 + 15,x
    inx
    cpx #10
    bne intro_col
    lda #ST_INTRO
    sta game_state
    rts

enter_title:
    lda #0
    sta VIC_SPR_EN
    sta VIC_BORDER
    sta VIC_BG
    sta state_timer
    jsr seed_rng
    jsr clear_screen
    jsr draw_background
    jsr draw_stars
    PRINT str_title, SCREEN + 6*40 + 11
    PRINT str_press, SCREEN + 12*40 + 15
    PRINT str_high,  SCREEN + 16*40 + 11
    ; Yellow title letters.
    ldx #0
title_col:
    lda #7
    sta COLOR_RAM + 6*40 + 11,x
    inx
    cpx #18
    bne title_col
    ; High score digits.
    lda #<(hi_bcd+2)
    sta ptr1
    lda #>(hi_bcd+2)
    sta ptr1+1
    jsr bcd_to_digits6
    lda #<(SCREEN + 16*40 + 22)
    sta ptr2
    lda #>(SCREEN + 16*40 + 22)
    sta ptr2+1
    jsr draw_digits6
    lda #ST_TITLE
    sta game_state
    rts

enter_gameover:
    lda #0
    sta VIC_SPR_EN
    sta VIC_BORDER
    sta VIC_BG
    sta state_timer
    jsr clear_screen
    jsr draw_background
    jsr draw_stars
    PRINT str_gameover, SCREEN + 4*40 + 15
    PRINT str_score_go, SCREEN + 8*40 + 14
    lda #<(score_bcd+2)
    sta ptr1
    lda #>(score_bcd+2)
    sta ptr1+1
    jsr bcd_to_digits6
    lda #<(SCREEN + 8*40 + 20)
    sta ptr2
    lda #>(SCREEN + 8*40 + 20)
    sta ptr2+1
    jsr draw_digits6
    PRINT str_hi_go, SCREEN + 10*40 + 11
    lda #<(hi_bcd+2)
    sta ptr1
    lda #>(hi_bcd+2)
    sta ptr1+1
    jsr bcd_to_digits6
    lda #<(SCREEN + 10*40 + 22)
    sta ptr2
    lda #>(SCREEN + 10*40 + 22)
    sta ptr2+1
    jsr draw_digits6
    PRINT str_press, SCREEN + 14*40 + 15
    ldx #0
go_col:
    lda #2
    sta COLOR_RAM + 4*40 + 15,x
    inx
    cpx #9
    bne go_col
    SFX1 sfx_gameover_tbl
    lda #ST_GAME_OVER
    sta game_state
    rts

; ---- Screen helpers ----
clear_screen:
    lda #<$0400
    sta ptr1
    lda #>$0400
    sta ptr1+1
    lda #<$D800
    sta ptr2
    lda #>$D800
    sta ptr2+1
    ldx #3
clear_pages:
    ldy #0
clear_page_loop:
    lda #32
    sta (ptr1),y
    lda #1
    sta (ptr2),y
    iny
    bne clear_page_loop
    inc ptr1+1
    inc ptr2+1
    dex
    bne clear_pages
    ldy #0
clear_tail:
    lda #32
    sta (ptr1),y
    lda #1
    sta (ptr2),y
    iny
    cpy #232
    bne clear_tail
    rts

draw_text:
    lda ptr2
    sta ptr3
    lda ptr2+1
    clc
    adc #$D4
    sta ptr3+1
    ldy #0
draw_text_loop:
    lda (ptr1),y
    beq draw_text_done
    cmp #$40
    bcc draw_text_store
    sec
    sbc #$40
draw_text_store:
    sta (ptr2),y
    lda #1
    sta (ptr3),y
    iny
    bne draw_text_loop
draw_text_done:
    rts

draw_stars:
    ldx #0
star_loop:
    lda star_table,x
    cmp #$FF
    beq star_done
    sta tmp1
    inx
    lda star_table,x
    sta tmp2
    lda #0
    sta tmp16
    sta tmp16+1
star_mul40:
    lda tmp16
    clc
    adc #40
    sta tmp16
    lda tmp16+1
    adc #0
    sta tmp16+1
    dec tmp1
    bne star_mul40
    lda tmp16
    clc
    adc tmp2
    sta tmp16
    lda tmp16+1
    adc #0
    sta tmp16+1
    lda tmp16
    clc
    adc #<SCREEN
    sta ptr1
    lda tmp16+1
    adc #>SCREEN
    sta ptr1+1
    lda tmp16
    clc
    adc #<COLOR_RAM
    sta ptr2
    lda tmp16+1
    adc #>COLOR_RAM
    sta ptr2+1
    ldy #0
    lda #GLYPH_STAR
    sta (ptr1),y
    lda #14
    sta (ptr2),y
    inx
    jmp star_loop
star_done:
    rts

setup_play_screen:
    jsr clear_screen
    jsr draw_background
    jsr draw_stars
    PRINT str_score, SCREEN + 0*40 + 0
    PRINT str_lv,    SCREEN + 0*40 + 14
    PRINT str_fuel,  SCREEN + 1*40 + 0
    PRINT str_cargo, SCREEN + 1*40 + 26
    rts

; ---- Sprite MSB helper ----
; Input: A = bit mask, X = high byte (0 = clear bit, nonzero = set bit).
set_msb:
    sta tmp4
    lda VIC_SPR_MSB
    cpx #0
    beq set_msb_clear
    ora tmp4
    sta VIC_SPR_MSB
    rts
set_msb_clear:
    lda tmp4
    eor #$FF
    and VIC_SPR_MSB
    sta VIC_SPR_MSB
    rts

; ---- Modules ----
.include "background.asm"
.include "player.asm"
.include "enemies.asm"
.include "rescue.asm"
.include "hud.asm"
.include "sound.asm"

.segment "SPRITES"
.include "data/sprites.inc"
