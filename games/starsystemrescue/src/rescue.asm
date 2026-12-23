; rescue.asm — RNG helpers, rescue pods, fuel, landing and level completion.

; ---- RNG (8-bit LFSR, polynomial x^8+x^4+x^3+x^2+1) ----
seed_rng:
    lda frame_ctr
    sta rng_seed
    bne seed_rng_done
    lda #1
    sta rng_seed
seed_rng_done:
    rts

rand_byte:
    lda rng_seed
    asl a
    bcc rand_no_xor
    eor #$1D
rand_no_xor:
    sta rng_seed
    rts

; Random playfield Y in 24..150, returned in A.
rand_pit_y:
    jsr rand_byte
    and #$7F
    cmp #127
    bcc rand_pit_y_ok
    lda #126
rand_pit_y_ok:
    clc
    adc #24
    rts

; Random pod X in 24..296 (16-bit result in tmp16).
rand_pod_x:
    jsr rand_byte
    sta tmp16
    jsr rand_byte
    and #$01
    sta tmp16+1
    lda tmp16+1
    beq rand_pod_x_add
    lda tmp16
    cmp #$11
    bcc rand_pod_x_add
    lda tmp16
    sec
    sbc #$11
    sta tmp16
    lda tmp16+1
    sbc #$01
    sta tmp16+1
rand_pod_x_add:
    lda tmp16
    clc
    adc #24
    sta tmp16
    lda tmp16+1
    adc #0
    sta tmp16+1
    rts

; Random pod spawn delay 50..150 frames, returned in A.
rand_delay_pod:
    jsr rand_byte
    cmp #202
    bcc rand_delay_lt202
    sec
    sbc #202
    jmp rand_delay_add
rand_delay_lt202:
    cmp #101
    bcc rand_delay_add
    sec
    sbc #101
rand_delay_add:
    clc
    adc #50
    rts

; ---- Pods ----
update_pods:
    lda pod_spawn_tmr
    beq pods_try_spawn
    dec pod_spawn_tmr
    jmp pods_move
pods_try_spawn:
    lda pod_active
    beq pods_slot0
    lda pod_active+1
    beq pods_slot1
    jmp pods_move
pods_slot0:
    ldx #0
    jmp pods_do_spawn
pods_slot1:
    ldx #1
pods_do_spawn:
    stx tmp3
    lda #1
    sta pod_active,x
    jsr rand_pod_x
    ldx tmp3
    lda tmp16
    sta pod_x_lo,x
    lda tmp16+1
    sta pod_x_hi,x
    jsr rand_pit_y
    ldx tmp3
    sta pod_y,x
    lda #0
    sta pod_xf,x
    jsr rand_byte
    ldx tmp3
    and #$01
    sta pod_dir,x
    jsr rand_delay_pod
    sta pod_spawn_tmr

pods_move:
    ldx #0
pods_loop:
    lda pod_active,x
    bne pods_process
    jmp pods_next
pods_process:
    stx tmp3
    lda pod_dir,x
    bne pods_left
    lda pod_xf,x
    clc
    adc #$40
    sta pod_xf,x
    lda pod_x_lo,x
    adc #0
    sta pod_x_lo,x
    lda pod_x_hi,x
    adc #0
    sta pod_x_hi,x
    lda pod_x_hi,x
    cmp #1
    bcc pods_write
    bne pods_bounce_r
    lda pod_x_lo,x
    cmp #$29
    bcc pods_write
pods_bounce_r:
    lda #$28
    sta pod_x_lo,x
    lda #$01
    sta pod_x_hi,x
    lda #0
    sta pod_xf,x
    lda #1
    sta pod_dir,x
    jmp pods_write
pods_left:
    lda pod_xf,x
    sec
    sbc #$40
    sta pod_xf,x
    lda pod_x_lo,x
    sbc #0
    sta pod_x_lo,x
    lda pod_x_hi,x
    sbc #0
    sta pod_x_hi,x
    bcs pods_write
    lda #0
    sta pod_x_lo,x
    sta pod_x_hi,x
    sta pod_xf,x
    sta pod_dir,x
pods_write:
    stx tmp3
    txa
    asl a
    tay
    lda pod_y,x
    clc
    adc #SPRITE_Y_OFFSET
    sta $D00B,y
    lda pod_x_lo,x
    clc
    adc #SPRITE_X_OFFSET
    sta $D00A,y
    lda pod_x_hi,x
    adc #0
    sta tmp2
    lda #$20
    ldx tmp3
    beq pods_mask
    lda #$40
pods_mask:
    ldx tmp2
    jsr set_msb
    ldx tmp3
pods_next:
    inx
    cpx #POD_MAX
    beq pods_done
    jmp pods_loop
pods_done:
    rts

; ---- Fuel ----
update_fuel:
    lda fuel
    beq fuel_kill
    dec fuel_tick
    bne fuel_after_tick
    lda #12
    sta fuel_tick
    dec fuel
    lda hud_dirty
    ora #HUD_FUEL
    sta hud_dirty
    lda fuel
    beq fuel_kill
fuel_after_tick:
    lda fuel
    cmp #21
    bcs fuel_no_warn
    dec fuel_warn_tmr
    bne fuel_flash
    lda #50
    sta fuel_warn_tmr
    SFX2 sfx_fuel_tbl
fuel_flash:
    dec fuel_flash_tmr
    bne fuel_done
    lda #6
    sta fuel_flash_tmr
    lda fuel_flash_on
    eor #$01
    sta fuel_flash_on
    lda hud_dirty
    ora #HUD_FUEL
    sta hud_dirty
    rts
fuel_no_warn:
    lda #0
    sta fuel_flash_on
    lda #50
    sta fuel_warn_tmr
    lda #6
    sta fuel_flash_tmr
fuel_done:
    rts
fuel_kill:
    jsr lose_life
    rts

; ---- Landing ----
start_landing:
    lda fuel
    sta land_fuel
    lda #FUEL_MAX
    sta fuel
    lda #12
    sta fuel_tick
    lda #50
    sta fuel_warn_tmr
    lda #6
    sta fuel_flash_tmr
    lda #0
    sta fuel_flash_on
    lda hud_dirty
    ora #HUD_FUEL
    sta hud_dirty
    lda #0
    sta s_active
    sta es_active
    lda #$FF
    sta $D003
    sta $D00F
    lda #ST_LANDING
    sta game_state
    lda #25
    sta state_timer
    SFX1 sfx_landing_tbl
    rts

landing_update:
    jsr hud_update
    dec state_timer
    beq landing_finish
    lda state_timer
    and #$04
    beq landing_off
    lda VIC_SPR_EN
    ora #$01
    sta VIC_SPR_EN
    rts
landing_off:
    lda VIC_SPR_EN
    and #$FE
    sta VIC_SPR_EN
    rts
landing_finish:
    lda cargo
    cmp #CARGO_MAX
    beq landing_full
    cmp #1
    bcs landing_partial
    jsr advance_landing_stage
    jsr lose_life
    rts
landing_partial:
    dec cargo
    lda hud_dirty
    ora #HUD_CARGO
    sta hud_dirty
    jsr advance_landing_stage
    lda VIC_SPR_EN
    ora #$01
    sta VIC_SPR_EN
    lda #ST_PLAY
    sta game_state
    jsr hud_update
    rts
landing_full:
    lda #ST_DISEMBARK
    sta game_state
    lda #4
    sta state_timer
    rts

; Advance the landing/difficulty stage (internal level capped at 255).
advance_landing_stage:
    lda level
    cmp #255
    beq advance_stage_recalc
    inc level
    lda level
    cmp #LAB_UPGRADE_LEVEL
    bne advance_stage_recalc
    jsr draw_lab
advance_stage_recalc:
    jsr update_difficulty
    lda hud_dirty
    ora #HUD_LEVEL
    sta hud_dirty
    rts

disembark_update:
    jsr hud_update
    dec state_timer
    bne disembark_done
    ; One rescued crew member leaves the cargo HUD.
    dec cargo
    lda hud_dirty
    ora #HUD_CARGO
    sta hud_dirty
    ; Award rescue_points for this crew member.
    lda rescue_pts
    sta add_lo
    lda rescue_pts+1
    sta add_hi
    jsr add_score_16
    ; Play the next ascending chime note (index = 5 - cargo).
    lda #5
    sec
    sbc cargo
    sta tmp1
    asl a
    clc
    adc tmp1
    asl a
    clc
    adc #<sfx_chime_tbl
    sta snd1_ptr
    lda #>sfx_chime_tbl
    adc #0
    sta snd1_ptr+1
    jsr sound1_load
    jsr hud_update
    lda cargo
    beq full_landing_finish
    lda #4
    sta state_timer
disembark_done:
    rts

full_landing_finish:
    ; Apply landing_bonus = land_fuel * 10 after all six crew are disembarked.
    lda #0
    sta add_lo
    sta add_hi
    ldx #10
landing_f10:
    lda add_lo
    clc
    adc land_fuel
    sta add_lo
    lda add_hi
    adc #0
    sta add_hi
    dex
    bne landing_f10
    jsr add_score_16
    ; Banner shows the landing just completed (level is still pre-increment).
    jsr draw_level_message
    jsr advance_landing_stage
    lda hud_dirty
    ora #HUD_CARGO|HUD_LEVEL
    sta hud_dirty
    jsr hud_update
    lda #0
    sta VIC_SPR_EN
    lda #ST_LEVEL_CMPL
    sta game_state
    lda #50
    sta state_timer
    rts

draw_level_message:
    PRINT str_level, SCREEN + 12*40 + 15
    lda #<(SCREEN + 12*40 + 23)
    sta ptr2
    lda #>(SCREEN + 12*40 + 23)
    sta ptr2+1
    jsr draw_level_digits
    rts

levelcomplete_update:
    dec state_timer
    beq levelcomplete_finish
    lda state_timer
    and #$08
    beq levelcomplete_black
    lda #7
    jmp levelcomplete_flash
levelcomplete_black:
    lda #0
levelcomplete_flash:
    ldx #0
levelcomplete_col:
    sta COLOR_RAM + 12*40 + 15,x
    inx
    cpx #10
    bne levelcomplete_col
    rts
levelcomplete_finish:
    jsr setup_play_screen
    jsr reset_field
    jsr place_player_center
    lda #0
    sta p_invuln
    sta cargo
    sta fuel_flash_on
    lda #FUEL_MAX
    sta fuel
    lda #12
    sta fuel_tick
    lda #50
    sta fuel_warn_tmr
    lda #6
    sta fuel_flash_tmr
    lda #$FF
    sta VIC_SPR_EN
    jsr write_player_sprite
    lda #$1F
    sta hud_dirty
    jsr hud_update
    lda #ST_PLAY
    sta game_state
    rts
