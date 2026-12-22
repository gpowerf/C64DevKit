; player.asm — player movement, shooting, collision, life/death, PLAY tick.

play_update:
    jsr update_fuel
    lda game_state
    cmp #ST_PLAY
    bne play_update_hud
    jsr update_player
    lda game_state
    cmp #ST_PLAY
    bne play_update_hud
    jsr update_shot
    jsr update_pods
    jsr update_fighters
    jsr update_patrol
    jsr update_eshot
    jsr do_collisions
play_update_hud:
    jsr hud_update
    rts

; ---- Player update ----
update_player:
    lda input_state
    and #IN_RIGHT
    beq up_chk_left
    jsr player_move_right
up_chk_left:
    lda input_state
    and #IN_LEFT
    beq up_chk_up
    jsr player_move_left
up_chk_up:
    lda input_state
    and #IN_UP
    beq up_chk_down
    jsr player_move_up
up_chk_down:
    lda input_state
    and #IN_DOWN
    beq up_chk_fire
    jsr player_move_down
up_chk_fire:
    lda input_state
    and #IN_FIRE
    beq up_no_fire
    lda s_active
    bne up_no_fire
    jsr player_fire_shot
up_no_fire:
    lda p_invuln
    beq up_no_inv
    dec p_invuln
up_no_inv:
    lda p_y+1
    cmp #SHIP_Y_LAND
    bcs up_at_land
    lda #0
    sta p_land_latch
up_at_land:
    lda input_state
    and #IN_DOWN
    beq up_write_sprite
    lda p_y+1
    cmp #SHIP_Y_LAND
    bcc up_write_sprite
    lda p_land_latch
    bne up_write_sprite
    lda #1
    sta p_land_latch
    lda p_x+1
    bne up_land_miss
    lda p_x
    cmp #LAND_X_MIN
    bcc up_land_miss
    cmp #(LAND_X_MAX+1)
    bcs up_land_miss
    jsr start_landing
    jmp up_write_sprite
up_land_miss:
    jsr lose_life
up_write_sprite:
    jsr write_player_sprite
    rts

player_move_right:
    lda #0
    sta p_facing
    lda p_x
    clc
    adc #2
    sta p_x
    lda p_x+1
    adc #0
    sta p_x+1
    lda p_x+1
    cmp #>SHIP_X_MAX
    bcc pmr_ok
    bne pmr_clamp
    lda p_x
    cmp #<(SHIP_X_MAX+1)
    bcc pmr_ok
pmr_clamp:
    lda #<SHIP_X_MAX
    sta p_x
    lda #>SHIP_X_MAX
    sta p_x+1
pmr_ok:
    rts

player_move_left:
    lda #1
    sta p_facing
    lda p_x+1
    bne pml_sub
    lda p_x
    cmp #2
    bcc pml_clamp
pml_sub:
    lda p_x
    sec
    sbc #2
    sta p_x
    lda p_x+1
    sbc #0
    sta p_x+1
    rts
pml_clamp:
    lda #0
    sta p_x
    sta p_x+1
    rts

player_move_up:
    lda p_y
    sec
    sbc #$80
    sta p_y
    lda p_y+1
    sbc #$01
    sta p_y+1
    lda p_y+1
    cmp #SHIP_Y_MIN
    bcs pmu_ok
    lda #0
    sta p_y
    lda #SHIP_Y_MIN
    sta p_y+1
pmu_ok:
    rts

player_move_down:
    lda p_y
    clc
    adc #$80
    sta p_y
    lda p_y+1
    adc #$01
    sta p_y+1
    lda p_y+1
    cmp #SHIP_Y_LAND
    bcc pmd_ok
    bne pmd_clamp
    lda p_y
    beq pmd_ok
pmd_clamp:
    lda #0
    sta p_y
    lda #SHIP_Y_LAND
    sta p_y+1
pmd_ok:
    rts

player_fire_shot:
    lda #1
    sta s_active
    lda p_facing
    sta s_dir
    bne pfs_left
    ; Right: spawn 12 px ahead, clamp to x=319.
    lda p_x
    clc
    adc #12
    sta s_x
    lda p_x+1
    adc #0
    sta s_x+1
    lda s_x+1
    cmp #1
    bcc pfs_y
    bne pfs_clampmax
    lda s_x
    cmp #$40
    bcc pfs_y
pfs_clampmax:
    lda #$3F
    sta s_x
    lda #$01
    sta s_x+1
    jmp pfs_y
pfs_left:
    lda p_x+1
    bne pfs_sub12
    lda p_x
    cmp #12
    bcc pfs_zero
pfs_sub12:
    lda p_x
    sec
    sbc #12
    sta s_x
    lda p_x+1
    sbc #0
    sta s_x+1
    jmp pfs_y
pfs_zero:
    lda #0
    sta s_x
    sta s_x+1
pfs_y:
    lda p_y+1
    clc
    adc #3
    sta s_y
    SFX1 sfx_shoot_tbl
    rts

write_player_sprite:
    lda p_x
    clc
    adc #SPRITE_X_OFFSET
    sta $D000
    lda p_x+1
    adc #0
    tax
    lda p_y+1
    clc
    adc #SPRITE_Y_OFFSET
    sta $D001
    lda #$01
    jsr set_msb
    lda p_invuln
    beq wps_enable
    and #$04
    beq wps_disable
wps_enable:
    lda VIC_SPR_EN
    ora #$01
    sta VIC_SPR_EN
    rts
wps_disable:
    lda VIC_SPR_EN
    and #$FE
    sta VIC_SPR_EN
    rts

; ---- Player shot ----
update_shot:
    lda s_active
    beq us_done
    lda s_dir
    bne us_left
    lda s_x
    clc
    adc #4
    sta s_x
    lda s_x+1
    adc #0
    sta s_x+1
    lda s_x+1
    cmp #1
    bcc us_write
    bne us_despawn
    lda s_x
    cmp #$40
    bcs us_despawn
    jmp us_write
us_left:
    lda s_x+1
    bne us_sub4
    lda s_x
    cmp #4
    bcc us_despawn
us_sub4:
    lda s_x
    sec
    sbc #4
    sta s_x
    lda s_x+1
    sbc #0
    sta s_x+1
    jmp us_write
us_despawn:
    lda #0
    sta s_active
    lda #$FF
    sta $D003
    rts
us_write:
    lda s_x
    clc
    adc #SPRITE_X_OFFSET
    sta $D002
    lda s_x+1
    adc #0
    tax
    lda s_y
    clc
    adc #SPRITE_Y_OFFSET
    sta $D003
    lda #$02
    jsr set_msb
us_done:
    rts

; ---- Collisions ----
do_collisions:
    ; Box A = player.
    lda p_x
    clc
    adc #(4 + COLLISION_X_OFFSET)
    sta col_ax
    lda p_x+1
    adc #0
    sta col_ax+1
    lda p_y+1
    clc
    adc #4
    sta col_ay
    lda #16
    sta col_aw
    lda #14
    sta col_ah

    ; Player vs pods.
    lda cargo
    cmp #CARGO_MAX
    bcs col_pods_done
    ldx #0
col_pod_loop:
    stx tmp3
    lda pod_active,x
    beq col_pod_next
    lda pod_x_lo,x
    clc
    adc #(6 + COLLISION_X_OFFSET)
    sta col_bx
    lda pod_x_hi,x
    adc #0
    sta col_bx+1
    lda pod_y,x
    clc
    adc #5
    sta col_by
    lda #12
    sta col_bw
    sta col_bh
    jsr check_boxes
    bcc col_pod_next
    ldx tmp3
    lda #0
    sta pod_active,x
    txa
    asl a
    tay
    lda #$FF
    sta $D00B,y
    inc cargo
    lda hud_dirty
    ora #HUD_CARGO
    sta hud_dirty
    jsr rand_delay_pod
    sta pod_spawn_tmr
    lda cargo
    cmp #CARGO_MAX
    bcs col_cargo_full
    SFX1 sfx_pickup_tbl
    jmp col_pod_next
col_cargo_full:
    SFX1 sfx_cargofull_tbl
    jmp col_pods_done
col_pod_next:
    ldx tmp3
    inx
    cpx #POD_MAX
    bne col_pod_loop
col_pods_done:

    ; Lethal player collisions (ignored while invulnerable).
    lda p_invuln
    beq col_lethal_active
    jmp col_lethal_skip
col_lethal_active:

    ; Player vs fighters.
    ldx #0
col_pf_loop:
    stx tmp3
    lda fx_active,x
    beq col_pf_next
    jsr check_fighter_hit
    bcc col_pf_next
    jsr lose_life
    rts
col_pf_next:
    ldx tmp3
    inx
    cpx #MAX_FIGHTERS
    bne col_pf_loop

    ; Player vs patrol.
    lda pt_active
    beq col_pe_check
    jsr check_patrol_hit
    bcc col_pe_check
    jsr lose_life
    rts

    ; Player vs enemy shot.
col_pe_check:
    lda es_active
    beq col_lethal_skip
    lda es_x
    clc
    adc #(9 + COLLISION_X_OFFSET)
    sta col_bx
    lda es_x+1
    adc #0
    sta col_bx+1
    lda es_y
    clc
    adc #7
    sta col_by
    lda #6
    sta col_bw
    lda #8
    sta col_bh
    jsr check_boxes
    bcc col_lethal_skip
    lda #0
    sta es_active
    lda #$FF
    sta $D00F
    jsr lose_life
    rts
col_lethal_skip:

    ; Player shot vs enemies.
    lda s_active
    bne col_shot_active
    jmp col_done
col_shot_active:
    lda s_x
    clc
    adc #(8 + COLLISION_X_OFFSET)
    sta col_ax
    lda s_x+1
    adc #0
    sta col_ax+1
    lda s_y
    clc
    adc #8
    sta col_ay
    lda #8
    sta col_aw
    lda #6
    sta col_ah

    ldx #0
col_sf_loop:
    stx tmp3
    lda fx_active,x
    beq col_sf_next
    jsr check_fighter_hit
    bcc col_sf_next
    ldx tmp3
    lda #0
    sta fx_active,x
    txa
    asl a
    tay
    lda #$FF
    sta $D007,y
    lda #0
    sta s_active
    lda #$FF
    sta $D003
    jsr add_fighter_score
    SFX2 sfx_kill_tbl
    jmp col_done
col_sf_next:
    ldx tmp3
    inx
    cpx #MAX_FIGHTERS
    bne col_sf_loop

    ; Shot vs patrol.
    lda pt_active
    beq col_done
    jsr check_patrol_hit
    bcc col_done
    lda #0
    sta pt_active
    lda #$FF
    sta $D005
    lda #0
    sta pt_xf
    lda #120
    sta pt_cooldown
    lda #0
    sta s_active
    lda #$FF
    sta $D003
    lda #<200
    sta add_lo
    lda #>200
    sta add_hi
    jsr add_score_16
    SFX2 sfx_kill_tbl
col_done:
    rts

add_fighter_score:
    lda fx_points
    sta add_lo
    lda #0
    sta add_hi
    lda fx_double,x
    beq afs_add
    asl add_lo
    rol add_hi
afs_add:
    jsr add_score_16
    rts

; Check col_a box against the patrol ship. Ignores the ship while it is
; still fully off-screen. Carry set on overlap. Preserves X and Y.
check_patrol_hit:
    lda pt_x+1
    cmp #1
    bne cph_check
    lda pt_x
    cmp #$40
    bcs cph_miss
cph_check:
    lda pt_x
    clc
    adc #(2 + COLLISION_X_OFFSET)
    sta col_bx
    lda pt_x+1
    adc #0
    sta col_bx+1
    lda pt_y
    clc
    adc #6
    sta col_by
    lda #20
    sta col_bw
    lda #10
    sta col_bh
    jmp check_boxes
cph_miss:
    clc
    rts

; Check col_a box against fighter slot X, including both halves of a
; double-fighter formation. Ignores a fighter still fully off-screen
; on the right. Carry set on overlap. Preserves X and Y.
check_fighter_hit:
    lda fx_x_hi,x
    cmp #1
    bne cfh_on_screen
    lda fx_x_lo,x
    cmp #$40
    bcs cfh_miss
cfh_on_screen:
    lda fx_double,x
    bne cfh_double
    lda fx_x_lo,x
    clc
    adc #(4 + COLLISION_X_OFFSET)
    sta col_bx
    lda fx_x_hi,x
    adc #0
    sta col_bx+1
    lda fx_y,x
    sec
    sbc fx_bounce,x
    clc
    adc #5
    sta col_by
    lda #16
    sta col_bw
    lda #12
    sta col_bh
    jmp check_boxes
cfh_double:
    lda #FORMATION_BOX
    sta col_bw
    sta col_bh
    lda fx_y,x
    sec
    sbc fx_bounce,x
    clc
    adc #FORMATION_LEFT_Y
    sta col_by
    lda fx_x_lo,x
    clc
    adc #COLLISION_X_OFFSET
    sta col_bx
    lda fx_x_hi,x
    adc #0
    sta col_bx+1
    jsr check_boxes
    bcs cfh_done
    lda fx_y,x
    sec
    sbc fx_bounce,x
    clc
    adc #FORMATION_RIGHT_Y
    sta col_by
    lda fx_x_lo,x
    clc
    adc #(FORMATION_RIGHT_X + COLLISION_X_OFFSET)
    sta col_bx
    lda fx_x_hi,x
    adc #0
    sta col_bx+1
    jsr check_boxes
cfh_done:
    rts
cfh_miss:
    clc
    rts

; Check two AABB rectangles in col_a* / col_b*.
; Returns carry set on overlap. Uses only A/tmp1/tmp16, preserves X and Y.
check_boxes:
    lda col_by
    clc
    adc col_bh
    sta tmp1
    lda col_ay
    cmp tmp1
    bcs cb_fail
    lda col_ay
    clc
    adc col_ah
    sta tmp1
    lda col_by
    cmp tmp1
    bcs cb_fail
    lda col_bx
    clc
    adc col_bw
    sta tmp16
    lda col_bx+1
    adc #0
    sta tmp16+1
    lda col_ax+1
    cmp tmp16+1
    bcc cb_x1ok
    bne cb_fail
    lda col_ax
    cmp tmp16
    bcs cb_fail
cb_x1ok:
    lda col_ax
    clc
    adc col_aw
    sta tmp16
    lda col_ax+1
    adc #0
    sta tmp16+1
    lda col_bx+1
    cmp tmp16+1
    bcc cb_x2ok
    bne cb_fail
    lda col_bx
    cmp tmp16
    bcs cb_fail
cb_x2ok:
    sec
    rts
cb_fail:
    clc
    rts

; ---- Life / death / respawn ----
lose_life:
    lda lives
    beq ll_no_dec
    dec lives
ll_no_dec:
    lda hud_dirty
    ora #HUD_LIVES
    sta hud_dirty
    lda #0
    sta s_active
    sta es_active
    sta VIC_SPR_EN
    lda #$FF
    sta $D003
    sta $D00F
    lda #ST_DEATH
    sta game_state
    lda #75
    sta state_timer
    SFX2 sfx_death_tbl
    jsr hud_update
    rts

death_update:
    lda state_timer
    and #$04
    beq death_black
    lda #2
    sta VIC_BORDER
    jmp death_dec
death_black:
    lda #0
    sta VIC_BORDER
death_dec:
    dec state_timer
    bne death_done
    lda #0
    sta VIC_BORDER
    lda lives
    beq death_to_gameover
    jsr respawn
    rts
death_to_gameover:
    jsr enter_gameover
death_done:
    rts

respawn:
    jsr place_player_center
    lda #100
    sta p_invuln
    lda #0
    sta cargo
    sta fuel_flash_on
    sta fuel_flash_tmr
    lda #FUEL_MAX
    sta fuel
    lda #12
    sta fuel_tick
    lda #50
    sta fuel_warn_tmr
    lda hud_dirty
    ora #HUD_CARGO|HUD_FUEL|HUD_LIVES
    sta hud_dirty
    lda #$FF
    sta VIC_SPR_EN
    lda #ST_PLAY
    sta game_state
    jsr write_player_sprite
    jsr hud_update
    rts
