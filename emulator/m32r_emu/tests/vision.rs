use std::path::Path;

use m32r_emu::ipma::IpmaEmu;
use m32r_emu::vision::{init_vision_pipeline, run_vision_frame, SyntheticBayerFrame};

const EXE_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin");
const CAL_BIN_PATH: &str =
    concat!(env!("CARGO_MANIFEST_DIR"), "/../../firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin");

#[test]
fn test_m32r_vision_dark_vs_night_scene() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() {
        return;
    }

    // 1. Pure dark frame -> 0 peaks, 0 merged spots
    {
        let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
        assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
        let (r_row, r_col) = init_vision_pipeline(&mut emu, 320).unwrap();
        let dark = SyntheticBayerFrame::new_dark(320, 6, r_row, r_col);
        let vrep = run_vision_frame(&mut emu, &dark).unwrap();
        assert_eq!(vrep.raw_peak_count, 0, "dark frame should have 0 peaks");
        assert!(vrep.merged_spots.is_empty(), "dark frame should have 0 spots");
    }

    // 2. Night demo scene (2 white headlights + 2 red taillights + 2 overhead streetlights)
    {
        let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
        assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
        let (r_row, r_col) = init_vision_pipeline(&mut emu, 320).unwrap();
        let demo = SyntheticBayerFrame::night_demo_scene(r_row, r_col);
        let vrep = run_vision_frame(&mut emu, &demo).unwrap();

        assert!(
            vrep.merged_spots.len() >= 6,
            "expected all 6 synthetic light sources detected, got {:?}",
            vrep.merged_spots
        );

        // Verify red taillight spots near (420,196) and (448,196) have strictly higher R/G ratio than white headlights near (250,170)
        let headlight = vrep
            .merged_spots
            .iter()
            .find(|s| (s.x as i32 - 250).abs() <= 6 && (s.y as i32 - 170).abs() <= 6)
            .expect("oncoming headlight at (250,170) not detected");
        let taillight = vrep
            .merged_spots
            .iter()
            .find(|s| (s.x as i32 - 420).abs() <= 6 && (s.y as i32 - 196).abs() <= 6)
            .expect("preceding red taillight at (420,196) not detected");

        assert!(
            taillight.red_to_green() > headlight.red_to_green() * 1.8,
            "red taillight R/G ({:.2}, RGB={},{},{}) must far exceed white headlight ({:.2}, RGB={},{},{})",
            taillight.red_to_green(),
            taillight.r,
            taillight.g,
            taillight.b,
            headlight.red_to_green(),
            headlight.r,
            headlight.g,
            headlight.b
        );
        assert_eq!(taillight.class_hint(), "RED (taillight)");
        assert_eq!(headlight.class_hint(), "WHITE (headlight)");
    }
}

/// Proves the firmware's 256-byte Red/Green LUT (`0x81099C`, built by `0x7368C` with `*0x80BD1C = 0.30`):
/// Below `sat_thr` (100), a dim pure-red taillight (`R=78, G=10, B=10`) IS detected by `0x73828`
/// because `G_avg < LUT[R]`, whereas an equally bright white reflection (`R=78, G=78, B=78`) is REJECTED!
#[test]
fn test_m32r_vision_red_green_lut_separation() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() {
        return;
    }

    let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
    assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
    let (r_row, r_col) = init_vision_pipeline(&mut emu, 320).unwrap();

    let mut frame = SyntheticBayerFrame::new_dark(320, 6, r_row, r_col);
    // Dim red taillight below sat_thr=100 (R=78, G=10, B=10 -> total R~84 < 100, G~16 < LUT[84]=25)
    frame.add_light(360.0, 200.0, 2.0, 78.0, 10.0, 10.0);
    // Equally bright white reflection below sat_thr=100 (R=78, G=78, B=78 -> G~84 >= LUT[84]=25 -> rejected!)
    frame.add_light(520.0, 200.0, 2.0, 78.0, 78.0, 78.0);

    let vrep = run_vision_frame(&mut emu, &frame).unwrap();
    assert_eq!(
        vrep.merged_spots.len(),
        1,
        "only the dim red taillight should pass the Red/Green LUT filter below sat_thr=100, got {:?}",
        vrep.merged_spots
    );
    let sp = &vrep.merged_spots[0];
    assert!(
        (sp.x as i32 - 360).abs() <= 4 && (sp.y as i32 - 200).abs() <= 4,
        "detected spot should be at dim taillight (360,200), got ({},{})",
        sp.x,
        sp.y
    );
    assert!(
        sp.r > sp.g * 2,
        "dim taillight should be strongly red in 0x742D4 output: RGB=({},{},{})",
        sp.r,
        sp.g,
        sp.b
    );
}

/// Verify distance & ambient/urban thresholds unpacked by `0xAFEE0` + `0xAFD34`.
#[test]
fn test_ahb_distance_and_ambient_thresholds() {
    if !Path::new(EXE_PATH).exists() || !Path::new(CAL_BIN_PATH).exists() {
        return;
    }

    let mut emu = IpmaEmu::load(Path::new(EXE_PATH), Path::new(CAL_BIN_PATH)).unwrap();
    assert!(emu.run_cal_verify(&[0u8; 12]).unwrap().passed);
    let dump = emu.run_ahb_cal_load(0).unwrap();

    assert_eq!(dump.dist_thresholds_m, [600.0, 450.0, 150.0, 300.0]);
    assert_eq!(dump.ambient_dark_hyst, [6, 8, 8, 14]);
    assert_eq!(dump.urban_light_params, [150, 14, 8, 1, 13, 10, 6]);
}
