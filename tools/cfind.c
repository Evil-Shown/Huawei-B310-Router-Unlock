/* Brute-force CRC16 polynomial/init/xorout for the u16 at section hdr+0x5c. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

static uint8_t *buf; static size_t blen; static uint16_t target;

static void test(const char *name) {
    /* reflected and non-reflected CRC16 for every polynomial */
    for (uint32_t poly = 1; poly < 0x10000; poly++) {
        /* reflected */
        for (int init_i = 0; init_i < 2; init_i++) {
            uint16_t init = init_i ? 0xFFFF : 0;
            uint16_t crc = init;
            for (size_t i = 0; i < blen; i++) {
                crc ^= buf[i];
                for (int b = 0; b < 8; b++)
                    crc = (crc & 1) ? (uint16_t)((crc >> 1) ^ poly) : (uint16_t)(crc >> 1);
            }
            if (crc == target || (crc ^ 0xFFFF) == target) {
                printf("HIT ref name=%s poly=0x%04x init=0x%04x xorout=0x%04x\n", name, poly, init, crc == target ? 0 : 0xFFFF);
            }
        }
        /* non-reflected */
        for (int init_i = 0; init_i < 2; init_i++) {
            uint16_t init = init_i ? 0xFFFF : 0;
            uint16_t crc = init;
            for (size_t i = 0; i < blen; i++) {
                crc ^= (uint16_t)buf[i] << 8;
                for (int b = 0; b < 8; b++)
                    crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ poly) : (uint16_t)(crc << 1);
            }
            if (crc == target || (crc ^ 0xFFFF) == target) {
                printf("HIT fwd name=%s poly=0x%04x init=0x%04x xorout=0x%04x\n", name, poly, init, crc == target ? 0 : 0xFFFF);
            }
        }
    }
}

int main(int argc, char **argv) {
    if (argc < 5) { fprintf(stderr, "usage: %s file secoff dlen target\n", argv[0]); return 1; }
    FILE *f = fopen(argv[1], "rb");
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *d = malloc(n); fread(d, 1, n, f); fclose(f);
    long off = strtol(argv[2], 0, 0);
    long dlen = strtol(argv[3], 0, 0);
    target = (uint16_t)strtol(argv[4], 0, 0);
    long hdrlen = *(uint32_t *)(d + off + 4);
    uint8_t *data = d + off + hdrlen;
    uint8_t *h = d + off;

    /* 1. data */
    buf = data; blen = dlen; test("data");
    /* 2. hdr fixed */
    buf = h; blen = 0x5c; test("hdr[:5c]");
    uint8_t tmp[4096];
    memcpy(tmp, h, hdrlen);
    memset(tmp + 0x5c, 0, 2); buf = tmp; blen = 0x60; test("hdr[:60],lo=0");
    memset(tmp + 0x5c, 0, 4); buf = tmp; blen = 0x60; test("hdr[:60],lo+hi=0");
    memcpy(tmp, h, hdrlen); tmp[0x5c] = tmp[0x5d] = 0; buf = tmp; blen = 0x5e; test("hdr[:5e],lo=0");
    /* 3. header with table zeroed */
    memcpy(tmp, h, hdrlen); memset(tmp + 0x60, 0, hdrlen - 0x60); buf = tmp; blen = 0x5c; test("hdr[:5c]+zero table");
    /* 4. table bytes */
    buf = h + 0x60; blen = hdrlen - 0x60; test("table");
    buf = h + 0x62; blen = hdrlen - 0x62; test("table[1:]");
    buf = h + 0x60; blen = hdrlen - 0x62; test("table[:-2]");
    /* 5. data checksum combos */
    printf("done\n");
    return 0;
}
