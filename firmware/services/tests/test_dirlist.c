#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "dirlist.h"

/* Reverse order exercises every index, including those above 255. */
int fs_scan(const char *path, fs_scan_cb cb, void *u)
{
    (void)path;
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
    assert(dirlist_load("/Internal", NULL, 1, &more) == 1 && !more);
    assert(dirlist_ref(0)->clus == 1 && dirlist_kind_at(0) == DL_MP3);
    puts("test_dirlist: ok");
    return 0;
}
