CA65 ?= ca65
LD65 ?= ld65
X64SC ?= x64sc

SRC        := src/main.asm
OBJ        := build/main.o
PRG        := build/starsystemrescue.prg
SPLASH_SRC := src/splash.asm
SPLASH_OBJ := build/splash.o
SPLASH_PRG := build/splash.prg
D64        := build/starsystemrescue.d64
DEPS       := $(wildcard src/*.asm src/*.inc src/data/*.inc)

all: $(PRG) $(SPLASH_PRG) $(D64)

$(PRG): $(OBJ) starsystemrescue.cfg
	@mkdir -p build
	$(LD65) -C starsystemrescue.cfg --dbgfile build/starsystemrescue.dbg -o $@ $(OBJ) -m build/starsystemrescue.map -Ln build/starsystemrescue.lbl

$(OBJ): $(SRC) $(DEPS)
	@mkdir -p build
	$(CA65) -g -o $@ $(SRC)

$(SPLASH_PRG): $(SPLASH_OBJ) splash.cfg
	@mkdir -p build
	$(LD65) -C splash.cfg --dbgfile build/splash.dbg -o $@ $(SPLASH_OBJ) -m build/splash.map -Ln build/splash.lbl

$(SPLASH_OBJ): $(SPLASH_SRC) $(DEPS)
	@mkdir -p build
	$(CA65) -g -o $@ $(SPLASH_SRC)

$(D64): $(SPLASH_PRG) $(PRG)
	@mkdir -p build
	@rm -f $@
	c1541 -format "starsystemrescue,01" d64 $@
	c1541 -attach $@ -write $(SPLASH_PRG) splash
	c1541 -attach $@ -write $(PRG) starsystemrescue

dist: $(D64)

run: $(PRG)
	@if [ -d "$$HOME/.c64devk/roms" ]; then \
		cd "$$HOME/.c64devk/roms" && $(X64SC) -pal -autostartprgmode 1 -autostart "$(CURDIR)/$(PRG)"; \
	else \
		$(X64SC) -pal -autostartprgmode 1 -autostart "$(CURDIR)/$(PRG)"; \
	fi

run-splash: $(D64)
	@echo "Booting $(D64) from a 1541; this is slow unless warp is enabled."
	@if [ -d "$$HOME/.c64devk/roms" ]; then \
		cd "$$HOME/.c64devk/roms" && $(X64SC) -pal -warp -autostart "$(CURDIR)/$(D64)"; \
	else \
		$(X64SC) -pal -warp -autostart "$(CURDIR)/$(D64)"; \
	fi

clean:
	rm -rf build

.DELETE_ON_ERROR:

.PHONY: all dist run run-splash clean
