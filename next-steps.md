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

Plug in USB first, then put the batteries in. Start the [web app](web_app/README.md) and press the buttons under "Move the parts", one at a time. **Stop movement** is always at the top.

Write down which side of the chute belongs to metal, paper and plastic, and which position opens the trapdoor. With that, the bin can sort by itself.

## 3. Connect and test the metal detector

```bash
python3 smart_bin_program/test_parts.py metal
```

## 4. Connect and test the L298N and the yellow motor

```bash
python3 smart_bin_program/test_parts.py motor
```

## 5. Run everything together

```bash
python3 smart_bin_program/test_parts.py together
```

## 6. Connect the paper and plastic model

Put it in `web_app/model.py`. The photos are 320 x 240, so check which size the model expects.

## 7. Later: Wi-Fi

The web app works over USB for now. Only `web_app/chip.py` and the chip's program have to change for Wi-Fi. The app then also needs a password.

If a part stops answering, check its wires in [wiring-guide.html](wiring-guide.html). All measurements and sources are in [findings.md](findings.md).
