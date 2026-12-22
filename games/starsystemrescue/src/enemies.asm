; enemies.asm — fighters, patrol ship, enemy shot.

update_fighters:
    lda fx_spawn_tmr
    beq fx_try_spawn
    dec fx_spawn_tmr
    jmp fx_move_all

fx_try_spawn:
    lda fx_active
    clc
    adc fx_active+1
    cmp max_fx
    bcc fx_try_spawn_ok
    jmp fx_move_all
fx_try_spawn_ok:
    lda fx_active
    beq fx_spawn_slot0
    lda fx_active+1
    beq fx_spawn_slot1
    jmp fx_move_all
fx_spawn_slot0:
    ldx #0
    jmp fx_do_spawn
fx_spawn_slot1:
    ldx #1
fx_do_spawn:
    stx tmp3
    lda #1
    sta fx_active,x
    lda #0
    sta fx_xf,x
    sta fx_bounce,x
    lda #30
    sta fx_drift,x
    jsr rand_byte
    and #$01
    beq fx_spawn_left
    ; Enter from just off the right edge at x=320, moving left.
    ldx tmp3
    lda #$40
    sta fx_x_lo,x
    lda #$01
    sta fx_x_hi,x
    lda #1
    sta fx_dir,x
    jmp fx_spawn_y
fx_spawn_left:
    ; Enter from just off the left edge at x=-24, moving right.
    ldx tmp3
    lda #$E8
    sta fx_x_lo,x
    lda #$FF
    sta fx_x_hi,x
    lda #0
    sta fx_dir,x
fx_spawn_y:
    jsr rand_pit_y
    ldx tmp3
    sta fx_y,x
    lda #0
    sta fx_double,x
    lda level
    cmp #10
    bcc fx_set_ptr
    cmp #22
    bcs fx_spawn_double_half
    jsr rand_byte
    and #$03
    bne fx_set_ptr
    jmp fx_spawn_mark_double
fx_spawn_double_half:
    jsr rand_byte
    and #$01
    bne fx_set_ptr
fx_spawn_mark_double:
    ldx tmp3
    lda #1
    sta fx_double,x
fx_set_ptr:
    ldx tmp3
    lda fx_double,x
    beq fx_ptr_single
    lda #$88
    jmp fx_ptr_write
fx_ptr_single:
    txa
    clc
    adc #$83
fx_ptr_write:
    sta $07FB,x
    ldx tmp3
    ; Formation fighters turn yellow once formations can fire (level 15+).
    lda fx_double,x
    beq fx_color_base
    lda level
    cmp #FORMATION_FIRE_LEVEL
    bcc fx_color_base
    lda #FIGHTER_COLOR_YELLOW
    jmp fx_color_write
fx_color_base:
    lda level
    cmp #FIGHTER_PINK_LEVEL
    bcc fx_color_green
    lda #FIGHTER_COLOR_PINK
    jmp fx_color_write
fx_color_green:
    lda #FIGHTER_COLOR_GREEN
fx_color_write:
    sta VIC_SPR_COL+3,x
    ; Formations are ready to fire from spawn; reset to 90 after a shot.
    lda #0
    sta fx_fire_tmr,x
    jsr rand_byte
    and #$3F
    clc
    adc #60
    sta fx_spawn_tmr

fx_move_all:
    ldx #0
fx_loop:
    lda fx_active,x
    bne fx_process
    jmp fx_next
fx_process:
    stx tmp3
    lda fx_dir,x
    bne fx_left
    ; Move right using fx_speed (8.8 word).
    lda fx_xf,x
    clc
    adc fx_speed
    sta fx_xf,x
    lda fx_x_lo,x
    adc fx_speed+1
    sta fx_x_lo,x
    lda fx_x_hi,x
    adc #0
    sta fx_x_hi,x
    lda fx_x_hi,x
    beq fx_do_drift
    cmp #$FF
    beq fx_do_drift
    cmp #1
    bne fx_despawn
    lda fx_x_lo,x
    cmp #$40
    bcs fx_despawn
    jmp fx_do_drift
fx_left:
    lda fx_xf,x
    sec
    sbc fx_speed
    sta fx_xf,x
    lda fx_x_lo,x
    sbc fx_speed+1
    sta fx_x_lo,x
    lda fx_x_hi,x
    sbc #0
    sta fx_x_hi,x
    lda fx_x_hi,x
    beq fx_do_drift
    cmp #1
    beq fx_do_drift
    cmp #$FF
    bne fx_despawn
    lda fx_x_lo,x
    cmp #$E8
    beq fx_despawn
    bcs fx_do_drift
    jmp fx_despawn
fx_despawn:
    lda #0
    sta fx_active,x
    txa
    asl a
    tay
    lda #$FF
    sta $D007,y
    ldx tmp3
    jmp fx_next
fx_do_drift:
    dec fx_drift,x
    bne fx_write
    lda #30
    sta fx_drift,x
    jsr rand_byte
    ldx tmp3
    and #$01
    beq fx_drift_up
    lda fx_y,x
    cmp #150
    bcs fx_write
    inc fx_y,x
    jmp fx_write
fx_drift_up:
    lda fx_y,x
    cmp #18
    bcc fx_write
    beq fx_write
    dec fx_y,x
    jmp fx_write
fx_write:
    stx tmp3
    lda frame_ctr
    lsr a
    lsr a
    and #$03
    tay
    lda fx_bounce_tbl,y
    sta fx_bounce,x
    lda fx_double,x
    beq fx_anim_single
    lda fx_form_tbl,y
    jmp fx_anim_store
fx_anim_single:
    lda fx_anim_tbl,y
fx_anim_store:
    sta $07FB,x
fx_anim_done:
    txa
    asl a
    tay
    lda fx_y,x
    sec
    sbc fx_bounce,x
    clc
    adc #SPRITE_Y_OFFSET
    sta $D007,y
    lda fx_x_lo,x
    clc
    adc #SPRITE_X_OFFSET
    sta $D006,y
    lda fx_x_hi,x
    adc #0
    sta tmp2
    lda #$08
    ldx tmp3
    beq fx_mask
    lda #$10
fx_mask:
    ldx tmp2
    jsr set_msb
    ldx tmp3
    lda fx_double,x
    beq fx_next
    lda level
    cmp #15
    bcc fx_next
    lda fx_fire_tmr,x
    beq fx_do_fire
    dec fx_fire_tmr,x
    jmp fx_next
fx_do_fire:
    ; Fire only when the formation is directly above the player: above
    ; the player's Y and horizontally aligned for the shot to hit.
    lda fx_y,x
    cmp p_y+1
    bcs fx_next
    lda fx_x_lo,x
    sta tmp16
    lda fx_x_hi,x
    sta tmp16+1
    jsr check_aim_x
    bcc fx_next
    lda es_active
    bne fx_next
    lda #90
    sta fx_fire_tmr,x
    lda #1
    sta es_active
    lda fx_x_lo,x
    sta es_x
    lda fx_x_hi,x
    sta es_x+1
    lda fx_y,x
    clc
    adc #12
    sta es_y
    jmp fx_next
fx_next:
    inx
    cpx #MAX_FIGHTERS
    beq fx_done
    jmp fx_loop
fx_done:
    rts

; Ping-pong wing-flap sequence: frame 1 (up), frame 2 (mid), frame 3 (down), mid.
fx_anim_tbl:
    .byte $83, $84, $8B, $84

; Opposite-phase formation sequence: left up/right down, both mid,
; left down/right up, both mid.
fx_form_tbl:
    .byte $88, $89, $8A, $89

; Upward bounce in pixels for each flap phase: 0, 1, 2, 1.
fx_bounce_tbl:
    .byte 0, 1, 2, 1

; ---- Patrol ship ----
update_patrol:
    lda pt_cooldown
    beq pt_check_spawn
    dec pt_cooldown
pt_check_spawn:
    lda pt_active
    bne pt_move
    lda cargo
    cmp #CARGO_MAX
    beq pt_cargo_ok
    jmp pt_done
pt_cargo_ok:
    lda pt_allowed
    bne pt_allow_ok
    jmp pt_done
pt_allow_ok:
    lda pt_cooldown
    beq pt_do_spawn
    jmp pt_done
pt_do_spawn:
    ; Spawn just off-screen at a side, moving inward.
    lda #1
    sta pt_active
    lda #0
    sta pt_xf
    lda #20
    sta pt_y
    lda #90
    sta pt_fire_tmr
    jsr rand_byte
    and #$01
    beq pt_spawn_left
    lda #$40
    sta pt_x
    lda #$01
    sta pt_x+1
    lda #1
    sta pt_dir
    jmp pt_move
pt_spawn_left:
    lda #$E8
    sta pt_x
    lda #$FF
    sta pt_x+1
    lda #0
    sta pt_dir
pt_move:
    lda pt_dir
    bne pt_left
    lda pt_xf
    clc
    adc pt_speed
    sta pt_xf
    lda pt_x
    adc pt_speed+1
    sta pt_x
    lda pt_x+1
    adc #0
    sta pt_x+1
    lda pt_x+1
    beq pt_write
    cmp #$FF
    beq pt_write
    cmp #1
    bne pt_bounce_r
    lda pt_x
    cmp #$29
    bcc pt_write
pt_bounce_r:
    lda #$28
    sta pt_x
    lda #$01
    sta pt_x+1
    lda #0
    sta pt_xf
    lda #1
    sta pt_dir
    jmp pt_write
pt_left:
    lda pt_xf
    sec
    sbc pt_speed
    sta pt_xf
    lda pt_x
    sbc pt_speed+1
    sta pt_x
    lda pt_x+1
    sbc #0
    sta pt_x+1
    bcs pt_write
    lda #0
    sta pt_x
    sta pt_x+1
    sta pt_xf
    sta pt_dir
pt_write:
    lda pt_x
    clc
    adc #SPRITE_X_OFFSET
    sta $D004
    lda pt_x+1
    adc #0
    tax
    lda pt_y
    clc
    adc #SPRITE_Y_OFFSET
    sta $D005
    lda #$04
    jsr set_msb
    lda pt_fire_tmr
    beq pt_try_fire
    dec pt_fire_tmr
    rts
pt_try_fire:
    ; Fire only when the patrol ship is directly above the player: above
    ; the player's Y and horizontally aligned for the shot to hit.
    lda pt_y
    cmp p_y+1
    bcs pt_no_fire
    lda pt_x
    sta tmp16
    lda pt_x+1
    sta tmp16+1
    jsr check_aim_x
    bcc pt_no_fire
    lda es_active
    bne pt_no_fire
    lda #1
    sta es_active
    lda pt_x
    sta es_x
    lda pt_x+1
    sta es_x+1
    lda pt_y
    clc
    adc #12
    sta es_y
    lda #90
    sta pt_fire_tmr
pt_no_fire:
pt_done:
    rts

; Return carry set when tmp16 (enemy shot origin X) is within
; ENEMY_AIM_TOL of the player X, i.e. a shot fired there would hit.
; Uses A, tmp1, tmp2; preserves X.
check_aim_x:
    lda tmp16
    sec
    sbc p_x
    sta tmp1
    lda tmp16+1
    sbc p_x+1
    bcs cax_positive
    sta tmp2
    lda #0
    sec
    sbc tmp1
    sta tmp1
    lda #0
    sbc tmp2
    cmp #1
    bcs cax_miss
    lda tmp1
    cmp #(ENEMY_AIM_TOL+1)
    bcs cax_miss
    sec
    rts
cax_positive:
    cmp #1
    bcs cax_miss
    lda tmp1
    cmp #(ENEMY_AIM_TOL+1)
    bcs cax_miss
    sec
    rts
cax_miss:
    clc
    rts

; ---- Enemy shot ----
update_eshot:
    lda es_active
    beq es_done
    lda es_y
    clc
    adc #2
    sta es_y
    cmp #EARTH_LINE
    bcs es_despawn
    lda es_x
    clc
    adc #SPRITE_X_OFFSET
    sta $D00E
    lda es_x+1
    adc #0
    tax
    lda es_y
    clc
    adc #SPRITE_Y_OFFSET
    sta $D00F
    lda #$80
    jsr set_msb
    rts
es_despawn:
    lda #0
    sta es_active
    lda #$FF
    sta $D00F
es_done:
    rts
