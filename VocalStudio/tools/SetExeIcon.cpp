// Replaces the icon of a Windows executable with the images of an .ico file.
// Used after the browser bootstrap is copied to VocalStudio.exe, so Explorer, the taskbar and shortcuts show the app icon.
// Usage: SetExeIcon <exe> <ico>. A failure only costs the icon, so the build keeps going and the reason is printed.
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#pragma pack(push, 2)
struct IconDir { WORD reserved, type, count; };
struct IconDirEntry { BYTE w, h, colors, reserved; WORD planes, bits; DWORD bytes, offset; };
struct GroupEntry { BYTE w, h, colors, reserved; WORD planes, bits; DWORD bytes; WORD id; };
#pragma pack(pop)

namespace {
struct Name { bool numeric = false; WORD id = 0; std::wstring text; WORD lang = 0; };
struct Collect { std::vector<Name> names; };

BOOL CALLBACK onLanguage(HMODULE, LPCWSTR, LPCWSTR name, WORD lang, LONG_PTR param) {
    auto& list = reinterpret_cast<Collect*>(param)->names;
    Name n;
    if (IS_INTRESOURCE(name)) { n.numeric = true; n.id = WORD(reinterpret_cast<uintptr_t>(name)); }
    else n.text = name;
    n.lang = lang;
    list.push_back(n);
    return TRUE;
}
BOOL CALLBACK onName(HMODULE module, LPCWSTR type, LPWSTR name, LONG_PTR param) {
    EnumResourceLanguagesW(module, type, name, onLanguage, param);
    return TRUE;
}
bool readFile(const wchar_t* path, std::vector<BYTE>& out) {
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER size{};
    bool ok = GetFileSizeEx(f, &size) && size.QuadPart > 0 && size.QuadPart < 16 * 1024 * 1024;
    if (ok) {
        out.resize(size_t(size.QuadPart));
        DWORD got = 0;
        ok = ReadFile(f, out.data(), DWORD(out.size()), &got, nullptr) && got == out.size();
    }
    CloseHandle(f);
    return ok;
}
int fail(const char* why) { std::fprintf(stderr, "SetExeIcon: icon not changed: %s\n", why); return 0; }
}

int wmain(int argc, wchar_t** argv) {
    if (argc != 3) { std::fprintf(stderr, "usage: SetExeIcon <exe> <ico>\n"); return 2; }
    std::vector<BYTE> ico;
    if (!readFile(argv[2], ico) || ico.size() < sizeof(IconDir)) return fail("cannot read the .ico file");
    const auto* dir = reinterpret_cast<const IconDir*>(ico.data());
    if (dir->reserved != 0 || dir->type != 1 || dir->count == 0 || dir->count > 32) return fail("not a valid .ico file");
    const auto* entries = reinterpret_cast<const IconDirEntry*>(ico.data() + sizeof(IconDir));
    if (ico.size() < sizeof(IconDir) + sizeof(IconDirEntry) * dir->count) return fail("truncated .ico directory");
    for (WORD i = 0; i < dir->count; ++i)
        if (size_t(entries[i].offset) + entries[i].bytes > ico.size()) return fail("truncated .ico image");

    SetFileAttributesW(argv[1], FILE_ATTRIBUTE_NORMAL);
    Collect existing;
    if (HMODULE m = LoadLibraryExW(argv[1], nullptr, LOAD_LIBRARY_AS_DATAFILE)) {
        EnumResourceNamesW(m, RT_GROUP_ICON, onName, reinterpret_cast<LONG_PTR>(&existing));
        FreeLibrary(m);
    }
    HANDLE update = BeginUpdateResourceW(argv[1], FALSE);
    if (!update) return fail("cannot open the executable for resource update");
    bool ok = true;
    // Remove the icon groups the executable came with, so Windows has only ours to pick.
    for (const auto& n : existing.names)
        ok = UpdateResourceW(update, RT_GROUP_ICON, n.numeric ? MAKEINTRESOURCEW(n.id) : n.text.c_str(), n.lang, nullptr, 0) && ok;
    std::vector<BYTE> group(sizeof(IconDir) + sizeof(GroupEntry) * dir->count);
    auto* gd = reinterpret_cast<IconDir*>(group.data());
    gd->reserved = 0; gd->type = 1; gd->count = dir->count;
    auto* ge = reinterpret_cast<GroupEntry*>(group.data() + sizeof(IconDir));
    for (WORD i = 0; i < dir->count; ++i) {
        const WORD id = WORD(100 + i);
        ge[i] = { entries[i].w, entries[i].h, entries[i].colors, 0, entries[i].planes, entries[i].bits, entries[i].bytes, id };
        ok = UpdateResourceW(update, RT_ICON, MAKEINTRESOURCEW(id), 0, const_cast<BYTE*>(ico.data() + entries[i].offset), entries[i].bytes) && ok;
    }
    ok = UpdateResourceW(update, RT_GROUP_ICON, MAKEINTRESOURCEW(1), 0, group.data(), DWORD(group.size())) && ok;
    if (!EndUpdateResourceW(update, !ok)) return fail("could not write the resources");
    if (!ok) return fail("a resource update step failed; the file was left as it was");
    std::printf("SetExeIcon: %u icon images written\n", unsigned(dir->count));
    return 0;
}
