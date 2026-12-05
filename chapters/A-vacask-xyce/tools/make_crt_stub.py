"""Write a minimal COFF object with the two CRT symbols an OSDI DLL needs.

OpenVAF-Reloaded on Windows links each compiled Verilog-A model into a DLL
with the MSVC linker and expects msvcrt.lib to supply _DllMainCRTStartup and
_fltused. Without Visual Studio installed we use LLVM lld-link as link.exe and
build msvcrt.lib from this object:

    python make_crt_stub.py crt_stub.obj
    link.exe /lib /out:msvcrt.lib crt_stub.obj      (link.exe = lld-link)

_DllMainCRTStartup simply returns TRUE (mov eax,1 ; ret); _fltused is an int.
"""
import struct
import sys

text = bytes([0xB8, 0x01, 0x00, 0x00, 0x00, 0xC3])  # mov eax,1 ; ret
data = b"\x00\x00\x00\x00"

n_sect = 2
hdr_size, sect_size = 20, 40
p_text = hdr_size + n_sect * sect_size
p_data = p_text + len(text)
p_sym = p_data + len(data)

strtab_names = [b"_DllMainCRTStartup"]
strtab = b""
offsets = {}
for s in strtab_names:
    offsets[s] = 4 + len(strtab)
    strtab += s + b"\x00"
strtab = struct.pack("<I", 4 + len(strtab)) + strtab


def sym(name, value, section, typ, sclass=2):
    if len(name) <= 8:
        n = name.ljust(8, b"\x00")
    else:
        n = struct.pack("<II", 0, offsets[name])
    return n + struct.pack("<IhHBB", value, section, typ, sclass, 0)


syms = sym(b"_DllMainCRTStartup", 0, 1, 0x20) + sym(b"_fltused", 0, 2, 0)
header = struct.pack("<HHIIIHH", 0x8664, n_sect, 0, p_sym, 2, 0, 0)
s_text = struct.pack("<8sIIIIIIHHI", b".text", 0, 0, len(text), p_text, 0, 0, 0, 0, 0x60500020)
s_data = struct.pack("<8sIIIIIIHHI", b".data", 0, 0, len(data), p_data, 0, 0, 0, 0, 0xC0300040)

out = sys.argv[1] if len(sys.argv) > 1 else "crt_stub.obj"
with open(out, "wb") as f:
    f.write(header + s_text + s_data + text + data + syms + strtab)
print("wrote", out)
