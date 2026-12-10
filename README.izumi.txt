Project Izumi -- Qualcomm Galaxy S3 d2vzw kernel

DEVELOPMENT BRANCH: Linux 3.4.112 from LineageOS cm-14.1, with separately
attributed upstream ashmem fixes. Baseline and patched zImage builds passed
with LineageOS ARM GCC 4.9. Neither was tested on physical hardware.

The jf Android 11 Binder driver and generic 3.4 API prerequisites now compile
and link into a 4209984-byte zImage. Its UAPI uses 64-bit Binder fields on this
32-bit ARM CPU, with binder/hwbinder/vndbinder devices. Runtime validation is
still pending. Seccomp and memory compatibility work is NOT complete.
Do not treat this raw kernel as an installable Android 11 boot image.
No claim of current complete kernel security coverage is made.

Original upstream author and license notices are retained. Cherry-picked
fixes identify their source commits. UID adaptation retains d2's global UID
representation and rejects CONFIG_USER_NS until kuid_t support is ported.

Owner's d2vzw firmware is LG1-era. MF1 is the hard maximum. Never package
bootloader, modem, EFS, NV or other unrelated firmware writes with this kernel.
