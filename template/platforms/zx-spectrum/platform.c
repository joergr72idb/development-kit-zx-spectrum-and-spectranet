/* The ZX Spectrum's machine layer: the rp_ calls of retro_platform.h. Text through the ROM's
 * print routine (RST 16: the ROM font, 32 columns; the Makefile points z88dk's putchar at it with
 * -pragma-redirect:fputc_cons=fputc_cons_rom_rst, which also keeps the ROM from asking "scroll?").
 * Keys from the ROM's keyboard routine: the interrupt puts each new key into LAST_K and sets
 * bit 5 of FLAGS. */
#include <stdio.h>
#include <string.h>
#include "retro_platform.h"

#define LAST_K   (*(volatile unsigned char *)23560)
#define FLAGS    (*(volatile unsigned char *)23611)

unsigned char rp_init(void)
{
    rp_clear();                         /* the loader left "Bytes: name" on the screen */
    FLAGS &= ~0x20;                     /* forget keys from before the start */
    return RP_OK | RP_NO_NETWORK;       /* no network calls in this start; the Spectranet layer adds them */
}

void rp_exit(void)
{
    /* nothing to undo: BASIC goes on */
}

void rp_clear(void)
{
    memset((void *)0x4000, 0, 6144);    /* the bitmap */
    memset((void *)0x5800, 56, 768);    /* the attributes: black ink on white paper */
    putchar(22);                        /* the ROM's AT row, column: the cursor top left */
    putchar(0);
    putchar(0);
}

void rp_print(const char *s)
{
    for (; *s; ++s)
        putchar(*s);
}

/* the ROM's key codes -> the codes of retro_platform.h. The cursor keys are CAPS SHIFT + 5-8,
   DELETE is CAPS SHIFT + 0, EDIT (CAPS SHIFT + 1) stands in for ESC. */
static unsigned char key_code(unsigned char c)
{
    switch (c) {
    case 11: return RP_KEY_UP;          /* CAPS SHIFT + 7 */
    case 10: return RP_KEY_DOWN;        /* CAPS SHIFT + 6 */
    case 8:  return RP_KEY_LEFT;        /* CAPS SHIFT + 5 */
    case 9:  return RP_KEY_RIGHT;       /* CAPS SHIFT + 8 */
    case 12: return RP_KEY_DEL;
    case 7:  return RP_KEY_ESC;
    }
    if (c >= 'a' && c <= 'z')
        return c - 'a' + 'A';
    return c;                           /* ENTER is 13 already */
}

unsigned char rp_key(void)
{
    if (!(FLAGS & 0x20))
        return RP_KEY_NONE;
    FLAGS &= ~0x20;
    return key_code(LAST_K);
}

unsigned char rp_wait_key(void)
{
    while (!(FLAGS & 0x20))
        ;
    FLAGS &= ~0x20;
    return key_code(LAST_K);            /* a cursor joystick types keys 5-8: digits here */
}
