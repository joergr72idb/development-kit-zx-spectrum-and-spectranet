/* The ZX Spectrum's machine layer: the rp_ calls of retro_platform.h. Text through the ROM's
 * print routine (RST 16: the ROM font, 32 columns; the Makefile points z88dk's putchar at it with
 * -pragma-redirect:fputc_cons=fputc_cons_rom_rst, which also keeps the ROM from asking "scroll?").
 * Keys from the ROM's keyboard routine: the interrupt puts each new key into LAST_K and sets
 * bit 5 of FLAGS. */
#include <stdio.h>
#include <stdlib.h>              /* inp */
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

/* straight into the bitmap with the ROM's font (from the space at $3D00): no cursor, no scrolling */
void rp_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned char *p, *font;
    unsigned char l;

    if (row >= RP_ROWS)
        return;
    for (; width && col < RP_COLS; --width, ++col) {
        p = (unsigned char *)(0x4000 | (unsigned int)(row & 0x18) << 8 | (row & 7) << 5 | col);
        font = (unsigned char *)(0x3C00 + ((unsigned int)(*s ? *s++ : ' ') << 3));
        for (l = 0; l < 8; ++l) {
            *p = *font++;
            p += 256;                   /* the next pixel line of a character is 256 bytes on */
        }
    }
}

/* the ROM's frame counter FRAMES: the low two bytes */
#define FRAMES   (*(volatile unsigned int *)23672)

unsigned int rp_clock(void)
{
    unsigned int t;

    do                                  /* the interrupt may count between the two bytes */
        t = FRAMES;
    while (t != FRAMES);
    return t;
}

/* A Kempston joystick at port 31: bits 0-4 right, left, down, up, fire. Without one the port reads
   whatever is on the bus, often $FF: bits 5-7 set mean "no Kempston". */
static unsigned char kempston(void)
{
    unsigned char k = inp(31);

    return k & 0xE0 ? 0 : k;
}

/* Then a cursor joystick, or the keys it types: 5 left, 6 down, 7 up, 8 right, 0 fire. Keyboard
   half-rows, 0 = pressed: $EFFE bits 0-4 = 0 9 8 7 6, $F7FE bit 4 = 5. */
unsigned char rp_stick(void)
{
    unsigned char k = kempston();

    if (k & 8) return RP_KEY_UP;
    if (k & 4) return RP_KEY_DOWN;
    if (k & 2) return RP_KEY_LEFT;
    if (k & 1) return RP_KEY_RIGHT;
    k = inp(0xEFFE);
    if (!(k & 0x08)) return RP_KEY_UP;
    if (!(k & 0x10)) return RP_KEY_DOWN;
    if (!(inp(0xF7FE) & 0x10)) return RP_KEY_LEFT;
    if (!(k & 0x04)) return RP_KEY_RIGHT;
    return 0;
}

unsigned char rp_fire(void)
{
    return (kempston() & 0x10) != 0 || !(inp(0xEFFE) & 1);
}
