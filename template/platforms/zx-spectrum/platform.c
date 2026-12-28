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
#define ATTR_P   (*(volatile unsigned char *)23693)     /* the ROM's colours for printing */
#define ATTR_T   (*(volatile unsigned char *)23695)
#define BORDCR   (*(volatile unsigned char *)23624)     /* the border's colour, times 8 */
#define WHITE_ON_BLACK 0x47             /* attribute: bit 6 bright, bits 3-5 paper, bits 0-2 ink */
#define FLAGS    (*(volatile unsigned char *)23611)

static unsigned char chars[96 * 8];

void rp_shape(char code, const unsigned char *bits)
{
    memcpy(chars + ((unsigned int)(code - 32) << 3), bits, 8);
}

unsigned char rp_init(void)
{
    ATTR_P = ATTR_T = BORDCR = WHITE_ON_BLACK;
    outp(254, 0);                       /* the border */
    memcpy(chars, (void *)0x3D00, sizeof chars);        /* the ROM's font, from the blank on */
    rp_clear();                         /* the loader left "Bytes: name" on the screen */
    FLAGS &= ~0x20;                     /* forget keys from before the start */
    return RP_OK | RP_NO_NETWORK;       /* no network calls in this start; the Spectranet layer adds them */
}

void rp_exit(void)
{
    ATTR_P = ATTR_T = 56;               /* BASIC goes on: black on white */
    BORDCR = 56;
    outp(254, 7);
}

void rp_clear(void)
{
    memset((void *)0x4000, 0, 6144);    /* the bitmap */
    memset((void *)0x5800, WHITE_ON_BLACK, 768);        /* the attributes */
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

static unsigned char attribute = WHITE_ON_BLACK;

void rp_colour(unsigned char c)
{
    static const unsigned char inks[6] = { 7, 2, 4, 6, 5, 3 };

    attribute = 0x40 | inks[c];
}

/* straight into the bitmap with a copy of the ROM's font: no cursor, no scrolling */
void rp_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned char *p, *font;
    unsigned char l;

    if (row >= RP_ROWS)
        return;
    for (; width && col < RP_COLS; --width, ++col) {
        p = (unsigned char *)(0x4000 | (unsigned int)(row & 0x18) << 8 | (row & 7) << 5 | col);
        *(unsigned char *)(0x5800 + ((unsigned int)row << 5) + col) = attribute;
        font = chars + ((unsigned int)((*s ? *s++ : ' ') - 32) << 3);
        for (l = 0; l < 8; ++l) {
            *p = *font++;
            p += 256;                   /* the next pixel line of a character is 256 bytes on */
        }
    }
}

static unsigned int period(unsigned char note)  /* an octave up is half of it */
{
    static const unsigned int periods[12] = {   /* C2 to B2 */
        1029, 971, 917, 865, 817, 771, 728, 687, 648, 612, 578, 545 };
    unsigned char octave = 0;

    for (note -= RP_TONE_LOW; note >= 12; note -= 12)
        ++octave;
    return periods[note] >> octave;
}

/* The loudspeaker is bit 4 of port 254 (bits 0-2, the border, stay black). Half a wave is count x 26 + 92
   T states; the interrupts stay on for the clock. */
unsigned int rp_count, rp_left;
unsigned char rp_level;

static void tone_burst(void)
{
#asm
        ld      hl, (_rp_left)
        ld      a, (_rp_level)
        ld      d, a
.tone1
        ld      a, d
        xor     16
        ld      d, a
        out     (254), a
        ld      bc, (_rp_count)
.tone2
        dec     bc
        ld      a, b
        or      c
        jr      nz, tone2
        ld      bc, (_rp_count)
        or      a
        sbc     hl, bc
        jr      nc, tone1
        ld      a, d
        ld      (_rp_level), a
#endasm
}

static void noise_burst(void)           /* the ROM's bytes, from another place every time */
{
#asm
        ld      a, r
        ld      l, a
        ld      a, (_rp_level)
        inc     a
        and     15
        ld      (_rp_level), a
        ld      h, a
        ld      e, 0
.noise1
        ld      a, (hl)
        inc     hl
        and     16
        out     (254), a
        ld      b, 8
.noise2
        djnz    noise2
        dec     e
        jr      nz, noise1
#endasm
}

void rp_tone(unsigned char note)
{
    if (note == RP_NOISE)
        noise_burst();
    else if (note) {
        rp_count = period(note) - 3;
        rp_left = 2000;                 /* x 26 T states: 15 ms */
        tone_burst();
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
