Project Izumi -- Qualcomm Galaxy S3 d2vzw kernel

DEVELOPMENT BRANCH: Linux 3.4.112 from LineageOS cm-14.1, with separately
attributed upstream ashmem fixes. Baseline and patched zImage builds passed
with LineageOS ARM GCC 4.9. Neither was tested on physical hardware.

Android 11 Binder, seccomp and memory compatibility work is NOT complete.
Do not treat this raw kernel as an installable Android 11 boot image.
No claim of current complete kernel security coverage is made.

Original upstream author and license notices are retained. Cherry-picked
fixes identify their source commits. See the izumi/android11 branch history.

Owner's d2vzw firmware is LG1-era. MF1 is the hard maximum. Never package
bootloader, modem, EFS, NV or other unrelated firmware writes with this kernel.
