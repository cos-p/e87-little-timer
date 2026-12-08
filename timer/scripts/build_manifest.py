#!/usr/bin/env python3
"""Validate the candidate container and record what it does (and does not) prove."""
from pathlib import Path
import datetime
import hashlib
import json
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / 'vendor/jieli-ble-badge-research'
OUT = ROOT / 'timer/build'
sys.path.insert(0, str(RESEARCH / 'tools/ufw-repack'))
from repack_ufw import parse_ufw, jl_crc16, crc16_ccitt_false


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise SystemExit('Candidate validation failed: ' + message)


base_path = RESEARCH / 'firmware/custom-fw-ac707n.ufw'
candidate_path = OUT / 'little-timer-reference-CANDIDATE.ufw'
app_path = OUT / 'little-timer-reference-app.bin'
base = parse_ufw(base_path.read_bytes())
candidate = parse_ufw(candidate_path.read_bytes())
raw, app = candidate.raw, app_path.read_bytes()
inner = raw[candidate.inner_offset:]
check(len(raw) == len(base.raw), 'container length changed')
check(candidate.chipkey == base.chipkey == 0x9847, 'reference chipkey differs')
check(jl_crc16(candidate.header_plain[2:64]) == struct.unpack_from('<H', candidate.header_plain)[0], 'UFW header CRC')
check(jl_crc16(inner[0x40:0x40+candidate.numents*0x50]) == struct.unpack_from('<H', candidate.header_plain, 2)[0], 'UFW directory CRC')
check(crc16_ccitt_false(inner) == struct.unpack_from('<H', raw, 25)[0], 'Qix wrapper CRC')
check(raw[:25] == base.raw[:25], 'Qix wrapper metadata changed')
check(candidate.numents == base.numents, 'UFW entry count differs')
preserved = {}
inherited_unverified_crcs = []
for old, entry in zip(base.entries, candidate.entries):
    check((old.name, old.eoffset, old.esize) == (entry.name, entry.eoffset, entry.esize), 'UFW layout changed')
    data = inner[entry.eoffset:entry.eoffset+entry.esize]
    if entry.name == 'flash.bin':
        check(jl_crc16(data) == entry.edcrc, 'UFW flash data CRC')
    if entry.name != 'flash.bin':
        old_data = base.raw[base.inner_offset+old.eoffset:base.inner_offset+old.eoffset+old.esize]
        check(data == old_data, 'non-application UFW data changed: ' + entry.name)
        check(entry.edcrc == old.edcrc, 'inherited CRC metadata changed: ' + entry.name)
        if jl_crc16(data) != entry.edcrc:
            inherited_unverified_crcs.append('ufw/' + entry.name)
        preserved['ufw/' + entry.name] = sha(data)

entries = candidate.jlfs_top + candidate.jlfs_app_dir
old_entries = {entry.name: entry for entry in base.jlfs_top + base.jlfs_app_dir}
for entry in entries:
    header = entry.plain_header
    check(jl_crc16(header[2:32]) == struct.unpack_from('<H', header)[0], 'JLFS header CRC: ' + entry.name)
    # FFFF marks virtual/unmaterialised partitions, not a valid payload CRC.
    if entry.data_crc != 0xffff:
        data = candidate.flash_bin_plain[entry.data_offset:entry.data_offset+entry.data_size]
        check(len(data) == entry.data_size, 'truncated JLFS data: ' + entry.name)
        if jl_crc16(data) != entry.data_crc:
            # The reference parser leaves some bootloader payloads encoded.
            # Do not falsely certify their CRC. Require byte-identical data and
            # CRC metadata to the pinned, previously flashed reference instead.
            old = old_entries[entry.name]
            old_data = base.flash_bin_plain[old.data_offset:old.data_offset+old.data_size]
            check(data == old_data and entry.data_crc == old.data_crc,
                  'changed payload has invalid CRC: ' + entry.name)
            inherited_unverified_crcs.append('jlfs/' + entry.name)
    if entry.name in ('uboot.boot', 'isd_config.ini', 'key_mac', 'otp_cfg'):
        old = old_entries[entry.name]
        check((entry.data_offset, entry.data_size, entry.plain_header) ==
              (old.data_offset, old.data_size, old.plain_header),
              'protected reference partition metadata changed: ' + entry.name)
        if entry.data_offset + entry.data_size > len(candidate.flash_bin_plain):
            # key_mac/otp can be described but absent from an app-only container.
            # This verifies the layout, not the contents of the physical badge.
            preserved['jlfs-metadata/' + entry.name] = sha(entry.plain_header)
            continue
        data = candidate.flash_bin_plain[entry.data_offset:entry.data_offset+entry.data_size]
        old_data = base.flash_bin_plain[old.data_offset:old.data_offset+old.data_size]
        check(len(data) == entry.data_size and data == old_data, 'protected reference data changed: ' + entry.name)
        preserved['jlfs/' + entry.name] = sha(data)
slot = next(entry for entry in entries if entry.name == 'app.bin')
data = candidate.flash_bin_plain[slot.data_offset:slot.data_offset+slot.data_size]
check(data == app + b'\xff' * (slot.data_size-len(app)), 'embedded application is not our build plus padding')

sources = {}
for folder in ('core', 'firmware', 'scripts'):
    for path in sorted((ROOT / 'timer' / folder).rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            sources[str(path.relative_to(ROOT))] = sha(path.read_bytes())
# Record actual patched SDK inputs, including vendor libraries, rather than
# treating the upstream Git commit as the complete build provenance.
sdk = RESEARCH / 'tools/community-re/jieli-sdks/e_badge_707_sdk_200/SDK'
sdk_inputs = {}
for path in sorted(sdk.rglob('*')):
    if not path.is_file() or 'objs' in path.relative_to(sdk).parts:
        continue
    if path.suffix in ('.c', '.h', '.inc', '.S', '.s', '.a', '.ld', '.mk', '.cfg', '.ini') or path.name in ('Makefile', 'makefile'):
        sdk_inputs[str(path.relative_to(sdk))] = sha(path.read_bytes())
(OUT / 'sdk-input-sha256.json').write_text(json.dumps(sdk_inputs, indent=2) + '\n')
with (OUT / 'sdk-working-tree.patch').open('wb') as patch:
    subprocess.run(['git', '-C', str(sdk.parent), 'diff', '--binary', 'HEAD'], stdout=patch, check=True)
manifest = {
    'built_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'status': 'REFERENCE BOARD CANDIDATE: NOT INSTALLED OR VERIFIED ON OUR UNIT',
    'research_commit': subprocess.check_output(['git', '-C', str(RESEARCH), 'rev-parse', 'HEAD'], text=True).strip(),
    'sdk_commit': subprocess.check_output(['git', '-C', str(RESEARCH / 'tools/community-re/jieli-sdks/e_badge_707_sdk_200'), 'rev-parse', 'HEAD'], text=True).strip(),
    'toolchain_archive_sha256': sha((OUT / 'jieli-toolchain.tar.xz').read_bytes()),
    'toolchain_archive_version': '20260730.1',
    'reference_base_sha256': sha(base.raw),
    'candidate_sha256': sha(raw),
    'candidate_bytes': len(raw),
    'app_sha256': sha(app),
    'app_bytes': len(app),
    'app_slot_bytes': slot.data_size,
    'headroom_bytes': slot.data_size-len(app),
    'reference_chipkey': '0x9847 (not established for our badge)',
    'validated': ['Qix CRC', 'UFW header/list/flash CRCs', 'JLFS header CRCs', 'changed application payload CRCs', 'embedded app matches local build', 'reference bootloader/config payloads and key_mac/otp partition metadata unchanged'],
    'inherited_payload_crcs_not_independently_validated': inherited_unverified_crcs,
    'not_validated': ['our unit chipkey', 'our unit panel/touch/pin assignments', 'our unit flash geometry', 'on-device operation or clock accuracy', 'stock backup/recovery'],
    'preserved_reference_data_sha256': preserved,
    'source_sha256': sources,
    'sdk_input_inventory_sha256': sha((OUT / 'sdk-input-sha256.json').read_bytes()),
    'sdk_working_tree_patch_sha256': sha((OUT / 'sdk-working-tree.patch').read_bytes()),
    'compiler_executable_sha256': sha((OUT / 'toolchain/pi32v2/bin/clang').read_bytes()),
    'firmware_build_log_sha256': sha((OUT / 'firmware-build.log').read_bytes()),
    'sdk_inventory_scope': 'C, headers, includes, assembly, libraries, linker scripts, make/config files; excludes objs. Inventory is not a reproducible-build proof.',
}
(OUT / 'candidate-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
print(f'Validated candidate container: app {len(app):,} bytes; {slot.data_size-len(app):,} bytes headroom.')
print('This validates packaging against the reference base, not compatibility with our badge.')
