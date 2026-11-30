// SPDX-License-Identifier: GPL-2.0-or-later
/* Prepare regular images only. Linux MTD operations belong to mtd-utils. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <openssl/evp.h>

#define CAPACITY 0x1000000U
#define HEADER 0x30800U
#define FACTORY 0x200000U
#define TRAILER 520U
struct blob { unsigned char *data; size_t size; };
struct parts { size_t hw, ub, fsbl, end, size[3]; };
static void require(int ok, const char *message)
{
    if (!ok) { fprintf(stderr, "SPI image: %s\n", message); exit(1); }
}
static struct blob load(const char *path, size_t limit)
{
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    struct stat st;
    struct blob b;
    size_t done = 0;
    require(fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) &&
            st.st_size > 0 && (uint64_t)st.st_size <= limit,
            "input must be a nonempty bounded regular file");
    b.size = st.st_size;
    b.data = malloc(b.size);
    require(b.data != NULL, "allocation failed");
    while (done < b.size) {
        ssize_t n = read(fd, b.data + done, b.size - done);
        if (n < 0 && errno == EINTR) continue;
        require(n > 0, "short input read");
        done += n;
    }
    unsigned char extra;
    require(read(fd, &extra, 1) == 0 && !close(fd), "input size changed");
    return b;
}
static uint32_t le32(const unsigned char *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static struct parts decode(struct blob image, struct blob key)
{
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    unsigned char plain[112], digest[32];
    unsigned int digest_size;
    int n, tail;
    struct parts p;
    require(image.size >= HEADER + 96 && key.size == 16, "invalid header/key size");
    require(ctx && EVP_DecryptInit_ex(ctx, EVP_aes_128_ecb(), NULL, key.data, NULL) &&
            EVP_CIPHER_CTX_set_padding(ctx, 0) &&
            EVP_DecryptUpdate(ctx, plain, &n, image.data + HEADER, 96) &&
            EVP_DecryptFinal_ex(ctx, plain + n, &tail) && n + tail == 96,
            "header decryption failed");
    EVP_CIPHER_CTX_free(ctx);
    require(EVP_Digest(plain, 64, digest, &digest_size, EVP_sha256(), NULL) &&
            digest_size == 32 && !memcmp(digest, plain + 64, 32),
            "header digest failed");
    for (size_t i = 12; i < 64; i++)
        require(!plain[i], "unsupported header fields");
    p.end = HEADER + 96;
    for (size_t i = 0; i < 3; i++) {
        uint32_t raw = le32(plain + i * 4);
        require(raw > 0 && raw <= FACTORY - TRAILER &&
                raw + TRAILER <= FACTORY - p.end, "header overlaps factory data");
        p.size[i] = raw + TRAILER;
        p.end += p.size[i];
    }
    require(p.end <= image.size, "truncated header payload");
    p.hw = HEADER + 96;
    p.ub = p.hw + p.size[0];
    p.fsbl = p.ub + p.size[1];
    return p;
}
static void same_firmware(struct blob a, struct parts x, struct blob b, struct parts y)
{
    require(x.size[0] == y.size[0] && !memcmp(a.data + x.hw, b.data + y.hw, x.size[0]),
            "DDR settings do not match the selected RAM variant");
    require(x.size[2] == y.size[2] && !memcmp(a.data + x.fsbl, b.data + y.fsbl, x.size[2]),
            "retained FSBL differs");
}
static size_t erase_size(const char *text)
{
    char *end;
    errno = 0;
    unsigned long n = strtoul(text, &end, 10);
    require(!errno && *text && !*end && n >= 4096 && n <= 65536 && !(n & (n - 1)),
            "unsupported erase geometry");
    return n;
}
static void bounds(struct blob before, struct blob target, size_t erase,
                   size_t *start, size_t *count)
{
    require(before.size == CAPACITY && target.size == CAPACITY, "expected complete 16 MiB images");
    require(!memcmp(before.data, target.data, HEADER) &&
            !memcmp(before.data + FACTORY, target.data + FACTORY, CAPACITY - FACTORY),
            "target changes ROM, parameters or factory data");
    size_t end = HEADER;
    for (size_t i = HEADER; i < FACTORY; i++)
        if (before.data[i] != target.data[i]) end = i + 1;
    *start = HEADER & ~(erase - 1);
    *count = end == HEADER ? 0 : ((end + erase - 1) & ~(erase - 1)) - *start;
    require(*start + *count <= FACTORY, "erase rounding overlaps factory data");
}
static void save(int dir, const char *name, const unsigned char *data, size_t size)
{
    int fd = openat(dir, name, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    size_t done = 0;
    require(fd >= 0, "output must be new");
    while (done < size) {
        ssize_t n = write(fd, data + done, size - done);
        if (n < 0 && errno == EINTR) continue;
        require(n > 0, "output write failed");
        done += n;
    }
    require(!fsync(fd) && !close(fd), "output persistence failed");
}
/* Recover only the recognized plaintext vendor writer from a private image. */
static int recovery(char **argv)
{
    struct blob image = load(argv[2], CAPACITY), key = load(argv[3], 16);
    struct blob template = load(argv[4], 76);
    struct parts p = decode(image, key);
    require(image.size == CAPACITY && template.size == 76 &&
            le32(template.data + 12) == 0xd2800002 &&
            le32(template.data + 16) == 0xf2a00002, "unsupported recovery template");
    require(p.size[1] <= 0xc0000, "writer exceeds bounded handoff");
    const unsigned char *writer = image.data + p.ub;
    if (!memmem(writer, p.size[1], "U-Boot 2015.07", sizeof("U-Boot 2015.07") - 1) ||
        !memmem(writer, p.size[1], "rtkspi", 6)) {
        fprintf(stderr, "No original vendor writer in this image; retain an existing UART recovery set.\n");
        return 4;
    }
    uint32_t words[2] = { 0xd2800002 | ((p.size[1] & 65535) << 5),
                          0xf2a00002 | ((p.size[1] >> 16) << 5) };
    for (size_t i = 0; i < 2; i++)
        for (size_t j = 0; j < 4; j++)
            template.data[12 + i * 4 + j] = words[i] >> (8 * j);
    int dir = open(argv[5], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    require(dir >= 0, "output directory must already exist");
    save(dir, "SPIWR.BIN", writer, p.size[1]);
    save(dir, "SPIHAND.BIN", template.data, template.size);
    require(!fsync(dir) && !close(dir), "directory persistence failed");
    free(image.data); free(key.data); free(template.data);
    return 0;
}
static void crc_file(const char *path)
{
    struct blob b = load(path, CAPACITY);
    uint32_t crc = UINT32_MAX;
    for (size_t i = 0; i < b.size; i++) {
        crc ^= b.data[i];
        for (unsigned int bit = 0; bit < 8; bit++)
            crc = (crc >> 1) ^ (0xedb88320U & (0U - (crc & 1U)));
    }
    printf("%08x\n", crc ^ UINT32_MAX);
    free(b.data);
}
int main(int argc, char **argv)
{
    if (argc == 3 && !strcmp(argv[1], "crc")) { crc_file(argv[2]); return 0; }
    require(OPENSSL_init_crypto(OPENSSL_INIT_NO_LOAD_CONFIG, NULL), "crypto initialization failed");
    if (argc == 6 && !strcmp(argv[1], "recovery")) return recovery(argv);
    int prepare = argc == 8 && !strcmp(argv[1], "prepare");
    int restore = argc == 8 && !strcmp(argv[1], "restore");
    int check = argc == 6 && !strcmp(argv[1], "check");
    require(prepare || restore || check,
            "usage: prepare|restore BEFORE SECOND CANDIDATE KEY ERASE OUTDIR | check BEFORE TARGET KEY ERASE");
    struct blob before = load(argv[2], CAPACITY);
    struct blob other = load(argv[3], CAPACITY);
    struct blob key = load(argv[check ? 4 : 5], 16);
    size_t erase = erase_size(argv[check ? 5 : 6]);
    struct blob target;
    struct parts old = decode(before, key), next;
    size_t start, count;
    require(before.size == CAPACITY, "expected a complete 16 MiB baseline");
    if (check) {
        target = other;
        next = decode(target, key);
        same_firmware(before, old, target, next);
    } else {
        require(other.size == CAPACITY && !memcmp(before.data, other.data, CAPACITY),
                "complete chip captures differ");
        target = load(argv[4], prepare ? FACTORY : CAPACITY);
        next = decode(target, key);
        same_firmware(before, old, target, next);
        if (prepare) {
            require(target.size == next.end, "candidate/header size differs");
            struct blob full = { malloc(CAPACITY), CAPACITY };
            require(full.data != NULL, "allocation failed");
            memcpy(full.data, before.data, CAPACITY);
            memcpy(full.data + HEADER, target.data + HEADER, target.size - HEADER);
            free(target.data);
            target = full;
        }
    }
    bounds(before, target, erase, &start, &count);
    if (!check) {
        int dir = open(argv[7], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        require(dir >= 0, "output directory must already exist");
        save(dir, "ORIGINAL.BIN", before.data, CAPACITY);
        save(dir, "TARGET.BIN", target.data, CAPACITY);
        require(!fsync(dir) && !close(dir), "directory persistence failed");
    }
    printf("%zu %zu\n", start, count);
    free(before.data); free(key.data); free(target.data);
    if (!check) free(other.data);
    return 0;
}
