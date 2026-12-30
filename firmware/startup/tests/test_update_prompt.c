/* Run the real UI confirmation, save and power-off paths against fake
 * firmware slots. Any player or config access after success fails the test. */
#include <assert.h>
#include "../ap_ui.c"

config_t g_cfg;
display_geometry_t display_geometry = { 320, 170, 0 };
ui_catalog_t ui_catalog;
const font_t font_b13, font_s8;
static int installed, cancelled, failed, scans, prompts, waited, cleanup_error;
static char events[32];
static unsigned used;
static void record(char c)
{
    assert(used + 1 < sizeof events);
    events[used++] = c;
    events[used] = 0;
}

int fw_update_find(uint32_t lba, fw_image_t *img, fwu_progress_t progress)
{
    strcpy(img->name, "MINIV923.IMG");
    img->size = 5242884;
    return 0;
}
int fw_update_install(const fw_image_t *img, fwu_progress_t progress)
{
    record('I');
    if (failed) return FWU_EWRITE;
    installed = 1;
    return 0;
}
int fw_update_retire(const fw_image_t *img)
{
    assert(installed);
    record('R');
    return cleanup_error ? FWU_EIO : 0;
}
long ap_npx_queue(int op) { assert(!installed && op == 0); record('Q'); return 0; }
int player_stop(void) { assert(!installed); record('S'); return 0; }
int config_save(void) { assert(!installed); record('C'); return 0; }
int fs_target_sync(int idx) { assert(!installed && idx == 1); record('F'); return 0; }
void ap_bg_sync(void) { record('D'); }
int log_flush(const char *tag) { record('L'); return 0; }
void board_power_off(void) { record('P'); }
int player_process(void) { assert(!installed); return 0; }
void ap_bg_poll(void) { assert(!installed); }
void panel_io_poll(void) { assert(!installed); }
void bt_app_tick(void) { assert(!installed); }
void input_mock_clear(void) { scans = 0; prompts++; }
int input_scan(int adc, int power) { scans++; return 0; }
int input_poll(input_event_t *ev)
{
    assert(scans <= 4);
    if (scans < 4) return 0;
    *ev = (input_event_t){ .type = prompts > 1 ? KEY_POWER : cancelled ? KEY_BACK : KEY_SELECT };
    return 1;
}
void cpu_wait_tick(void) { if (installed) waited++; }
uint32_t time_ms(void) { return 1; }
void delay_ms(uint32_t ms) {}
int keys_adc(void) { return 0; }
int keys_power(void) { return installed && waited < 2; }
void backlight_set(int duty) {}
const page_t *nav_top(void) { return NULL; }
void log_printf(const char *fmt, ...) {}
void display_mark_input(uint32_t t, uint32_t in) {}
void display_clear(uint16_t c) {}
void display_fill_rect(int a, int b, int c, int d, uint16_t color) {}
void display_flush_rows(int y0, int y1) {}
int text_wrap(const font_t *f, const char *s, int n, int w, int l, text_line_t *lines) { return 0; }
void display_text(const font_t *f, int a, int b, int c, int d, int x, int y, const char *s, int n, uint16_t color) {}

static void check(int ui, int cancel, int fail, int cleanup, const char *expected)
{
    installed = waited = prompts = used = 0;
    events[0] = 0;
    s_user = s_bt_ready = 1;
    s_ui_up = ui;
    cancelled = cancel;
    failed = fail;
    cleanup_error = cleanup;
    update_prompt();
    assert(!strcmp(events, expected));
    if (installed) assert(waited >= 5);
}
int main(void)
{
    check(1, 1, 0, 0, "");              /* BACK leaves playback alone */
    check(1, 0, 1, 0, "QSCLFDI");       /* failed install: no retirement or power cut */
    check(0, 0, 0, 0, "IRLDP");         /* recovery has no settings to save */
    check(1, 0, 0, 0, "QSCLFDIRLDP");
    check(1, 0, 0, 1, "QSCLFDIRLDP");  /* both slots changed even if deletion failed */
    puts("PASS update prompt: cancel, failed install, recovery, success, failed cleanup");
    return 0;
}
