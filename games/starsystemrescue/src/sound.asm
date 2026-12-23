; sound.asm — non-blocking SID effect sequencer (voice 1 and voice 2).
; Table entries: duration, freq_lo, freq_hi, control, attack/decay, sustain/release.
; A 1-byte 0 terminates a sequence.

sound_update:
    lda snd1_tmr
    beq sound_v2
    dec snd1_tmr
    bne sound_v2
    jsr sound1_load
sound_v2:
    lda snd2_tmr
    beq sound_done
    dec snd2_tmr
    bne sound_done
    jsr sound2_load
sound_done:
    rts

sound1_load:
    ldy #0
    lda (snd1_ptr),y
    beq s1_end
    sta snd1_tmr
    iny
    lda (snd1_ptr),y
    sta SID_V1_FREQ_LO
    iny
    lda (snd1_ptr),y
    sta SID_V1_FREQ_HI
    iny
    lda (snd1_ptr),y
    sta tmp1
    and #$FE
    sta SID_V1_CTRL
    lda tmp1
    sta SID_V1_CTRL
    iny
    lda (snd1_ptr),y
    sta SID_V1_AD
    iny
    lda (snd1_ptr),y
    sta SID_V1_SR
    lda snd1_ptr
    clc
    adc #6
    sta snd1_ptr
    lda snd1_ptr+1
    adc #0
    sta snd1_ptr+1
    rts
s1_end:
    lda #0
    sta SID_V1_CTRL
    sta snd1_tmr
    rts

sound2_load:
    ldy #0
    lda (snd2_ptr),y
    beq s2_end
    sta snd2_tmr
    iny
    lda (snd2_ptr),y
    sta SID_V2_FREQ_LO
    iny
    lda (snd2_ptr),y
    sta SID_V2_FREQ_HI
    iny
    lda (snd2_ptr),y
    sta tmp1
    and #$FE
    sta SID_V2_CTRL
    lda tmp1
    sta SID_V2_CTRL
    iny
    lda (snd2_ptr),y
    sta SID_V2_AD
    iny
    lda (snd2_ptr),y
    sta SID_V2_SR
    lda snd2_ptr
    clc
    adc #6
    sta snd2_ptr
    lda snd2_ptr+1
    adc #0
    sta snd2_ptr+1
    rts
s2_end:
    lda #0
    sta SID_V2_CTRL
    sta snd2_tmr
    rts

.pushseg
.segment "DATA"

sfx_shoot_tbl:
    .byte 4, $D2, $4F, $41, $08, $A0   ; 1200 Hz pulse blip
    .byte 0

sfx_pickup_tbl:
    .byte 3, $CE, $22, $41, $08, $A0   ; C5
    .byte 3, $DA, $2B, $41, $08, $A0   ; E5
    .byte 0

sfx_cargofull_tbl:
    .byte 6, $9C, $45, $41, $0A, $A0   ; C6
    .byte 6, $B4, $57, $41, $0A, $A0   ; E6
    .byte 6, $4C, $68, $41, $0A, $A0   ; G6
    .byte 0

sfx_landing_tbl:
    .byte 8, $CE, $22, $11, $08, $A0   ; C5 triangle
    .byte 8, $DA, $2B, $11, $08, $A0   ; E5
    .byte 9, $26, $34, $11, $08, $A0   ; G5
    .byte 0

; Ascending six-note ring chime; one note is triggered per disembarking crew.
sfx_chime_tbl:
    .byte 6, $9C, $45, $41, $08, $A0   ; C6
    .byte 6, $B4, $57, $41, $08, $A0   ; E6
    .byte 6, $4C, $68, $41, $08, $A0   ; G6
    .byte 6, $38, $8B, $41, $08, $A0   ; C7
    .byte 6, $68, $AF, $41, $08, $A0   ; E7
    .byte 6, $98, $D0, $41, $08, $A0   ; G7
    .byte 0

sfx_gameover_tbl:
    .byte 15, $13, $1A, $41, $0A, $A0  ; G4
    .byte 15, $ED, $15, $41, $0A, $A0  ; E4
    .byte 15, $67, $11, $41, $0A, $A0  ; C4
    .byte 15, $A2, $0E, $41, $0A, $A0  ; A3
    .byte 0

sfx_kill_tbl:
    .byte 10, $00, $30, $81, $09, $F0  ; noise burst
    .byte 0

sfx_fuel_tbl:
    .byte 4, $D2, $4F, $41, $0A, $A0   ; 1200 Hz alarm high
    .byte 4, $37, $35, $41, $0A, $A0   ; 800 Hz alarm low
    .byte 4, $D2, $4F, $41, $0A, $A0   ; 1200 Hz alarm high
    .byte 4, $37, $35, $41, $0A, $A0   ; 800 Hz alarm low
    .byte 0

sfx_death_tbl:
    .byte 4, $00, $40, $21, $09, $A0
    .byte 4, $00, $38, $21, $09, $A0
    .byte 4, $00, $30, $21, $09, $A0
    .byte 4, $00, $28, $21, $09, $A0
    .byte 4, $00, $20, $21, $09, $A0
    .byte 4, $00, $18, $21, $09, $A0
    .byte 4, $00, $10, $21, $09, $A0
    .byte 4, $00, $08, $21, $09, $A0
    .byte 0

.popseg
