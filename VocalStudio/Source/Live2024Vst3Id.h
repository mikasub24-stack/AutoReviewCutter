#pragma once
#include <bit>
#include <charconv>
#include <cstdint>
#include <optional>
#include <string_view>

namespace live2024 {
// Only the first V10 x64 shell contains the nine processors in this profile.
// Never initialise the unrelated second shell or legacy 9.7 shell.
inline bool allowedShell(std::string_view filename) noexcept {
    return filename=="waveshell1-vst3 10.0_x64.vst3";
}
// Canonical VST3 UID strings have four 32-bit words; this is JUCE's public
// PluginDescription::uniqueId representation for the pinned host version.
inline std::optional<std::int32_t> normalisedVst3Id(std::string_view cid) noexcept {
    if(cid.size()!=32)return {};
    std::uint32_t result=0;
    for(std::size_t i=0;i<cid.size();i+=8){
        std::uint32_t word=0;
        const auto* end=cid.data()+i+8;
        const auto parsed=std::from_chars(cid.data()+i,end,word,16);
        if(parsed.ec!=std::errc{}||parsed.ptr!=end)return {};
        result=result*31u+word;
    }
    return std::bit_cast<std::int32_t>(result);
}
}
