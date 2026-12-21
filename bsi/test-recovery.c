/* Host-only eMMC. No device file or raw write interface. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "drivers/emmc.h"
#include "services/fw_update.h"

enum { HALF = 0x11000, VOL = 0x88000, MAXVOL = 96*2048 };
static unsigned char slots[2][HALF*512], volume[MAXVOL*512], original[HALF*512];
static unsigned writes, fail_at, mismatch, bad_read, half = HALF, vlen;
static fw_image_t img;

int emmc_read(uint32_t lba, uint32_t count, void *buf)
{
    if (bad_read && lba == bad_read)
        return -1;
    if (lba >= VOL) {
        assert(lba - VOL + count <= vlen);
        memcpy(buf, volume + (lba - VOL)*512, count*512);
    } else {
        assert(lba >= EMMC_FW_BASE);
        unsigned rel = lba - EMMC_FW_BASE;
        assert(rel + count <= 2*HALF && rel%HALF + count <= HALF);
        memcpy(buf, slots[rel/HALF] + rel%HALF*512, count*512);
        if (mismatch && writes == mismatch)
            ((unsigned char *)buf)[0] ^= 1;
    }
    return 0;
}

int emmc_write(uint32_t lba, uint32_t count, const void *buf)
{
    assert(lba >= VOL && lba - VOL + count <= vlen);
    memcpy(volume + (lba - VOL)*512, buf, count*512);
    return 0;
}

uint32_t emmc_fw_sectors(void) { return 2*half; }

int emmc_fw_write(uint32_t rel, uint32_t count, const void *buf)
{
    assert(rel + count <= 2*half && rel%half + count <= half);
    if (++writes == fail_at)
        return -1;
    memcpy(slots[rel/half] + rel%half*512, buf, count*512);
    return 0;
}

static size_t load(const char *path, unsigned char *dst, size_t cap)
{
    FILE *f = fopen(path, "rb");
    assert(f);
    size_t n = fread(dst, 1, cap, f);
    assert(n && !ferror(f) && fgetc(f) == EOF);
    fclose(f);
    return n;
}

static void pair(const char *old)
{
    memset(slots, 0x5a, sizeof slots);
    size_t len = load(old, slots[0], sizeof slots[0]);
    memcpy(slots[1], slots[0], len);
    writes = fail_at = mismatch = bad_read = 0;
    assert(fw_update_repair(NULL) == 0 && !writes);
}

int main(int argc, char **argv)
{
    assert(argc == 4);
    size_t len = load(argv[1], original, sizeof original);
    vlen = load(argv[3], volume, sizeof volume)/512;
    pair(argv[2]);
    assert(fw_update_find(VOL, &img, NULL) == 0 && img.size == len);
    printf("%s SHA256 ", img.name);
    for (unsigned i=0; i<32; i++) printf("%02x", img.sha256[i]);
    printf(" extents=%u\n", img.n_ext);
    unsigned char *entry = volume + (img.dir_lba - VOL)*512 + img.dir_off;
    unsigned char *file = volume + (img.lba - VOL)*512;
    unsigned end = img.fw_end/512;
    unsigned char saved_name[11];
    memcpy(saved_name, entry, 11);
    memcpy(entry, "HIFIEC40IMG", 11);
    assert(fw_update_find(VOL, &img, NULL) == FWU_NONE);
    memcpy(entry, saved_name, 11);
    file[65536] ^= 1;
    assert(fw_update_find(VOL, &img, NULL) == FWU_ECRC);
    file[65536] ^= 1;
    file[504] ^= 1;
    assert(fw_update_find(VOL, &img, NULL) == FWU_EFORMAT);
    file[504] ^= 1;
    entry[28]--;
    assert(fw_update_find(VOL, &img, NULL) == FWU_EFORMAT);
    entry[28]++;
    half = end;
    assert(fw_update_find(VOL, &img, NULL) == FWU_EFIT);
    assert(fw_update_install(&img, NULL) == FWU_EFIT && !writes);
    half = HALF;
    assert(fw_update_find(VOL, &img, NULL) == 0);
    puts("Wrong name, payload CRC, header, truncation and slot boundary OK");

    for (unsigned k=0; k<2; k++) {
        bad_read = EMMC_FW_BASE + k*HALF;
        assert(fw_update_repair(NULL) == FWU_EIO && !writes);
    }
    bad_read = 0;
    slots[0][504] = slots[1][504] = 0;
    assert(fw_update_repair(NULL) == FWU_EIO && !writes);
    assert(fw_update_install(&img, NULL) == FWU_EIO && !writes);
    pair(argv[2]);
    slots[0][504] = 0;
    fail_at = 1;
    assert(fw_update_install(&img, NULL) < 0 && slots[1][504] == 'R');
    pair(argv[2]);
    mismatch = 3;
    assert(fw_update_install(&img, NULL) == FWU_EVERIFY);
    mismatch = 0;
    assert(fw_update_repair(NULL) == 2);
    puts("Read fault, missing headers, failed repair and write verification OK");

    /* Fail before invalidation, data, final signature and the handoff. */
    unsigned per = 2 + (end + 16)/16;
    unsigned cuts[] = {1, 2, per/2, per, per+1, per+2, per+per/2, 2*per};
    for (unsigned k=0; k<sizeof cuts/sizeof cuts[0]; k++) {
        pair(argv[2]);
        fail_at = cuts[k];
        assert(fw_update_install(&img, NULL) == FWU_EWRITE);
        fail_at = 0;
        int repair = fw_update_repair(NULL);
        assert(repair == (cuts[k] == 1 || cuts[k] == per+1 ? 0 : cuts[k] <= per ? 2 : 1));
        assert(fw_update_repair(NULL) == 0);
        if (cuts[k] != per+1) {
            uint32_t bytes;
            memcpy(&bytes, slots[0]+500, 4);
            assert(bytes <= sizeof slots[0]-512);
            assert(!memcmp(slots[0], slots[1], bytes+512));
        }
    }
    puts("8 interruption points, boot header checks and slot repairs OK");
    pair(argv[2]);
    /* A smaller update must leave the previous slot contents beyond its header copy intact. */
    static unsigned char prior[HALF*512];
    memcpy(prior, slots[0], sizeof prior);
    unsigned tail = (end+1)*512;
    assert(fw_update_install(&img, NULL) == 0 && writes == 2*per);
    for (unsigned k=0; k<2; k++) {
        assert(!memcmp(slots[k], original, len));
        assert(!memcmp(slots[k]+tail, prior+tail, sizeof prior-tail));
    }
    assert(!fw_update_repair(NULL));
    assert(!fw_update_retire(&img));
    assert(fw_update_find(VOL, &img, NULL) == FWU_NONE);
    FILE *out = fopen("after.fat", "wb");
    assert(out && fwrite(volume,512,vlen,out) == vlen && !fclose(out));
    puts("Both slots match input byte for byte, slot tails unchanged, update retired");
}
