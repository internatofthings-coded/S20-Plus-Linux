/*
 * SPDX-License-Identifier: MIT
 *
 * naomi_uinput_filter.c — Userspace N-005 /dev/uinput capability compatibility shim.
 *
 * Boot-056 kernel patch N-005 restricts unprivileged (!CAP_SYS_ADMIN) /dev/uinput
 * devices to a narrow on-screen keyboard (OSK) key allowlist and excludes them
 * from SysRq. Some OSK binaries (such as upstream Buffyboard) attempt to register
 * broader keysets (e.g., function keys, Alt, Meta, SysRq) via UI_SET_KEYBIT and
 * abort on -EPERM.
 *
 * This reviewed LD_PRELOAD shim silently filters disallowed UI_SET_EVBIT /
 * UI_SET_KEYBIT / UI_SET_*BIT ioctls on /dev/uinput BEFORE they reach the kernel,
 * allowing unprivileged OSKs to run under Boot-056 WITHOUT weakening any kernel
 * N-005 security restriction.
 */

#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <linux/input-event-codes.h>
#include <linux/uinput.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

typedef int (*real_ioctl_fn)(int fd, unsigned long request, ...);

static bool naomi_n005_ev_allowed(unsigned long ev)
{
	return ev == EV_SYN || ev == EV_KEY || ev == EV_REP;
}

/*
 * Exact mirror of kernel N-005 uinput_unprivileged_key_allowed() in
 * drivers/input/misc/uinput.c (patch 0017).
 */
static bool naomi_n005_key_allowed(unsigned long code)
{
	if (code >= KEY_ESC && code <= KEY_RIGHTSHIFT)
		return true;
	if (code == KEY_SPACE || code == KEY_CAPSLOCK ||
	    code == KEY_102ND || code == KEY_RIGHTCTRL)
		return true;
	if (code >= KEY_HOME && code <= KEY_DELETE)
		return true;
	return false;
}

static bool fd_is_uinput(int fd)
{
	struct stat st;
	char proc_path[64];
	char link_target[256];
	ssize_t n;

	if (fd < 0)
		return false;
	if (fstat(fd, &st) != 0)
		return false;
	if (!S_ISCHR(st.st_mode))
		return false;

	snprintf(proc_path, sizeof(proc_path), "/proc/self/fd/%d", fd);
	n = readlink(proc_path, link_target, sizeof(link_target) - 1);
	if (n <= 0)
		return false;
	link_target[n] = '\0';

	return strcmp(link_target, "/dev/uinput") == 0 ||
	       strcmp(link_target, "/dev/input/uinput") == 0;
}

static bool is_uinput_setbit_ioctl(unsigned long request)
{
	switch (request) {
	case UI_SET_EVBIT:
	case UI_SET_KEYBIT:
	case UI_SET_RELBIT:
	case UI_SET_ABSBIT:
	case UI_SET_MSCBIT:
	case UI_SET_LEDBIT:
	case UI_SET_SNDBIT:
	case UI_SET_FFBIT:
	case UI_SET_SWBIT:
	case UI_SET_PROPBIT:
		return true;
	default:
		return false;
	}
}

int ioctl(int fd, unsigned long request, ...)
{
	static real_ioctl_fn real_ioctl = NULL;
	va_list ap;
	unsigned long arg;

	if (!real_ioctl) {
		real_ioctl = (real_ioctl_fn)dlsym(RTLD_NEXT, "ioctl");
		if (!real_ioctl) {
			errno = ENOSYS;
			return -1;
		}
	}

	va_start(ap, request);
	arg = va_arg(ap, unsigned long);
	va_end(ap);

	if (is_uinput_setbit_ioctl(request) && fd_is_uinput(fd)) {
		if (request == UI_SET_EVBIT) {
			if (!naomi_n005_ev_allowed(arg))
				return 0;
		} else if (request == UI_SET_KEYBIT) {
			if (!naomi_n005_key_allowed(arg))
				return 0;
		} else {
			/* REL, ABS, MSC, LED, SND, FF, SW, PROP are blocked by N-005 */
			return 0;
		}
	}

	return real_ioctl(fd, request, arg);
}
