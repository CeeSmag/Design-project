# Next steps: find the power or ground fault

Written on 2026-12-24, after the second USB test. None of these checks has been done yet.

**Unplug USB and keep the batteries out before you touch any wire.** A swapped power wire can damage a part.

## What the test showed

| Part | Result |
|---|---|
| Resistors on D19 | Look connected |
| Camera | Gets 3.3V, but does not answer |
| Distance sensor | No echo |
| Servos | Not tested yet |
| Yellow motor, L298N, metal detector | Not connected yet |

The neighbouring ESP32 pins were tried too, for the sensor's trigger and the camera's clock. Nothing answered there. That points to a power or ground wire, but it is **not confirmed**.

## Check these five places

Hold the ESP32 with the USB port at the bottom.

### 1. ESP32, side with VIN

- [ ] **VIN** (the last pin) goes to the **left + lane**
- [ ] **GND** (next to VIN) goes to the **right − lane**

These two are easy to swap, so start here.

### 2. ESP32, other side

- [ ] **3V3** (the last pin) goes to the **right + lane**
- [ ] **GND** (next to 3V3) goes to the **left − lane**

### 3. Distance sensor

- [ ] **Red** (Vcc) goes to the **left + lane**
- [ ] **White** (Gnd) goes to the **left − lane**
- [ ] **Orange** (Trig) goes to the row under **55**
- [ ] **Black** (Echo) goes to the row under **50**. It is not ground here

### 4. Camera

- [ ] **3.3V** and **RET** go to the **right + lane**
- [ ] **DGND** and **PWDN** go to the **right − lane**
- [ ] **XLK** goes to **D4 on the ESP32**. The camera has its own D4, which is a different pin

### 5. Lanes

- [ ] Every wire in a + or − lane is in the **upper half** of the board, above the gap in the printed lines
- [ ] Every plug is pushed in fully

To see only these wires, open [wiring-guide.html](wiring-guide.html) and press **ESP32**, **Distance sensor** or **Camera**.

## Then test again

1. Put a book about 20 cm in front of the distance sensor.
2. Plug in **USB only**. If anything gets hot or smells, unplug it straight away.
3. Run this in the project folder:

   ```bash
   python3 all_parts/test_all.py distance camera bars photo
   ```

4. If both parts answer, put the batteries in and test the servos:

   ```bash
   python3 all_parts/test_all.py servos
   ```

If they still do not answer, take a photo from straight above. It should show the whole breadboard and both sides of the ESP32.

## After that

1. Connect and test the metal detector.
2. Connect and test the L298N and the yellow motor.
3. Run everything together: `python3 all_parts/test_all.py together`

All measurements and sources are in [findings.md](findings.md).
