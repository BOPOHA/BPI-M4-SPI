// SPDX-License-Identifier: GPL-2.0-or-later
/* Add the RTD1395 SHA padding and digest to our compiled U-Boot. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <openssl/evp.h>

static void require(int ok, const char *message)
{
    if (!ok) { fprintf(stderr, "SPI loader: %s\n", message); exit(1); }
}

int main(int argc, char **argv)
{
    require(argc == 3, "usage: loader-pack INPUT OUTPUT");
    FILE *input = fopen(argv[1], "rb");
    long length = 0;
    require(input && !fseek(input, 0, SEEK_END) && (length = ftell(input)) >= 0 && length <= 0xc0000,
            "invalid loader length");
    rewind(input);
    size_t size = (size_t)length;
    unsigned char *data = calloc(1, size + 1);
    require(data && fread(data, 1, size, input) == size && !ferror(input) && !fclose(input),
            "loader read failed");
    unsigned char padding[128] = {0x80}, digest[32];
    size_t pad = 64 - ((size + 8) % 64) + 8;
    uint64_t bits = (uint64_t)size * 8;
    for (unsigned int i = 0; i < 8; i++) padding[pad - 1 - i] = (unsigned char)(bits >> (8 * i));
    unsigned int digest_size = 0;
    require(size + pad + sizeof(digest) <= 0xc0000, "packed loader exceeds the limit");
    require(EVP_Digest(data, size, digest, &digest_size, EVP_sha256(), NULL) && digest_size == sizeof(digest),
            "SHA256 failed");
    FILE *output = fopen(argv[2], "wb");
    require(output && fwrite(data, 1, size, output) == size &&
            fwrite(padding, 1, pad, output) == pad &&
            fwrite(digest, 1, sizeof(digest), output) == sizeof(digest) && !fclose(output),
            "loader write failed");
    free(data);
    return 0;
}
