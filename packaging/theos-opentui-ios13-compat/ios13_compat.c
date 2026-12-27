/* iOS 13 compatibility shims for symbols introduced in iOS 14 that Zig 0.17.1 references. */
#include <errno.h>
#include <stdint.h>
#include <sys/types.h>
#include <sys/uio.h>
#include <unistd.h>

extern int __ulock_wait(uint32_t operation, void *addr, uint64_t value, uint32_t timeout_us);

int __ulock_wait2(uint32_t operation, void *addr, uint64_t value, uint64_t timeout_ns, uint64_t value2) {
    (void)value2;
    uint32_t timeout_us = 0;
    if (timeout_ns > 0) {
        uint64_t us = (timeout_ns + 999ULL) / 1000ULL;
        timeout_us = (us > UINT32_MAX) ? UINT32_MAX : (uint32_t)us;
    }
    return __ulock_wait(operation, addr, value, timeout_us);
}

ssize_t preadv(int fd, const struct iovec *iov, int iovcnt, off_t offset) {
    if (iovcnt < 0 || offset < 0) {
        errno = EINVAL;
        return -1;
    }
    ssize_t total = 0;
    for (int i = 0; i < iovcnt; ++i) {
        if (iov[i].iov_len == 0) continue;
        ssize_t n = pread(fd, iov[i].iov_base, iov[i].iov_len, offset);
        if (n < 0) {
            return (total > 0) ? total : -1;
        }
        total += n;
        offset += n;
        if ((size_t)n < iov[i].iov_len) break;
    }
    return total;
}

ssize_t pwritev(int fd, const struct iovec *iov, int iovcnt, off_t offset) {
    if (iovcnt < 0 || offset < 0) {
        errno = EINVAL;
        return -1;
    }
    ssize_t total = 0;
    for (int i = 0; i < iovcnt; ++i) {
        if (iov[i].iov_len == 0) continue;
        ssize_t n = pwrite(fd, iov[i].iov_base, iov[i].iov_len, offset);
        if (n < 0) {
            return (total > 0) ? total : -1;
        }
        total += n;
        offset += n;
        if ((size_t)n < iov[i].iov_len) break;
    }
    return total;
}
