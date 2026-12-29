/* Check the real renderer against the physical (landscape) panel simulator. */
#include "display.h"
#include "text.h"
#include "panel_io_sim.h"
#include "test_util.h"

int main(void)
{
    CHECK(DISPLAY_W == 170 && DISPLAY_H == 320);
    CHECK(TEXT_BAND_W == DISPLAY_W);
    display_init();
    display_clear(0);
    display_fill_rect(0, 0, 0, 0, 0xf800);
    display_fill_rect(169, 319, 169, 319, 0x07e0);
    display_flush_rows(0, DISPLAY_H - 1);
    CHECK(panel_io_sim_pixel(319, 0) == 0xf800);
    CHECK(panel_io_sim_pixel(0, 169) == 0x07e0);
    display_clear(0xffff);
    display_flush_rect(5, 10, 7, 16);
    int errors = 0;
    for (int y = 0; y < 170; ++y)
        for (int x = 0; x < 320; ++x) {
            uint16_t expected = 0;
            if (x == 319 && y == 0) expected = 0xf800;
            if (x == 0 && y == 169) expected = 0x07e0;
            if (y >= 5 && y <= 7 && x >= 303 && x <= 309) expected = 0xffff;
            errors += panel_io_sim_pixel(x, y) != expected;
        }
    CHECK(!errors);
    CHECK(!panel_io_sim_overflow());
    TEST_END("test_portrait");
}
