#include <linux/module.h>
#include <linux/export-internal.h>
#include <linux/compiler.h>

MODULE_INFO(name, KBUILD_MODNAME);

__visible struct module __this_module
__section(".gnu.linkonce.this_module") = {
	.name = KBUILD_MODNAME,
	.init = init_module,
#ifdef CONFIG_MODULE_UNLOAD
	.exit = cleanup_module,
#endif
	.arch = MODULE_ARCH_INIT,
};



static const struct modversion_info ____versions[]
__used __section("__versions") = {
	{ 0xcb8b6ec6, "kfree" },
	{ 0x0c8e9a2d, "usb_free_urb" },
	{ 0x52b15b3b, "__unregister_chrdev" },
	{ 0xe8213e80, "_printk" },
	{ 0x8c18c8e2, "usb_submit_urb" },
	{ 0x9479a1e8, "strnlen" },
	{ 0x546c19d9, "validate_usercopy_range" },
	{ 0xa61fd7aa, "__check_object_size" },
	{ 0x092a35a2, "_copy_to_user" },
	{ 0xe54e0a6b, "__fortify_panic" },
	{ 0xa8f96c6e, "usb_deregister" },
	{ 0x37031a65, "__register_chrdev" },
	{ 0x3fdc3369, "usb_alloc_urb" },
	{ 0xd710adbf, "__kmalloc_noprof" },
	{ 0xd272d446, "__fentry__" },
	{ 0xadb55ac9, "usb_register_driver" },
	{ 0xd272d446, "__x86_return_thunk" },
	{ 0x0c8e9a2d, "usb_kill_urb" },
	{ 0xbebe66ff, "module_layout" },
};

static const u32 ____version_ext_crcs[]
__used __section("__version_ext_crcs") = {
	0xcb8b6ec6,
	0x0c8e9a2d,
	0x52b15b3b,
	0xe8213e80,
	0x8c18c8e2,
	0x9479a1e8,
	0x546c19d9,
	0xa61fd7aa,
	0x092a35a2,
	0xe54e0a6b,
	0xa8f96c6e,
	0x37031a65,
	0x3fdc3369,
	0xd710adbf,
	0xd272d446,
	0xadb55ac9,
	0xd272d446,
	0x0c8e9a2d,
	0xbebe66ff,
};
static const char ____version_ext_names[]
__used __section("__version_ext_names") =
	"kfree\0"
	"usb_free_urb\0"
	"__unregister_chrdev\0"
	"_printk\0"
	"usb_submit_urb\0"
	"strnlen\0"
	"validate_usercopy_range\0"
	"__check_object_size\0"
	"_copy_to_user\0"
	"__fortify_panic\0"
	"usb_deregister\0"
	"__register_chrdev\0"
	"usb_alloc_urb\0"
	"__kmalloc_noprof\0"
	"__fentry__\0"
	"usb_register_driver\0"
	"__x86_return_thunk\0"
	"usb_kill_urb\0"
	"module_layout\0"
;

MODULE_INFO(depends, "");

MODULE_ALIAS("usb:v36B0p3114d*dc*dsc*dp*ic*isc*ip*in*");

MODULE_INFO(srcversion, "69577F8EA9837FD03AD4B74");
