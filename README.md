# Easyduino

Open-source KiCad PCB designs for common microcontroller devboards with USB-C, forked from [Hanqaqa/Easyduino](https://github.com/Hanqaqa/Easyduino) with [Schematik](https://www.schematik.io)'s ESP32 and ESP32-S3 edits, renders, and PCBWay quote packages.

## Boards

| Board | Directory |
|---|---|
| Arduino Uno (ATmega328P) | [`Atmega328p Arduino Uno`](Atmega328p%20Arduino%20Uno/) |
| Arduino Nano (ATmega328P) | [`Atmega328p Arduino Nano`](Atmega328p%20Arduino%20Nano/) |
| ESP32 | [`ESP32`](ESP32/) |
| ESP32-S3 | [`ESP32S3`](ESP32S3/) |
| Raspberry Pi Pico (RP2040) | [`Raspberry Pi Pico 2040`](Raspberry%20Pi%20Pico%202040/) |
| STM32F103 Bluepill | [`STM32F103 Bluepill`](STM32F103%20Bluepill/) |

Each board directory contains the KiCad project (`.kicad_pro`, `.kicad_sch`, `.kicad_pcb`), board-specific notes (`readme.md`), and a `ProductionFiles/` folder with Gerbers, BOM, CPL, PDFs, datasheets, and photos. `ESP32/` and `ESP32S3/` also include `ProductionFiles/PCBWay/` quotation packages.

## Usage

1. Install [KiCad](https://www.kicad.org/) 8 or later.
2. Clone this repository:

```bash
git clone https://github.com/schematik-engineering/Easyduino.git
```

3. Open any `.kicad_pro` file in KiCad to inspect or edit the schematic and PCB, or upload the files in `ProductionFiles/` directly to a PCB manufacturer. See [`Assets/JLCPCB Constraints`](Assets/JLCPCB%20Constraints/) for JLCPCB stackup and CPL notes.

## Links

- [Schematik](https://www.schematik.io)
- [YouTube (@schematik-workshop)](https://www.youtube.com/@schematik-workshop)
- Upstream: [Hanqaqa/Easyduino](https://github.com/Hanqaqa/Easyduino)
- License: [License.txt](License.txt)
