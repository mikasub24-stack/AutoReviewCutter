#pragma once
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <vector>

// A bounded reader for the verified HÁT LIVE 2024 layout, not a general CPR importer.
// Reads ordinary plugin-state data only; never saves or modifies a Cubase project.
namespace live2024 {
using namespace std::literals;
struct Effect {
    std::string name, cid, bus;
    int slot=0;
    std::vector<std::uint8_t> component, controller;
};
struct Profile {
    std::vector<Effect> effects;
    std::array<double,3> micSendDb{};
    double micDb=0, beatDb=0, masterDb=0;
    std::array<double,3> returnDb{};
};
struct Expected {std::string_view bus,name;int slot;};
inline constexpr std::array<Expected,20> layout{{
    {"VERB","ArtsAcousticReverb",1},{"VERB","FabFilter Pro-Q 3",2},
    {"VERB 2","RVerb Stereo",1},{"VERB 2","FabFilter Pro-Q 3",2},
    {"DELAY","SuperTap 2-Taps Stereo",1},{"DELAY","FabFilter Pro-Q 3",2},
    {"BEAT","SoundShifter Pitch Stereo",1},{"BEAT","Auto-Key",2},{"BEAT","FabFilter Pro-Q 3",3},
    {"MIC","NS1 Mono",1},{"MIC","Auto-Tune Pro",2},{"MIC","RVox Mono",3},
    {"MIC","FabFilter Pro-C 2",4},{"MIC","FabFilter Pro-Q 3",5},{"MIC","Red 2 EQ",6},
    {"MIC","CLA-2A Mono",7},{"MIC","RDeEsser Mono",8},{"MIC","C4 Mono",9},
    {"MASTER","T-RackS CS",1},{"MASTER","L2 Stereo",2}
}};
inline std::optional<Profile> parse(std::span<const std::uint8_t> bytes) {
    using SV=std::string_view;
    if(bytes.size()<24||bytes.size()>64u*1024u*1024u)return {};
    const SV data(reinterpret_cast<const char*>(bytes.data()),bytes.size());
    if(data.substr(0,4)!="RIFF"||data.substr(8,8)!="NUNDROOT")return {};
    constexpr SV record="VstCtrlInternalEffect\0"sv, nameKey="Plugin Name\0\0\x08"sv, cidKey="IDString\0\0\x08"sv;
    constexpr SV compKey="audioComponent\0\0\x02\0\x07"sv, ctrlKey="editController\0\0\x02\0\x07"sv;
    constexpr SV anchor="AnchorValue\0\0\x04"sv, folder="SendFolder\0"sv;
    auto number=[](SV s,std::size_t p,int size)->std::uint64_t{
        if(p>s.size()||static_cast<std::size_t>(size)>s.size()-p)return 0;
        std::uint64_t v=0;for(int i=0;i<size;++i)v=(v<<8)|static_cast<unsigned char>(s[p+i]);
        return v;
    };
    if(number(data,4,4)+12!=data.size())return {};
    auto field=[&](SV s,SV k,bool str)->std::optional<SV>{
        auto p=s.find(k);
        if(p==SV::npos)return {};
        p+=k.size();
        const auto len=number(s,p,4);
        if(p+4>s.size()||len>s.size()-p-4||len>1024u*1024u)return {};
        auto v=s.substr(p+4,static_cast<std::size_t>(len));
        if(str){auto end=v.find('\0');if(end==SV::npos)return {};v=v.substr(0,end);}
        return v;
    };
    std::array<std::size_t,21> offsets{};
    std::size_t p=0;
    for(std::size_t i=0;i<layout.size();++i){
        p=data.find(record,p);
        if(p==SV::npos)return {};
        offsets[i]=p;p+=record.size();
    }
    if(data.find(record,p)!=SV::npos)return {};
    offsets.back()=data.size();
    Profile out;
    out.effects.reserve(layout.size());
    for(std::size_t i=0;i<layout.size();++i){
        const auto s=data.substr(offsets[i],offsets[i+1]-offsets[i]);
        const auto n=field(s,nameKey,true),id=field(s,cidKey,true),c=field(s,compKey,false),t=field(s,ctrlKey,false);
        if(!n||*n!=layout[i].name||!id||id->size()<33||(*id)[32]!='-'||!c||c->empty()||!t)return {};
        const auto cid=id->substr(0,32);
        if(!std::all_of(cid.begin(),cid.end(),[](char a){return (a>='0'&&a<='9')||(a>='A'&&a<='F');}))return {};
        const auto* cp=reinterpret_cast<const std::uint8_t*>(c->data());
        const auto* tp=reinterpret_cast<const std::uint8_t*>(t->data());
        out.effects.push_back({std::string(*n),std::string(cid),std::string(layout[i].bus),layout[i].slot,
            {cp,cp+c->size()},{tp,tp+t->size()}});
    }
    auto safeDb=[](double x){return std::isfinite(x)&&x>=-85&&x<=12;};
    auto dbBefore=[&](std::size_t i)->std::optional<double>{
        auto found=data.rfind(anchor,i);
        if(found==SV::npos||i-found>3000)return {};
        const auto d=std::bit_cast<double>(number(data,found+anchor.size(),8));
        if(!safeDb(d))return {};
        return d;
    };
    const auto mic=dbBefore(offsets[9]),beat=dbBefore(offsets[6]),master=dbBefore(offsets[18]);
    if(!mic||!beat||!master)return {};
    out.micDb=*mic;out.beatDb=*beat;out.masterDb=*master;
    for(std::size_t i=0;i<3;++i){
        const auto f=dbBefore(offsets[i*2]);if(!f)return {};
        out.returnDb[i]=*f;
    }
    // This project's first three enabled slots address the three adjacent FX buses.
    // Refuse unknown IDs instead of guessing a send mapping.
    p=data.find(folder,offsets[17]);
    if(p==SV::npos||p>=offsets[18])return {};
    constexpr SV onKey="\x03On\0\0\x01"sv,outputKey="Output\0"sv,valueKey="Value\0\0\x01"sv;
    constexpr std::array<std::uint64_t,3> buses{28,31,34};
    for(std::size_t i=0;i<3;++i){
        const auto en=data.find(onKey,p);
        if(en==SV::npos||en>=offsets[18]||en-p>1800||number(data,en+onKey.size(),8)!=1)return {};
        const auto a=data.find(anchor,en),o=data.find(outputKey,en);
        if(a==SV::npos||o==SV::npos||a-en>400||o-en>400)return {};
        const auto v=data.find(valueKey,o+outputKey.size());
        if(v==SV::npos||v-o>150||number(data,v+valueKey.size(),8)!=buses[i])return {};
        const auto d=std::bit_cast<double>(number(data,a+anchor.size(),8));
        if(!safeDb(d))return {};
        out.micSendDb[i]=d;p=v+valueKey.size()+8;
    }
    return out;
}
inline std::vector<std::uint8_t> preset(const Effect& slot) {
    std::vector<std::uint8_t> result;
    auto text=[&](std::string_view s){for(char c:s)result.push_back(static_cast<std::uint8_t>(c));};
    auto le=[&](std::uint64_t v,int n){for(int i=0;i<n;++i){result.push_back(static_cast<std::uint8_t>(v&255u));v>>=8;}};
    if(slot.cid.size()!=32||slot.component.empty())return result;
    text("VST3");le(1,4);text(slot.cid);
    constexpr std::uint64_t head=48;
    le(head+slot.component.size()+slot.controller.size(),8);
    result.insert(result.end(),slot.component.begin(),slot.component.end());
    result.insert(result.end(),slot.controller.begin(),slot.controller.end());
    text("List");le(slot.controller.empty()?1:2,4);
    text("Comp");le(head,8);le(slot.component.size(),8);
    if(!slot.controller.empty()){text("Cont");le(head+slot.component.size(),8);le(slot.controller.size(),8);}
    return result;
}
}
