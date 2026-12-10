#!/usr/bin/env python3
"""Exercise actual SDCC acquisition/cleanup functions with faulted regulators.
Host regression coverage only; no claim of hardware voltage/probe validation.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2] / 'drivers/mmc/host/msm_sdcc.c')
a = p.parse_args()
src = a.source.read_text()
start = src.index('static inline int msmsdcc_vreg_init_reg(')
end = src.index('/* This init function should be called only once', start)
functions = src[start:end]
header = r'''
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define EPROBE_DEFER 517
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define PTR_ERR(p) ((intptr_t)(p))
#define pr_err(...) ((void)0)
struct device { int unused; };
struct regulator { int marker; };
struct msm_mmc_reg_data {
    struct regulator *reg;
    const char *name;
    int set_voltage_sup, high_vol_level, hpm_uA;
};
static int next_error, acquire_count, release_count, live;
static struct regulator *regulator_get(struct device *dev, const char *name) {
    (void)dev; (void)name;
    acquire_count++;
    if (next_error) return (void *)(intptr_t)next_error;
    struct regulator *r = malloc(sizeof(*r));
    assert(r); r->marker = 42; live++; return r;
}
static int regulator_count_voltages(struct regulator *r) {
    assert(r && !IS_ERR(r)); assert(r->marker == 42); return 1;
}
static void regulator_put(struct regulator *r) {
    assert(r && !IS_ERR(r)); assert(r->marker == 42);
    r->marker = 0; release_count++; live--; free(r);
}
static struct msm_mmc_reg_data fresh(void) {
    return (struct msm_mmc_reg_data){ .name = "sdc_vdd", .high_vol_level = 1800000, .hpm_uA = 600000 };
}
'''
main = r'''
int main(void) {
    struct device d = {0};
    const int errors[] = {-EPROBE_DEFER, -ENODEV, -ENOMEM};
    for (unsigned i = 0; i < sizeof(errors)/sizeof(errors[0]); i++) {
        struct msm_mmc_reg_data v = fresh();
        next_error = errors[i];
        for (int retry = 0; retry < 3; retry++) {
            int before = acquire_count;
            assert(msmsdcc_vreg_init_reg(&v, &d) == errors[i]);
            assert(v.reg == NULL); assert(acquire_count == before + 1);
        }
        msmsdcc_vreg_deinit_reg(&v);
        next_error = 0;
        assert(msmsdcc_vreg_init_reg(&v, &d) == 0);
        int before = acquire_count;
        assert(msmsdcc_vreg_init_reg(&v, &d) == 0);
        assert(acquire_count == before); /* live handle is intentionally cached */
        msmsdcc_vreg_deinit_reg(&v); assert(v.reg == NULL);
        msmsdcc_vreg_deinit_reg(&v); assert(live == 0);
    }
    /* vdd succeeds, vdd_io defers: probe unwinds vdd, then both retry. */
    struct msm_mmc_reg_data vdd = fresh(), vio = fresh();
    next_error = 0;
    assert(msmsdcc_vreg_init_reg(&vdd, &d) == 0);
    next_error = -EPROBE_DEFER;
    assert(msmsdcc_vreg_init_reg(&vio, &d) == -EPROBE_DEFER);
    msmsdcc_vreg_deinit_reg(&vdd);
    assert(!vdd.reg && !vio.reg && !live);
    next_error = 0;
    assert(msmsdcc_vreg_init_reg(&vdd, &d) == 0);
    assert(msmsdcc_vreg_init_reg(&vio, &d) == 0);
    assert(live == 2);
    msmsdcc_vreg_deinit_reg(&vio); msmsdcc_vreg_deinit_reg(&vdd);
    /* Invalid platform constraints must release the newly acquired handle. */
    for (int constraint = 0; constraint < 2; constraint++) {
        struct msm_mmc_reg_data v = fresh();
        if (constraint) v.hpm_uA = 0; else v.high_vol_level = 0;
        assert(msmsdcc_vreg_init_reg(&v, &d) == -EINVAL);
        assert(v.reg == NULL && live == 0);
        msmsdcc_vreg_deinit_reg(&v);
        v.high_vol_level = 1800000; v.hpm_uA = 600000;
        assert(msmsdcc_vreg_init_reg(&v, &d) == 0);
        msmsdcc_vreg_deinit_reg(&v);
    }
    assert(live == 0);
    printf("PASS: deferred/error retries, cached live handles, two-supply unwind, repeated cleanup, invalid constraints (%d lookups / %d releases)\n", acquire_count, release_count);
}
'''
with tempfile.TemporaryDirectory(prefix='izumi-sdcc-') as td:
    c = Path(td) / 'test.c'
    exe = Path(td) / 'test'
    c.write_text(header + functions + main)
    subprocess.run(['cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer', str(c), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
