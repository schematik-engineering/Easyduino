# PCBWay quote package

This directory contains a fresh manufacturing export for the current
`Easyduino_ESP32.kicad_pcb` design.

## Files to upload

- `Easyduino_ESP32_PCBWay_Gerbers.zip`: PCB fabrication Gerbers and NC drill.
- `Easyduino_ESP32_PCBWay_BOM.csv`: grouped turnkey assembly BOM.
- `Easyduino_ESP32_PCBWay_CPL.csv`: top-side pick-and-place centroid in millimetres.
- `Easyduino_ESP32_PCBWay_Assembly_Drawing.svg`: top assembly reference.
- `Easyduino_ESP32_PCBWay_Order_Notes.txt`: fabrication and assembly requirements.
- `Easyduino_ESP32_PCBWay_Quote_Package.zip`: combined convenience archive.

The mechanical/reference footprint `U4` is intentionally absent from the BOM and
CPL. It is not a physical part.

## Validation status

- Schematic ERC: passed with no errors or warnings.
- Board export: Gerber, drill, assembly SVG and centroid exports completed with
  KiCad 10.0.4.
- Cross-file checks: 28 BOM designators match 28 centroid designators; all are
  top-side SMD placements.
- KiCad 10.0.4 command-line DRC is currently blocked by a KiCad crash
  (`SwiftNativeNSArray: Array index out of range`) on this board. Run the interactive
  PCB Editor DRC and review its results before releasing a paid production order.

The package is prepared for obtaining a quote. The final production release should
not be approved until the interactive DRC and PCBWay's controlled-impedance stackup
review are complete.
