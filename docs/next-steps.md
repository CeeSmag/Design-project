# Next steps

Written on 2026-12-24. The distance sensor and the camera both work. The program for the chip is in [smart_bin_program](../smart_bin_program/README.md), and the [web app](../web_app/README.md) shows and controls everything over USB or Wi-Fi.

**Unplug USB and keep the batteries out before you touch any wire.**

## 1. Check the lens again in the bin

The lens is sharp now, but for the distance in the room. When the camera is in its place in the bin, put an item where it will lie and check:

```bash
python3 smart_bin_program/test_parts.py focus
```

Open http://localhost:8765 and turn the lens slowly until the number is highest.

## 2. Test the servos

All three servos work since 2026-12-25. The LM2596 is set to 5.0V since 2026-12-26.

To test the servos again, one at a time, stop the web app first, then:

```bash
python3 smart_bin_program/test_parts.py servo1 servo2 servo3
```

Follow [wiring-guide.html](wiring-guide.html). **Set the LM2596 to 5.0V with a multimeter before the servos get power.** The two 18650 batteries give 7.4V, and a servo takes 6V at most.

Plug in USB first, then put the batteries in. Start the [web app](../web_app/README.md) and use the sliders under "Move the parts", one servo at a time. **Stop movement** is always at the top.

Then set up the [Operation station](http://localhost:8000/station), one kind after another. Keep your fingers away.

1. Metal: press **Move here** for unlocked, dropped, closed and locked, in this order. Look whether the door really does that. Then press **Try metal**.
2. Put the hole of the disc above the metal bin. Press **Try paper**: it must turn to the right, stop above paper and come back. Change the degrees if it does not fit.
3. Do the same with **Try plastic**, to the left.
4. When all three are right, press **Start** and put in one item.

## 3. Test the model with real items

The camera and the model tell metal, paper and plastic apart.

Put the camera in its place, with a light and a plain light background. Hold at least 10 items in front of it, one at a time: some metal, some paper, some plastic. Press **Take a photo and check it** in the [web app](../web_app/README.md), then press what it really was.

Then train the model with your own photos. In a test with photos from the internet, 10 real photos of each kind already helped, and 50 helped more. Use many different items, and keep the camera, the light and the background as they will be in the finished bin. When you have named the photos on the page, stop the web app and run:

```bash
python3 web_app/train_model.py
```

## 4. The L298N and the yellow motor: done

The motor turned both ways on 2026-12-25. Before the next use, look at the motor board: the **ENA** jumper must be on, and the **5V** jumper beside the three-screw terminal must be off.

To test it again:

```bash
python3 smart_bin_program/test_parts.py motor
```

## 5. Run everything together

```bash
python3 smart_bin_program/test_parts.py together
```

## 6. Wi-Fi, without the USB cable

Wi-Fi works since 2026-12-26 through the hotspot of your phone, Haider, while USB powers the chip. Since 2026-12-28 it also works on batteries only, and the servos and the motor have moved that way. The connection was sometimes slow or lost, and the cause is not proven yet. Steps 1 to 5 are done, 6 is left:

1. Unplug USB, with the batteries still out.
2. Add the one new wire of [wiring-guide-without-usb.html](wiring-guide-without-usb.html).
3. Turn on the hotspot, connect the laptop to it, and put the batteries in. Keep your fingers away from the motor and the gates.
4. Start the web app. At the top it must say **Connected over Wi-Fi**.
5. Move one servo, then the motor, and watch if the connection stays.
6. Turn the hotspot off and on again. The web app must find the chip again by itself.

Pull the new wire out before you plug in USB again.

If a part stops answering, check its wires in [wiring-guide.html](wiring-guide.html). All measurements and sources are in [findings.md](findings.md).
