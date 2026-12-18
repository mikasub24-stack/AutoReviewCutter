#pragma once
#include <algorithm>
#include <array>
#include <cctype>
#include <filesystem>
#include <string>
#include <vector>

namespace vocal {

enum class FxSlot { Tuner, EQ, Compressor, DeEsser, Room, Echo, Count };
struct ProbedFx {
    std::string vendor,name,stableId;
    bool verified=false; // populated from isolated format scan + smoke render, not filenames
    int latencySamples=-1;
};
struct FxChoice {std::string stableId;bool bundled() const noexcept{return stableId.empty();}};
inline std::string normalizedFx(std::string s){
    std::string a;
    for(unsigned char c:s)if(c<128&&std::isalnum(c))a.push_back(static_cast<char>(std::tolower(c)));
    return a;
}
// Discover bundles only; enumeration never loads a DLL, changes user settings,
// traverses junctions/symlinks, or reads above the supplied standard VST roots.
inline std::vector<std::filesystem::path> vstBundleCandidates(const std::vector<std::filesystem::path>& roots){
    namespace fs=std::filesystem;
    std::vector<fs::path> out;
    auto scan=[&](auto&& self,const fs::path& here,int depth)->void{
        if(depth>7)return;
        std::error_code ec;
        if(fs::is_symlink(fs::symlink_status(here,ec))||ec)return;
        fs::directory_iterator itr(here,fs::directory_options::skip_permission_denied,ec),end;
        for(;itr!=end;itr.increment(ec)){
            if(ec)break;
            const auto path=itr->path();
            const auto st=itr->symlink_status(ec);
            if(ec){ec.clear();continue;}
            if(fs::is_symlink(st))continue;
            if(normalizedFx(path.extension().string())=="vst3"){
                if(fs::is_regular_file(st)||fs::is_directory(st))out.push_back(path);
            }else if(fs::is_directory(st))self(self,path,depth+1);
        }
    };
    for(const auto& root:roots)scan(scan,root,0);
    std::sort(out.begin(),out.end());out.erase(std::unique(out.begin(),out.end()),out.end());
    return out;
}

inline auto selectVocalFx(const std::vector<ProbedFx>& choices,double rate,std::string existingTuner={}){
    constexpr auto count=static_cast<std::size_t>(FxSlot::Count);
    std::array<FxChoice,count> result{};
    result[0].stableId=std::move(existingTuner);
    std::array<int,count> scores{};
    const auto accepts=[](const std::string& n,const char* product){return n==product;};
    auto set=[&](FxSlot slot,const ProbedFx& p,int score){
        const auto i=static_cast<std::size_t>(slot);
        if(i==0&&scores[0]==0&&!result[0].stableId.empty())return;
        if(score>scores[i]||(score==scores[i]&&p.stableId<result[i].stableId)){
            result[i].stableId=p.stableId;scores[i]=score;
        }
    };
    for(const auto& p:choices){
        // Stay conservative for live monitoring; bypass high-latency configs.
        if(!p.verified||p.stableId.empty()||p.latencySamples<0||p.latencySamples>rate*.004)continue;
        const auto v=normalizedFx(p.vendor),n=normalizedFx(p.name);
        if(v=="antares"||v=="antarestech"||v=="antaresaudiotechnologies"){
            if(accepts(n,"autotunepro")||accepts(n,"autotuneartist")||accepts(n,"autotunerealtime"))set(FxSlot::Tuner,p,5);
        }else if(v=="fabfilter"){
            if(accepts(n,"fabfilterproq4")||accepts(n,"proq4"))set(FxSlot::EQ,p,10);
            if(accepts(n,"fabfilterproq3")||accepts(n,"proq3"))set(FxSlot::EQ,p,9);
            if(accepts(n,"fabfilterpror2")||accepts(n,"pror2"))set(FxSlot::Room,p,10);
            if(accepts(n,"fabfilterpror")||accepts(n,"pror"))set(FxSlot::Room,p,9);
            if(accepts(n,"fabfilterproc2")||accepts(n,"proc2"))set(FxSlot::Compressor,p,10);
            if(accepts(n,"fabfilterprods")||accepts(n,"prods"))set(FxSlot::DeEsser,p,10);
            if(accepts(n,"fabfiltertimeless2")||accepts(n,"timeless2"))set(FxSlot::Echo,p,10);
        }else if(v=="waves"||v=="wavesaudio"){
            if(accepts(n,"rvoxmono")||accepts(n,"rvoxstereo")||accepts(n,"rvocals"))set(FxSlot::Compressor,p,8);
            if(accepts(n,"deessermono")||accepts(n,"deesserstereo")||accepts(n,"deesser"))set(FxSlot::DeEsser,p,8);
            if(accepts(n,"hdelaystereo")||accepts(n,"hdelay"))set(FxSlot::Echo,p,8);
        }else if(v=="tokyodawnlabs"||v=="tdr"){
            if(accepts(n,"tdrnova")||accepts(n,"nova"))set(FxSlot::EQ,p,7);
        }
    }
    return result;
}
}
