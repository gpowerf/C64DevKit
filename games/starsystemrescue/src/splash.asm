; splash.asm — boot splash loader PRG.
; Displays the multicolor bitmap splash, waits ~5 s or Fire/Space, then
; loads the game PRG ("STARSYSTEMRESCUE") to $0801 via KERNAL LOAD and
; jumps to the game entry ($080D) through a trampoline at $C000 (safe RAM
; that survives the load overwriting this PRG).
.setcpu "6502"

SPLASH_FRAMES = 250

SCREEN        = $0400
COLOR_RAM     = $D800
VIC_RASTER    = $D012
VIC_CTRL1     = $D011
VIC_CTRL2     = $D016
VIC_MEMPTR    = $D018
VIC_BORDER    = $D020
VIC_BG        = $D021
VIC_SPR_EN    = $D015
CIA1_PRA      = $DC00
CIA1_PRB      = $DC01
CIA1_DDRA     = $DC02

GAME_ENTRY    = $080D
TRAMPOLINE    = $C000

.segment "LOADADDR"
.word $0801

.segment "ZEROPAGE"
src_ptr:   .res 2
dst_ptr:   .res 2
frame_ctr: .res 1
fire_now:  .res 1
fire_prev: .res 1

.segment "CODE"

; BASIC stub: 10 SYS 2061 ($080D)
    .word $080B
    .word 10
    .byte $9E
    .byte "2061"
    .byte 0
    .word 0

start:
    sei
    ldx #$FF
    txs
    lda #$37
    sta $01

    lda #0
    sta frame_ctr
    sta fire_now
    lda #1
    sta fire_prev

    ; Disable IRQ sources while polling the splash.
    lda #$7F
    sta $DC0D
    lda #0
    sta $D01A

    ; Copy screen attributes (1000 bytes) to $0400.
    lda #<splash_screen
    sta src_ptr
    lda #>splash_screen
    sta src_ptr+1
    lda #<SCREEN
    sta dst_ptr
    lda #>SCREEN
    sta dst_ptr+1
    jsr copy_1000

    ; Copy colour attributes (1000 bytes) to $D800.
    lda #<splash_color
    sta src_ptr
    lda #>splash_color
    sta src_ptr+1
    lda #<COLOR_RAM
    sta dst_ptr
    lda #>COLOR_RAM
    sta dst_ptr+1
    jsr copy_1000

    ; VIC-II: multicolor bitmap, screen $0400, bitmap $2000.
    lda #$3B          ; BMM=1, DEN=1, RSEL=3 (25 rows)
    sta VIC_CTRL1
    lda #$D8          ; MCM=1, CSEL=1, X/Y scroll 0
    sta VIC_CTRL2
    lda #$18          ; video matrix $0400, bitmap base $2000
    sta VIC_MEMPTR
    lda #0
    sta VIC_BORDER
    sta VIC_BG
    sta VIC_SPR_EN
    sta $D01C
    sta $D01D
    sta $D017
    sta $D01B
    sta $D010
    lda #$FF
    sta $D019         ; clear pending VIC IRQ flags

splash_loop:
    jsr wait_frame
    inc frame_ctr
    jsr read_fire

    lda fire_now
    beq splash_no_skip
    lda fire_prev
    beq load_game     ; rising edge: Fire or Space skips
splash_no_skip:
    lda fire_now
    sta fire_prev
    lda frame_ctr
    cmp #SPLASH_FRAMES
    bcs load_game
    jmp splash_loop

; Wait for the next frame's raster line 250 (PAL 50 Hz cadence).
wait_frame:
    lda VIC_RASTER
    cmp #250
    bne wait_frame
    rts

; Sample joystick port 2 fire (bit 4) and Space (row 7/column 4).
; Result: fire_now = 1 if pressed, 0 otherwise.
read_fire:
    lda #0
    sta fire_now
    lda #0
    sta CIA1_DDRA
    lda CIA1_PRA
    and #$10
    bne read_space
    lda #1
    sta fire_now
read_space:
    lda #$FF
    sta CIA1_DDRA
    lda #$EF
    sta CIA1_PRA
    lda CIA1_PRB
    and #$80
    bne read_fire_done
    lda #1
    sta fire_now
read_fire_done:
    lda #$FF
    sta CIA1_PRA
    rts

; Copy 1000 bytes from (src_ptr) to (dst_ptr): 3 pages + 232 bytes.
copy_1000:
    ldx #3
copy_pages:
    ldy #0
copy_page_loop:
    lda (src_ptr),y
    sta (dst_ptr),y
    iny
    bne copy_page_loop
    inc src_ptr+1
    inc dst_ptr+1
    dex
    bne copy_pages
    ldy #0
copy_tail:
    lda (src_ptr),y
    sta (dst_ptr),y
    iny
    cpy #232
    bne copy_tail
    rts

; Write a return trampoline at $C000 (safe RAM, survives the game load):
;   BCC +3        ; carry clear -> load succeeded
;   JMP load_error
;   JMP $080D     ; game start
; Written as raw bytes for the RTS return below.
load_game:
    lda #$90
    sta TRAMPOLINE+0
    lda #$03
    sta TRAMPOLINE+1
    lda #$4C
    sta TRAMPOLINE+2
    lda #<load_error
    sta TRAMPOLINE+3
    lda #>load_error
    sta TRAMPOLINE+4
    lda #$4C
    sta TRAMPOLINE+5
    lda #<GAME_ENTRY
    sta TRAMPOLINE+6
    lda #>GAME_ENTRY
    sta TRAMPOLINE+7

    ; Restore normal KERNAL state (CIA timer IRQ on, interrupts enabled).
    lda #$7F
    sta $DC0D
    lda $DC0D
    lda #$81
    sta $DC0D
    lda #$FF
    sta CIA1_DDRA
    sta CIA1_PRA

    ; Blank the display before LOAD: the game loads over $0801-$6FFF, which
    ; includes the splash bitmap at $2000-$3F3F and would corrupt it.
    lda #$0B            ; text mode, display off
    sta VIC_CTRL1
    lda #$C8
    sta VIC_CTRL2

    ; KERNAL LOAD "STARSYSTEMRESCUE" from drive 8 to its header address.
    lda #(game_name_end - game_name)
    ldx #<game_name
    ldy #>game_name
    jsr $FFBD         ; SETNAM
    lda #1
    ldx #8
    ldy #1
    jsr $FFBA         ; SETLFS: logical file 1, device 8, SA 1
    ; Push return address TRAMPOLINE-1 (high byte first): RTS pulls it
    ; and increments PC, so execution lands at TRAMPOLINE ($C000).
    lda #>(TRAMPOLINE - 1)
    pha
    lda #<(TRAMPOLINE - 1)
    pha
    lda #0            ; load, not verify
    cli
    jmp $FFD5         ; LOAD; overwrites $0801-$6FFF, returns to $C000

; Load failed (carry set): flash red border and wait for fire to retry.
load_error:
    sei
    lda #2
    sta VIC_BORDER
load_error_release:
    jsr read_fire
    lda fire_now
    bne load_error_release
load_error_press:
    jsr wait_frame
    jsr read_fire
    lda fire_now
    beq load_error_press
    lda #0
    sta VIC_BORDER
    jmp load_game

game_name:
    .byte "STARSYSTEMRESCUE"
game_name_end:

.include "data/splash.inc"
