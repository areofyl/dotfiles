CC      = cc
CFLAGS  = -O2 -Wall -Wextra $(shell pkg-config --cflags gtk4-layer-shell-0 gtk4)
LDFLAGS = $(shell pkg-config --libs gtk4-layer-shell-0 gtk4) -lpam -lm
PREFIX  ?= /usr
BINDIR  ?= $(PREFIX)/bin
DESTDIR ?=
INSTALL ?= install

lockscreen: lockscreen.c
	$(CC) $(CFLAGS) -o $@ $< $(LDFLAGS)

install: lockscreen
	$(INSTALL) -d "$(DESTDIR)$(BINDIR)"
	$(INSTALL) -m 755 lockscreen "$(DESTDIR)$(BINDIR)/lockscreen"

clean:
	rm -f lockscreen

.PHONY: clean install
