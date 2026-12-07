CC ?= gcc
CROSS_COMPILE ?= aarch64-linux-gnu-
SYSROOT ?=
CFLAGS ?= -O2 -Wall -Wextra -Werror -fPIC -fstack-protector-strong -D_FORTIFY_SOURCE=2
LDFLAGS ?= -shared -Wl,-z,relro,-z,now

all: libnaomi_uinput_filter.so

libnaomi_uinput_filter.so: naomi_uinput_filter.c
ifneq ($(SYSROOT),)
	$(CROSS_COMPILE)gcc -I$(SYSROOT)/usr/include -I$(SYSROOT)/usr/include/aarch64-linux-gnu \
		$(CFLAGS) $(LDFLAGS) -nostartfiles -nodefaultlibs \
		-Wl,-soname,libnaomi_uinput_filter.so \
		-o $@ $< $(SYSROOT)/usr/lib/aarch64-linux-gnu/libc.so.6
else
	$(CROSS_COMPILE)gcc $(CFLAGS) -o $@ $< $(LDFLAGS) -ldl
endif

host-test: test_uinput_filter.c naomi_uinput_filter.c
	$(CC) $(CFLAGS) -o libnaomi_uinput_filter_host.so naomi_uinput_filter.c $(LDFLAGS) -ldl
	$(CC) -O2 -Wall -Wextra -Werror -o test_uinput_filter test_uinput_filter.c
	./test_uinput_filter
	rm -f test_uinput_filter libnaomi_uinput_filter_host.so

clean:
	rm -f libnaomi_uinput_filter.so libnaomi_uinput_filter_host.so test_uinput_filter

.PHONY: all host-test clean
