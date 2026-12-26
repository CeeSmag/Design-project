# Next steps

Written on 2026-12-24. The distance sensor and the camera both work. The program for the chip is in [smart_bin_program](smart_bin_program/README.md), and the [web app](web_app/README.md) shows and controls everything over USB.

**Unplug USB and keep the batteries out before you touch any wire.**

## 1. Check the lens again in the bin

The lens is sharp now, but for the distance in the room. When the camera is in its place in the bin, put an item where it will lie and check:

```bash
python3 smart_bin_program/test_parts.py focus
```

Open http://localhost:8765 and turn the lens slowly until the number is highest.

## 2. Test the servos

All three servos work since 2026-12-25. Left to do: measure the LM2596. It was at 5.9V, so turn it down to 5.0V if that is not done yet.

To test the servos again, one at a time, stop the web app first, then:

```bash
python3 smart_bin_program/test_parts.py servo1 servo2 servo3
```

Follow [wiring-guide-with-battery.html](wiring-guide-with-battery.html). **Set the LM2596 to 5.0V with a multimeter before the servos get power.** The two 18650 batteries give 7.4V, and a servo takes 6V at most.

Plug in USB first, then put the batteries in. Start the [web app](web_app/README.md) and press the buttons under "Move the parts", one at a time. **Stop movement** is always at the top.

Write down which side of the chute belongs to metal, paper and plastic, and which position opens the trapdoor. With that, the bin can sort by itself.

## 3. Test the model with real items

The bin sorts with the camera only. The metal detector is not used, because it reported metal all the time, also after the repairs ([findings.md](findings.md), section 5).

Put the camera in its place, with a light and a plain light background. Hold at least 10 items in front of it, one at a time: some metal, some paper, some plastic. Press **Take a photo and check it** in the [web app](web_app/README.md), then press what it really was.

If many answers are wrong, take about 100 photos of each kind this way. They can train the model for this camera.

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

## 6. Later: Wi-Fi

The web app works over USB for now. Only `web_app/chip.py` and the chip's program have to change for Wi-Fi. The app then also needs a password.

If a part stops answering, check its wires in [wiring-guide-with-battery.html](wiring-guide-with-battery.html). All measurements and sources are in [findings.md](findings.md).
