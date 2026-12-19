#pragma once
#include "Live2024Preset.h"

namespace live2024 {
struct LegacyBank {
    std::uint32_t id;
    std::span<const std::uint8_t> payload;
};
// The CPR embeds a VstW header followed by a big-endian chunk-based FXB.
// Recognize only the observed bank format; never pass an unknown state to a DLL.
inline std::optional<LegacyBank> legacyBank(const Effect& e) {
    const std::span<const std::uint8_t> s(e.component);
    if(s.size()<177 || s.size()>1024*1024 || !e.controller.empty()
        || e.cid.size()!=32 || !e.cid.starts_with("565354"))return {};
    const std::string_view str(reinterpret_cast<const char*>(s.data()),s.size());
    auto be=[&](std::size_t i){
        return (std::uint32_t(s[i])<<24)|(std::uint32_t(s[i+1])<<16)
             |(std::uint32_t(s[i+2])<<8)|std::uint32_t(s[i+3]);
    };
    if(str.substr(0,4)!="VstW" || be(4)!=8 || be(8)!=1
       || str.substr(16,4)!="CcnK" || be(20)!=s.size()-24
       || str.substr(24,4)!="FBCh" || be(28)!=2
       || be(172)!=s.size()-176)return {};
    std::uint32_t id=0;
    for(const char x:e.cid.substr(6,8)){
        if(!(x>='0'&&x<='9')&&!(x>='A'&&x<='F'))return {};
        id=(id<<4)|std::uint32_t(x<='9'?x-'0':x-'A'+10);
    }
    if(id==0||id!=be(32))return {};
    return LegacyBank{id,s.subspan(176)};
}
}
