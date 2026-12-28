#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "dirlist.h"

/* Reverse order exercises every index, including those above 255. */
int fs_scan(const char *path, fs_scan_cb cb, void *u)
{
    if (path && !strcmp(path, "/missing"))
        return FS_ERR_GONE;
    if (!path) {
        /* More than one full page in total, but even the first page will
         * fill the name pool before DL_MAX. No two names differ before byte 240. */
        for (int i = 0; i < DL_MAX + 3; i++) {
            fs_ref_t r = { .clus = i + 1 };
            char name[FS_NAME_MAX];

            if (cb(u, ".hidden.flac", &r) || cb(u, "notes.txt", &r))
                break;
            memset(name, 'x', 240);
            snprintf(name + 240, sizeof name - 240, "%03d.flac", i);
            if (cb(u, name, &r))
                break;
        }
        return 0;
    }
    for (int i = DL_MAX; i >= 0; --i) {
        fs_ref_t r = { .clus = i + 1, .flags = i == DL_MAX ? FS_REF_DIR : 0 };
        char name[44];
        snprintf(name, sizeof name, "abcdefghijklmnopqrstuvwxy%d.%s", i, i % 2 ? "FLAC" : "mp3");
        if (cb(u, name, &r))
            break;
    }
    return 0;
}

int fs_scan_ref(const fs_ref_t *dir, fs_scan_cb cb, void *u)
{
    (void)dir;
    return fs_scan(NULL, cb, u);
}

int main(void)
{
    int more;
    assert(dirlist_load("/Internal", NULL, 0, &more) == DL_MAX && more);
    assert(dirlist_is_dir(0) && dirlist_ref(0)->clus == DL_MAX + 1);
    for (int i = 1; i < DL_MAX; i++) {
        char expected[44];
        snprintf(expected, sizeof expected, "abcdefghijklmnopqrstuvwxy%d.%s", i, i % 2 ? "FLAC" : "mp3");
        assert(!strcmp(dirlist_name(i), expected));
        assert(!dirlist_is_dir(i) && dirlist_ref(i)->clus == i + 1u);
        assert(dirlist_kind_at(i) == (i % 2 ? DL_FLAC : DL_MP3));
    }
    uint32_t gen = dirlist_gen();
    assert(dirlist_load("/Internal", NULL, DL_MAX, &more) == 1 && !more);
    assert(dirlist_gen() != gen);
    assert(dirlist_ref(0)->clus == 1 && dirlist_kind_at(0) == DL_MP3);

    fs_ref_t folder = { .flags = FS_REF_DIR };
    int skip = 0;
    do {
        gen = dirlist_gen();
        int n = dirlist_load(NULL, &folder, skip, &more);
        assert(n > 0 && n < DL_MAX && dirlist_count() == n && dirlist_gen() != gen);
        for (int i = 0; i < n; i++) {
            char suffix[20];
            snprintf(suffix, sizeof suffix, "%03d.flac", skip + i);
            assert(dirlist_ref(i)->clus == (unsigned)(skip + i + 1));
            assert(dirlist_kind_at(i) == DL_FLAC);
            assert(strlen(dirlist_name(i)) == 240 + strlen(suffix));
            assert(!strcmp(dirlist_name(i) + 240, suffix));
        }
        skip += n;
        assert(more == (skip < DL_MAX + 3));
    } while (more);
    assert(skip == DL_MAX + 3);
    gen = dirlist_gen();
    assert(dirlist_load("/missing", NULL, 0, &more) == FS_ERR_GONE);
    assert(!dirlist_count() && dirlist_gen() != gen);
    puts("test_dirlist: ok");
    return 0;
}
