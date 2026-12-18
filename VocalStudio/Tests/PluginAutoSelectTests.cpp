#include "PluginAutoSelect.h"
#include <stdexcept>
#include <filesystem>
#include <fstream>
#include <iostream>
void require(bool condition){ if(!condition) throw std::runtime_error("FX automatch test"); }
int main(int argc,char** argv){
    require(argc==2);
    const std::filesystem::path root(argv[1]);
    std::filesystem::create_directories(root/"Folder"/"Valid.vst3"/"Contents");
    std::ofstream(root/"WaveShell1-VST3.VST3").put('\n');
    std::ofstream(root/"Other.dll").put('\n');
    auto packages=vocal::vstBundleCandidates({root,root});
    require(packages.size()==2);
    using vocal::FxSlot;
    auto choice=vocal::selectVocalFx({
        {"FabFilter","Pro-Q 4","q4-unsafe-latency",true,2000},
        {"FabFilter","Pro-Q 3","q3",true,0},
        {"Waves","H-Delay Stereo","echo",true,10},
        {"Waves","DeEsser Stereo","deess-unprobed",false,0},
        {"Waves","R-Vox Mono","comp",true,20},
        {"Renamed","Pro-Q 4","fake",true,0},
        {"Antares","Auto-Tune Pro","candidate-tune",true,0}
    },48000,"existing-tune");
    const auto get=[&](FxSlot slot){return choice[static_cast<std::size_t>(slot)];};
    require(get(FxSlot::Tuner).stableId=="existing-tune");
    require(get(FxSlot::EQ).stableId=="q3"&&get(FxSlot::Echo).stableId=="echo");
    require(get(FxSlot::Compressor).stableId=="comp"&&get(FxSlot::DeEsser).bundled()&&get(FxSlot::Room).bundled());
    std::cout<<"PASS: bundle discovery, no duplicates, role policy, latency gating, preserve tuner, bundled fallback\n";
}
