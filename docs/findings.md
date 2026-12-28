# Smart bin: findings

Last updated: 2026-12-26

How to read this file:

- **Documented**: read in a datasheet or on a manufacturer or seller page. The source is linked.
- **Measured**: seen on your own ESP32.
- **Calculated**: worked out from documented numbers.
- **Unconfirmed**: no document found for your exact part. Do not rely on it until we test it.

## Where the project stands

| Stage | State |
|---|---|
| 1. Distance sensor | **Working** since 2026-12-23. Details in section 2 |
| 2. Camera | **Working** since 2026-12-24 with `smart_bin_program`. Photos are 320 x 240. Details in section 6 |
| Metal detector | Removed from the project by you on 2026-12-26. The camera and the model do its job |
| Model for metal, paper and plastic | Since 2026-12-26 it is CLIP with a small part that we trained. Measured on 300 real waste photos from the internet: 86% right. About 50 ms per photo. Only 4 items tried with this camera so far. Section 10 |
| Yellow motor | **Working** since 2026-12-25, both ways, from the batteries through the L298N. Section 8 |
| Servos | All three **working** since 2026-12-25. You set the LM2596 to 5.0V on 2026-12-26, before that it was at 5.9V. New batteries since 2026-12-25: **two 18650 cells, 7.4V**. Sections 4 and 8, and `wiring-guide.html` |
| Screen | Removed from the project by you |
| Web app | **Working** over USB since 2026-12-24, in `web_app`. Live view 2.5 photos a second, a photo without compression takes about 2.5 seconds |
| Wi-Fi | **Working** since 2026-12-26 through the hotspot of your phone, with USB as the power. Live view 2.5 photos a second, a photo takes 1.3 seconds. **Works on batteries only** since 2026-12-28, with nothing moving yet |
| Operation station | Built on 2026-12-26, and changed to your real bin on 2026-12-28: metal falls through a door (servo 2 drops it, servo 3 locks it), and the motor turns the disc 95° right to paper and 90° left to plastic. Tested with a pretend chip only. **Not tested with the real parts yet**. **Unconfirmed:** that forward turns the disc to the right |
| Motor limit | 20 seconds since 2026-12-26, because you asked for it. Before that 3 seconds, measured on the empty pin D12. Measured on the chip without batteries: the signal went off after 20.03 seconds. The chip also stops the motor when it hears nothing from the laptop for 2 seconds. Measured over Wi-Fi without batteries: the signal was still on after 1.5 seconds of silence, and off after 2.4. **The motor itself has not run for 20 seconds yet** |

**Your resistors are one 470Ω, one 1kΩ and one 10kΩ.** All three are used by the distance sensor, so later stages cannot count on a spare one.

**Lessons so far**

- Read a resistor's colour bands before using it. Two wrong values cost us most of stage 1.
- D19 and D21 sit side by side and are easy to mix up. Read the printed name each time.
- Change one thing, then test it.

## Everything together (2026-12-23)

Every part is connected at once and tested with one program, `all_parts`. On the laptop, `test_all.py` runs the tests and prints a report. `wiring-guide.html` is now one interactive drawing with all 56 connections.

`all_parts` and the earlier stage programs were removed on 2026-12-26, because `smart_bin_program` does everything they did. They are still in the git history, last in commit `f320a0c`.

**Decisions**

- The screen is out. That freed D23, D18 and D2, so the third servo (D18) and the motor board (IN1 on D23, IN2 on D2) now fit. D12, EN, TX0 and RX0 stay empty.
- The four capacitors stay out. Guides suggest 470µF or more across servo power [11] [25], and yours are smaller. Their voltage ratings are also unknown.
- The batteries are now two EFCELL 18650 lithium cells of 2000 mAh in a holder that joins them one after the other: 7.4V, and 8.4V when full. They replace the four 1.5V cells (6V). `wiring-guide.html` is for the new ones. The guide for the old ones was removed on 2026-12-26.
- The battery wires go straight to IN+ and IN- on the LM2596 (your change), not through the breadboard. A second wire on each of those pins feeds the motor board through the rows under 15 and under 10. The servos do not need those two wires.

**Seen in the photos** (in `docs/images`)

- The LM2596 already has pins soldered to IN+, IN-, OUT+ and OUT-, and the battery holder has a red and a black wire. The servo power needs no soldering.
- The motor already has a red and a white wire. The L298N board is marked ZX-040.

**The drawing** follows your photos. Two things in it are not clear in the photos: the order of the L298N input pins (go by the printed names), and which way round the LM2596 lies on your table.

**Power groups, never joined:** USB 5V (distance sensor and motor board logic), 3.3V (camera), 7.4V from the batteries (motor board and LM2596 input), and the LM2596 output (servos). All grounds are joined.

**Load on USB (calculated, everything at its highest):** ESP32 with Wi-Fi 240 mA, sensor 20, camera about 20, motor board logic 36. That is about 320 mA.

**First run: no part was detected**

| Test | Result |
|---|---|
| Program | Loads and runs. All tests finish |
| Distance sensor | No echo, also with the old program that worked before |
| Camera | No answer, and SDA and SCL no longer have their pull-ups, also with the old program |
| Wire check on 11 pins | Nothing holds any of them. D19 should be held LOW by its resistors even without power |
| Servos, motor | The program sends the signals. Nothing was connected |

So the cause is the wiring, not the new program: the wires are off the ESP32, or its ground wires are. Which one is not known yet.

**Second run, 2026-12-24, USB only.** Not connected yet: motor, L298N.

| Test | Result |
|---|---|
| D19 | Held LOW, as it should be with its resistors to ground |
| Camera SDA and SCL | Held HIGH by the camera module, so 3.3V reaches it |
| Camera ID | No answer, with SDA and SCL normal or swapped, and with the clock on D4 or on 12 other pins |
| Distance sensor | No echo, with the trigger on D5 or on 6 other pins |

So the ESP32 ends of those signal wires are probably not just one pin off. Left to check: VIN and the GND beside it, the power wires of the sensor and camera, RET, PWDN and XLK. The cause is **not confirmed**.

**Third run, 2026-12-24: distance sensor and camera both work.** The sensor answered after its wires were checked and USB was plugged in again. Which wire it was is not known. From now on the program is `smart_bin_program`, which replaces `all_parts` and the stage programs.

**Without USB (built on 2026-12-28, see the tests below):** `wiring-guide-without-usb.html` adds one wire, from the LM2596 output (the row under 25) to the left + lane. Then the batteries power everything.

- **Documented:** Espressif's similar board may get power from USB or from its 5V pin, but only one at a time. Otherwise the board or the supply can be damaged [31]. So before USB goes in, the batteries come out and the new wire is pulled out.
- **Calculated:** three stuck servos (1.08 A) and the 320 mA above make 1.4 A at the very most. The LM2596 board can give 1.5 A for long use [23].
- **Calculated:** full batteries last about 6 hours at 320 mA, if the LM2596 passes on 80% of the energy and 80% of the batteries is used. Less when the motor and servos move a lot.
- **Documented:** the ESP32 uses 2.4 GHz Wi-Fi only [1]. An iPhone hotspot needs "Maximize Compatibility" for that [33], and its name is the name of the iPhone [32]. Yours is called Haider.
- **Unconfirmed:** whether the chip keeps running while a servo starts, and whether the motor turns for a moment when the batteries go in.

**Wi-Fi (built and tested on 2026-12-26):** the chip joins the hotspot, and the web app finds it there. USB still works.

All of this was measured with the real chip, USB as the power and the batteries out:

- The phone lets the laptop and the chip talk with each other. The web app finds the chip in less than a second, and an answer usually takes about 25 thousandths of a second.
- All photos arrive complete. The live view gives 2.5 photos a second, as over USB.
- After **Stop movement**, the chip switches the motor signal off after about 6 thousandths of a second. While the live view runs it takes about 85, and 285 at most. The page knows it after 0.6 to 1 second.
- A laptop with a wrong key is refused, and the right laptop keeps working.
- Free memory: 51 KB. After many connections it stays at 47 KB, and it comes back after a rest. While the live view and Wi-Fi are both busy, it went down to 10 KB for a moment.
- The program takes 60% of the chip's space (25% without Wi-Fi).

**First try on batteries only, 2026-12-28:** the LM2596 gave about 4.8V (your reading), and you saw the red light of the chip on. Measured: the chip did not join the hotspot. Back on USB, with the same program and hotspot, it was on the hotspot at the first check, and the camera and the distance sensor worked. **Unconfirmed:** the cause. The voltage at VIN may drop too low when Wi-Fi starts.

**Second try on batteries only, 2026-12-28: it works.** Measured, with USB out: connected over Wi-Fi, 20 of 20 pings answered, the distance sensor gave 190 cm, and the live view gave 50 photos in 30 seconds without losing the connection. That is 1.6 photos a second. **Not tested:** the servos and the motor on batteries only.

Tested with a pretend chip only: a hotspot that disappears or is slow. **Unconfirmed:** whether the real chip comes back by itself after the hotspot was off. The servos and the motor moved on batteries only on 2026-12-28, one at a time.

Two things had to change for Wi-Fi:

- **Memory.** A photo needs 150 KB, and with Wi-Fi the rest was too small for the live view. Now a quarter of the photo is in memory that can only be used 4 bytes at a time. Nothing else used that memory.
- **Missing bytes.** While the chip is on Wi-Fi, one line missed a byte in about every second picture. Now the chip keeps the good lines and takes the others from the next picture. In the live view, up to 24 of the 240 lines may still show the photo before.

## 1. Power summary

| Part | Voltage it needs | Current | Power it from |
|---|---|---|---|
| ESP32 board | 5V by USB | Supply should deliver at least 500 mA [1] | USB |
| HC-SR04 sensor | 4.5 to 5.5V, 5V typical [4] | 15 mA typical, 20 mA max [4] | VIN (works, see section 2) |
| OV7670 camera module | 3.3V [6] | Sensor: 60 mW typical [7] | 3V3 |
| SG90 servo (each) | 4.8 to 6V [11] | 10 mA idle, 100 to 250 mA moving, 360 mA stalled [11] | Batteries through the LM2596, not the ESP32 |
| Yellow motor | 3 to 6V [12] | 150 mA with no load [12] | Batteries, through the L298N |
| L298N | Motor side at least 4.8V, logic 4.5 to 7V [13] | Up to 36 mA for its own logic [13] | Motor side: batteries. Logic: VIN |

All grounds must be joined: ESP32, sensor, camera, motor board, LM2596 and batteries.

## 2. HC-SR04 distance sensor: working

**Documented**

- Supply: 4.5V minimum, 5.0V typical, 5.5V maximum [4]. Another manual says only "+5V" [3]. A third says the first version works only from 4.8 to 5V, and a newer version from 3.3 to 5V [5].
- Trig must be above 2.4V for high and below 0.8V for low, for **more than** 10 µs [3]. The ESP32 gives at least 2.64V for high [1], so it fits.
- Leave at least 60 ms between measurements [3].
- Range 2 to 400 cm [4]. One manual claims ±3 mm [5].
- Connect Gnd before Vcc [4].

**The Echo resistors (calculated)**

Echo is about 5V, and D19 must get 2.48 to 3.6V [1]. All 18 layouts of your three resistors were calculated for a 4.5 to 5.25V supply and resistors up to 5% off. Only one passes:

| Echo to D19 | D19 to ground | D19 at 4.5 / 5.0 / 5.5V | Worst case, 4.5 to 5.25V supply |
|---|---|---|---|
| **470Ω** | **1kΩ and 10kΩ side by side** | **2.97 / 3.30 / 3.63V** | **2.86 to 3.58V** |

A supply above 5.25V is not covered, so this sensor stays on USB power through VIN.

**Working wiring**

| From | To |
|---|---|
| ESP32 GND | Left − lane |
| ESP32 VIN | Left + lane |
| ESP32 D5 | Row under 55 |
| ESP32 D19 | Row under 45 |
| Sensor Vcc (red) | Left + lane |
| Sensor Trig (orange) | Row under 55 |
| Sensor Echo (black) | Row under 50 |
| Sensor Gnd (white) | Left − lane |
| 470Ω | Row under 50 to row under 45 |
| 1kΩ and 10kΩ | Both from row under 45 to row under 40 |
| Short wire | Row under 40 to left − lane |

**Measured on 2026-12-23**

| Test | Result |
|---|---|
| Book at about 20 cm, run 1 | 25 of 25 readings found it: 24 at 18.7 cm, one at 19.7 cm |
| Same, run 2 | 25 of 25 at 18.7 cm |
| Same, run 3 | 25 of 25: 19 at 19.4 cm, 6 at 20.3 to 20.4 cm |
| Your ruler | 18 cm from the board, about 20 cm from the round eyes. The eyes stick out, so these two may be swapped (**unconfirmed**) |
| Book at 20 cm, 2026-12-24, with `smart_bin_program` | 19.7 cm in 5 of 5 tests, each the middle of 9 measurements |
| Nothing placed in front on purpose | Some distances, and many Echo pulses of 47.4 ms (813 cm). One manual gives about 38 ms when no object is found [5]. The program shows "nothing in range" above 400 cm |

So it always finds a book at 20 cm, to within about 2 cm. That is enough to notice an item.

**What went wrong on the way**

| Problem | How it was found |
|---|---|
| Trig and Echo wires swapped at first | You noticed it |
| The resistor listed as 4.7kΩ was 470Ω, so Echo reached D19 too weak | You noticed it |
| The blue wire was on D21 instead of D19 | D19 was connected to nothing, and D21 had a path to ground |
| One "1kΩ" resistor was 10kΩ, which hid Echo again | VIN read as if through 9.2 to 10.4kΩ, and you confirmed the resistor |

The sensor and VIN were never faulty. An earlier note of "about 1V on VIN" was wrong, because it assumed 1kΩ. With 10kΩ the same reading works out to about 5V.

**Still to try:** a bottle, a can and paper. One manual says soft materials like cloth are harder to detect [4].

**Unconfirmed**

- The exact VIN voltage. On Espressif's similar board a diode takes 0.25 to 0.5V off the USB voltage [2] [14].
- Which version of the HC-SR04 you have.
- Whether Echo holds its voltage while feeding about 3.6 mA into the resistors. The manuals give no figure, but it works.

**Batteries for this sensor?** Not needed. Four 1.5V cells give about 6V, above its 5.5V maximum. They would need the LM2596 set to 5V first.

## 3. ESP32

**Documented**

- Input pins: high is 0.75 × VDD to VDD + 0.3V, so 2.48 to 3.6V. Low is at most 0.25 × VDD, so 0.83V [1].
- **Never put 5V straight on a pin.** The limit is 3.6V [1].
- Wi-Fi sending draws up to 240 mA, and receiving 95 to 100 mA [1].
- D2, D5, D12 and D15 are read at start-up. D12 must not be pulled high then [15].
- Analog inputs: 0.15 to 2.45V at the widest setting [1].

**The 3V3 pin**

- An AMS1117-3.3 regulator can give up to 1 A and needs up to 1.3V of headroom at 0.8 A, so about 4.6V in [16].
- **Unconfirmed:** the exact regulator on your board, and how much spare current it has when hot.

**Problem found in my own tests:** D5 is pulled up by the sensor. If that pull-up goes to the sensor's 5V supply, D5 sees more than 3.6V whenever the ESP32 is not driving it. Some of my tests released D5 for short moments. D5 still worked in the last test. From now on our programs keep D5 as an output the whole time.

## 4. Servos and batteries

**Documented**

- SG90: 4.8 to 6V [11]. Red is power, brown is ground, orange is signal [11].
- LM2596: input 4.5 to 40V, output adjustable from 1.2V [17].
- LM2596 needs about 0.95V more at its input than its output at 1 A and room temperature (Figure 7-6) [17].

**Calculated**

- Three servos stalled together draw about 1.1 A. That is too much for the ESP32's USB supply, but below the 1.5 A that one seller recommends for the LM2596 board [23].
- For 5.0V out at 1 A, the LM2596 needs about 5.95V in. The two 18650 cells give 7.4V, and still about 6.4V when it is time to recharge them, so the output stays at 5V.

**Unconfirmed**

- The limits of your EFCELL cells. No data sheet was found. Two similar 2000 mAh cells: 3.7V, empty at 2.75V, 6 A at most [28] [29]. One is charged to 4.2V [28], the other has no short circuit protection [29].

**Set the LM2596 to 5.0V with a multimeter before the servos are connected.** Turning the screw clockwise raises the output [23]. With the old 6V batteries it could not go above the servo limit of 6V, so no meter was needed. **With 7.4V that is no longer true:** it can give more than 6V. For the same reason the servos must never be connected straight to these batteries.

**Tested on 2026-12-25: servo 1 moves** (seen by you) to the middle, left and right, with its signal on TX2 and its power from the LM2596. The ESP32 stayed connected.

- The 3.3V signal is enough for your servos. No datasheet was found that says so, but all three move with it.
- You measured the LM2596 output: first 6.2V, then set to 5.9V. That is just under the servo limit of 6V [11], so **turn it down to 5.0V**. It is not known whether that was done before servos 2 and 3 were connected. On 2026-12-26 you set it to 5.0V.

**All three servos connected, 2026-12-25 at 16:38.** Each one got left, right and middle, one servo at a time:

| Servo | Signal pin | Chip | Seen moving |
|---|---|---|---|
| 1 | TX2 | All moves accepted | Yes |
| 2 | D15 | All moves accepted | Yes |
| 3 | D18 | All moves accepted | Yes |

The ESP32 did not restart. The chip cannot feel whether a servo moves, so you watched them. To repeat this test: `test_parts.py servo1 servo2 servo3`.

**Any angle, since 2026-12-26:** the web app turns each servo to any angle. The pulses stay from 1 to 2 ms, because further out a servo can hit its end, draw a lot of current and strip its gears [11]. Tested the same day at 30° left, 30° right and the middle: all three servos moved (seen by you).

- **From 0° to 90°, since 2026-12-28:** the web app now shows 0° as closed and 90° as open for all servos. The chip still counts from the middle: for servo 1 these are 45° left and 45° right there, all that it allows. You put in another servo 1 that day, because the gears of the first one sounded stuck. The chip accepted the whole turn over Wi-Fi, on batteries. **You saw that a turn of 60° on that scale is not 60° in reality.** How far it really turns is not measured yet.
- **Servos 2 and 3 open to the left, since 2026-12-28:** you saw that they went to the right from 0° to 90°, and wanted the left. The web app now turns them around: 0° is 45° right for the chip, and 90° is 45° left. Servo 1 still opens to the right. Tested with a pretend chip only, not on the real servos yet.
- **Unconfirmed:** the degrees on the page. They count 1 to 2 ms as 90° in total, 45° to each side. One seller says the same pulses give 180° [11], so your servos may turn up to twice as far as the page says. Measure it once with a protractor.

**Servos that disturb each other, 2026-12-26.** You saw that a command for one servo also moved another one, that some servos kept moving at 5° right, and that the speed was not right.

- **Documented:** setting up a timer of the ESP32 restarts it [34]. Servo 1 and 2 share a timer, and the program set it up again each time that a servo was switched on.
- **Measured on the pins, without batteries:** servo 1 was switched on 365 times in 12 seconds while servo 2 and 3 had to hold still. Servo 2 got 739 pulses instead of 599. 13 of them had a wrong length, up to 2.46 ms instead of 1.5 ms. Servo 3 has its own timer and got only good pulses.
- **Fixed:** the timers are now set up once, at the start. The same measurement then gave no wrong pulse at all.
- **Documented:** the SG90 is sold in two types that look the same: 180° and 360° [35]. With the 360° type, the signal sets the speed and not the angle, and only a signal near 1.5 ms stops it [36].
- **Unconfirmed:** whether some of your servos are the 360° type. That would explain why they keep moving. The label does not say it.

## 5. Metal detector

Removed from the project on 2026-12-26. The camera and the model tell metal, paper and plastic apart. RX2 is free now.

The tests and repairs of the detector are in the older versions of this file, last in commit `b45de9d`.

## 6. Camera (OV7670)

**Documented**

- Module: single 3.3V supply, with a regulator on board [6].
- Sensor chip: I/O supply 1.7 to 3.0V recommended, 4.5V absolute maximum [7].
- It needs a clock (XCLK) of 10 to 48 MHz [7]. The ESP32 must supply it.
- RESET must be high for normal use. PWDN must be low, and the chip has its own pull-down on it [7].
- It answers at address 0x42 (0x21 in Arduino code), and its ID registers read 76 and 73 [7]. That makes a safe first test with few wires.
- Espressif's camera library lists the OV7670 [18]. The ESP32 software installed on your laptop has it switched on (checked in its settings file).
- The library says it needs extra memory (PSRAM), except for small JPEG pictures [18]. The OV7670 datasheet lists no JPEG output [7]. But the library's own code can also store a picture in the ESP32's normal memory [19].

**Measured on 2026-12-23**

- Your chip is an ESP32-D0WD-V3 with 4 MB flash. No PSRAM was detected.
- Largest free piece of memory: 110,580 bytes, with Wi-Fi off.

**Calculated: which picture fits?** Colour pictures take 2 bytes per dot.

| Picture | Bytes | Fits? |
|---|---|---|
| 160 × 120 | 38,400 | **Yes** |
| 320 × 240 | 153,600 | No |
| 640 × 480 | 614,400 | No |

So plan for **160 × 120** pictures. Whether that is sharp enough to tell paper from plastic is **unconfirmed** and needs testing with real photos.

**Read from your photo**, lens facing you and pins at the top:

| Row | Left to right |
|---|---|
| Top | RET, D1, D3, D5, D7, PLK, VS, SCL, 3.3V |
| Bottom | PWDN, D0, D2, D4, D6, XLK, HS, SDA, DGND |

The lens partly covers "D4" and "D6", so those two come from the order of the others.

**Unconfirmed**

- Whether your module feeds the chip's I/O with 3.3V, which would be above the recommended 3.0V but below the absolute maximum.
- Whether pictures arrive complete over loose jumper wires.

**Part 1, measured on 2026-12-23: the camera answers**

| Test | Result |
|---|---|
| Camera ID | 76 73 every time, which is an OV7670 |
| Pull-ups on SDA and SCL | The module has its own |
| 800 ID reads at control speeds of 20 to 200 kHz, camera clock 10 and 20 MHz | 799 good, one failed (at the slowest speed) |

**A problem in the camera library, found and worked around**

- Espressif's library said "camera not supported", although the camera answers.
- The library reads the camera with a "repeated start" (no stop between the two halves). Its own source notes that some devices reject this [20].
- Measured on your camera: 0 of 90 reads worked that way, and 90 of 90 worked with a stop in between.
- The file `camera_control_fix.cpp` replaced those functions. With it, the library started the camera. It is not needed any more, because `smart_bin_program` does not use the library.

**Solved on 2026-12-24: complete, clean photos**

`smart_bin_program` reads the camera without the camera library. Measured: 80 of 80 photos of 320 x 240 complete over five restarts (before that 120 of 120 at 160 x 120), colour bars in the right order.

| Problem | Cause | Now |
|---|---|---|
| Every picture was thrown away | The library asks for 478 rows, which gives 119 lines instead of 120 | 480 rows |
| Slanted, speckled pictures | False ticks on PLK. Better after the camera wires were pushed in again, but the library's fast receiver still lost bytes | The ESP32 reads each byte slowly, in the middle of the clock tick, and checks that every line is complete |
| Thin coloured outlines | The library clears bits 7 and 6 of register 32 | Kept at the factory value |
| Dark | The library leaves the gamma curve off | On |
| Grainy | At most 40 ms of light, with gain up to 128 times. OmniVision advises long exposure and low gain [26] | Up to 160 ms, gain at most 16 times. In the room: 127 ms and gain 1 |
| Blurry | The lens was out of focus: small lights showed as large round discs | Turned by hand, with `test_parts.py focus` |
| Jagged edges (aliasing) | Only 160 x 120 dots, the camera skipped dots while shrinking (register 72, bits 6 and 2), automatic sharpening, and a viewer that drew hard squares | 320 x 240, dots are averaged (72 = 99), no sharpening, smooth viewer |
| Almost black at the slower clock | The camera chose the 60 Hz lamp filter itself. Its step is 13 rows at this clock, and the exposure does not climb from so small a step | Fixed 50 Hz filter, 16 rows. Recovers from the dark in about 4 seconds |

## 7. Screen

Removed from the project on 2026-12-23.

## 8. Yellow motor and L298N

- Motor: 3 to 6V, 150 mA with no load [12].
- The L298 loses 1.8 to 3.2V at 1 A [13]. From 7.4 to 8.4V of batteries the motor would get about 4.2 to 6.6V, so with full batteries it can be a little above its 6V. The program runs it for 20 seconds at most. **Unconfirmed:** how warm the motor gets in 20 seconds with full batteries. Feel it after the first long run.
- Motor supply must be at least 4.8V, logic 4.5 to 7V. A signal of 2.3V or more is HIGH, so the ESP32's 3.3V works [13].
- **Remove the 5V enable jumper.** The board's manual feeds 5V from outside with that jumper off [22]. Its regulator sits between the motor supply and the 5V terminal.
- Leave the ENA jumper on, so the motor channel is enabled.
- IN2 is on D2, which must not be HIGH while a program is being loaded. The L298 pushes at most 10 µA out of a LOW input [13], which the ESP32's own pull-down should hold near 0.45V (calculated).
- **Unconfirmed:** VIN may be close to the 4.5V minimum of the logic side, but the board works on it. The motor may also turn briefly while the ESP32 starts.

**Tested on 2026-12-25: the motor turns both ways** (seen by you), 3 seconds each way, with the two 18650 batteries. The ESP32 did not restart.

- In the tests before that, the chip sent the signals, but a jumper was missing on the motor board. The motor was seen turning after you put it on. Most likely it was the ENA jumper.
- **Unconfirmed:** that the 5V enable jumper is off. Look at the board before the next use.

**Time and speed, since 2026-12-26:** the web app sets how long the motor runs (0.1 to 3.0 seconds then, 20.0 since later that day) and how fast (30 to 100%). The chip switches the signal on and off 1000 times a second, and the speed says for how much of that time it is on. The motor has no sensor that counts its turns, so the same time and speed give about the same distance, not exactly.

**In degrees, since 2026-12-28:** the web app works out the time for a turn from one measurement: how many turns the motor makes in 3 seconds, at one speed. The chip still gets only a time. Measured the same day, on batteries and over Wi-Fi: 3 turns forward in 3 seconds at 100% speed (counted by you), so 90° takes 0.25 seconds (calculated). The connection stayed. The chip ends a run within 0.03 seconds of the time, which is about 11° at this speed (calculated). **Unconfirmed:** how exact a turn of 90° really is, and whether backward is as fast as forward.

Measured on the chip: set to 0.3, 1.0 and 2.5 seconds, it switched the motor off within 0.03 seconds of that time. The motor turned both ways, at speeds from 40 to 100% (seen by you).

Measured again with the program that allows 20 seconds, without batteries, so only the chip's signal: 0.5 seconds gave 0.51, 5 seconds gave 5.01, no time given gave 3.03, and 20 seconds gave 20.03.

## 9. Your breadboard

Measured from your photo: MB-102, 63 rows, 830 holes. The printed numbers sit between holes. The lane lines stop halfway, level with the printed 30. Whether the lanes are really cut there is **unconfirmed**, so the guide stays in the upper half.

## 10. The model for metal, paper and plastic

You chose CLIP with our own trained part on 2026-12-26, after this comparison. Every model got the same 300 real waste photos, 100 of each kind, that it had not learned from.

| Model | Right (measured) | Right when made blurry and grainy (measured) |
|---|---|---|
| **CLIP with our own trained part, now in the web app** | **86%** | **84%** |
| MobileNetV2 of the co-worker | 74% | 63% |
| MobileNetV2 from Hugging Face, used until 2026-12-26 | 70% | 60% |
| WasteWise, YOLOv8n | 63% | 48% |
| CLIP with words only | 63% | 60% |

- With 300 photos, a score can be off by about 5 points.
- The old model called 33 of the 100 plastic items paper.
- Pictures without an item (plain white, plain grey, the white door, the room) got less than 60% on 2026-12-26, so the answer was "Not sure". For plain white it was 59%, so do not rely on it.
- **First photos with this bin's camera** (measured on 2026-12-26, 7 photos of 4 items on white paper, saved as items 4 to 10):

| Item | Old model | New model |
|---|---|---|
| Spray can, named metal by you | Not sure (paper 34%) | Metal 89% |
| Clear container, named plastic by you | Plastic 65% | Plastic 95% |
| Clear ruler, not named | Paper 93% | Not sure (plastic 59%) |
| Clear bottle with a label, not named, 4 photos | Paper, 83% to 96% | Plastic in 3 photos, 74% to 91%. Not sure in 1 |

- 4 items are too few for a score. No paper item was tried yet, so how well it knows paper with this camera is **unconfirmed**.
- Sources and licences are in `web_app/waste_model/SOURCE.md`.

## Sources

1. [Espressif ESP32 datasheet v5.3](https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf), sections 4 and 5
2. [Espressif ESP32-DevKitC V4 schematic](https://dl.espressif.com/dl/schematics/esp32_devkitc_v4_sch.pdf) (a similar board, not yours)
3. [HC-SR04 manual, AccuDIY](https://www-users.cs.york.ac.uk/~mjf/roach/Datasheets/HCSR04_Manual.pdf)
4. [HC-SR04 user's manual, Cytron](https://embedded.fel.cvut.cz/sites/default/files/kurzy/lpe/ultrasonic_hc-sr04/HCSR04_DS_Cytron.pdf), and the [same manual at the University of Maine](https://web.eece.maine.edu/%7Ezhu/book/lab/HC-SR04%20User%20Manual.pdf)
5. [HC-SR04 user guide, second version](https://digsys.upc.edu/csd/units/TIMER/HC_SR04_Ultrasonic.pdf)
6. [OV7670 camera module datasheet](https://components101.com/sites/default/files/component_datasheet/CMOS-OV7670-Camera-Module-Datasheet.pdf)
7. [OmniVision OV7670 datasheet, 2006](https://people.ece.cornell.edu/land/courses/ece4760/FinalProjects/f2021/jfw225_aei23_dsb298/jfw225_aei23_dsb298/OV7670_2006.pdf)
8. Not used any more (metal detector)
9. Not used any more (screen)
10. Not used any more (screen)
11. [ProtoSupplies SG90 servo](https://protosupplies.com/product/servo-motor-micro-sg90/) (stall current is their own measurement)
12. [Adafruit TT motor 3777](https://www.adafruit.com/product/3777)
13. [ST L298 datasheet](https://www.ece.nus.edu.sg/ee3032/html/Common/L298datasheet.pdf)
14. [Diodes Inc. BAT760 datasheet](https://www.diodes.com/assets/Datasheets/ds30498.pdf)
15. [Espressif ESP32-WROOM-32 datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32_datasheet_en.pdf), strapping pins
16. [AMS1117 datasheet](http://www.advanced-monolithic.com/pdf/ds1117.pdf)
17. [TI LM2596 datasheet](https://www.ti.com/lit/gpn/lm2596)
18. [Espressif esp32-camera README](https://github.com/espressif/esp32-camera/blob/master/README.md)
19. [Espressif esp32-camera, cam_hal.c](https://github.com/espressif/esp32-camera/blob/master/driver/cam_hal.c)
20. [Espressif esp32-camera, sccb-ng.c](https://github.com/espressif/esp32-camera/blob/master/driver/sccb-ng.c)
21. Not used any more (metal detector)
22. [Handson L298N board manual](https://www.handsontec.com/dataspecs/L298N%20Motor%20Driver.pdf)
23. [ProtoSupplies LM2596S board](https://protosupplies.com/product/lm2596s-adjustable-dc-dc-step-down-module/)
24. [Varta AA data sheet, 2009](https://asset.conrad.com/media10/add/160267/c1/-/ml/000650908DS01/000650908DS01-ml.pdf)
25. [Adafruit, if the servo misbehaves](https://learn.adafruit.com/adafruit-arduino-lesson-14-servo-motors/if-the-servo-misbehaves)
26. [OmniVision OV7670 implementation guide 1.0](https://www.fdi.ucm.es/profesor/mendias/das/docs/OV7670app.pdf)
27. [Linux ov7670 driver](https://github.com/torvalds/linux/blob/master/drivers/media/i2c/ov7670.c), for the reserved camera registers
28. [18650 cell, 2000 mAh, hwkitchen](https://hwkitchen.cz/user/related_files/akumulator-18650-li-ion-3-7v-2000mah-datasheet-pdf.pdf), a similar cell
29. [Ufine 18650 cell, 2000 mAh](https://www.ufinebattery.com/images/upload/ufx0709-14-3-7v-2000mah-18650-battery-product-datasheet.pdf), a similar cell
30. Not used any more (metal detector)
31. [Espressif ESP32-DevKitC guide, power supply options](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html) (a similar board, not yours)
32. [Apple, connect to a Personal Hotspot](https://support.apple.com/en-us/111785)
33. [Apple, Wi-Fi of a Personal Hotspot](https://support.apple.com/guide/platform-support/sup025284ac0)
34. [Espressif, ledc.c in ESP-IDF 4.4.7](https://github.com/espressif/esp-idf/blob/v4.4.7/components/driver/ledc.c), the function `ledc_timer_config`
35. [Makerguides, positional and continuous SG90 servos](https://www.makerguides.com/positional-vs-continuous-sg90-servos/)
36. [ProtoSupplies SG90, 360 degree type](https://protosupplies.com/product/servo-motor-micro-sg90-360-degree-continuous-rotation/)
