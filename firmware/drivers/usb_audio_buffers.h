#ifndef BSI_USB_AUDIO_BUFFERS_H
#define BSI_USB_AUDIO_BUFFERS_H
#include <stdint.h>

/* USB host and USB device share one controller and one overlay window.
 * Each session rebuilds its descriptors and fills packets before use.
 * The union keeps the device FIFO word aligned, without aliasing casts. */
typedef union {
    struct { uint8_t cfg[1024], packet[1024]; } host;
    struct { uint8_t cfg[320], reply[256]; uint32_t packet[256]; } device;
} usb_audio_buffers_t;
extern usb_audio_buffers_t g_usb_audio_buffers;
#endif
