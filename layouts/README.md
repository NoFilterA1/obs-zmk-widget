# Geometries

`zmk.json` holds the physical layouts from [ZMK](https://github.com/zmkfirmware/zmk) (MIT, Copyright (c) 2020 The ZMK Contributors). A geometry is chosen automatically if the keymap has the name of one of its boards and the number of keys fits. Otherwise set its name in `config.toml`:

```toml
geometry = "foostan/corne/6column"
```

`corne.keymap` and `corne-6col.dtsi` are samples, also from ZMK.

## Your own geometry

Set `geometry` to a file with a `zmk,physical-layout` node. Boards that support ZMK Studio have one, usually in `boards/shields/<name>/<name>-layouts.dtsi`. Otherwise write it by hand, in the order of the keys in the keymap:

```dts
/ {
    my_layout {
        compatible = "zmk,physical-layout";
        display-name = "My board";
        keys  //                     w   h    x    y     rot    rx    ry
            = <&key_physical_attrs 100 100    0    0       0     0     0>
            , <&key_physical_attrs 100 100  100    0       0     0     0>
            , <&key_physical_attrs 150 100  200    0    1500   200   100>
            ;
    };
};
```

Sizes and positions are in hundredths of a key, the rotation is in hundredths of a degree around the point `rx`, `ry`. The [ZMK documentation](https://zmk.dev/docs/development/hardware-integration/physical-layouts) describes the format and has a converter from other formats.

## Bundled geometries

| Name | Keys | Keymap names |
|---|---|---|
| `a_dux/default` | 34 | a_dux |
| `adv360pro/default` | 76 | adv360pro |
| `bdn9/bdn9` | 9 | bdn9 |
| `boardsource3x4/horizontal-layout` | 12 | boardsource3x4 |
| `boardsource3x4/vertical-layout` | 12 | boardsource3x4 |
| `common/60percent/all1u` | 66 | bt60, bt60_1_0_0, bt60_2_0_0, bt60_hs |
| `common/60percent/ansi` | 61 | bt60, bt60_1_0_0, bt60_2_0_0, bt60_hs, m60, nice60 |
| `common/60percent/hhkb` | 60 | bt60, bt60_1_0_0, bt60_2_0_0, bt60_hs |
| `common/60percent/iso` | 62 | bt60, bt60_1_0_0, bt60_2_0_0, bt60_hs |
| `common/65percent/all1u` | 71 | bt65 |
| `common/65percent/ansi` | 68 | bt65, tofu65 |
| `common/65percent/hhkb` | 65 | bt65 |
| `common/65percent/iso` | 69 | bt65 |
| `common/75percent/all1u` | 87 | bt75 |
| `common/75percent/ansi` | 84 | bt75 |
| `common/75percent/iso` | 85 | bt75 |
| `common/numpad/17_key` | 17 |  |
| `common/numpad/18_key` | 18 |  |
| `common/numpad/18_key_00` | 18 |  |
| `common/numpad/19_key_00` | 19 |  |
| `common/numpad/20_key` | 20 |  |
| `common/numpad/21_key` | 21 |  |
| `common/numpad/22_key` | 22 |  |
| `common/numpad/22_key_00` | 22 |  |
| `common/numpad/23_key_00` | 23 |  |
| `common/numpad/24_key` | 24 |  |
| `common/ortho_4x10/1x2u` | 39 |  |
| `common/ortho_4x10/all1u` | 40 |  |
| `common/ortho_4x12/1x2u` | 47 | planck |
| `common/ortho_4x12/2x2u` | 46 | planck |
| `common/ortho_4x12/all1u` | 48 | contra, crbn, planck |
| `common/ortho_5x12/1x2u` | 59 | preonic |
| `common/ortho_5x12/2x2u` | 58 | preonic |
| `common/ortho_5x12/all1u` | 60 | boardsource5x12, preonic |
| `common/tkl/ansi` | 87 |  |
| `cuddlykeyboards/ferris` | 34 | cradio, ferris, splitkb_aurora_sweep |
| `foostan/corne/5column` | 36 | corne, corneish_zen, jorne, splitkb_aurora_corne |
| `foostan/corne/6column` | 42 | corne, corneish_zen, jorne, splitkb_aurora_corne |
| `glove80/default` | 80 | glove80, glove80_lh, glove80_rh |
| `gtips/reviung41` | 41 | reviung41 |
| `hummingbird/default` | 30 | hummingbird |
| `jiran/full-with-pinky-numbers` | 56 | jiran |
| `jorne/full-with-pinky` | 44 | jorne |
| `josefadamcik/sofle` | 60 | sofle, splitkb_aurora_sofle |
| `kata0510/lily58` | 58 | lily58, splitkb_aurora_lily58 |
| `kgoh/jian/5column` | 36 | jian |
| `kgoh/jian/6column` | 42 | jian, jiran |
| `kgoh/jian/full` | 44 | jian, jiran |
| `kyria/5-column` | 44 | kyria, kyria_rev2, kyria_rev3 |
| `kyria/6-column` | 50 | kyria, kyria_rev2, kyria_rev3 |
| `lotus58/default` | 60 | lotus58 |
| `minivan_studio_tester/arrows` | 45 | minivan_studio_tester |
| `minivan_studio_tester/jetvan` | 43 | minivan_studio_tester |
| `minivan_studio_tester/southpaw` | 45 | minivan_studio_tester |
| `minivan_studio_tester/standard` | 44 | minivan_studio_tester |
| `murphpad/default` | 30 | murphpad |
| `murphpad/left-numpad` | 27 | murphpad |
| `murphpad/right-numpad` | 27 | murphpad |
| `qaz/big-bar` | 34 | qaz |
| `qaz/split-bar` | 37 | qaz |
| `qaz/split-big-bar` | 35 | qaz |
| `redox/default` | 70 | redox |
| `reviung34/dual-1u-34-keys` | 34 | reviung34 |
| `reviung34/single-2u-33-keys` | 33 | reviung34 |
| `tester_pro_micro/pro-micro-pinout` | 18 | tester_pro_micro |
| `tester_pro_micro/single-row` | 18 | tester_pro_micro |
| `tester_rpi_pico/rpi-pico-pinout` | 26 | tester_rpi_pico |
| `tester_rpi_pico/single-row` | 26 | tester_rpi_pico |
| `tester_xiao/single-row` | 11 | tester_xiao |
| `tester_xiao/xiao-pinout` | 11 | tester_xiao |
| `zmk_uno/direct-wire-layout` | 8 | zmk_uno, zmk_uno_split |
| `zmk_uno/matrix-layout` | 8 | zmk_uno, zmk_uno_split |

To refresh them from a ZMK checkout: `venv/bin/python tools/update_layouts.py PATH_TO_ZMK`, then update this table.
