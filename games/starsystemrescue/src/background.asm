; background.asm — multicolor bitmap band (rows 18-24), raster split IRQ,
; animated ocean phases and lab lights.

; Raster split: rows 0-17 stay in standard text mode; rows 18-24 use
; multicolor bitmap mode (BMM + MCM).  Top boundary is timed to change mode
; during the horizontal blanking between row 17 and row 18 (raster line 194
; IRQ, writing near the start of line 195); bottom boundary restores text mode
; on line 251 (bottom border).
irq_handler:
    pha
    lda irq_state
    bne irq_bottom
    lda #$01
    sta $D019
    sec
    lda #6
irq_delay:
    sbc #1
    bne irq_delay
    lda #$3B
    sta VIC_CTRL1
    lda #$D8
    sta VIC_CTRL2
    lda #251
    sta VIC_RASTER
    lda #1
    sta irq_state
    pla
    rti
irq_bottom:
    lda #$01
    sta $D019
    lda #$1B
    sta VIC_CTRL1
    lda #$C8
    sta VIC_CTRL2
    lda #194
    sta VIC_RASTER
    lda #0
    sta irq_state
    pla
    rti

nmi_handler:
    rti

; Copy 160 bytes from (ptr1) to (ptr2) (four 40-byte attribute rows).
copy_160:
    ldy #0
c160_loop:
    lda (ptr1),y
    sta (ptr2),y
    iny
    cpy #160
    bne c160_loop
    rts

; Copy one 320-byte character row of the current ocean phase bitmap.
; Inputs: bg_phase (0..7), bg_copy_row (0..2).  Clobbers A/X/Y/ptr1/ptr2.
copy_ocean_row:
    lda bg_phase
    asl a
    tax
    lda ocean_phase_ptrs,x
    sta ptr1
    lda ocean_phase_ptrs+1,x
    sta ptr1+1
    lda #<OCEAN_BITMAP
    sta ptr2
    lda #>OCEAN_BITMAP
    sta ptr2+1
    ldx bg_copy_row
    beq cor_ready
cor_off:
    lda ptr1
    clc
    adc #$40
    sta ptr1
    lda ptr1+1
    adc #$01
    sta ptr1+1
    lda ptr2
    clc
    adc #$40
    sta ptr2
    lda ptr2+1
    adc #$01
    sta ptr2+1
    dex
    bne cor_off
cor_ready:
    ldy #0
cor_page:
    lda (ptr1),y
    sta (ptr2),y
    iny
    bne cor_page
    inc ptr1+1
    inc ptr2+1
    ldy #0
cor_tail:
    lda (ptr1),y
    sta (ptr2),y
    iny
    cpy #64
    bne cor_tail
    rts

; Copy 120 bytes from (ptr1) to (ptr2) (ocean rows 22-24).
copy_120:
    ldy #0
c120_loop:
    lda (ptr1),y
    sta (ptr2),y
    iny
    cpy #120
    bne c120_loop
    rts

; Apply the per-phase ocean screen/color attributes (rows 22-24) to screen
; RAM and colour RAM.  Shore cells swap their accent colour (foam white vs
; light blue) per phase.  Clobbers A/X/Y/ptr1/ptr2.
apply_ocean_attrs:
    lda #<ocean_screen_attrs
    sta ptr1
    lda #>ocean_screen_attrs
    sta ptr1+1
    lda #<(SCREEN + 22*40)
    sta ptr2
    lda #>(SCREEN + 22*40)
    sta ptr2+1
    jsr copy_120
    lda bg_phase
    asl a
    tax
    lda ocean_color_ptrs,x
    sta ptr1
    lda ocean_color_ptrs+1,x
    sta ptr1+1
    lda #<(COLOR_RAM + 22*40)
    sta ptr2
    lda #>(COLOR_RAM + 22*40)
    sta ptr2+1
    jsr copy_120
    rts

; Copy 1280 bytes from (ptr1) to (ptr2) (five 256-byte pages = four
; 320-byte cell-major static band rows).
copy_1280:
    ldx #5
c1280_page:
    ldy #0
c1280_loop:
    lda (ptr1),y
    sta (ptr2),y
    iny
    bne c1280_loop
    inc ptr1+1
    inc ptr2+1
    dex
    bne c1280_page
    rts

; Apply the animated light colours for phase A (0..7).  The upgraded lab
; has three animated window cells alongside the beacon (four total), while
; the standard lab has two window cells (three total).
apply_light_colors:
    ldx base_upgraded
    bne alc_upgraded
    sta tmp1
    asl a
    clc
    adc tmp1
    sta tmp1
    ldx #0
alc_loop:
    txa
    asl a
    tay
    lda light_cell_addrs,y
    sta ptr2
    lda light_cell_addrs+1,y
    sta ptr2+1
    txa
    clc
    adc tmp1
    tay
    lda light_colors,y
    ldy #0
    sta (ptr2),y
    inx
    cpx #3
    bne alc_loop
    rts
alc_upgraded:
    asl a
    asl a
    sta tmp1
    ldx #0
alc_up_loop:
    txa
    asl a
    tay
    lda up_light_cell_addrs,y
    sta ptr2
    lda up_light_cell_addrs+1,y
    sta ptr2+1
    txa
    clc
    adc tmp1
    tay
    lda up_light_colors,y
    ldy #0
    sta (ptr2),y
    inx
    cpx #4
    bne alc_up_loop
    rts

; Full background setup: restore ocean phase 0 (bitmap + attributes) and
; draw the current lab (static rows 18-21 + light colours).
draw_background:
    lda #0
    sta bg_phase
    sta bg_copy_row
db_ocean_rows:
    jsr copy_ocean_row
    inc bg_copy_row
    lda bg_copy_row
    cmp #3
    bne db_ocean_rows
    jsr apply_ocean_attrs
    jmp draw_lab

; Draw the standard or level-20 upgraded static band rows 18-21 (Avila ridge
; + lab) and refresh its light colours for the current ocean phase.  Both
; full 4-row static blocks (bitmap + screen/colour attrs) are stored in
; BGDATA so the lab can revert on a new game and upgrade mid-play.  Ocean
; rows 22-24 are untouched.
draw_lab:
    lda #0
    sta base_upgraded
    lda level
    cmp #LAB_UPGRADE_LEVEL
    bcc dl_std
    lda #1
    sta base_upgraded
    lda #<up_static_bitmap
    sta ptr1
    lda #>up_static_bitmap
    sta ptr1+1
    jmp dl_bitmap
dl_std:
    lda #<std_static_bitmap
    sta ptr1
    lda #>std_static_bitmap
    sta ptr1+1
dl_bitmap:
    lda #<BAND_BITMAP
    sta ptr2
    lda #>BAND_BITMAP
    sta ptr2+1
    jsr copy_1280
    lda base_upgraded
    beq dl_screen_std
    lda #<up_static_screen_attrs
    sta ptr1
    lda #>up_static_screen_attrs
    sta ptr1+1
    jmp dl_screen
dl_screen_std:
    lda #<std_static_screen_attrs
    sta ptr1
    lda #>std_static_screen_attrs
    sta ptr1+1
dl_screen:
    lda #<(SCREEN + 18*40)
    sta ptr2
    lda #>(SCREEN + 18*40)
    sta ptr2+1
    jsr copy_160
    lda base_upgraded
    beq dl_color_std
    lda #<up_static_color_attrs
    sta ptr1
    lda #>up_static_color_attrs
    sta ptr1+1
    jmp dl_color
dl_color_std:
    lda #<std_static_color_attrs
    sta ptr1
    lda #>std_static_color_attrs
    sta ptr1+1
dl_color:
    lda #<(COLOR_RAM + 18*40)
    sta ptr2
    lda #>(COLOR_RAM + 18*40)
    sta ptr2+1
    jsr copy_160
    lda bg_phase
    jsr apply_light_colors
    rts

; Called once per frame from main_loop: every 4 frames advance the 8-phase
; ocean/lab-light animation ((frame_ctr >> 2) & 7).  The three character rows
; of the ocean bitmap are spread over three consecutive frames to keep the
; per-frame cost well inside the PAL frame budget; the per-phase ocean
; attributes and lab lights update on the phase tick frame.
update_background:
    lda bg_copy_row
    cmp #3
    bcs ub_check_phase
    jsr copy_ocean_row
    inc bg_copy_row
    rts
ub_check_phase:
    lda frame_ctr
    and #$03
    bne ub_done
    lda frame_ctr
    lsr a
    lsr a
    and #$07
    cmp bg_phase
    beq ub_done
    sta bg_phase
    jsr apply_light_colors
    jsr apply_ocean_attrs
    lda #0
    sta bg_copy_row
    jsr copy_ocean_row
    inc bg_copy_row
ub_done:
    rts
