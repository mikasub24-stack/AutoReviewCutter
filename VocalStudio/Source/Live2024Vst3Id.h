#pragma once
#include <bit>
#include <charconv>
#include <cstdint>
#include <optional>
#include <string_view>

namespace live2024 {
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
