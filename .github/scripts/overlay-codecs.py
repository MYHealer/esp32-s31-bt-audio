"""Use the project's vendor-codec host with the ESP-IDF 6.2 platform."""

from pathlib import Path
from shutil import copy2, copytree
import os
import sys


def main():
    idf, fork = map(Path, sys.argv[1:])
    bt = idf / "components/bt"
    host = bt / "host/bluedroid"
    fork_host = fork / "components/bt/host/bluedroid"
    copytree(fork_host, host, dirs_exist_ok=True)

    patches = Path(__file__).resolve().parents[2] / "fork_patches"
    for directory, files in {
        "btc/profile/std/a2dp": ["btc_av.c"],
        "btc/profile/std/include": ["btc_av.h"],
        "bta/include/bta": ["bta_av_api.h"],
        "api/include/api": ["esp_a2dp_api.h"],
        "stack/a2dp": ["a2dp_vendor_ldacbt_decoder.c", "a2dp_vendor_lhdcv5_decoder.c"],
        "stack/include/stack": ["a2dp_vendor_mihc_constants.h"],
    }.items():
        for name in files:
            copy2(patches / name, host / directory / name)

    btc_av = host / "btc/profile/std/a2dp/btc_av.c"
    btc_source = btc_av.read_text()
    btc_av.write_text(btc_source.replace(
        '#include "stack/a2dp_vendor_ldac_constants.h"',
        '#include "stack/a2dp_vendor_ldac_constants.h"\n#include "stack/a2dp_vendor_mihc_constants.h"',
        1,
    ))
    if os.environ.get("S31_WITHOUT_MIHC") != "ON":
        if not any(host.rglob("mihc_pvq.h")):
            raise SystemExit("The full build requires the separate MIHC CELT sources (mihc_pvq.h).")
        for name in ("a2dp_vendor_mihc.c", "a2dp_vendor_mihc_decoder.c"):
            copy2(patches / name, host / "stack/a2dp" / name)
        copy2(patches / "a2dp_vendor_mihc.h", host / "stack/include/stack/a2dp_vendor_mihc.h")

    # Keep the 6.2 component registration and controller libraries.
    cmake = bt / "CMakeLists.txt"
    source = cmake.read_text()
    anchor = "    register_ble_log_idf_commit()"
    if source.count(anchor) != 1:
        raise SystemExit("Could not find the IDF 6.2 Bluetooth build hooks")
    flags = """    target_compile_options(${COMPONENT_LIB} PRIVATE
        -Wno-error=unterminated-string-initialization
        -Wno-error=type-limits -Wno-error=shift-negative-value)
    if(CONFIG_BT_A2DP_OPUS_DECODER)
        target_compile_definitions(${COMPONENT_LIB} PRIVATE HAVE_CONFIG_H)
    endif()
    if(CONFIG_BT_A2DP_AAC_DECODER)
        target_compile_definitions(${COMPONENT_LIB} PRIVATE ESP32)
    endif()
"""
    cmake.write_text(source.replace(anchor, flags + anchor))


if __name__ == "__main__":
    main()
