#!/bin/bash

# 1. Định nghĩa vị trí thiết bị và tên driver 
DEV_ADDR="1-2.1:1.0"
MY_DRIVER_NAME="neo_code_75_driver"

echo "--- BAT DAU QUY TRINH NAP DRIVER ---"

# 2. Kiểm tra và giải phóng thiết bị khỏi bất kỳ driver mặc định nào (usbhid hoặc hid-generic)
if [ -L "/sys/bus/usb/devices/$DEV_ADDR/driver" ]; then
    CURRENT_DRIVER=$(basename $(readlink /sys/bus/usb/devices/$DEV_ADDR/driver))
    if [ "$CURRENT_DRIVER" != "$MY_DRIVER_NAME" ]; then
        echo "--- Dang giai phong thiet bi khoi $CURRENT_DRIVER ---"
        echo "$DEV_ADDR" | sudo tee /sys/bus/usb/devices/$DEV_ADDR/driver/unbind > /dev/null
    fi
fi

# 3. Biên dịch mã nguồn Driver
echo "--- Dang bien dich Driver C ---"
cd /home/thai/neo_driver/kernel
make clean && make > /dev/null

# 4. Nạp Module vào Kernel
echo "--- Dang nap Module kbd_driver ---"
sudo rmmod kbd_driver 2>/dev/null
sudo insmod kbd_driver.ko

sleep 1

# 5. ÉP BUỘC Driver nhận thiết bị (Force Bind)
echo "--- Dang ep thiet bi ket noi voi Driver moi ---"
if [ -e "/sys/bus/usb/drivers/$MY_DRIVER_NAME" ]; then
    echo "$DEV_ADDR" | sudo tee /sys/bus/usb/drivers/$MY_DRIVER_NAME/bind 2>/dev/null
fi

# 6. Kiểm tra số Major từ hệ thống
MAJOR=$(grep neo_kbd /proc/devices | awk '{print $1}')

if [ -n "$MAJOR" ]; then
    # 7. Tạo file thiết bị /dev/neo_kbd
    sudo rm -f /dev/neo_kbd
    sudo mknod /dev/neo_kbd c $MAJOR 0
    sudo chmod 666 /dev/neo_kbd
    echo "------------------------------------------"
    echo "--- THANH CONG! Major: $MAJOR ---"
    echo "--- Thiet bi da san sang tai /dev/neo_kbd ---"
    echo "------------------------------------------"
else
    echo "------------------------------------------"
    echo "--- THAT BAI: Driver van chua Probe duoc. ---"
    echo "--- Hay kiem tra lai PID trong file .c ---"
    echo "------------------------------------------"
    dmesg | tail -n 5
fi
