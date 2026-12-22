; screens.inc — text strings (ASCII, converted at draw time) and starfield data.
.segment "DATA"
str_score:      .byte "SCORE", 0
str_lv:         .byte "LANDING ", 0
str_fuel:       .byte "FUEL", 0
str_cargo:      .byte "CARGO", 0
str_title:      .byte "STAR SYSTEM RESCUE", 0
str_press:      .byte "PRESS FIRE", 0
str_intro_1:    .byte "BEFORE THE LAST STAR SYSTEM...", 0
str_intro_2:    .byte "ROOKIE PILOT JOSE GREGORIO GUZMAN,", 0
str_intro_3:    .byte "STATIONED ON EARTH AT LA GUAIRA.", 0
str_intro_4:    .byte "HIS FIRST WATCH.", 0
str_intro_5:    .byte "ALIEN FIGHTERS SWEEP THE APPROACH.", 0
str_intro_6:    .byte "LIFE PODS ARE DOWN.", 0
str_intro_7:    .byte "RESCUE SIX PODS AND BRING THEM HOME", 0
str_intro_8:    .byte "TO LA GUAIRA BEFORE YOUR FUEL RUNS OUT.", 0
str_high:       .byte "HIGH SCORE ", 0
str_gameover:   .byte "GAME OVER", 0
str_level:      .byte "LANDING ", 0
str_score_go:   .byte "SCORE ", 0
str_hi_go:      .byte "HIGH SCORE ", 0

; Starfield positions: (row, col) pairs, rows 2..21, terminated by $FF.
star_table:
    .byte 2, 7, 2, 29, 3, 15, 3, 36
    .byte 4, 3, 4, 22, 5, 31, 6, 12
    .byte 6, 38, 7, 19, 8, 6, 8, 27
    .byte 9, 34, 10, 14, 11, 24, 11, 4
    .byte 12, 37, 13, 18, 14, 8, 15, 30
    .byte 16, 13, 17, 23
    .byte $FF
