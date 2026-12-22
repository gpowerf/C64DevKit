; zeropage.inc — constants and zero-page variable definitions for STAR SYSTEM RESCUE
; Zero page is reserved $02-$8F (KERNAL/BASIC workspace $90-$FF is untouched).

; ---- Hardware ----
SCREEN          = $0400
COLOR_RAM       = $D800
SPRITE_DATA     = $2000
CHARSET         = $2800

; Multicolor bitmap band (rows 18-24) lives at $3680-$3F3F in the $2000
; bitmap window.  Rows 22-24 (the animated ocean) start at $3B80.
BITMAP_BASE     = $2000
BAND_BITMAP     = $3680
OCEAN_BITMAP    = $3B80

VIC_SPR_X       = $D000
VIC_SPR_Y       = $D001
VIC_SPR_MSB     = $D010
VIC_RASTER      = $D012
VIC_SPR_EN      = $D015
VIC_CTRL1       = $D011
VIC_CTRL2       = $D016
VIC_MEMPTR      = $D018
VIC_BORDER      = $D020
VIC_BG          = $D021
VIC_SPR_COL     = $D027

; Screen-pixel -> VIC-II sprite register offsets (visible screen starts at 24,50).
SPRITE_X_OFFSET = 24
SPRITE_Y_OFFSET = 50

; Collision boxes are shifted by the VIC X origin so enemies entering from
; the left edge (x = -24..-1) keep unsigned box coordinates. Overlap tests are
; translation-invariant, so every box X uses the same offset.
COLLISION_X_OFFSET = 24

CIA1_PRA        = $DC00
CIA1_PRB        = $DC01
CIA1_DDRA       = $DC02

SID_V1_FREQ_LO  = $D400
SID_V1_FREQ_HI  = $D401
SID_V1_PW_LO    = $D402
SID_V1_PW_HI    = $D403
SID_V1_CTRL     = $D404
SID_V1_AD       = $D405
SID_V1_SR       = $D406
SID_V2_FREQ_LO  = $D407
SID_V2_FREQ_HI  = $D408
SID_V2_PW_LO    = $D409
SID_V2_PW_HI    = $D40A
SID_V2_CTRL     = $D40B
SID_V2_AD       = $D40C
SID_V2_SR       = $D40D
SID_VOLUME      = $D418

; ---- Game constants ----
ST_TITLE        = 0
ST_PLAY         = 1
ST_LANDING      = 2
ST_LEVEL_CMPL   = 3
ST_DEATH        = 4
ST_GAME_OVER    = 5
ST_INTRO        = 6

HUD_SCORE       = $01
HUD_FUEL        = $02
HUD_CARGO       = $04
HUD_LEVEL       = $08
HUD_LIVES       = $10

GLYPH_SHIP      = 0
GLYPH_FUEL      = 27
GLYPH_POD       = 28
GLYPH_STAR      = 29

SHIP_Y_MIN      = 18
SHIP_Y_LAND     = 155
SHIP_X_MAX      = 296
LAND_X_MIN      = 141   ; legs span sprite cols 3-20; deck left 144 minus 3
LAND_X_MAX      = 227   ; deck right 247 minus leg column 20
ENEMY_AIM_TOL   = 10
EARTH_LINE      = 176
LAB_UPGRADE_LEVEL = 20
LAB_COL0        = 30
LAB_ROWS        = 4
LAB_BITMAP_CHUNK = 72
LAB_BITMAP_STRIDE = 320
LAB_ATTR_CHUNK  = 9
LAB_ATTR_STRIDE = 40
MAX_FIGHTERS    = 2
FORMATION_RIGHT_X = 14
FORMATION_LEFT_Y  = 8
FORMATION_RIGHT_Y = 3
FORMATION_BOX     = 10
FIGHTER_PINK_LEVEL = 5
FIGHTER_COLOR_GREEN = 5
FIGHTER_COLOR_PINK  = $0A
FORMATION_FIRE_LEVEL = 15
FIGHTER_COLOR_YELLOW = 7
CARGO_MAX       = 6
FUEL_MAX        = 100
START_LIVES     = 3
LIVES_CAP       = 5
POD_MAX         = 2

; Input bit masks (active high)
IN_UP           = $01
IN_DOWN         = $02
IN_LEFT         = $04
IN_RIGHT        = $08
IN_FIRE         = $10

; ---- Zero page variables ($02-$8F) ----
.segment "ZEROPAGE"

; Shared scratch
ptr1:           .res 2
ptr2:           .res 2
ptr3:           .res 2
tmp1:           .res 1
tmp2:           .res 1
tmp3:           .res 1
tmp4:           .res 1
tmp16:          .res 2
add_lo:         .res 1
add_hi:         .res 1
bcd_lo:         .res 1
bcd_hi:         .res 1

; State / loop
game_state:     .res 1
state_timer:    .res 1
frame_ctr:      .res 1
rng_seed:       .res 1
input_state:    .res 1
fire_edge:      .res 1
fire_prev:      .res 1

; Player (p_x is 16-bit integer pixel 0..296; p_y is 8.8 fixed word)
p_x:            .res 2
p_y:            .res 2
p_xf:           .res 1
p_facing:       .res 1
p_invuln:       .res 1
p_land_latch:   .res 1

; Player shot
s_active:       .res 1
s_x:            .res 2
s_y:            .res 1
s_dir:          .res 1

; Rescue pods (2 slots)
pod_active:     .res 2
pod_x_lo:       .res 2
pod_x_hi:       .res 2
pod_xf:         .res 2
pod_y:          .res 2
pod_dir:        .res 2
pod_spawn_tmr:  .res 1

; Fighters (2 slots)
fx_active:      .res 2
fx_double:      .res 2
fx_x_lo:        .res 2
fx_x_hi:        .res 2
fx_xf:          .res 2
fx_y:           .res 2
fx_bounce:      .res 2
fx_dir:         .res 2
fx_drift:       .res 2
fx_fire_tmr:    .res 2
fx_spawn_tmr:   .res 1

; Patrol ship
pt_active:      .res 1
pt_x:           .res 2
pt_xf:          .res 1
pt_y:           .res 1
pt_dir:         .res 1
pt_fire_tmr:    .res 1
pt_cooldown:    .res 1

; Enemy shot
es_active:      .res 1
es_x:           .res 2
es_y:           .res 1

; Game counters
fuel:           .res 1
fuel_tick:      .res 1
fuel_warn_tmr:  .res 1
fuel_flash_tmr: .res 1
fuel_flash_on:  .res 1
land_fuel:      .res 1
cargo:          .res 1
level:          .res 1
lives:          .res 1

; Score stored as three packed-BCD bytes, least significant first.
score_bcd:      .res 3
hi_bcd:         .res 3
extra_lo:       .res 1
extra_mid:      .res 1
extra_hi:       .res 1

; HUD dirty flags (bits = HUD_*)
hud_dirty:      .res 1

; Sound voice state
snd1_ptr:       .res 2
snd1_tmr:       .res 1
snd2_ptr:       .res 2
snd2_tmr:       .res 1

; Derived difficulty values
fx_speed:       .res 2
pt_speed:       .res 2
rescue_pts:     .res 2
fx_points:      .res 1
max_fx:         .res 1
pt_allowed:     .res 1

; Background split/animation
bg_phase:       .res 1
bg_copy_row:    .res 1
irq_state:      .res 1
base_upgraded:  .res 1

; Collision box scratch
col_ax:         .res 2
col_ay:         .res 1
col_aw:         .res 1
col_ah:         .res 1
col_bx:         .res 2
col_by:         .res 1
col_bw:         .res 1
col_bh:         .res 1

; Six decimal digit values (most significant first) for display
digits:         .res 6

; Aliases
score0 = score_bcd
score1 = score_bcd + 1
score2 = score_bcd + 2
hi0    = hi_bcd
hi1    = hi_bcd + 1
hi2    = hi_bcd + 2
