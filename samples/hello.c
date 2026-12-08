/* hello - the kit's first program: text through the ROM's print routine, and whether the
 * Spectranet is there. Built as build/samples/hello.tap: LOAD "" (make run does it). */
#include <stdio.h>
#include <spectranet.h>

int main(void)
{
    printf("%c", 12);                   /* clear the screen (the loader left "Bytes: hello") */
    printf("HELLO FROM THE ZX SPECTRUM\n\n");
    printf("6*7 = %d\n", 6 * 7);
    printf("Spectranet: %s\n", spectranet_detect() == 0 ? "found" : "not found");
    return 0;
}
