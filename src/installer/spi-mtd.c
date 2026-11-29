// SPDX-License-Identifier: GPL-2.0-or-later
/* Static Linux userspace helper. Only explicit apply opens MTD for writing.
 * Use the existing NOR MTD driver; never access MMIO or guessed block nodes.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <mtd/mtd-user.h>

#define CHIP_BYTES 0x1000000U
#define HEADER_OFFSET 0x30800U
#define FACTORY_OFFSET 0x200000U

static void require(int ok, const char *message)
{
    if (!ok) { fprintf(stderr, "SPI MTD: %s (%s)\n", message, strerror(errno)); exit(1); }
}

static int exact_io(int fd, void *data, size_t size, off_t offset, int writing)
{
    unsigned char *p = data;
    while (size) {
        ssize_t n = writing ? pwrite(fd, p, size, offset) : pread(fd, p, size, offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return -1;
        p += n; offset += n; size -= n;
    }
    return 0;
}

static unsigned char *load_image(const char *path)
{
    struct stat st;
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
    unsigned char *data = malloc(CHIP_BYTES);
    require(fd >= 0 && data && !fstat(fd, &st) && S_ISREG(st.st_mode) &&
            st.st_size == CHIP_BYTES && !exact_io(fd, data, CHIP_BYTES, 0, 0),
            "expected a regular complete 16 MiB image");
    require(!close(fd), "image close failed");
    return data;
}

static int open_mtd(const char *path, int writing, struct mtd_info_user *info)
{
    struct stat st;
    int fd = open(path, (writing ? O_RDWR : O_RDONLY) | O_NOFOLLOW | O_NONBLOCK);
    require(fd >= 0 && !fstat(fd, &st) && S_ISCHR(st.st_mode), "expected a NOR MTD character node");
    require(!flock(fd, LOCK_EX | LOCK_NB), "another updater holds the MTD lock");
    require(!ioctl(fd, MEMGETINFO, info) && info->type == MTD_NORFLASH &&
            info->size == CHIP_BYTES && info->erasesize >= 4096 &&
            info->erasesize <= 65536 && !(info->erasesize & (info->erasesize - 1)),
            "unsupported MTD mapping, capacity, type or erase size");
    require(!writing || (info->flags & MTD_WRITEABLE), "MTD is not writable");
    return fd;
}

static void save_image(const char *path, unsigned char *data)
{
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
    require(fd >= 0 && !exact_io(fd, data, CHIP_BYTES, 0, 1) && !fsync(fd) && !close(fd),
            "cannot durably save capture; no hardware was written");
}

/* Caller retains original RAM data and a durable original file throughout. */
static int program_span(int fd, unsigned char *image, unsigned char *readback,
                        uint32_t start, uint32_t count, uint32_t erase)
{
    for (uint32_t pos = start; pos < start + count; pos += erase) {
        struct erase_info_user request = {pos, erase};
        if (ioctl(fd, MEMERASE, &request)) return -1;
        if (exact_io(fd, readback + pos, erase, pos, 0)) return -1;
        for (uint32_t i = 0; i < erase; i++)
            if (readback[pos + i] != 0xff) { errno = EIO; return -1; }
        if (exact_io(fd, image + pos, erase, pos, 1)) return -1;
        if (exact_io(fd, readback + pos, erase, pos, 0) ||
            memcmp(image + pos, readback + pos, erase)) { errno = EIO; return -1; }
    }
    if (exact_io(fd, readback, CHIP_BYTES, 0, 0) || memcmp(image, readback, CHIP_BYTES)) {
        errno = EIO; return -1;
    }
    return 0;
}

static uint32_t number(const char *text)
{
    char *end;
    unsigned long value;
    errno = 0;
    value = strtoul(text, &end, 0);
    require(!errno && *text && !*end && value <= UINT32_MAX, "invalid numeric argument");
    return value;
}

static int apply(const char *device, const char *before_path, const char *target_path,
                 uint32_t start, uint32_t count, uint32_t erase)
{
    struct mtd_info_user info;
    unsigned char *before = load_image(before_path), *target = load_image(target_path);
    unsigned char *readback = malloc(CHIP_BYTES);
    require(readback && erase >= 4096 && erase <= 65536 && !(erase & (erase - 1)) &&
            start <= HEADER_OFFSET && start >= HEADER_OFFSET - erase + 1 &&
            !(start % erase) && count && !(count % erase) && start < FACTORY_OFFSET &&
            count <= FACTORY_OFFSET - start, "invalid bounded programming span");
    require(!memcmp(before, target, HEADER_OFFSET) &&
            !memcmp(before + start + count, target + start + count, CHIP_BYTES - start - count),
            "target modifies preserved bytes outside the reviewed span");
    int fd = open_mtd(device, 1, &info);
    require(info.erasesize == erase, "MTD erase size changed since preparation");
    require(!exact_io(fd, readback, CHIP_BYTES, 0, 0), "preflight chip read failed");
    if (!memcmp(target, readback, CHIP_BYTES)) {
        puts("Target already installed; no erase/write.");
        return 0;
    }
    require(!memcmp(before, readback, CHIP_BYTES), "physical chip differs from captured baseline; no erase/write");
    if (program_span(fd, target, readback, start, count, erase)) {
        fputs("Programming failed. Restoring original span while the current OS is running.\n", stderr);
        if (program_span(fd, before, readback, start, count, erase)) {
            fputs("RESTORATION FAILED: keep power on; UART/external recovery required.\n", stderr);
            return 3;
        }
        fputs("Original full chip verified after restoration. Update failed.\n", stderr);
        return 2;
    }
    puts("Target full chip verified: all 16777216 bytes equal. No reboot performed.");
    require(!close(fd), "MTD close failed after verification");
    free(before); free(target); free(readback);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 5 && !strcmp(argv[1], "capture")) {
        struct mtd_info_user info;
        int fd = open_mtd(argv[2], 0, &info);
        unsigned char *a = malloc(CHIP_BYTES), *b = malloc(CHIP_BYTES);
        require(a && b && !exact_io(fd, a, CHIP_BYTES, 0, 0) &&
                !exact_io(fd, b, CHIP_BYTES, 0, 0) && !memcmp(a, b, CHIP_BYTES),
                "full chip reads differ or failed; no hardware was written");
        save_image(argv[3], a); save_image(argv[4], b);
        printf("{\"capacity\":%u,\"erase_bytes\":%u,\"type\":\"NOR\"}\n", info.size, info.erasesize);
        return 0;
    }
    if (argc == 8 && !strcmp(argv[1], "apply"))
        return apply(argv[2], argv[3], argv[4], number(argv[5]), number(argv[6]), number(argv[7]));
    fputs("Usage: spi-mtd capture DEVICE OUT-A OUT-B | apply DEVICE BEFORE TARGET OFFSET BYTES ERASE\n", stderr);
    return 1;
}
