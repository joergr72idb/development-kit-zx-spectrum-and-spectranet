/* nettest - a TCP connection through the Spectranet, with the plain Spectranet socket library
 * (libsocket): sends a line to the kit's echo server (tools/echo.py, port 6800 on the computer
 * Fuse runs on - in Fuse, 127.0.0.1 is that computer) and prints the answer.
 * Programs written for fujinet-lib use fujinet-network-zx-spectrum instead (the same calls as FujiNet).
 */
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <netdb.h>
#include <sockpoll.h>

#ifndef ECHO_HOST
#define ECHO_HOST "127.0.0.1"
#endif
#define ECHO_PORT 6800

int main(void)
{
    static struct sockaddr_in sa;
    static char buf[128];
    static const char line[] = "HELLO FROM THE SPECTRUM\r\n";
    struct hostent *he;
    int fd, n, i;

    printf("%c", 12);
    printf("NETTEST: %s:%d\n", ECHO_HOST, ECHO_PORT);
    if ((he = gethostbyname(ECHO_HOST)) == 0) {
        printf("no address for %s\n", ECHO_HOST);
        return 1;
    }
    if ((fd = socket(AF_INET, SOCK_STREAM, 0)) < 0) {
        printf("no socket\n");
        return 1;
    }
    sa.sin_family = AF_INET;
    sa.sin_port = ECHO_PORT;
    sa.sin_addr.s_addr = he->h_addr;
    if (connect(fd, &sa, sizeof sa) < 0) {
        printf("connect failed\n");
        sockclose(fd);
        return 1;
    }
    send(fd, (void *)line, strlen(line), 0);
    for (i = 0; i < 5000 && !(poll_fd(fd) & POLLIN); ++i)
        ;
    n = (poll_fd(fd) & POLLIN) ? recv(fd, buf, sizeof buf - 1, 0) : 0;
    buf[n > 0 ? n : 0] = 0;
    printf("answer: %s", buf);
    printf("%s\n", n == (int)strlen(line) && !memcmp(buf, line, n) ? "PASS" : "FAIL");
    sockclose(fd);
    return 0;
}
