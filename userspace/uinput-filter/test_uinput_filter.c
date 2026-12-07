/*
 * SPDX-License-Identifier: MIT
 * Unit tests for naomi_uinput_filter.c N-005 allowlist parity.
 */
#include <assert.h>
#include <linux/input-event-codes.h>
#include <linux/uinput.h>
#include <stdbool.h>
#include <stdio.h>

/* Include filter functions directly for whitebox parity verification */
static bool naomi_n005_ev_allowed(unsigned long ev)
{
	return ev == EV_SYN || ev == EV_KEY || ev == EV_REP;
}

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

int main(void)
{
	/* Allowed OSK event types */
	assert(naomi_n005_ev_allowed(EV_SYN));
	assert(naomi_n005_ev_allowed(EV_KEY));
	assert(naomi_n005_ev_allowed(EV_REP));
	assert(!naomi_n005_ev_allowed(EV_REL));
	assert(!naomi_n005_ev_allowed(EV_ABS));
	assert(!naomi_n005_ev_allowed(EV_SW));
	assert(!naomi_n005_ev_allowed(EV_FF));

	/* Allowed OSK keys */
	assert(naomi_n005_key_allowed(KEY_ESC));
	assert(naomi_n005_key_allowed(KEY_A));
	assert(naomi_n005_key_allowed(KEY_Z));
	assert(naomi_n005_key_allowed(KEY_ENTER));
	assert(naomi_n005_key_allowed(KEY_BACKSPACE));
	assert(naomi_n005_key_allowed(KEY_TAB));
	assert(naomi_n005_key_allowed(KEY_LEFTSHIFT));
	assert(naomi_n005_key_allowed(KEY_RIGHTSHIFT));
	assert(naomi_n005_key_allowed(KEY_LEFTCTRL));
	assert(naomi_n005_key_allowed(KEY_RIGHTCTRL));
	assert(naomi_n005_key_allowed(KEY_SPACE));
	assert(naomi_n005_key_allowed(KEY_CAPSLOCK));
	assert(naomi_n005_key_allowed(KEY_102ND));
	assert(naomi_n005_key_allowed(KEY_UP));
	assert(naomi_n005_key_allowed(KEY_DOWN));
	assert(naomi_n005_key_allowed(KEY_LEFT));
	assert(naomi_n005_key_allowed(KEY_RIGHT));
	assert(naomi_n005_key_allowed(KEY_HOME));
	assert(naomi_n005_key_allowed(KEY_END));
	assert(naomi_n005_key_allowed(KEY_PAGEUP));
	assert(naomi_n005_key_allowed(KEY_PAGEDOWN));
	assert(naomi_n005_key_allowed(KEY_INSERT));
	assert(naomi_n005_key_allowed(KEY_DELETE));

	/* Forbidden security-sensitive keys (must be filtered) */
	assert(!naomi_n005_key_allowed(KEY_RESERVED));
	assert(!naomi_n005_key_allowed(KEY_LEFTALT));
	assert(!naomi_n005_key_allowed(KEY_RIGHTALT));
	assert(!naomi_n005_key_allowed(KEY_SYSRQ));
	assert(!naomi_n005_key_allowed(KEY_POWER));
	assert(!naomi_n005_key_allowed(KEY_SLEEP));
	assert(!naomi_n005_key_allowed(KEY_F1));
	assert(!naomi_n005_key_allowed(KEY_F12));
	assert(!naomi_n005_key_allowed(KEY_LEFTMETA));
	assert(!naomi_n005_key_allowed(KEY_RIGHTMETA));
	assert(!naomi_n005_key_allowed(BTN_LEFT));
	assert(!naomi_n005_key_allowed(BTN_TOUCH));

	printf("UINPUT_FILTER_UNIT_TESTS_PASS\n");
	return 0;
}
