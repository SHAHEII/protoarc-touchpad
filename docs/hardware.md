# ProtoArc T1 Plus hardware

The ProtoArc T1 Plus is a Bluetooth LE HID-over-GATT clickpad. ProtoArc sells it as a Windows 10/11 device. Linux talks to it as a normal BLE HID peripheral. It is not a USB mouse and it has no dongle. The USB-C port only charges the battery.

## Identity

| Field | Value |
|---|---|
| Bluetooth name | `ProtoArc T1 Plus` |
| HID bus | Bluetooth (`0005`) |
| Vendor / product | `04E8` / `7021` (the vendor id is Samsung's) |
| Version | `0125` |
| udev input modalias | `input:b0005v04E8p7021e0125-…` |
| HID modalias | `hid:b0005g0002v000004E8p00007021` |
| BlueZ appearance | `0x03c1` (keyboard) — misleading |
| BlueZ icon | `input-keyboard` — misleading |
| Manufacturer data | Microsoft company id `0x0006`, payload `03 00 80` |
| Kernel input name | `ProtoArc T1 Plus Touchpad` |
| udev tags | `ID_INPUT=1`, `ID_INPUT_TOUCHPAD=1` |
| Size | 160 mm × 100 mm |
| Input properties | pointer + buttonpad (`PROP=5`) |

Do not treat the pad as a keyboard because BlueZ says so. After the HID service comes up, the kernel creates a touchpad.

## Fingers

The evdev node has the multitouch protocol B axes (`ABS_MT_SLOT`, position, tracking id) plus `BTN_LEFT`, `BTN_TOUCH`, and `BTN_TOOL_FINGER` through `BTN_TOOL_QUINTTAP`. The hardware reports one to five fingers. There is no pressure axis.

## Channels, LED, sleep

There are three channel buttons, B1, B2, and B3.

- A short press selects that channel.
- Holding a button for 3–5 seconds puts that channel into pairing. The LED blinks fast.
- A solid LED means connected.
- A dark LED means off or asleep. A tap on the surface wakes a sleeping pad. The pad sleeps after about 30 minutes of idle.
- The power switch has to be on.

Each channel uses a **different random LE address**. An address saved from B1 will never connect while the pad is advertising on B3. Pair the address that is advertising at that moment (BlueZ reports an RSSI). A paired device with no RSSI and `Connected=no` is a stale channel.

Example from one machine, only to show that the addresses differ: one channel was `E6:44:88:2C:73:27` and the working channel was `E6:44:88:2C:74:27`. Those are not universal addresses. Do not hardcode them.

## Two failures that look like "Linux doesn't support it"

**Paired but dead.** BlueZ shows paired, bonded, and trusted, but not connected. There is no kernel input node. `bluetoothctl connect` returns `le-connection-abort-by-local`, and a scan never shows RSSI for the saved MAC. The keys belong to a channel that is not advertising. Fix: pairing mode on the channel you want, pair the new address, then remove the stale one.

**Connected, but it feels like a mouse.** `hid-multitouch` is bound, one-finger movement and the corner clicks work, and tap-to-click is off because that is libinput's default. Natural scrolling is off. Two-finger scroll is already on. This is userspace configuration, not a missing driver. The app's recommended defaults turn tapping and natural scrolling on and keep click method on button areas so the physical corners stay left and right click.

## Driver grab

On some kernels `hid-samsung` also matches `04E8:7021`. The HID group on this pad is `g0002` (multitouch), and `hid-multitouch` normally wins. If sysfs shows the `samsung` driver, gestures will be wrong. The optional udev rule unbinds `samsung` and binds `hid-multitouch`. `uhid` has to be loaded for any BLE HID device.

Tapping is a user setting. A libinput quirk is not required on libinput 1.28, which already tags the device as a touchpad.
