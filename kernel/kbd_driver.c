#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/usb.h>
#include <linux/slab.h>
#include <linux/fs.h>
#include <linux/uaccess.h>
#include <linux/ctype.h>
#include <linux/timer.h>
#include <linux/jiffies.h>
#include <linux/spinlock.h>

#define MY_VID 0x36b0
#define MY_PID 0x3114
#define BUF_SIZE 256
#define DEVICE_NAME "neo_kbd"

static int major_number;
static char ring_buf[BUF_SIZE];
static unsigned int ring_head;
static unsigned int ring_tail;
static spinlock_t ring_lock;

static unsigned char prev_keys[6];
static unsigned char prev_mods;

static struct timer_list repeat_timer;
static bool repeat_active;
static unsigned char repeat_keycode;
static unsigned char repeat_mods;
static spinlock_t repeat_lock;

#define REPEAT_DELAY_MS 400
#define REPEAT_RATE_MS  33

// Bảng Keymap: Chữ, Số, Ký tự đặc biệt, Space, Enter và Backspace (\b)
static const char usb_kbd_map[256] = {
    [0x04]='a', [0x05]='b', [0x06]='c', [0x07]='d', [0x08]='e', [0x09]='f', [0x0a]='g', [0x0b]='h',
    [0x0c]='i', [0x0d]='j', [0x0e]='k', [0x10]='m', [0x11]='n', [0x12]='o', [0x13]='p', [0x0f]='l',
    [0x14]='q', [0x15]='r', [0x16]='s', [0x17]='t', [0x18]='u', [0x19]='v', [0x1a]='w', [0x1b]='x',
    [0x1c]='y', [0x1d]='z',
    [0x1e]='1', [0x1f]='2', [0x20]='3', [0x21]='4', [0x22]='5', [0x23]='6', [0x24]='7', [0x25]='8', [0x26]='9', [0x27]='0',
    [0x28]='\n', [0x2c]=' ', [0x2d]='-', [0x2e]='=', [0x2f]='[', [0x30]=']', [0x31]='\\', [0x33]=';', [0x34]='\'', [0x36]=',', [0x37]='.', [0x38]='/',
    [0x2a]='\b' 
};

static inline bool ring_empty(void)
{
    return ring_head == ring_tail;
}

static inline bool ring_full(void)
{
    return ((ring_head + 1) % BUF_SIZE) == ring_tail;
}

static void ring_push_char(char c)
{
    unsigned long flags;
    spin_lock_irqsave(&ring_lock, flags);

    if (!ring_full()) {
        ring_buf[ring_head] = c;
        ring_head = (ring_head + 1) % BUF_SIZE;
    }

    spin_unlock_irqrestore(&ring_lock, flags);
}

static size_t ring_pop_to_user(char __user *user_buf, size_t len)
{
    size_t copied = 0;
    unsigned long flags;

    spin_lock_irqsave(&ring_lock, flags);
    while (copied < len && !ring_empty()) {
        char c = ring_buf[ring_tail];
        ring_tail = (ring_tail + 1) % BUF_SIZE;
        spin_unlock_irqrestore(&ring_lock, flags);

        if (copy_to_user(user_buf + copied, &c, 1))
            return copied ? copied : (size_t)-EFAULT;

        copied++;
        spin_lock_irqsave(&ring_lock, flags);
    }
    spin_unlock_irqrestore(&ring_lock, flags);

    return copied;
}

static bool key_in_list(unsigned char key, const unsigned char *list, size_t n)
{
    size_t i;
    for (i = 0; i < n; i++) {
        if (list[i] == key)
            return true;
    }
    return false;
}

static bool mods_shift(unsigned char mods)
{
    /* HID modifiers: bit1 = LSHIFT, bit5 = RSHIFT */
    return (mods & (1 << 1)) || (mods & (1 << 5));
}

static char keycode_to_ascii(unsigned char keycode, unsigned char mods)
{
    bool shift = mods_shift(mods);
    char c = usb_kbd_map[keycode];

    if (!c)
        return 0;

    if (!shift)
        return c;

    if (c >= 'a' && c <= 'z')
        return c - 'a' + 'A';

    /* US-ANSI shifted symbols for common keys */
    switch (c) {
    case '1': return '!';
    case '2': return '@';
    case '3': return '#';
    case '4': return '$';
    case '5': return '%';
    case '6': return '^';
    case '7': return '&';
    case '8': return '*';
    case '9': return '(';
    case '0': return ')';
    case '-': return '_';
    case '=': return '+';
    case '[': return '{';
    case ']': return '}';
    case '\\': return '|';
    case ';': return ':';
    case '\'': return '"';
    case ',': return '<';
    case '.': return '>';
    case '/': return '?';
    default: return c;
    }
}

static ssize_t dev_read(struct file *file, char __user *user_buf, size_t len, loff_t *off) {
    size_t copied;

    if (len == 0)
        return 0;

    if (ring_empty())
        return 0;

    copied = ring_pop_to_user(user_buf, len);
    if ((ssize_t)copied < 0)
        return (ssize_t)copied;
    return (ssize_t)copied;
}

static struct file_operations fops = { .owner = THIS_MODULE, .read = dev_read };

static void repeat_timer_cb(struct timer_list *t)
{
    unsigned long flags;
    unsigned char keycode;
    unsigned char mods;
    char ascii;

    spin_lock_irqsave(&repeat_lock, flags);
    if (!repeat_active) {
        spin_unlock_irqrestore(&repeat_lock, flags);
        return;
    }
    keycode = repeat_keycode;
    mods = repeat_mods;
    spin_unlock_irqrestore(&repeat_lock, flags);

    ascii = keycode_to_ascii(keycode, mods);
    if (ascii)
        ring_push_char(ascii);

    mod_timer(&repeat_timer, jiffies + msecs_to_jiffies(REPEAT_RATE_MS));
}

// Xử lý ngắt: phát hiện keydown/keyup + key repeat kiểu bàn phím thường
static void kbd_irq(struct urb *urb) {
    unsigned char *data = (unsigned char *)urb->transfer_buffer;
    unsigned char mods;
    unsigned char keys[6];
    int i;

    if (urb->status == 0 && urb->actual_length >= 8) {
        mods = data[0];
        for (i = 0; i < 6; i++)
            keys[i] = data[2 + i];

        /* Key down events: key in current report but not in previous */
        for (i = 0; i < 6; i++) {
            unsigned char keycode = keys[i];
            char ascii;

            if (keycode == 0)
                continue;
            if (key_in_list(keycode, prev_keys, 6))
                continue;

            ascii = keycode_to_ascii(keycode, mods);
            if (ascii)
                ring_push_char(ascii);

            /* Repeat follows the last pressed key */
            spin_lock(&repeat_lock);
            repeat_keycode = keycode;
            repeat_mods = mods;
            repeat_active = true;
            spin_unlock(&repeat_lock);
            mod_timer(&repeat_timer, jiffies + msecs_to_jiffies(REPEAT_DELAY_MS));
        }

        /* Stop repeating if the repeat key is no longer held */
        spin_lock(&repeat_lock);
        if (repeat_active && !key_in_list(repeat_keycode, keys, 6)) {
            repeat_active = false;
            spin_unlock(&repeat_lock);
            timer_delete(&repeat_timer);
        } else {
            spin_unlock(&repeat_lock);
        }

        memcpy(prev_keys, keys, sizeof(prev_keys));
        prev_mods = mods;
    }
    usb_submit_urb(urb, GFP_ATOMIC);
}

static int kbd_probe(struct usb_interface *interface, const struct usb_device_id *id) {
    struct usb_device *udev = interface_to_usbdev(interface);
    struct usb_endpoint_descriptor *endpoint;
    struct urb *urb;
    void *buffer;
    int pipe, maxp;

    if (interface->cur_altsetting->desc.bInterfaceNumber != 0) return -ENODEV;

    major_number = register_chrdev(0, DEVICE_NAME, &fops);
    if (major_number < 0) return major_number;

    spin_lock_init(&ring_lock);
    spin_lock_init(&repeat_lock);
    ring_head = ring_tail = 0;
    memset(prev_keys, 0, sizeof(prev_keys));
    prev_mods = 0;
    repeat_active = false;
    repeat_keycode = 0;
    repeat_mods = 0;
    timer_setup(&repeat_timer, repeat_timer_cb, 0);

    endpoint = &interface->cur_altsetting->endpoint[0].desc;
    pipe = usb_rcvintpipe(udev, endpoint->bEndpointAddress);
    maxp = usb_maxpacket(udev, pipe);

    urb = usb_alloc_urb(0, GFP_KERNEL);
    buffer = kzalloc(maxp, GFP_KERNEL);

    usb_fill_int_urb(urb, udev, pipe, buffer, maxp, kbd_irq, NULL, endpoint->bInterval);
    usb_set_intfdata(interface, urb);

    if (usb_submit_urb(urb, GFP_KERNEL)) return -EIO;

    printk(KERN_INFO "Neo75: Driver Up! Major: %d\n", major_number);
    return 0;
}

static void kbd_disconnect(struct usb_interface *interface) {
    struct urb *urb = usb_get_intfdata(interface);
    if (urb) {
        usb_kill_urb(urb);
        kfree(urb->transfer_buffer);
        usb_free_urb(urb);
    }
    spin_lock(&repeat_lock);
    repeat_active = false;
    spin_unlock(&repeat_lock);
    timer_delete_sync(&repeat_timer);
    unregister_chrdev(major_number, DEVICE_NAME);
    printk(KERN_INFO "Neo75: Down.\n");
}

static struct usb_device_id kbd_table[] = { { USB_DEVICE(MY_VID, MY_PID) }, {} };
MODULE_DEVICE_TABLE(usb, kbd_table);

static struct usb_driver my_kbd_driver = {
    .name = "neo_code_75_driver",
    .id_table = kbd_table,
    .probe = kbd_probe,
    .disconnect = kbd_disconnect,
};

module_usb_driver(my_kbd_driver);
MODULE_LICENSE("GPL");
